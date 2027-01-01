#!/usr/bin/env python3
"""Build and verify disposable read-only milestone working-memory briefs."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Any

GENERATOR_VERSION = "tabilet.working-memory/v1"
MANIFEST_SCHEMA = "tabilet.working-memory/v1"
WORKING_MEMORY_THRESHOLD_BYTES = 400_000
SMALL_LESSONS_BYTES = 16_384
TIER3_STUB_MIN_BYTES = 2_048

BANNER_FIRST_LINE = "> **GENERATED READ-ONLY VIEW — DO NOT EDIT.**"
META_PREFIX = "<!-- tabilet:working-memory-meta "
META_SUFFIX = " -->"

MILESTONE_ID_RE = re.compile(r"^[A-Z][0-9]{2,}(?:-[0-9]{2})?$")
ROOT_HEADING_PREFIX_RE = re.compile(r"^([A-Z][0-9]{2,})(?:$|\s|-(?!\d)|[–—:])")
STATUS_MARKER_RE = re.compile(r"`\[(?: |\+|~|!|X|-)\]`")
FND_ID_RE = re.compile(r"\bFND-\d+\b")
LINK_RE = re.compile(r"(!?\[[^\]]*\]\()([^)\s]+)([^)]*\))")
EXPLICIT_ID_RE = re.compile(r"\s*\{#([A-Za-z0-9_.:-]+)\}\s*$")
ATX_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")

MILESTONE_BOILERPLATE_TITLES = frozenset({
    "candidate directions",
    "out of scope",
    "new review intake",
    "long-term memory and retirement",
    "consolidate before retiring",
    "keep active memory small",
    "retire a closed milestone",
    "additional milestone examples",
})


class BuildError(Exception):
    """Structural failure preventing a valid working-memory brief."""


@dataclass
class Heading:
    """One ATX heading outside code fences."""

    level: int
    raw_title: str
    title: str
    slug: str
    explicit_id: str | None
    line_start: int
    section_end: int
    raw_line: str


@dataclass
class LeafUnit:
    """Non-overlapping line span within a source file."""

    rel_path: str
    heading: Heading | None
    title: str
    level: int
    line_start: int
    line_end: int
    text: str
    byte_len: int
    sha256: str
    primary: bool = False
    included: bool = True
    stub_reason: str = ""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _est_tokens_range(char_count: int) -> str:
    low = max(1, round(char_count / 4.0)) if char_count else 0
    high = max(1, round(char_count / 3.5)) if char_count else 0
    return f"~{low:,}-{high:,}"


def _est_tokens_mid(char_count: int) -> int:
    return max(1, round(char_count / 3.75)) if char_count else 0


def _scan_fences(text: str):
    """Yield (1-based line_no, raw_line, stripped, indent, inside_or_fence_marker)."""
    fence_char = ""
    fence_len = 0
    for line_no, raw in enumerate(text.splitlines(keepends=True), 1):
        line_no_nl = raw.rstrip("\r\n")
        stripped = line_no_nl.lstrip(" ")
        indent = len(line_no_nl) - len(stripped)
        match = re.match(r"(`{3,}|~{3,})(.*)$", stripped) if indent <= 3 else None
        if match:
            token, tail = match.group(1), match.group(2)
            if not fence_char:
                if token[0] == "~" or "`" not in tail:
                    fence_char = token[0]
                    fence_len = len(token)
                    yield line_no, raw, stripped, indent, True
                    continue
            elif token[0] == fence_char and len(token) >= fence_len and not tail.strip():
                fence_char = ""
                fence_len = 0
                yield line_no, raw, stripped, indent, True
                continue
        yield line_no, raw, stripped, indent, bool(fence_char)


def _slugify(title: str) -> str:
    cleaned = re.sub(r"[`*]", "", title).strip().lower()
    cleaned = re.sub(r"[^\w\s-]", "", cleaned, flags=re.UNICODE)
    return re.sub(r"\s+", "-", cleaned.strip("-"))


def parse_headings(text: str) -> tuple[list[Heading], list[str]]:
    """Parse ATX headings outside fenced blocks and compute section end lines."""
    lines = text.splitlines(keepends=True)
    raw_headings: list[tuple[int, int, str, str, str | None, str]] = []
    for line_no, _raw, stripped, indent, fenced in _scan_fences(text):
        if fenced or indent > 3:
            continue
        match = ATX_HEADING_RE.match(stripped)
        if not match:
            continue
        level = len(match.group(1))
        raw_title = match.group(2).strip()
        explicit = None
        id_match = EXPLICIT_ID_RE.search(raw_title)
        title = raw_title
        if id_match:
            explicit = id_match.group(1)
            title = raw_title[: id_match.start()].strip()
        slug = explicit or _slugify(title)
        raw_headings.append((line_no, level, raw_title, title, explicit, slug))

    total_lines = len(lines)
    headings: list[Heading] = []
    for idx, (line_no, level, raw_title, title, explicit, slug) in enumerate(raw_headings):
        end_line = total_lines
        for nxt_line, nxt_level, *_ in raw_headings[idx + 1:]:
            if nxt_level <= level:
                end_line = nxt_line - 1
                break
        headings.append(
            Heading(
                level=level,
                raw_title=raw_title,
                title=title,
                slug=slug,
                explicit_id=explicit,
                line_start=line_no,
                section_end=end_line,
                raw_line=lines[line_no - 1].rstrip("\r\n"),
            )
        )
    return headings, lines


def build_leaf_units(rel_path: str, text: str) -> tuple[list[LeafUnit], list[Heading], list[str]]:
    """Split a Markdown file into non-overlapping leaf line units."""
    headings, lines = parse_headings(text)
    total_lines = len(lines)
    if not lines:
        return [], headings, lines
    if not headings:
        raw_text = "".join(lines)
        return [
            LeafUnit(
                rel_path=rel_path,
                heading=None,
                title="(document)",
                level=0,
                line_start=1,
                line_end=total_lines,
                text=raw_text,
                byte_len=len(raw_text.encode("utf-8")),
                sha256=_sha256_text(raw_text),
            )
        ], headings, lines

    units: list[LeafUnit] = []
    first_h_line = headings[0].line_start
    if first_h_line > 1:
        preamble = "".join(lines[: first_h_line - 1])
        if preamble.strip():
            units.append(
                LeafUnit(
                    rel_path=rel_path,
                    heading=None,
                    title="(preamble)",
                    level=0,
                    line_start=1,
                    line_end=first_h_line - 1,
                    text=preamble,
                    byte_len=len(preamble.encode("utf-8")),
                    sha256=_sha256_text(preamble),
                )
            )

    for idx, heading in enumerate(headings):
        start = heading.line_start
        end = headings[idx + 1].line_start - 1 if idx + 1 < len(headings) else total_lines
        chunk = "".join(lines[start - 1: end])
        units.append(
            LeafUnit(
                rel_path=rel_path,
                heading=heading,
                title=heading.raw_line,
                level=heading.level,
                line_start=start,
                line_end=end,
                text=chunk,
                byte_len=len(chunk.encode("utf-8")),
                sha256=_sha256_text(chunk),
            )
        )
    return units, headings, lines


def match_selector(rel_path: str, headings: list[Heading], selector: str) -> Heading:
    """Match exactly one heading against a manifest selector, or raise BuildError."""
    sel = selector.strip()
    level_req: int | None = None
    m = re.match(r"^(#{1,6})\s+(.+?)\s*$", sel)
    if m:
        level_req = len(m.group(1))
        target_text = m.group(2).strip()
    else:
        target_text = sel
    target_norm = " ".join(target_text.split()).lower()

    matches: list[Heading] = []
    for h in headings:
        if level_req is not None and h.level != level_req:
            continue
        cand_title = " ".join(h.title.split()).lower()
        cand_raw = " ".join(h.raw_title.split()).lower()
        if target_norm in (cand_title, cand_raw) or (h.explicit_id and target_text == f"#{h.explicit_id}"):
            matches.append(h)

    if not matches:
        raise BuildError(f"{rel_path}: selector {selector!r} matched no heading")
    if len(matches) > 1:
        lines_list = ", ".join(f"L{h.line_start}" for h in matches)
        raise BuildError(f"{rel_path}: selector {selector!r} matched {len(matches)} headings ({lines_list})")
    return matches[0]


def milestone_heading_re(milestone_id: str) -> re.Pattern[str]:
    """Build exact-boundary regex for `## <ID>` that rejects `<ID>-01` and `<ID>0`."""
    return re.compile(rf"^{re.escape(milestone_id)}(?:$|\s|-(?!\d)|[–—:])")


def find_milestone_heading(rel_path: str, headings: list[Heading], milestone_id: str) -> Heading:
    """Locate the unique H2 heading for a root milestone ID."""
    pat = milestone_heading_re(milestone_id)
    matches = [h for h in headings if h.level == 2 and pat.match(h.title)]
    if not matches:
        raise BuildError(f"{rel_path}: milestone heading for {milestone_id!r} not found")
    if len(matches) > 1:
        lines_list = ", ".join(f"L{h.line_start}" for h in matches)
        raise BuildError(f"{rel_path}: multiple H2 headings match {milestone_id!r} ({lines_list})")
    return matches[0]


def is_child_milestone(milestone_id: str) -> bool:
    return "-" in milestone_id


def parse_parent_id(child_id: str, child_text: str) -> str:
    """Extract `Parent: <ID>` from a child specification, or derive from `<ID>-NN`."""
    for _ln, _raw, stripped, indent, fenced in _scan_fences(child_text):
        if fenced or indent > 3:
            continue
        m = re.match(r"^(?:\*\*)?Parent:(?:\*\*)?\s*([A-Z][0-9]{2,})\b", stripped)
        if m:
            return m.group(1)
    return child_id.split("-", 1)[0]


def strip_child_mutable_rows(child_text: str) -> str:
    """Remove mutable task tables and task/check/review sections from a child file."""
    headings, lines = parse_headings(child_text)
    skip_ranges: list[tuple[int, int]] = []
    for h in headings:
        norm = h.title.strip().lower()
        if h.level >= 2 and (
            norm in {"tasks", "check record", "checks", "review", "review notes", "milestone review"}
            or norm.startswith("review iteration")
        ):
            skip_ranges.append((h.line_start, h.section_end))

    def in_skip(ln: int) -> bool:
        return any(s <= ln <= e for s, e in skip_ranges)

    kept: list[str] = []
    in_task_table = False
    for line_no, raw, stripped, _indent, fenced in _scan_fences(child_text):
        if in_skip(line_no):
            continue
        if not fenced:
            is_table_row = stripped.startswith("|") and stripped.endswith("|")
            if is_table_row:
                cells = [c.strip().lower() for c in stripped.strip("|").split("|")]
                if not in_task_table and ("state" in cells and ("item" in cells or "task" in cells or "id" in cells)):
                    in_task_table = True
                    continue
                if STATUS_MARKER_RE.search(stripped):
                    in_task_table = True
                    continue
                if in_task_table:
                    continue
            else:
                in_task_table = False
        kept.append(raw)
    return "".join(kept)


def parse_findings_register(milestone_text: str, headings: list[Heading], lines: list[str]) -> tuple[Heading | None, list[dict[str, Any]], int, int]:
    """Parse `## Open review findings` table rows and line range."""
    reg_matches = [h for h in headings if h.level == 2 and h.title.strip().lower() == "open review findings"]
    if not reg_matches:
        return None, [], 0, 0
    if len(reg_matches) > 1:
        raise BuildError("tabilet/memory-bank/milestone.md: multiple '## Open review findings' headings found")
    reg = reg_matches[0]
    header_cols: list[str] = []
    table_start = 0
    table_end = 0
    rows: list[dict[str, Any]] = []
    for line_no, raw, stripped, _indent, fenced in _scan_fences(milestone_text):
        if line_no < reg.line_start or line_no > reg.section_end:
            continue
        if fenced or not (stripped.startswith("|") and "|" in stripped[1:]):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not header_cols:
            if any(c.lower() == "id" for c in cells):
                header_cols = [c.lower() for c in cells]
                table_start = line_no
                table_end = line_no
            continue
        if all(re.fullmatch(r":?-{3,}:?", c or "---") for c in cells):
            table_end = line_no
            continue
        table_end = line_no
        row_map = {header_cols[i]: (cells[i] if i < len(cells) else "") for i in range(len(header_cols))}
        row_map["_line"] = line_no
        row_map["_raw"] = raw
        rows.append(row_map)
    return reg, rows, table_start, table_end


def fix_owner_matches_milestone(fix_owner: str, milestone_id: str) -> bool:
    """Match Fix owner cell on exact milestone ID, ignoring package-qualified IDs."""
    if not fix_owner:
        return False
    # Reject tokens preceded by `/` or `:` (package-qualified cross-repo references).
    pattern = re.compile(rf"(?<![A-Za-z0-9_/:.-]){re.escape(milestone_id)}(?:\.\d+)?(?![A-Za-z0-9_.-])")
    return bool(pattern.search(fix_owner))


def extract_anchor_targets(spec_text: str, default_rel_path: str) -> dict[str, set[str]]:
    """Collect `#anchor` links from milestone spec prose mapped to source relative path."""
    targets: dict[str, set[str]] = {}
    for _ln, _raw, stripped, _indent, fenced in _scan_fences(spec_text):
        if fenced:
            continue
        for match in LINK_RE.finditer(stripped):
            dest = match.group(2)
            if dest.startswith(("http://", "https://", "mailto:")):
                continue
            if "#" not in dest:
                continue
            path_part, anchor = dest.split("#", 1)
            anchor = anchor.strip()
            if not anchor:
                continue
            if not path_part:
                rel = default_rel_path
            else:
                base_dir = pathlib.PurePosixPath(default_rel_path).parent
                norm = posix_normjoin(base_dir, path_part)
                rel = norm
            targets.setdefault(rel, set()).add(anchor.lower())
    return targets


def posix_normjoin(base_dir: pathlib.PurePosixPath, rel_target: str) -> str:
    combined = base_dir / rel_target
    parts: list[str] = []
    for part in combined.parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts and parts[-1] != "..":
                parts.pop()
            else:
                parts.append("..")
        else:
            parts.append(part)
    return "/".join(parts)


def rewrite_relative_links(text: str, source_rel: str, output_rel: str) -> str:
    """Rewrite relative Markdown links outside fences from source_rel dir to output_rel dir."""
    src_dir = pathlib.PurePosixPath(source_rel).parent
    out_dir = pathlib.PurePosixPath(output_rel).parent

    def repl(match: re.Match[str]) -> str:
        prefix, dest, suffix = match.group(1), match.group(2), match.group(3)
        if dest.startswith(("http://", "https://", "mailto:", "/", "#")):
            return match.group(0)
        if "#" in dest:
            path_part, frag = dest.split("#", 1)
            frag = "#" + frag
        else:
            path_part, frag = dest, ""
        if not path_part:
            return match.group(0)
        target_from_root = posix_normjoin(src_dir, path_part)
        rebased = os.path.relpath(target_from_root, str(out_dir) or ".").replace(os.sep, "/")
        return f"{prefix}{rebased}{frag}{suffix}"

    out_lines: list[str] = []
    for _ln, raw, _stripped, _indent, fenced in _scan_fences(text):
        if fenced:
            out_lines.append(raw)
        else:
            out_lines.append(LINK_RE.sub(repl, raw))
    return "".join(out_lines)


def resolve_test_policy_path(project_root: pathlib.Path) -> tuple[str | None, bool]:
    """Resolve optional test policy path from AGENTS.md or default location.

    Returns (rel_path_or_None, explicitly_declared).
    """
    agents_path = project_root / "AGENTS.md"
    default_rel = "tabilet/memory-bank/test-policy.md"
    if agents_path.is_file():
        agents_text = agents_path.read_text(encoding="utf-8", errors="replace")
        for line in agents_text.splitlines():
            m = re.search(r"\bTEST_POLICY\s*:\s*`?([^\s`]+)`?", line)
            if m:
                val = m.group(1).strip()
                if val.lower() == "none":
                    return None, False
                return val, True
            if "test policy" in line.lower():
                m_path = re.search(r"`([^`]*test-policy[^`]*\.md)`|\]\(([^)]*test-policy[^)]*\.md)\)", line)
                if m_path:
                    found = (m_path.group(1) or m_path.group(2)).strip()
                    if found != default_rel:
                        return found, True
    if (project_root / default_rel).is_file():
        return default_rel, False
    return None, False


def _in_git(project_root: pathlib.Path) -> bool:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def _git_head_short(project_root: pathlib.Path) -> str:
    if not _in_git(project_root):
        return "non-git"
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "unborn-head"


def _git_is_tracked(rel_path: str, project_root: pathlib.Path) -> bool:
    proc = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "--", rel_path],
        cwd=project_root,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode == 0


def _git_is_ignored(rel_path: str, project_root: pathlib.Path) -> bool:
    proc = subprocess.run(
        ["git", "check-ignore", "-q", "--", rel_path],
        cwd=project_root,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode == 0


def _inside(path: pathlib.Path, root: pathlib.Path) -> bool:
    return path == root or root in path.parents


def validate_output_path(project_root: pathlib.Path, output_arg: pathlib.Path) -> tuple[pathlib.Path, str]:
    """Validate containment, gitignore, and overwrite-banner safety before writing."""
    root_real = project_root.resolve()
    candidate = output_arg if output_arg.is_absolute() else (project_root / output_arg)
    # Resolve existing ancestors to catch symlink escapes even if leaf doesn't exist yet.
    resolved_parent = candidate.parent.resolve()
    resolved = resolved_parent / candidate.name
    if not _inside(resolved, root_real):
        raise BuildError(f"--output {output_arg} must stay inside project root {root_real}")
    rel_posix = resolved.relative_to(root_real).as_posix()

    if _in_git(root_real):
        if _git_is_tracked(rel_posix, root_real):
            raise BuildError(f"Refusing to overwrite Git-tracked file '{rel_posix}'.")
        if not _git_is_ignored(rel_posix, root_real):
            raise BuildError(
                f"Refusing to write un-ignored file '{rel_posix}' in a Git worktree "
                f"(untracked files dirty the worktree and block API/controller runs). "
                f"Add '/tmp/' to .gitignore (or .git/info/exclude), or fall back to canonical reads."
            )

    if resolved.exists():
        if resolved.is_dir() or resolved.is_symlink():
            raise BuildError(f"--output {rel_posix} is not a regular file")
        existing = resolved.read_text(encoding="utf-8", errors="replace")
        if existing and existing.splitlines()[0].strip() != BANNER_FIRST_LINE:
            raise BuildError(
                f"Refusing to overwrite existing '{rel_posix}' because it lacks the generated banner"
            )
    return resolved, rel_posix


def atomic_write_text(dest: pathlib.Path, content: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".working-memory-", suffix=".tmp", dir=dest.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_name, dest)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_manifest(manifest_path: pathlib.Path | None, milestone_id: str) -> tuple[dict[str, Any], str | None]:
    if manifest_path is None or not manifest_path.is_file():
        return {}, None
    raw = manifest_path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BuildError(f"Invalid manifest JSON {manifest_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise BuildError(f"Manifest {manifest_path} must be a JSON object")
    schema = data.get("schema")
    if schema is not None and schema != MANIFEST_SCHEMA:
        raise BuildError(f"Unsupported manifest schema {schema!r} (expected {MANIFEST_SCHEMA!r})")
    if data.get("milestone") and data["milestone"] != milestone_id:
        raise BuildError(f"Manifest milestone {data['milestone']!r} != requested {milestone_id!r}")
    return data, _sha256_bytes(raw)


def discover_sources(
    project_root: pathlib.Path,
    milestone_id: str,
    manifest: dict[str, Any],
) -> tuple[list[tuple[str, bool]], str]:
    """Return ordered list of (rel_path, required) and canonical status_file path."""
    required_files = [
        "tabilet/memory-bank/product.md",
        "tabilet/memory-bank/architecture.md",
        "tabilet/memory-bank/tech-stack.md",
        "tabilet/memory-bank/milestone.md",
    ]
    sources: list[tuple[str, bool]] = [(p, True) for p in required_files]

    if "test_policy" in manifest:
        tp = manifest["test_policy"]
        if tp:
            sources.insert(3, (tp, True))
    else:
        tp_rel, tp_declared = resolve_test_policy_path(project_root)
        if tp_rel:
            sources.insert(3, (tp_rel, tp_declared))

    sources.append(("tabilet/memory-bank/lessons.md", False))
    sources.append(("tabilet/stages.md", False))

    status_file = manifest.get("status_file") or f"tabilet/memory-bank/status-{milestone_id}.md"
    if is_child_milestone(milestone_id):
        amend = f"tabilet/memory-bank/amend-{milestone_id}.md"
        option = f"tabilet/memory-bank/option-{milestone_id}.md"
        has_amend = (project_root / amend).is_file()
        has_option = (project_root / option).is_file()
        if has_amend and has_option:
            raise BuildError(f"Both {amend} and {option} exist for {milestone_id}")
        if not has_amend and not has_option:
            raise BuildError(f"Missing family child file {amend} or {option} for {milestone_id}")
        child_rel = amend if has_amend else option
        sources.append((child_rel, True))
        if not manifest.get("status_file"):
            status_file = child_rel

    # Validate explicit manifest file keys exist.
    known = {p for p, _ in sources}
    for key in manifest.get("files", {}):
        if key not in known:
            sources.append((key, True))

    return sources, status_file


def format_stub(rel_path: str, output_rel: str, title: str, start: int, end: int, byte_len: int, char_len: int, note: str = "") -> str:
    out_dir = pathlib.PurePosixPath(output_rel).parent
    link_target = os.path.relpath(rel_path, str(out_dir) or ".").replace(os.sep, "/")
    label = title.lstrip("#").strip() or "(section)"
    extra = f" — {note}" if note else ""
    return f"- [{label}]({link_target}#L{start}-L{end}) (lines {start}–{end}, {byte_len:,} B, {_est_tokens_range(char_len)} tok){extra}\n"


def _apply_section_selection(
    rel_path: str,
    units: list[LeafUnit],
    headings: list[Heading],
    file_cfg: dict[str, Any],
    auto_anchors: set[str],
    output_rel: str,
    default_keep_fn=None,
) -> None:
    """Apply manifest include/exclude/primary and anchor-primary flags to leaf units."""
    includes = file_cfg.get("include") or []
    excludes = file_cfg.get("exclude") or []
    primaries = file_cfg.get("primary") or []

    include_spans = [match_selector(rel_path, headings, s) for s in includes]
    exclude_spans = [match_selector(rel_path, headings, s) for s in excludes]
    primary_spans = [match_selector(rel_path, headings, s) for s in primaries]

    def in_spans(unit: LeafUnit, spans: list[Heading]) -> bool:
        return any(h.line_start <= unit.line_start <= h.section_end for h in spans)

    for unit in units:
        if include_spans:
            unit.included = in_spans(unit, include_spans)
            if not unit.included:
                unit.stub_reason = "omitted (outside manifest include)"
        elif default_keep_fn is not None:
            keep, reason = default_keep_fn(unit)
            unit.included = keep
            if not keep:
                unit.stub_reason = reason

        if exclude_spans and in_spans(unit, exclude_spans):
            unit.included = False
            unit.stub_reason = "omitted (manifest exclude)"

        if primary_spans and in_spans(unit, primary_spans):
            unit.primary = True
        elif unit.heading and not (exclude_spans and in_spans(unit, exclude_spans)):
            slug = unit.heading.slug.lower()
            eid = (unit.heading.explicit_id or "").lower()
            if slug in auto_anchors or (eid and eid in auto_anchors):
                unit.primary = True


def _collapse_excluded_h2_stubs(units: list[LeafUnit], file_cfg: dict[str, Any]) -> list[tuple[str, LeafUnit]]:
    """Group excluded units into display items, collapsing whole-H2 exclusions into one stub."""
    # Simply emit each excluded unit if small or collapse consecutive excluded units sharing an excluded H2.
    items: list[tuple[str, LeafUnit]] = []
    idx = 0
    while idx < len(units):
        u = units[idx]
        if u.included:
            items.append(("verbatim", u))
            idx += 1
            continue
        # Group consecutive excluded units if the first is an H2 excluded with all its H3 children.
        if u.heading and u.heading.level == 2:
            end_sec = u.heading.section_end
            j = idx + 1
            while j < len(units) and units[j].line_end <= end_sec and not units[j].included:
                j += 1
            if j > idx + 1 and units[j - 1].line_end == end_sec:
                combined_text = "".join(x.text for x in units[idx:j])
                merged = LeafUnit(
                    rel_path=u.rel_path,
                    heading=u.heading,
                    title=u.title,
                    level=2,
                    line_start=u.line_start,
                    line_end=end_sec,
                    text=combined_text,
                    byte_len=len(combined_text.encode("utf-8")),
                    sha256=_sha256_text(combined_text),
                    primary=False,
                    included=False,
                    stub_reason=u.stub_reason,
                )
                items.append(("stub", merged))
                idx = j
                continue
        items.append(("stub", u))
        idx += 1
    return items


def build_brief(
    project_root: pathlib.Path,
    milestone_id: str,
    manifest_path: pathlib.Path | None,
    output_path: pathlib.Path,
    threshold: int,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not MILESTONE_ID_RE.fullmatch(milestone_id):
        raise BuildError(f"Invalid milestone ID {milestone_id!r} (expected e.g. M01, M02, or M53-01)")

    if dry_run:
        root_real = project_root.resolve()
        candidate = output_path if output_path.is_absolute() else (project_root / output_path)
        output_rel = candidate.resolve().relative_to(root_real).as_posix()
        resolved_out = candidate.resolve()
    else:
        resolved_out, output_rel = validate_output_path(project_root, output_path)

    manifest, manifest_sha = load_manifest(manifest_path, milestone_id)
    sources, status_file = discover_sources(project_root, milestone_id, manifest)

    loaded_files: dict[str, dict[str, Any]] = {}
    missing_optional: list[str] = []
    source_bytes = 0
    for rel_path, required in sources:
        full_path = project_root / rel_path
        if not full_path.is_file():
            if required:
                raise BuildError(f"Missing required source file: {rel_path}")
            missing_optional.append(rel_path)
            continue
        raw = full_path.read_bytes()
        text = raw.decode("utf-8")
        units, headings, lines = build_leaf_units(rel_path, text)
        source_bytes += len(raw)
        loaded_files[rel_path] = {
            "raw": raw,
            "text": text,
            "bytes": len(raw),
            "sha256": _sha256_bytes(raw),
            "lines": lines,
            "headings": headings,
            "units": units,
        }

    # Validate milestone specs & findings register up front (structural checks apply in all tiers).
    ms_rel = "tabilet/memory-bank/milestone.md"
    ms_info = loaded_files[ms_rel]
    child_rel: str | None = None
    parent_id: str | None = None
    if is_child_milestone(milestone_id):
        child_rel = next(p for p, _ in sources if p.startswith("tabilet/memory-bank/") and (f"amend-{milestone_id}" in p or f"option-{milestone_id}" in p))
        parent_id = parse_parent_id(milestone_id, loaded_files[child_rel]["text"])
        target_h = find_milestone_heading(ms_rel, ms_info["headings"], parent_id)
        spec_text = loaded_files[child_rel]["text"] + "\n" + "".join(ms_info["lines"][target_h.line_start - 1: target_h.section_end])
    else:
        target_h = find_milestone_heading(ms_rel, ms_info["headings"], milestone_id)
        spec_text = "".join(ms_info["lines"][target_h.line_start - 1: target_h.section_end])

    # Auto-primary anchor detection from target spec (+ parent spec).
    anchor_map = extract_anchor_targets(spec_text, ms_rel)
    # Propagate anchor targets from H2 to its H3s if an H2 is linked directly.
    for rel_path, info in loaded_files.items():
        file_anchors = anchor_map.get(rel_path, set())
        if not file_anchors:
            continue
        for h in info["headings"]:
            if h.slug.lower() in file_anchors or (h.explicit_id and h.explicit_id.lower() in file_anchors):
                for u in info["units"]:
                    if h.line_start <= u.line_start <= h.section_end:
                        u.primary = True

    # Findings selection (Must Fix #1).
    reg_heading, reg_rows, reg_tbl_start, reg_tbl_end = parse_findings_register(
        ms_info["text"], ms_info["headings"], ms_info["lines"]
    )
    manifest_findings = [f.strip() for f in manifest.get("findings", []) if isinstance(f, str) and f.strip()]
    reg_by_id = {row.get("id", "").strip(): row for row in reg_rows if row.get("id")}
    selected_fnd_ids: set[str] = set()
    for fid in manifest_findings:
        if reg_heading is None or fid not in reg_by_id:
            raise BuildError(f"Manifest-listed finding {fid!r} not found in Open review findings register")
        selected_fnd_ids.add(fid)

    match_owner_id = parent_id if parent_id else milestone_id
    for row in reg_rows:
        fid = row.get("id", "").strip()
        owner_cell = row.get("fix owner", "")
        if fid and (fix_owner_matches_milestone(owner_cell, milestone_id) or (parent_id and fix_owner_matches_milestone(owner_cell, match_owner_id))):
            selected_fnd_ids.add(fid)

    # Warn on unselected FND-* IDs appearing in spec prose.
    warnings: list[str] = []
    prose_fnds = sorted({m.group(0) for m in FND_ID_RE.finditer(spec_text)} - selected_fnd_ids)
    if prose_fnds:
        details = []
        for fid in prose_fnds:
            if fid in reg_by_id:
                owner = reg_by_id[fid].get("fix owner", "unassigned")
                details.append(f"{fid} (in register, Fix owner={owner})")
            else:
                details.append(f"{fid} (not in register / foreign or retired)")
        warn_msg = f"WARNING: Unselected FND-* references in {milestone_id} spec prose: " + ", ".join(details)
        warnings.append(warn_msg)

    # Still validate manifest selectors even in Tier 1 so bad selectors always fail loudly.
    files_cfg = manifest.get("files", {})
    for rel_path, cfg in files_cfg.items():
        if rel_path not in loaded_files:
            raise BuildError(f"Manifest references missing source file {rel_path}")
        headings = loaded_files[rel_path]["headings"]
        for key in ("include", "exclude", "primary"):
            for sel in cfg.get(key, []) or []:
                match_selector(rel_path, headings, sel)

    # Build source metadata + table upfront so Tier 3 accounts for header/meta overhead.
    head_sha = _git_head_short(project_root)
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    meta_sources: dict[str, Any] = {}
    table_lines = [
        "| Source | Lines | Whole-File SHA-256 | Sections Tracked |",
        "| --- | ---: | --- | ---: |",
    ]
    for rel_path, info in loaded_files.items():
        sec_map = {
            f"{u.line_start}-{u.line_end}:{u.title}": u.sha256
            for u in info["units"]
        }
        meta_sources[rel_path] = {
            "sha256": info["sha256"],
            "bytes": info["bytes"],
            "sections": sec_map,
        }
        table_lines.append(
            f"| `{rel_path}` | 1–{len(info['lines'])} | `{info['sha256'][:12]}` | {len(sec_map)} |"
        )

    banner = "\n".join([
        BANNER_FIRST_LINE,
        "> Authoritative facts live in `tabilet/memory-bank/*.md`.",
        f"> Authoritative tasks, markers, and notes live in `{status_file}`.",
        "> Regenerate if any source hash below does not match disk.",
    ])

    manifest_rel_or_abs: str | None = None
    if manifest_path and manifest_sha:
        m_res = manifest_path.resolve()
        root_res = project_root.resolve()
        manifest_rel_or_abs = m_res.relative_to(root_res).as_posix() if _inside(m_res, root_res) else str(m_res)

    meta_payload = {
        "schema": GENERATOR_VERSION,
        "milestone": milestone_id,
        "status_file": status_file,
        "head_sha": head_sha,
        "generated_at": now_utc,
        "tier": "tier1-passthrough",
        "threshold_bytes": threshold,
        "manifest_path": manifest_rel_or_abs,
        "manifest_sha256": manifest_sha,
        "missing_optional": sorted(missing_optional),
        "sources": meta_sources,
    }

    def assemble(b_val: int, c_val: int, tier_val: str, body_val: str) -> str:
        meta_payload["tier"] = tier_val
        meta_comment = f"{META_PREFIX}{json.dumps(meta_payload, sort_keys=True)}{META_SUFFIX}"
        header = "\n".join([
            banner,
            "",
            f"# Working Memory Brief: {milestone_id}",
            "",
            f"- **Generated:** {now_utc} (`HEAD {head_sha}`)",
            f"- **Tier:** `{tier_val}` (threshold `{threshold:,}` B; canonical input `{source_bytes:,}` B)",
            f"- **Size:** {b_val:,} B ({c_val:,} chars, {_est_tokens_range(c_val)} est. tokens)",
            f"- **Owning status:** `{status_file}`",
            "",
            "### Source Inventory",
            "",
            *table_lines,
            "",
        ])
        if warnings:
            header += "\n".join(["### Build Warnings", "", *[f"- {w}" for w in warnings], ""])
        return header + "\n---\n\n" + body_val + "\n" + meta_comment + "\n"

    overhead_bytes = len(assemble(999_999, 999_999, "tier3-index-stub", "").encode("utf-8"))

    # Tier 1: Passthrough
    tier = "tier1-passthrough"
    rendered_sections: list[str] = []
    if source_bytes <= threshold:
        for rel_path, info in loaded_files.items():
            body = strip_child_mutable_rows(info["text"]) if rel_path == child_rel else info["text"]
            rewritten = rewrite_relative_links(body, rel_path, output_rel)
            src_dir = pathlib.PurePosixPath(rel_path).parent.as_posix()
            rendered_sections.append(
                f"## Source: `{rel_path}` (full, {info['bytes']:,} B, {_est_tokens_range(len(info['text']))} tok)\n\n"
                f"> Base path for relative links in this file: `{src_dir}/`\n\n"
                f"{rewritten.rstrip()}\n"
            )
    else:
        # Tier 2: Deterministic subtraction (with Tier 3 fallback if still > threshold)
        tier, rendered_sections = _render_tier2_and_tier3(
            loaded_files=loaded_files,
            milestone_id=milestone_id,
            parent_id=parent_id,
            target_h=target_h,
            child_rel=child_rel,
            reg_heading=reg_heading,
            reg_rows=reg_rows,
            reg_tbl_start=reg_tbl_start,
            reg_tbl_end=reg_tbl_end,
            selected_fnd_ids=selected_fnd_ids,
            files_cfg=files_cfg,
            output_rel=output_rel,
            threshold=threshold,
            overhead_bytes=overhead_bytes,
            warnings=warnings,
        )

    body_text = "\n---\n\n".join(rendered_sections).rstrip() + "\n"

    draft = assemble(0, 0, tier, body_text)
    for _ in range(2):
        draft = assemble(len(draft.encode("utf-8")), len(draft), tier, body_text)

    if not dry_run:
        atomic_write_text(resolved_out, draft)

    for w in warnings:
        print(w, file=sys.stderr)

    return {
        "status": "ok",
        "milestone": milestone_id,
        "tier": tier,
        "output": output_rel,
        "source_bytes": source_bytes,
        "output_bytes": len(draft.encode("utf-8")),
        "output_chars": len(draft),
        "est_tokens": _est_tokens_range(len(draft)),
        "warnings": warnings,
        "used_manifest": manifest_sha is not None,
    }


def _render_tier2_and_tier3(
    *,
    loaded_files: dict[str, dict[str, Any]],
    milestone_id: str,
    parent_id: str | None,
    target_h: Heading,
    child_rel: str | None,
    reg_heading: Heading | None,
    reg_rows: list[dict[str, Any]],
    reg_tbl_start: int,
    reg_tbl_end: int,
    selected_fnd_ids: set[str],
    files_cfg: dict[str, Any],
    output_rel: str,
    threshold: int,
    overhead_bytes: int,
    warnings: list[str],
) -> tuple[str, list[str]]:
    ms_rel = "tabilet/memory-bank/milestone.md"
    target_or_parent = parent_id or milestone_id
    target_pat = milestone_heading_re(target_or_parent)

    # Configure per-file Tier 2 keep/stub rules.
    for rel_path, info in loaded_files.items():
        cfg = files_cfg.get(rel_path, {})
        units: list[LeafUnit] = info["units"]
        headings: list[Heading] = info["headings"]

        if rel_path == child_rel:
            for u in units:
                u.primary = True
                u.included = True
            continue

        if rel_path == "tabilet/memory-bank/test-policy.md" or rel_path.endswith("test-policy.md"):
            for u in units:
                u.primary = True
            _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)
            continue

        if rel_path == ms_rel:
            def ms_default_keep(unit: LeafUnit) -> tuple[bool, str]:
                if unit.heading is None:
                    return True, ""
                # Find enclosing H2 for H3 units inside milestone.md.
                enclosing_h2 = None
                for h in headings:
                    if h.level == 2 and h.line_start <= unit.line_start <= h.section_end:
                        enclosing_h2 = h
                        break
                check_h = enclosing_h2 or unit.heading
                title_lower = unit.heading.title.strip().lower()
                enc_lower = check_h.title.strip().lower()
                if check_h.line_start == target_h.line_start:
                    return True, ""
                if reg_heading and check_h.line_start == reg_heading.line_start:
                    return True, ""
                if title_lower in MILESTONE_BOILERPLATE_TITLES or enc_lower in MILESTONE_BOILERPLATE_TITLES:
                    return False, "omitted (milestone boilerplate)"
                if check_h.level == 2 and ROOT_HEADING_PREFIX_RE.match(check_h.title) and not target_pat.match(check_h.title):
                    return False, "omitted (other milestone)"
                return True, ""

            _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel, ms_default_keep)
            # Mark target spec (and findings register) primary so Tier 3 never stubs them.
            for u in units:
                if target_h.line_start <= u.line_start <= target_h.section_end:
                    u.primary = True
                if reg_heading and reg_heading.line_start <= u.line_start <= reg_heading.section_end:
                    u.primary = True
            continue

        if rel_path == "tabilet/memory-bank/lessons.md":
            # If no manifest config and <= SMALL_LESSONS_BYTES, keep verbatim in Tier 2;
            # if larger without config, keep in Tier 2 so Tier 3 stubs heaviest entries if needed.
            _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)
            if not cfg and info["bytes"] <= SMALL_LESSONS_BYTES:
                for u in units:
                    u.primary = True
            continue

        _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)

    def render_unit(rel_path: str, kind: str, u: LeafUnit) -> str:
        if kind == "stub":
            return format_stub(rel_path, output_rel, u.title, u.line_start, u.line_end, u.byte_len, len(u.text), u.stub_reason)
        if rel_path == ms_rel and reg_heading and reg_heading.line_start <= u.line_start <= reg_heading.section_end:
            return _render_filtered_findings_unit(u, reg_rows, reg_tbl_start, reg_tbl_end, selected_fnd_ids, output_rel)
        text = strip_child_mutable_rows(u.text) if rel_path == child_rel else u.text
        return rewrite_relative_links(text, rel_path, output_rel).rstrip() + "\n"

    def build_all_sections() -> tuple[list[str], int]:
        sections: list[str] = []
        total_b = 0
        for rel_path, info in loaded_files.items():
            cfg = files_cfg.get(rel_path, {})
            items = _collapse_excluded_h2_stubs(info["units"], cfg)
            parts: list[str] = []
            for kind, u in items:
                parts.append(render_unit(rel_path, kind, u))
            src_dir = pathlib.PurePosixPath(rel_path).parent.as_posix()
            sec_text = (
                f"## Source: `{rel_path}` (whole file {info['bytes']:,} B)\n\n"
                f"> Base path for relative links in this file: `{src_dir}/`\n\n"
                + "\n".join(p.rstrip() for p in parts if p.strip())
                + "\n"
            )
            total_b += len(sec_text.encode("utf-8"))
            sections.append(sec_text)
        return sections, total_b

    tier = "tier2-subtraction"
    sections, body_bytes = build_all_sections()
    total_bytes = body_bytes + overhead_bytes

    if total_bytes > threshold:
        # Tier 3: Stub heaviest non-primary included units >= TIER3_STUB_MIN_BYTES.
        tier = "tier3-index-stub"
        candidates: list[LeafUnit] = []
        for rel_path, info in loaded_files.items():
            for u in info["units"]:
                if u.included and not u.primary and u.byte_len >= TIER3_STUB_MIN_BYTES:
                    candidates.append(u)
        candidates.sort(key=lambda u: u.byte_len, reverse=True)
        for u in candidates:
            if total_bytes <= threshold:
                break
            u.included = False
            u.stub_reason = "stubbed by Tier 3 (exceeded threshold)"
            sections, body_bytes = build_all_sections()
            total_bytes = body_bytes + overhead_bytes

        if total_bytes > threshold:
            heaviest: list[LeafUnit] = []
            for info in loaded_files.values():
                for u in info["units"]:
                    if u.included:
                        heaviest.append(u)
            heaviest.sort(key=lambda u: u.byte_len, reverse=True)
            top = ", ".join(
                f"{u.rel_path}#L{u.line_start}-L{u.line_end} ({u.byte_len:,} B, {_est_tokens_range(len(u.text))} tok)"
                for u in heaviest[:5]
            )
            warnings.append(
                f"WARNING: Brief ({total_bytes:,} B) still exceeds threshold ({threshold:,} B) after Tier 3. "
                f"Heaviest remaining sections: {top}"
            )

    return tier, sections


def _render_filtered_findings_unit(
    unit: LeafUnit,
    reg_rows: list[dict[str, Any]],
    tbl_start: int,
    tbl_end: int,
    selected_ids: set[str],
    output_rel: str,
) -> str:
    if not reg_rows or unit.line_end < tbl_start or unit.line_start > tbl_end:
        return rewrite_relative_links(unit.text, unit.rel_path, output_rel).rstrip() + "\n"

    row_lines = {r["_line"]: r.get("id", "").strip() for r in reg_rows}
    out_lines: list[str] = []
    omitted_lines: list[tuple[int, str]] = []
    for offset, raw in enumerate(unit.text.splitlines(keepends=True)):
        ln = unit.line_start + offset
        if ln in row_lines:
            if row_lines[ln] in selected_ids:
                out_lines.append(raw)
            else:
                omitted_lines.append((ln, raw))
        else:
            out_lines.append(raw)

    rendered = rewrite_relative_links("".join(out_lines), unit.rel_path, output_rel).rstrip()
    if omitted_lines:
        start_ln = omitted_lines[0][0]
        end_ln = omitted_lines[-1][0]
        omitted_bytes = sum(len(r.encode("utf-8")) for _, r in omitted_lines)
        out_dir = pathlib.PurePosixPath(output_rel).parent
        link_target = os.path.relpath(unit.rel_path, str(out_dir) or ".").replace(os.sep, "/")
        rendered += (
            f"\n\n> *Omitted {len(omitted_lines)} unselected finding row(s) from "
            f"[{unit.rel_path}#L{start_ln}-L{end_ln}]({link_target}#L{start_ln}-L{end_ln}) "
            f"(lines {start_ln}–{end_ln}, {omitted_bytes:,} B).*"
        )
    return rendered + "\n"


def check_brief(project_root: pathlib.Path, brief_path: pathlib.Path, manifest_override: pathlib.Path | None = None, threshold_override: int | None = None) -> tuple[int, str]:
    """Verify freshness of a generated brief against disk in <1s.

    Exit codes: 0 = fresh, 1 = stale, 2 = missing or malformed brief.
    """
    resolved = brief_path if brief_path.is_absolute() else (project_root / brief_path)
    if not resolved.is_file():
        return 2, f"Missing working-memory brief: {brief_path}"

    text = resolved.read_text(encoding="utf-8", errors="replace")
    if not text.splitlines() or text.splitlines()[0].strip() != BANNER_FIRST_LINE:
        return 2, f"Invalid working-memory brief (missing generated banner): {brief_path}"

    start_idx = text.rfind(META_PREFIX)
    if start_idx == -1:
        return 2, f"Malformed working-memory brief (missing metadata block): {brief_path}"
    end_idx = text.find(META_SUFFIX, start_idx + len(META_PREFIX))
    if end_idx == -1:
        return 2, f"Malformed working-memory brief (unterminated metadata block): {brief_path}"

    try:
        meta = json.loads(text[start_idx + len(META_PREFIX): end_idx])
    except json.JSONDecodeError as exc:
        return 2, f"Malformed working-memory metadata JSON: {exc}"

    reasons: list[str] = []
    if meta.get("schema") != GENERATOR_VERSION:
        reasons.append(f"generator version changed ({meta.get('schema')!r} != {GENERATOR_VERSION!r})")

    milestone_id = meta.get("milestone", "")
    recorded_threshold = meta.get("threshold_bytes")
    if threshold_override is not None and recorded_threshold != threshold_override:
        reasons.append(f"threshold changed ({recorded_threshold} -> {threshold_override})")

    # Check manifest presence & hash.
    recorded_manifest_rel = meta.get("manifest_path")
    recorded_manifest_sha = meta.get("manifest_sha256")
    default_manifest = project_root / f"tmp/context-{milestone_id}.manifest.json"
    if manifest_override is not None:
        active_manifest = manifest_override
    elif recorded_manifest_rel:
        rec_p = pathlib.Path(recorded_manifest_rel)
        active_manifest = rec_p if rec_p.is_absolute() else (project_root / rec_p)
    else:
        active_manifest = default_manifest if default_manifest.is_file() else None
    if recorded_manifest_sha is None:
        if active_manifest is not None and active_manifest.is_file():
            reasons.append(f"manifest appeared after build: {active_manifest}")
    else:
        if active_manifest is None or not active_manifest.is_file():
            reasons.append(f"manifest disappeared after build: {recorded_manifest_rel}")
        else:
            cur_m_sha = _sha256_bytes(active_manifest.read_bytes())
            if cur_m_sha != recorded_manifest_sha:
                reasons.append(f"manifest modified: {recorded_manifest_rel}")

    # Check missing optional sources that may have appeared.
    for opt_rel in meta.get("missing_optional", []):
        if (project_root / opt_rel).is_file():
            reasons.append(f"optional source appeared after build: {opt_rel}")

    # Check custom test policy resolution drift if applicable.
    manifest_data = {}
    if active_manifest is not None and active_manifest.is_file():
        try:
            manifest_data, _ = load_manifest(active_manifest, milestone_id)
        except BuildError as exc:
            reasons.append(str(exc))

    # Whole-file hash check across all recorded sources, plus section diagnostics.
    recorded_sources: dict[str, Any] = meta.get("sources", {})
    for rel_path, rec in recorded_sources.items():
        full_path = project_root / rel_path
        if not full_path.is_file():
            reasons.append(f"source disappeared: {rel_path}")
            continue
        raw = full_path.read_bytes()
        cur_sha = _sha256_bytes(raw)
        if cur_sha != rec.get("sha256"):
            sec_notes = _diagnose_section_changes(rel_path, raw.decode("utf-8", errors="replace"), rec.get("sections", {}))
            detail = f" ({'; '.join(sec_notes)})" if sec_notes else ""
            reasons.append(f"source modified: {rel_path}{detail}")

    # Check if test_policy path resolved via AGENTS.md changed.
    if not manifest_data.get("test_policy"):
        tp_rel, _ = resolve_test_policy_path(project_root)
        if tp_rel and tp_rel not in recorded_sources:
            reasons.append(f"declared test policy appeared or changed: {tp_rel}")

    if reasons:
        return 1, "STALE working-memory brief:\n- " + "\n- ".join(reasons)
    return 0, f"FRESH working-memory brief ({brief_path}, {len(recorded_sources)} sources verified)"


def _diagnose_section_changes(rel_path: str, current_text: str, old_sections: dict[str, str]) -> list[str]:
    cur_units, _, _ = build_leaf_units(rel_path, current_text)
    cur_by_key = {f"{u.line_start}-{u.line_end}:{u.title}": u.sha256 for u in cur_units}
    cur_by_title: dict[str, list[tuple[str, str]]] = {}
    for u in cur_units:
        cur_by_title.setdefault(u.title, []).append((f"{u.line_start}-{u.line_end}", u.sha256))

    old_by_title: dict[str, list[tuple[str, str]]] = {}
    for key, sha in old_sections.items():
        span, title = key.split(":", 1)
        old_by_title.setdefault(title, []).append((span, sha))

    notes: list[str] = []
    for title in sorted(set(cur_by_title) - set(old_by_title)):
        notes.append(f"added {title}")
    for title in sorted(set(old_by_title) - set(cur_by_title)):
        notes.append(f"removed {title}")
    for title in sorted(set(cur_by_title) & set(old_by_title)):
        old_entries = old_by_title[title]
        cur_entries = cur_by_title[title]
        if [s for _, s in old_entries] != [s for _, s in cur_entries]:
            notes.append(f"edited {title}")
        elif old_entries != cur_entries:
            notes.append(f"shifted lines {title}")
    if not notes and cur_by_key != old_sections:
        notes.append("whitespace or layout changed")
    return notes[:5]


def outline_sources(project_root: pathlib.Path, milestone_id: str | None = None) -> str:
    """Return a compact section outline table across memory-bank files."""
    candidates = [
        "tabilet/memory-bank/product.md",
        "tabilet/memory-bank/architecture.md",
        "tabilet/memory-bank/tech-stack.md",
        "tabilet/memory-bank/test-policy.md",
        "tabilet/memory-bank/lessons.md",
        "tabilet/memory-bank/milestone.md",
        "tabilet/stages.md",
    ]
    if milestone_id and is_child_milestone(milestone_id):
        for prefix in ("amend", "option"):
            rel = f"tabilet/memory-bank/{prefix}-{milestone_id}.md"
            if (project_root / rel).is_file():
                candidates.append(rel)

    rows = ["| File | Heading | Lines | Bytes | Est. Tokens |", "| --- | --- | ---: | ---: | ---: |"]
    for rel in candidates:
        full = project_root / rel
        if not full.is_file():
            continue
        text = full.read_text(encoding="utf-8", errors="replace")
        units, _, _ = build_leaf_units(rel, text)
        for u in units:
            rows.append(
                f"| `{rel}` | `{u.title}` | L{u.line_start}–L{u.line_end} | {u.byte_len:,} | {_est_tokens_range(len(u.text))} |"
            )
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")

    p_build = sub.add_parser("build", help="Build a milestone working-memory brief")
    p_build.add_argument("--milestone", required=True, help="Target milestone ID (e.g. M01 or M53-01)")
    p_build.add_argument("--project", type=pathlib.Path, default=pathlib.Path("."))
    p_build.add_argument("--manifest", type=pathlib.Path, default=None)
    p_build.add_argument("--output", type=pathlib.Path, default=None)
    p_build.add_argument("--threshold", type=int, default=WORKING_MEMORY_THRESHOLD_BYTES)
    p_build.add_argument("--json", action="store_true", help="Print build result as JSON")

    p_check = sub.add_parser("check", help="Check brief freshness against canonical files")
    p_check.add_argument("--milestone", help="Milestone ID (defaults output to tmp/context-<ID>.md)")
    p_check.add_argument("--brief", type=pathlib.Path, default=None)
    p_check.add_argument("--manifest", type=pathlib.Path, default=None)
    p_check.add_argument("--threshold", type=int, default=None)
    p_check.add_argument("--project", type=pathlib.Path, default=pathlib.Path("."))

    p_outline = sub.add_parser("outline", help="Print heading/line/byte outline for manifest authoring")
    p_outline.add_argument("--milestone", default=None)
    p_outline.add_argument("--project", type=pathlib.Path, default=pathlib.Path("."))

    # Also support `--check` as a top-level convenience flag matching the plan contract.
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "--check":
        argv = ["check", *argv[1:]]

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2

    project_root = args.project.resolve()
    if args.command == "outline":
        print(outline_sources(project_root, args.milestone))
        return 0

    if args.command == "check":
        brief = args.brief
        if brief is None:
            if not args.milestone:
                print("check requires --brief or --milestone", file=sys.stderr)
                return 2
            brief = pathlib.Path(f"tmp/context-{args.milestone}.md")
        code, msg = check_brief(project_root, brief, args.manifest, args.threshold)
        stream = sys.stdout if code == 0 else sys.stderr
        print(msg, file=stream)
        return code

    if args.command == "build":
        manifest = args.manifest
        if manifest is None:
            candidate = project_root / f"tmp/context-{args.milestone}.manifest.json"
            if candidate.is_file():
                manifest = candidate
        output = args.output or pathlib.Path(f"tmp/context-{args.milestone}.md")
        try:
            result = build_brief(project_root, args.milestone, manifest, output, args.threshold)
        except BuildError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"Built {result['output']} ({result['tier']}, {result['output_bytes']:,} B, "
                f"{result['est_tokens']} est. tokens)"
            )
            if result["tier"] != "tier1-passthrough" and not result["used_manifest"]:
                print(
                    f"Tip: run `python3 -I <script> outline --milestone {args.milestone}` to inspect section sizes "
                    f"before writing tmp/context-{args.milestone}.manifest.json.",
                    file=sys.stderr,
                )
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
