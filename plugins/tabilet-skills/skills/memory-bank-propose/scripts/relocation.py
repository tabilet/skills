"""Reconstruct a current-to-current move from approved bytes. Never write project files."""
from collections import Counter
import difflib
from pathlib import Path, PurePosixPath
import posixpath
import re
from urllib.parse import quote, urlsplit, urlunsplit

from batch_checks import (before_bytes, destination_tokens, local_target, markdown_inventory,
                          project_path)
from current_chapters import CHAPTER_MARKER, CHAPTER_REGISTRY, chapter_files, chapter_lines, chapter_target
from heavy_cleanup import digest


def pinned(root, name, spec):
    path = project_path(root, name)
    if spec is None:
        return None
    if set(spec) == {"base", "sha256"}:
        if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", spec["base"]):
            raise ValueError("pin the full baseline commit")
        data = before_bytes(path, spec["base"], None)
    elif set(spec) == {"saved", "sha256"}:
        saved = Path(spec["saved"])
        if not saved.is_absolute() or saved.resolve().is_relative_to(root):
            raise ValueError("before-images must be absolute scratch paths outside the project")
        data = saved.read_bytes()
    else:
        raise ValueError(f"{name}: expected a saved or committed before-image and digest")
    if digest(data) != spec["sha256"]:
        raise ValueError(f"{name}: stale before-image")
    return data


def moved_target(source, chapter, href, destinations):
    canonical = local_target(source, href)
    if canonical is None:
        return href
    path, fragment = canonical
    if path == source and fragment in destinations:
        path = destinations[fragment]
    url = urlsplit(href)
    if url.path.startswith("/") and path == canonical[0]:
        return href
    relative = "" if path == chapter and fragment else posixpath.relpath(path, posixpath.dirname(chapter))
    replacement = urlunsplit(("", "", quote(relative, safe="/-._~"), url.query, url.fragment))
    if local_target(chapter, replacement) != (path, fragment):
        raise ValueError(f"cannot preserve link target {href}")
    return replacement


def chapter_moves(root, source, original, specs, sections):
    titles = []
    original_anchors, original_links, _ = markdown_inventory(original, headings=titles, unique_ids=True)
    headings = {line: (title, anchor) for line, _, _, title, anchor in titles}
    destinations = {}
    moves = []
    new_paths = set()
    last = 0
    for spec in specs:
        name = spec["path"]
        chapter_target(source, name)
        project_path(root, name)
        if spec["before"] is not None or name in new_paths:
            raise ValueError(f"new chapter must have one absent destination: {name}")
        new_paths.add(name)
        section = sections[spec["line"]]
        if section["level"] != 2 or section["start"] < last:
            raise ValueError("expected distinct H2 chapters in source order")
        last = section["subtree_end"]
        title, anchor = headings[spec["line"]]
        if destination_tokens(("# " + title).encode()):
            raise ValueError("unclassified link in relocated chapter heading")
        start, end = spec["start"], spec["end"]
        if not (type(start) is int and type(end) is int and section["start"] < start < end <= last
                and original[start-1:start] == b"\n"):
            raise ValueError("body must start on a line inside its approved H2")
        intro = original[section["start"]:start].split(b"\n", 1)[1]
        if not any(line.strip() and not line.lstrip().startswith((b"#", b"<", b"```", b"~~~"))
                   for line in intro.splitlines()):
            raise ValueError("retain a meaningful introduction at the original landing")
        # Blank separator lines before the next heading stay in the startup file.
        boundary = last
        if last < len(original):
            for line in reversed(original[start:last].splitlines(keepends=True)):
                if line.strip(b" \t\r\n"):
                    break
                boundary -= len(line)
        if end != boundary:
            raise ValueError("body end differs from the chapter/separator boundary")
        body = original[start:end]
        anchors, links, _ = markdown_inventory(body)
        aliases = spec["aliases"]
        first_line = original.count(b"\n", 0, start) + 1
        last_line = first_line + len(body.splitlines()) - 1
        before_links = Counter((n - first_line + 1, href, missing) for n, href, missing in original_links
                               if first_line <= n <= last_line)
        if before_links != Counter(links):
            raise ValueError("chapter boundary changes link or literal context")
        moved_headings = [a for n, _, _, _, a in titles if first_line <= n <= section["subtree_end_line"]]
        if any(a not in anchors for a in moved_headings):
            raise ValueError("moved heading identity depends on its original document")
        if Counter(aliases) != anchors or any(not re.fullmatch(r"[\w.-]+", a)
                or original_anchors[a] != 1 or a in destinations for a in aliases):
            raise ValueError("moved anchors need unique, exact aliases at their owning stub")
        destinations.update(dict.fromkeys(aliases, name))
        moves.append((spec, title, anchor))
    return moves, destinations, original_anchors


