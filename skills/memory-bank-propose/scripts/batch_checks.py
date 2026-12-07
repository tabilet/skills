"""Offline comparisons for the Propose consolidation CLI. All offsets are raw bytes."""
from collections import Counter, defaultdict
import hashlib
import html
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit
import unicodedata

from current_chapters import (CHAPTER_OWNERS, INLINE_CODE, chapter_documents, chapter_text,
                              literal_span_declarations, strip_markdown_comments)


def local_git_env():
    return dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
                GIT_GRAFT_FILE=os.devnull, GIT_NO_REPLACE_OBJECTS="1",
                GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, env=local_git_env()).stdout


def raw_line_span(data, first, last):
    """Git line numbers use LF. Preserve CR and a missing final newline."""
    lines = data.split(b"\n")
    if (type(first) != int or type(last) != int or
            first < 1 or last < first or last > len(lines) - int(lines[-1] == b"")):
        raise ValueError("range outside source")
    return b"\n".join(lines[first - 1:last]) + (b"\n" if last < len(lines) else b"")


def commit_id(root, revision):
    return git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip().decode("ascii")


def project_path(root, name):
    """Record paths are relative to the project and cannot follow symlinks."""
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("expected a project-relative path")
    relative = PurePosixPath(name)
    if not relative.parts or relative.is_absolute() or ".." in relative.parts or ":" in relative.parts[0]:
        raise ValueError(f"invalid project-relative path: {name}")
    result = root
    for part in relative.parts:
        result = result / part
        if result.is_symlink():
            raise ValueError(f"symlink in project-relative path: {name}")
    return result


def knowledge_files(bank):
    """Yield the display name, path and raw bytes of each current knowledge file."""
    bank = Path(os.path.abspath(bank))
    installed = bank.name == "memory-bank" and bank.parent.name == "tabilet"
    if installed:
        root = bank.parent.parent.resolve()
        bank = project_path(root, "tabilet/memory-bank")
    for stem in CHAPTER_OWNERS:
        name = stem + ".md"
        owner = bank / name
        if owner.is_symlink():
            raise ValueError(f"symlink in knowledge inventory: {owner}")
        if not owner.is_file():
            continue
        data = owner.read_bytes()
        yield name, owner, data
        if installed:
            relative = owner.relative_to(root).as_posix()
            for row, text in chapter_documents(relative, data.decode(), lambda p: chapter_text(root, p)):
                yield row["path"], root / row["path"], text.encode()


def before_bytes(file, base, before):
    if before is not None:
        return before.read_bytes()
    root = Path(os.fsdecode(git(file.parent, "rev-parse", "--show-toplevel").rstrip(b"\n")))
    name = Path(os.path.abspath(file)).relative_to(root).as_posix()
    return git(root, "cat-file", "blob", f"{commit_id(root, base)}:{name}")


OPEN_FENCE = re.compile(rb" {0,3}(`{3,}|~{3,})([^\r\n]*)")


def next_fence(line, fence):
    marker = OPEN_FENCE.fullmatch(line)
    if marker:
        if fence:
            if marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                return b""
        elif marker[1][0] != 96 or b"`" not in marker[2]:
            return marker[1]
    return fence


def markdown_lines(data):
    """Yield numbered raw lines, distinguishing fence bodies from their delimiters."""
    fence = b""
    for number, raw in enumerate(data.splitlines(keepends=True), 1):
        line = raw.rstrip(b"\r\n")
        following = next_fence(line, fence)
        if fence:
            kind = "body" if following else "close"
        else:
            kind = "open" if following else "prose"
        fence = following
        yield number, kind, raw


def fenced_bytes(path, opening_line):
    chunks = []
    collecting = False
    for number, kind, raw in markdown_lines(path.read_bytes()):
        if number == opening_line:
            if kind != "open":
                break
            collecting = True
        elif collecting:
            if kind == "close":
                return b"".join(chunks)
            chunks.append(raw)
    raise ValueError(f"{path.name}:{opening_line}: expected a complete literal fence")