def rewrite_body(source, name, body, start, destinations, expected):
    edits = []
    shifted = bytearray()
    pos = 0
    for first, last, href in destination_tokens(body):
        new = moved_target(source, name, href, destinations)
        if new == href:
            continue
        edits.append(dict(start=start+first, end=start+last, old=href, new=new))
        shifted.extend(body[pos:first] + new.encode())
        pos = last
    shifted.extend(body[pos:])
    if edits != expected:
        raise ValueError(f"{name}: approved destination-token rewrites differ; expected {edits!r}")
    return bytes(shifted), edits


def verify_destinations(root, source, outputs, moves):
    def expected_text(path):
        if path in outputs:
            return outputs[path].decode()
        file = project_path(root, path)
        if not file.is_file():
            raise ValueError(f"expected a regular Markdown file: {path}")
        return file.read_bytes().decode()
    rows = chapter_files(source, outputs[source].decode(), expected_text)
    registered = {row["path"] for row in rows}
    if any(spec["path"] not in registered for spec, _, _ in moves):
        raise ValueError("chapter missing its owning stub")
    # Check all rewritten local links in their final context. A preserved alias
    # keeps inbound references from frozen and untouched documents meaningful.
    anchors_by_path = {}
    for spec, _, _ in moves:
        name = spec["path"]
        for _, href, _ in markdown_inventory(outputs[name])[1]:
            resolved = local_target(name, href)
            if resolved is None:
                continue
            path, fragment = resolved
            target = root if path == "." else project_path(root, path)
            if path not in outputs and not target.exists():
                raise ValueError(f"{name}: unresolved moved link {href}")
            if fragment and path.lower().endswith((".md", ".markdown")):
                if path not in anchors_by_path:
                    anchors_by_path[path] = markdown_inventory(expected_text(path).encode())[0]
                if anchors_by_path[path][fragment] != 1:
                    raise ValueError(f"{name}: unresolved or ambiguous moved fragment {href}")
    return rows


def append_journal(plan, source, original, stub, maps, prefix):
    heading = plan["entry_heading"]
    if not isinstance(heading, str) or not heading.strip() or len(heading.splitlines()) != 1:
        raise ValueError("expected a single journal entry heading")
    prior_headings = []
    markdown_inventory(prefix or b"", headings=prior_headings)
    if any(title == heading for _, _, _, title, _ in prior_headings):
        raise ValueError("journal entry heading already exists")
    lines = [f"## {heading}", "", plan["reason"], "",
             f"- {source}: {len(original)} bytes ({digest(original)}) to {len(stub)} bytes ({digest(stub)})."]
    for row in maps:
        lines.append(f"- {source} [{row['start']},{row['end']}) to {row['path']}: "
                     f"{row['before_bytes']} bytes ({row['before_sha256']}) to "
                     f"{row['after_bytes']} bytes ({row['after_sha256']}).")
    prefix = prefix or b""
    separator = b""
    if prefix:
        separator = b"\n" if prefix.endswith(b"\n") else b"\n\n"
    return prefix + separator + ("\n".join(lines) + "\n").encode()


def plan_outputs(root, plan, sections_for):
    source = plan["source"]
    journal = plan["journal"]
    if not re.fullmatch(r"tabilet/docs/history/knowledge(?:/(?:STG-[0-9]{2,}-|[0-9]{4}-)?part-[1-9][0-9]*)?\.md", journal):
        raise ValueError("expected an adopted knowledge journal")
    original = pinned(root, source, plan["before"])
    prefix = pinned(root, journal, plan["journal_before"])
    if not original or not plan["chapters"] or not plan["reason"].strip():
        raise ValueError("expected source bytes, a move reason and named chapters")
    inputs = {source: original, journal: prefix}
    outputs = {}
    sections = {row["line"]: row for row in sections_for(original)}
    moves, destinations, original_anchors = chapter_moves(root, source, original, plan["chapters"], sections)
    inputs.update({spec["path"]: None for spec, _, _ in moves})
    stub = bytearray()
    cursor = 0
    maps = []
    for spec, title, anchor in moves:
        name, start, end = spec["path"], spec["start"], spec["end"]
        newline = b"\r\n" if original[start-2:start] == b"\r\n" else b"\n"
        body = original[start:end]
        shifted, edits = rewrite_body(source, name, body, start, destinations, spec["rewrites"])
        back = posixpath.relpath(source, posixpath.dirname(name)) + "#" + anchor
        header = newline.join([f"# {title}".encode(), b"", f"[{PurePosixPath(source).name}]({back})".encode(), b"", b""])
        chapter = header + shifted
        outputs[name] = chapter
        targets = markdown_inventory(chapter, unique_ids=True)[0]
        if any(targets[a] != 1 for a in spec["aliases"]):
            raise ValueError(f"{name}: moved anchor has no unique destination")
        stub.extend(original[cursor:start])
        for alias in spec["aliases"]:
            stub.extend(f'<a id="{alias}"></a>'.encode() + newline)
        stub.extend(CHAPTER_MARKER.encode() + newline)
        stub.extend(f"Current design: [{name}]({chapter_target(source, name)})".encode() + newline)
        cursor = end
        lines = chapter.splitlines()
        whitespace = [i for i, line in enumerate(lines, 1) if line.endswith((b" ", b"\t"))]
        maps.append(dict(path=name, heading=title, aliases=spec["aliases"], start=start, end=end,
                         before_bytes=len(body), after_bytes=len(chapter), before_sha256=digest(body),
                         after_sha256=digest(chapter), rewrites=edits, trailing_whitespace_lines=whitespace,
                         blank_final_line=bool(lines and not lines[-1].strip())))
    stub.extend(original[cursor:])
    if not any(line == CHAPTER_REGISTRY for _, line in chapter_lines(original.decode())):
        first_heading = sections[plan["chapters"][0]["line"]]["start"]
        eol = b"\r\n" if original[first_heading:].split(b"\n", 1)[0].endswith(b"\r") else b"\n"
        stub[first_heading:first_heading] = CHAPTER_REGISTRY.encode() + eol + eol
    outputs[source] = bytes(stub)
    if markdown_inventory(outputs[source], unique_ids=True)[0] != original_anchors:
        raise ValueError("startup anchor identity changed; revise boundaries or aliases")
    rows = verify_destinations(root, source, outputs, moves)
    outputs[journal] = append_journal(plan, source, original, stub, maps, prefix)
    if any(len(data) > 4 * 1024 * 1024 for data in outputs.values()):
        raise ValueError("projected output exceeds the 4 MiB reader limit")
    chapter_bytes = sum(row["bytes"] for row in rows)
    sizes = dict(startup_bytes=len(stub), registered_chapters=rows, chapter_bytes=chapter_bytes,
                 combined_bytes=len(stub) + chapter_bytes, journal_growth=len(outputs[journal]) - len(prefix or b""))
    return inputs, outputs, maps, sizes


def git_patch(inputs, outputs):
    patch = bytearray()
    for name, after in outputs.items():
        before = inputs[name]
        name = name.encode()
        patch.extend(b"diff --git a/" + name + b" b/" + name + b"\n")
        if before is None:
            patch.extend(b"new file mode 100644\n")
        lines = difflib.diff_bytes(difflib.unified_diff, (before or b"").splitlines(True), after.splitlines(True),
                                   b"/dev/null" if before is None else b"a/" + name, b"b/" + name)
        for line in lines:
            patch.extend(line)
            if not line.endswith(b"\n"):
                patch.extend(b"\n\\ No newline at end of file\n")
    return bytes(patch)


def run(root, plan, sections_for, verify, output):
    inputs, outputs, maps, sizes = plan_outputs(root, plan, sections_for)
    actual = {}
    for name in outputs:
        path = project_path(root, name)
        if path.exists() and not path.is_file():
            raise ValueError(f"expected a regular file: {name}")
        actual[name] = path.read_bytes() if path.exists() else None
    if actual == outputs:
        state = "complete"
    elif actual == inputs and not verify:
        state = "ready"
    else:
        different = [name for name in outputs if actual[name] != outputs[name]]
        raise ValueError("mixed, stale or incomplete worktree: " + ", ".join(different))
    patch = git_patch(inputs, outputs)
    if output is not None:
        if state == "complete":
            raise ValueError("already complete; do not reapply")
        if output.resolve().is_relative_to(root):
            raise ValueError("emit the patch outside the project")
        with output.open("xb") as stream:
            stream.write(patch)
    files = {name: dict(bytes=len(data), sha256=digest(data), before_bytes=len(inputs[name] or b""),
                        before_sha256=digest(inputs[name]) if inputs[name] is not None else None)
             for name, data in outputs.items()}
    return dict(state=state, chapters=maps, patch_sha256=digest(patch), files=files, **sizes)