def verify_batch(root, file, plan, before):
    if not isinstance(plan, dict) or set(plan) - {"dispositions"} != {"source", "before_sha256", "edits"}:
        raise ValueError("expected source, before_sha256 and edits in the approved plan")
    if project_path(root, plan["source"]) != Path(os.path.abspath(file)) or not isinstance(plan["edits"], list):
        raise ValueError("plan source or edit list does not match")
    if hashlib.sha256(before).hexdigest() != plan["before_sha256"]:
        raise ValueError("before-image SHA-256 does not match the approved plan")
    expected = bytearray()
    counts = dict.fromkeys(("archived", "git_reference", "link_repair", "routine_text", "insertion"), 0)
    details = []
    cursor = 0
    for edit in plan["edits"]:
        required = {"start", "end", "replacement"}
        if not isinstance(edit, dict) or not required <= edit.keys():
            raise ValueError("invalid edit in the approved plan")
        start, end, replacement = edit["start"], edit["end"], edit["replacement"]
        if type(start) != int or type(end) != int or not cursor <= start <= end <= len(before):
            raise ValueError("invalid, overlapping or unordered byte range")
        if not isinstance(replacement, str):
            raise ValueError("replacement must be the approved UTF-8 text")
        excerpt = before[start:end]
        extra = edit.keys() - required
        if excerpt and extra == {"archive", "fence_line", "sha256"}:
            if type(edit["fence_line"]) != int or hashlib.sha256(excerpt).hexdigest() != edit["sha256"]:
                raise ValueError(f"invalid fence line or source span digest at byte {start}")
            recovered = fenced_bytes(project_path(root, edit["archive"]), edit["fence_line"])
            # Markdown requires a separator before the closing fence even if the source ended mid-line.
            endings = (b"",) if excerpt.endswith(b"\n") else (b"", b"\n", b"\r\n")
            if all(recovered != excerpt + ending for ending in endings):
                raise ValueError(f"archived fence differs from source bytes [{start},{end})")
            kind = "archived"
        elif excerpt and extra == {"git_reference"}:
            locator = edit["git_reference"]
            if not isinstance(locator, dict) or not {"commit", "path", "first_line", "last_line", "sha256"} <= locator.keys():
                raise ValueError("incomplete Git excerpt locator")
            commit = locator["commit"]
            if (not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit)
                    or locator["path"] != plan["source"] or commit_id(root, commit) != commit
                    or locator["sha256"] != hashlib.sha256(excerpt).hexdigest()):
                raise ValueError("Git excerpt identity differs from the approved source")
            blob = git(root, "cat-file", "blob", f"{commit}:{plan['source']}")
            if raw_line_span(blob, locator["first_line"], locator["last_line"]) != excerpt:
                raise ValueError("Git excerpt differs from the before-image")
            kind = "git_reference"
            details.append(dict(kind=kind, start=start, end=end, note="Remote reachability not checked here."))
        elif excerpt and extra == {"old_link"}:
            if not isinstance(edit["old_link"], str) or excerpt != edit["old_link"].encode() or not replacement:
                raise ValueError("link repair differs from the approved original or is empty")
            if not all(INLINE.fullmatch(value) for value in (edit["old_link"], replacement)):
                raise ValueError("link repair requires one complete Markdown link on each side")
            kind = "link_repair"
        elif excerpt and extra == {"old_text"}:
            if (not isinstance(edit["old_text"], str) or excerpt != edit["old_text"].encode("utf-8")
                    or not replacement.strip()):
                raise ValueError("routine wording edit requires the exact original text and a nonblank replacement")
            kind = "routine_text"
            details.append(dict(kind=kind, start=start, end=end, note="Not preserved (routine edit)."))
        elif excerpt or extra:
            raise ValueError("each removal needs a literal fence, Git excerpt, approved link repair or routine wording edit")
        else:
            kind = "insertion"
        counts[kind] += 1
        expected.extend(before[cursor:start])
        expected.extend(replacement.encode("utf-8"))
        cursor = end
    expected.extend(before[cursor:])
    actual = file.read_bytes()
    if actual != expected:
        mismatch = next((i for i, (wanted, got) in enumerate(zip(expected, actual)) if wanted != got),
                        min(len(expected), len(actual)))
        raise ValueError(f"after-image differs from approved edits at byte {mismatch}")
    return {"verified_edits": len(plan["edits"]), "edit_counts": counts, "review_details": details,
            "after_bytes": len(actual),
            "after_sha256": hashlib.sha256(actual).hexdigest()}


# Inline destinations may be enclosed in angle brackets or contain balanced parentheses.
BARE = r"(?:\\.|[^\s()\\]|\((?:\\.|[^\s()\\]|\([^()\s]*\))*\))*"
LABEL = r"\[(?:\\.|[^\[\]\\]|\[[^\[\]]*\])*\]"
INLINE = re.compile(r"!?(?P<label>" + LABEL + r")\(\s*(?:<(?P<angle>[^>\n]*)>|(?P<bare>" + BARE
                    + r"))(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)")
DEFINITION = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*(?:<([^>]+)>|(\S+))")
HTML_TAG = re.compile(r"<(?:a|img)\b[^>]*>", re.I)
ATTR = re.compile(r"""\s(id|name|href|src)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", re.I)
ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*)|$)")
REFERENCE = re.compile(r"\[([^\[\]]*)\](?:\[([^\]]*)\])?")
LIST_MARKER = rb"(?:[-+*]|[0-9]{1,9}[.)])"
LIST_ITEM = re.compile(rb" {0,3}(" + LIST_MARKER + rb")( +|$)")
LIST_INDENT = re.compile(rb"[ \t]*(?:" + LIST_MARKER + rb"[ \t]+)*")
THEMATIC = re.compile(rb" {0,3}([*_-])(?:[ \t]*\1){2,}[ \t]*")
SETEXT = re.compile(r" {0,3}(?:=+|-+)\s*")


def inventory_prose(data):
    """Read headings and links at their indentation relative to the current list item."""
    item_columns = []
    paragraph = False
    fence = b""
    fence_column = 0
    in_comment = False
    for number, raw in enumerate(data.splitlines(), 1):
        line = raw
        if in_comment:
            _, close, line = line.partition(b"-->")
            in_comment = not close
            if not line:
                continue
        if b"\t" in line:
            prefix = LIST_INDENT.match(line)[0]
            line = prefix.expandtabs(4) + line[len(prefix):]
        if not line.strip():
            paragraph = False
            continue
        indent = len(line) - len(line.lstrip(b" "))
        if fence:
            if indent >= fence_column:
                fence = next_fence(line[fence_column:], fence)
                continue
            # A fence in a list item also ends when its enclosing item ends.
            fence = b""
        while item_columns and indent < item_columns[-1]:
            item_columns.pop()
            paragraph = False
        column = item_columns[-1] if item_columns else 0
        content = line[column:]
        while (item := LIST_ITEM.match(content)) and not THEMATIC.fullmatch(content):
            if paragraph and (not content[item.end():] or
                              (item[1][:1].isdigit() and int(item[1][:-1]) != 1)):
                break  # Empty items and ordered starts other than 1 cannot interrupt a paragraph.
            padding = len(item[2])
            column += item.end(1) + (padding if 1 <= padding <= 4 else 1)
            item_columns.append(column)
            content = line[column:]
            paragraph = False
        fence = next_fence(content, b"")
        if fence:
            fence_column = column
            paragraph = False
            continue
        if content.startswith(b"    ") and not paragraph:
            continue  # Indented code can start only outside an open paragraph.
        text, in_comment = strip_markdown_comments(content.decode("utf-8"))
        yield number, text, paragraph
        paragraph = bool(text.strip() and not (
            ATX.match(text) or DEFINITION.match(text) or THEMATIC.fullmatch(content)
            or (paragraph and SETEXT.fullmatch(text))))


def heading_slug(title):
    # Delimiters around emphasized text are not part of the rendered title.
    # Preserve underscores inside identifiers and literal inline code.
    def prose(value):
        value = re.sub(r"<[^>]+>", "", value)
        return re.sub(r"(?<!\w)(_+)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", value)

    title = INLINE.sub(lambda m: m[0].split("](", 1)[0].removeprefix("!").removeprefix("["), title)
    chunks = []
    start = 0
    for match in INLINE_CODE.finditer(title):
        chunks.extend((prose(title[start:match.start()]), match[2]))
        start = match.end()
    title = "".join(chunks) + prose(title[start:])
    title = html.unescape(title).strip().lower()
    return "".join(c for c in title if c in "-_ " or unicodedata.category(c)[0] in "LMN").replace(" ", "-")


def markdown_inventory(data, *, headings=None, prior_labels=(), unique_ids=False):
    anchors, links, definitions, references = Counter(), [], {}, []
    used = set()
    suffixes = Counter()
    previous = ""
    for number, line, continues in inventory_prose(data):
        heading = ATX.match(line)
        title = re.sub(r"\s+#+\s*$", "", heading[2] or "") if heading else None
        if continues and previous.strip() and SETEXT.fullmatch(line):
            title = previous.strip()
        if title is not None:
            explicit = re.search(r"\s+\{#([^}\s]+)\}\s*$", title)
            base = explicit[1] if explicit else heading_slug(title)
            if unique_ids and explicit and base in used:
                raise ValueError(f"duplicate explicit heading ID {base!r} at line {number}")
            anchor = base
            while anchor in used:
                suffixes[base] += 1
                anchor = f"{base}-{suffixes[base]}"
            used.add(anchor)
            anchors[anchor] += 1
            if headings is not None:
                start = number if heading else number - 1
                level = len(heading[1]) if heading else (1 if line.lstrip().startswith("=") else 2)
                headings.append((start, number, level, title, anchor))
        previous = line if title is None else ""
        line = INLINE_CODE.sub(lambda m: " " * len(m[0]), line)
        definition = DEFINITION.match(line)
        if definition:
            definitions.setdefault(" ".join(definition[1].lower().split()), definition[2] or definition[3])
            continue
        for tag in HTML_TAG.finditer(line):
            for attr in ATTR.finditer(tag[0]):
                value = html.unescape(next(v for v in attr.groups()[1:] if v is not None))
                if attr[1].lower() in ("id", "name"):
                    anchors[value] += 1
                else:
                    links.append((number, value, False))
        def inline(match):
            links.append((number, match["angle"] if match["angle"] is not None else match["bare"], False))
            return " "
        line = INLINE.sub(inline, HTML_TAG.sub(" ", line))
        for match in REFERENCE.finditer(line):
            key = " ".join((match[2] or match[1]).lower().split())
            references.append((number, key, match[2] is not None))
    for number, key, explicit in references:
        if key in definitions:
            links.append((number, definitions[key], False))
        elif explicit or key in prior_labels:
            links.append((number, f"[{key}]", True))
    if unique_ids and any(count != 1 for count in anchors.values()):
        raise ValueError("duplicate anchor IDs in relocation document")
    return anchors, sorted(links), set(definitions)


def anchor_report(data, before=None):
    anchors, _, _ = markdown_inventory(data)
    result = {"anchors": dict(anchors)}
    if before is not None:
        prior, _, _ = markdown_inventory(before)
        result.update(before=dict(prior), added=dict(anchors - prior), removed=dict(prior - anchors))
    return result


def local_target(source, target):
    link = urlsplit(html.unescape(re.sub(r"\\([() ])", r"\1", target)))
    if link.scheme or link.netloc:
        return None
    path = unquote(link.path)
    if path.startswith("/"):
        dest = posixpath.normpath(path.lstrip("/"))
    elif path:
        dest = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
    else:
        dest = source
    return dest, unquote(link.fragment)


def project_names(root, saved):
    if saved:
        names = []
        for directory, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d != ".git" and not (Path(directory)/d).is_symlink()]
            names.extend((Path(directory)/f).relative_to(root).as_posix() for f in files)
    else:
        if git(root, "rev-parse", "--show-prefix").strip():
            raise ValueError("links requires the repository root")
        names = map(os.fsdecode, git(root, "ls-files", "-z", "--cached", "--others",
                                     "--exclude-standard").split(b"\0"))
    return names


def tree_inventory(root, base=None, *, saved=False, prior_labels=None):
    """Read path names for every target and parse only Markdown sources."""
    paths = set()
    docs = {}
    if base is not None:
        tree = git(root, "ls-tree", "-rz", commit_id(root, base))
        blobs = []
        for entry in tree.split(b"\0"):
            if not entry:
                continue
            meta, name = entry.split(b"\t", 1)
            mode, _, oid = meta.split()
            if mode not in (b"100644", b"100755"):
                continue
            path = os.fsdecode(name)
            paths.add(path)
            if path.lower().endswith((".md", ".markdown")):
                blobs.append((path, oid))
        # Batch reads avoid starting Git once per historical document.
        with subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"], env=local_git_env(),
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as reader:
            try:
                for path, oid in blobs:
                    reader.stdin.write(oid + b"\n")
                    reader.stdin.flush()
                    header = reader.stdout.readline().split()
                    if len(header) != 3 or header[:2] != [oid, b"blob"]:
                        raise ValueError(f"missing baseline blob for {path}")
                    size = int(header[2])
                    content = reader.stdout.read(size)
                    if len(content) != size or reader.stdout.read(1) != b"\n":
                        raise ValueError(f"incomplete baseline blob for {path}")
                    docs[path] = markdown_inventory(content)
            finally:
                reader.stdin.close()
            if reader.wait() != 0:
                raise ValueError("failed to read baseline Git objects")
    else:
        names = project_names(root, saved)
        for name in names:
            if not name:
                continue
            try:
                file = project_path(root, name)
            except ValueError:
                continue
            if not file.is_file():
                continue
            paths.add(name)
            if name.lower().endswith((".md", ".markdown")):
                docs[name] = markdown_inventory(file.read_bytes(), prior_labels=(prior_labels or {}).get(name, ()))
    dirs = {str(parent) for name in paths for parent in PurePosixPath(name).parents}
    occurrences, broken = defaultdict(list), defaultdict(list)
    for name, (_, links, _) in docs.items():
        for line, target, missing_definition in links:
            key = (name, target)
            if missing_definition:
                occurrences[key].append(line)
                broken[key].append(line)
                continue
            resolved = local_target(name, target)
            if resolved is None:
                continue
            dest, fragment = resolved
            occurrences[key].append(line)
            if (dest not in paths and dest not in dirs or
                    fragment and dest in docs and fragment not in docs[dest][0]):
                broken[key].append(line)
    return occurrences, broken, {path: doc[2] for path, doc in docs.items() if doc[2]}


def link_report(root, base, before_dir):
    if before_dir is not None and not before_dir.is_dir():
        raise ValueError("expected a saved project directory")
    prior = tree_inventory(before_dir or root, base, saved=before_dir is not None)
    current = tree_inventory(root, saved=not (root / ".git").exists() and before_dir is not None,
                             prior_labels=prior[2])
    def added(now, old):
        return [dict(source=name, target=target, line=line) for (name, target), lines in sorted(now.items())
                for line in lines[len(old.get((name, target), ())):]]
    return {"new_links": added(current[0], prior[0]), "newly_unresolved": added(current[1], prior[1])}


def historical_links(name, data, declared):
    """Read literal record bodies in original coordinates, retaining physical line numbers."""
    retired = re.fullmatch(r"tabilet/docs/history/(?:status|amend|option)-.+\.md", name)
    dated = name in declared
    journal = re.fullmatch(r"tabilet/docs/history/knowledge(?:/(?:STG-[0-9]{2,}-|[0-9]{4}-)?part-[1-9][0-9]*)?\.md", name)
    if not (retired or dated or journal):
        return
    sources = {}
    base = None
    section = None
    opening = None
    body = []
    for number, kind, raw in markdown_lines(data):
        line = raw.decode().strip()
        if kind == "prose":
            field = re.fullmatch(r"(?:[-+*]\s+)?(?:\*\*)?(Source status|Source specification|Source path|Original base|Source)"
                                 r"(?:[.:]\*\*|(?:\*\*)?:)\s+(?:`([^`]+)`|([^\s`]+))"
                                 r"(?:\s+[—–-]\s+#{1,6}\s+.+)?", line, re.I)
            if field:
                key = field[1].lower()
                value = (field[2] or field[3]).partition("#")[0]
                sources[key] = value
                if dated or journal:
                    base = value
            if line.startswith("## "):
                section = {"## Milestone specification": "source specification",
                           "## Status record": "source status"}.get(line)
                if dated:
                    base = sources.get("source path")
                elif journal:
                    base = None  # Each journal entry identifies its own original source.
        elif kind == "open" and (retired and section or dated and re.match(r"^`{5,}", line)
                                 or journal and re.fullmatch(r"(?:`{3,}|~{3,})\s*(?:(?:md|markdown|text)(?:\s+.*)?)?", line, re.I)):
            opening = number
            body = []
        elif opening is not None:
            if kind == "close":
                original = sources.get(section) if retired else base
                for offset, target, missing in markdown_inventory(b"".join(body))[1]:
                    yield opening + offset, target, missing, original
                opening = None
            else:
                body.append(raw)


def inbound_report(root, source):
    target_file = project_path(root, source)
    anchors = markdown_inventory(target_file.read_bytes())[0]
    history_index = project_path(root, "tabilet/docs/history/index.md")
    declared = {}
    if history_index.is_file():
        declared = {"tabilet/docs/history/" + name: sha for name, sha in
                    literal_span_declarations(history_index.read_text(encoding="utf-8")).items()}
    rows = []
    for name in sorted(project_names(root, saved=not (root / ".git").exists())):
        if not name.lower().endswith((".md", ".markdown")):
            continue
        try:
            file = project_path(root, name)
        except ValueError:
            continue
        if not file.is_file():
            continue
        data = file.read_bytes()
        if name in declared and hashlib.sha256(data).hexdigest() != declared[name]:
            raise ValueError(f"declared literal-span digest mismatch: {name}")
        frozen = (name in declared or bool(re.fullmatch(
            r"tabilet/(?:docs/history/(?:(?:status|amend|option)-[^/]+|knowledge(?:/[^/]+)?)|docs/archive-[A-Z][0-9]+|evolution/(?:prompt|result)-v[0-9]+)\.md",
            name)))
        links = [(n, href, missing, name) for n, href, missing in markdown_inventory(data)[1]]
        links.extend(historical_links(name, data, declared))
        for number, href, missing, base in links:
            if base:
                try:
                    project_path(root, base)
                except ValueError:
                    base = None
            resolved = local_target(base or name, href)
            if missing or resolved is None:
                continue
            dest, fragment = resolved
            if base and dest != source:
                continue
            rows.append(dict(source=name, line=number, token=href, base=base,
                             target=dest if base else None, fragment=fragment,
                             baseline="unknown base" if not base else
                             "resolved" if not fragment or anchors[fragment] else "already broken",
                             origin="same-file" if name == source else "frozen" if frozen else "maintained"))
    return rows


def destination_tokens(data):
    """Return editable byte ranges in proven inline links. Hold unfamiliar link syntax."""
    tokens = []
    classified = Counter()
    lines = data.splitlines(keepends=True)
    offsets = [0]
    for raw in lines:
        offsets.append(offsets[-1] + len(raw))
    for number, content, _ in inventory_prose(data):
        raw = lines[number-1].rstrip(b"\r\n")
        # inventory_prose removes list indentation. Use the original line for byte offsets.
        line = raw.decode()
        visible = INLINE_CODE.sub(lambda m: " " * len(m[0]), line)
        visible = re.sub(r"<!--[^<>]*?-->", lambda m: " " * len(m[0]), visible)
        if "`" in visible or re.search(r"\\[!\[\]]", visible):
            raise ValueError(f"unclassified inline code or escaped link at moved line {number}")
        residual = INLINE.sub(lambda m: " " * len(m[0]), visible)
        for tag in re.finditer(r"</?([A-Za-z][\w-]*)\b[^>]*>", residual):
            if tag[1].lower() not in ("a", "b", "br", "code", "em", "i", "strong", "sub", "sup"):
                raise ValueError(f"unclassified HTML at moved line {number}")
        if re.search(r"\[|\]\(|<!--|-->|<\s*(?:https?://|[^>]*(?:href|src)\s*=)|!\{", residual, re.I):
            raise ValueError(f"unclassified link form at moved line {number}")
        for match in INLINE.finditer(visible):
            if re.search(r"[\[<]", match["label"][1:-1]):
                raise ValueError(f"unclassified nested link label at moved line {number}")
            field = "angle" if match["angle"] is not None else "bare"
            first, last = match.span(field)
            base = offsets[number-1]
            classified[number, line[first:last]] += 1
            tokens.append((base + len(line[:first].encode()), base + len(line[:last].encode()), line[first:last]))
    # A scanner disagreement (e.g. a definition or a multiline comment) holds the move.
    scanned = Counter((n, href) for n, href, _ in markdown_inventory(data)[1])
    if scanned != classified:
        raise ValueError("unclassified moved link inventory")
    return tokens
