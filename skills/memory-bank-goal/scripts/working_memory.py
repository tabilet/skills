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
URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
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
    display_line_start: int | None = None
    display_line_end: int | None = None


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
    """Yield (1-based line_no, raw_line, stripped, indent, inside_or_fence_marker).

    Fenced-code detection also covers fences indented inside a list item
    and indented code blocks (4+ spaces past the current block context,
    after a blank line), which are yielded with the marker set (finding 2).
    """
    fence_char = ""
    fence_len = 0
    fence_col = 0
    prev_kind = "blank"
    in_list = False
    list_content_indent = 0
    list_marker_re = re.compile(r"^(?:(?:[-+*]|[0-9]{1,9}[.)])[ \t]+)+")
    for line_no, raw in enumerate(text.splitlines(keepends=True), 1):
        line_no_nl = raw.rstrip("\r\n")
        leading = len(line_no_nl) - len(line_no_nl.lstrip(" \t"))
        # A leading tab counts as 4 columns, as in Markdown tab stops.
        indent = len(line_no_nl[:leading].expandtabs(4))
        stripped = line_no_nl[leading:]
        if fence_char:
            max_close_indent = 3 if fence_col == 0 else fence_col + 3
            if indent <= max_close_indent:
                close_match = re.match(r"^(`{3,}|~{3,})(.*)$", stripped)
                if (close_match and close_match.group(1)[0] == fence_char
                        and len(close_match.group(1)) >= fence_len and not close_match.group(2).strip()):
                    fence_char = ""
                    fence_len = 0
                    fence_col = 0
                    yield line_no, raw, stripped, indent, True
                    prev_kind = "text"
                    continue
            yield line_no, raw, stripped, indent, True
            prev_kind = "text"
            continue

        is_blank = stripped == ""
        list_match = list_marker_re.match(stripped) if not is_blank else None
        is_list_start = list_match is not None
        is_heading = not is_blank and indent <= 3 and bool(ATX_HEADING_RE.match(stripped))
        if is_list_start:
            in_list = True
            list_content_indent = indent + (list_match.end() if list_match else 0)
        elif is_heading or (not is_blank and indent == 0 and prev_kind == "blank"):
            in_list = False
            list_content_indent = 0

        prefix_len = list_match.end() if list_match else 0
        after = stripped[prefix_len:]
        fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", after) if not is_blank else None
        if fence_match:
            token, tail = fence_match.group(1), fence_match.group(2)
            valid_fence = token[0] == "~" or "`" not in tail
            if valid_fence and (indent <= 3 or in_list or prefix_len > 0):
                fence_char = token[0]
                fence_len = len(token)
                fence_col = indent + prefix_len
                yield line_no, raw, stripped, indent, True
                prev_kind = "text"
                continue

        code_threshold = (list_content_indent + 4) if in_list else 4
        if (
            not is_blank
            and indent >= code_threshold
            and prev_kind in ("blank", "code")
            and not is_list_start
        ):
            yield line_no, raw, stripped, indent, True
            prev_kind = "code"
            continue

        yield line_no, raw, stripped, indent, False
        prev_kind = "blank" if is_blank else "text"


def _slugify(title: str) -> str:
    # Slug from rendered heading text: a link contributes its label and
    # inline HTML tags contribute nothing (finding 4).
    cleaned = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", title)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = re.sub(r"[`*]", "", cleaned).strip().lower()
    cleaned = re.sub(r"[^\w\s-]", "", cleaned, flags=re.UNICODE)
    return re.sub(r"\s", "-", cleaned)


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


def _split_table_cells(stripped_line: str) -> list[str]:
    """Split a Markdown pipe-table row on unescaped `|` delimiters."""
    s = stripped_line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            buf.append(ch)
            buf.append(s[i + 1])
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _is_table_row(stripped_line: str) -> bool:
    s = stripped_line.rstrip()
    return s.startswith("|") and s.endswith("|") and not s.endswith("\\|") and len(s) >= 2


def _strip_child_mutable_rows_with_map(child_text: str, child_rel: str = "child file") -> tuple[str, list[int]]:
    """Remove mutable rows/sections; return stripped text and stripped-line -> original-line map."""
    headings, _lines = parse_headings(child_text)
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

    all_rows = list(_scan_fences(child_text))
    kept: list[str] = []
    line_map: list[int] = []

    def _append(chunk: str, orig_line: int) -> None:
        kept.append(chunk)
        line_map.extend([orig_line] * len(chunk.splitlines()))

    omitted_any = False
    i = 0
    while i < len(all_rows):
        line_no, raw, stripped, _indent, fenced = all_rows[i]
        if in_skip(line_no):
            omitted_any = True
            i += 1
            continue
        if not fenced and _is_table_row(stripped):
            # Buffer contiguous non-fenced table rows and strip ONLY if any row has a status marker.
            table_block: list[tuple[int, str, str]] = []
            j = i
            while j < len(all_rows):
                ln_j, raw_j, str_j, _ind_j, fen_j = all_rows[j]
                if in_skip(ln_j) or fen_j or not _is_table_row(str_j):
                    break
                table_block.append((ln_j, raw_j, str_j))
                j += 1
            has_marker = any(STATUS_MARKER_RE.search(str_j) for _, _, str_j in table_block)
            if has_marker:
                omitted_any = True
                _append(
                    f"> *Omitted mutable task table from `{child_rel}` "
                    f"(lines {table_block[0][0]}–{table_block[-1][0]}; read `{child_rel}` directly for live rows).*\n",
                    table_block[-1][0],
                )
            else:
                for ln_j, raw_j, _str_j in table_block:
                    _append(raw_j, ln_j)
            i = j
            continue
        _append(raw, line_no)
        i += 1

    if skip_ranges:
        # Note omitted mutable sections at end if not already noted inline.
        _append(
            f"\n> *Omitted mutable task/check/review section(s) from `{child_rel}`; "
            f"read `{child_rel}` directly for live rows, checks, and review notes.*\n",
            line_map[-1] if line_map else skip_ranges[0][0],
        )
    elif omitted_any and not kept:
        _append(f"> *Omitted mutable task table from `{child_rel}`; read `{child_rel}` directly.*\n", all_rows[0][0] if all_rows else 1)
    return "".join(kept), line_map


def strip_child_mutable_rows(child_text: str, child_rel: str = "child file") -> str:
    """Remove mutable task tables and task/check/review sections from a child file."""
    return _strip_child_mutable_rows_with_map(child_text, child_rel)[0]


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
    entries = [
        (line_no, raw, stripped, fenced)
        for line_no, raw, stripped, _indent, fenced in _scan_fences(milestone_text)
        if reg.line_start <= line_no <= reg.section_end
    ]

    def _is_delimiter(cells_list: list[str]) -> bool:
        return bool(cells_list) and all(re.fullmatch(r":?-{3,}:?", c or "---") for c in cells_list)

    for idx, (line_no, raw, stripped, fenced) in enumerate(entries):
        is_pipe_row = (not fenced) and stripped.rstrip().startswith("|") and "|" in stripped.rstrip()[1:]
        if not is_pipe_row:
            # Blank lines/prose inside the section do not end the findings
            # table: rows may resume after them (see finding 6).
            continue
        cells = _split_table_cells(stripped)
        if not header_cols:
            if any(c.lower() == "id" for c in cells):
                header_cols = [c.lower() for c in cells]
                table_start = line_no
                table_end = line_no
            continue
        if _is_delimiter(cells):
            table_end = line_no
            continue
        # A pipe row immediately followed by a delimiter row starts a new
        # table; the findings table ends before it (finding 6).
        if idx + 1 < len(entries):
            _n_no, _n_raw, _n_stripped, _n_fenced = entries[idx + 1]
            if (
                (not _n_fenced)
                and _n_stripped.rstrip().startswith("|")
                and "|" in _n_stripped.rstrip()[1:]
                and _is_delimiter(_split_table_cells(_n_stripped))
            ):
                break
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


def _transform_outside_inline_code(line: str, fn) -> str:
    """Apply `fn` only to substrings outside Markdown inline code spans."""
    if "`" not in line:
        return fn(line)
    parts: list[str] = []
    cursor = 0
    for match in INLINE_CODE_RE.finditer(line):
        if match.start() > cursor:
            parts.append(fn(line[cursor:match.start()]))
        parts.append(match.group(0))
        cursor = match.end()
    if cursor < len(line):
        parts.append(fn(line[cursor:]))
    return "".join(parts)


def _inline_code_spans(line: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in INLINE_CODE_RE.finditer(line)]


def _link_match_in_inline_code(match: re.Match[str], spans: list[tuple[int, int]]) -> bool:
    return any(start <= match.start() and match.end() <= end for start, end in spans)


def _iter_link_matches_outside_inline_code(line: str):
    """Yield LINK_RE matches on the whole line, skipping any entirely inside a code span.

    A link whose label contains a code span (e.g. [`auth.py`](...)) is not
    entirely inside a code span, so it is yielded whole (finding 1).
    """
    spans = _inline_code_spans(line)
    for match in LINK_RE.finditer(line):
        if not _link_match_in_inline_code(match, spans):
            yield match


_INLINE_CODE_RE_DOTALL = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)


def _link_matches_in_paragraph(paragraph: str):
    """Yield link matches in a paragraph (single newlines kept).

    Matches entirely inside an inline code span are skipped; a code span
    may itself wrap across a single newline inside the paragraph.
    """
    spans = [(m.start(), m.end()) for m in _INLINE_CODE_RE_DOTALL.finditer(paragraph)]
    for match in LINK_RE.finditer(paragraph):
        if not _link_match_in_inline_code(match, spans):
            yield match


def _paragraph_texts(text: str):
    """Yield outside-fence paragraphs: maximal runs of non-blank lines."""
    para: list[str] = []
    for _ln, raw, _stripped, _indent, fenced in _scan_fences(text):
        if fenced or raw.strip() == "":
            if para:
                yield "".join(para)
                para = []
        else:
            para.append(raw)
    if para:
        yield "".join(para)


def _transform_link_paragraphs(text: str, transform) -> str:
    """Apply `transform` to each outside-fence paragraph, verbatim elsewhere."""
    out: list[str] = []
    para: list[str] = []

    def flush() -> None:
        if para:
            out.append(transform("".join(para)))
            para.clear()

    for _ln, raw, _stripped, _indent, fenced in _scan_fences(text):
        if fenced or raw.strip() == "":
            flush()
            out.append(raw)
        else:
            para.append(raw)
    flush()
    return "".join(out)


def _angle_link_parts(match: re.Match[str]) -> tuple[str, str, str] | None:
    """Return (prefix, dest-inside-<>, rest) for an angle-bracket destination."""
    m = re.match(r"(!?\[[^\]]*\]\(<)([^>]*)(>.*)", match.group(0), flags=re.DOTALL)
    if not m:
        return None
    return m.group(1), m.group(2).replace("\r", "").replace("\n", ""), m.group(3)


def _exact_anchor_headings(headings: list[Heading], anchor: str) -> list[Heading]:
    return [h for h in headings if h.slug.lower() == anchor or (h.explicit_id and h.explicit_id.lower() == anchor)]


def _resolve_anchor_suffix(headings: list[Heading], anchor: str) -> Heading | None:
    """Resolve a GitHub duplicate-heading suffix: `dup-1` is the second `Dup` heading."""
    m = re.fullmatch(r"(.+)-(\d+)", anchor)
    if not m:
        return None
    base, num = m.group(1), int(m.group(2))
    matches = [h for h in headings if h.slug.lower() == base]
    return matches[num] if 1 <= num < len(matches) else None


def extract_anchor_targets(spec_text: str, default_rel_path: str) -> dict[str, set[str]]:
    """Collect `#anchor` links from milestone spec prose mapped to source relative path."""
    targets: dict[str, set[str]] = {}

    def scan_segment(seg: str) -> str:
        for match in _link_matches_in_paragraph(seg):
            angle = _angle_link_parts(match)
            dest = angle[1] if angle else match.group(2)
            if URI_SCHEME_RE.match(dest) or "#" not in dest:
                continue
            path_part, anchor = dest.split("#", 1)
            anchor = anchor.strip()
            if not anchor:
                continue
            if not path_part:
                rel = default_rel_path
            else:
                base_dir = pathlib.PurePosixPath(default_rel_path).parent
                rel = posix_normjoin(base_dir, path_part)
            targets.setdefault(rel, set()).add(anchor.lower())
        return seg

    for paragraph in _paragraph_texts(spec_text):
        scan_segment(paragraph)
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
    """Rewrite relative Markdown links outside fences and inline code spans."""
    src_dir = pathlib.PurePosixPath(source_rel).parent
    out_dir = pathlib.PurePosixPath(output_rel).parent

    def repl(match: re.Match[str]) -> str:
        angle = _angle_link_parts(match)
        if angle is not None:
            a_prefix, a_dest, a_rest = angle
            if URI_SCHEME_RE.match(a_dest) or a_dest.startswith(("/", "#")) or not a_dest:
                return match.group(0)
            if "#" in a_dest:
                a_path, a_frag = a_dest.split("#", 1)
                a_frag = "#" + a_frag
            else:
                a_path, a_frag = a_dest, ""
            if not a_path:
                return match.group(0)
            a_target = posix_normjoin(src_dir, a_path)
            a_rebased = os.path.relpath(a_target, str(out_dir) or ".").replace(os.sep, "/")
            return f"{a_prefix}{a_rebased}{a_frag}{a_rest}"
        prefix, dest, suffix = match.group(1), match.group(2), match.group(3)
        if dest.startswith("<"):
            return match.group(0)
        if URI_SCHEME_RE.match(dest) or dest.startswith(("/", "#")):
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

    def rewrite_paragraph(paragraph: str) -> str:
        parts: list[str] = []
        cursor = 0
        for match in _link_matches_in_paragraph(paragraph):
            parts.append(paragraph[cursor:match.start()])
            parts.append(repl(match))
            cursor = match.end()
        parts.append(paragraph[cursor:])
        return "".join(parts)

    return _transform_link_paragraphs(text, rewrite_paragraph)


def _clean_policy_token(raw_val: str) -> str:
    """Strip surrounding Markdown emphasis/backticks and trailing punctuation."""
    val = raw_val.strip()
    m_link = re.fullmatch(r"\[[^\]]*\]\(([^)]+)\)[.,;:]*", val)
    if m_link:
        val = m_link.group(1).strip()
    val = val.strip("*_`")
    val = val.rstrip(".,;:")
    val = val.strip("*_`")
    return val.strip()


def resolve_test_policy_path(project_root: pathlib.Path) -> tuple[str | None, bool]:
    """Resolve optional test policy path from AGENTS.md or default location.

    Returns (rel_path_or_None, explicitly_declared).
    """
    agents_path = project_root / "AGENTS.md"
    default_rel = "tabilet/memory-bank/test-policy.md"
    if agents_path.is_file():
        agents_text = agents_path.read_text(encoding="utf-8", errors="replace")
        # Only a line that is itself a declaration counts (finding 5): an
        # optional list marker, then emphasis/backticks or the label first,
        # outside fenced/indented code. Prose mentions are ignored. The
        # stock template sentence "follows the test policy in <path>" also
        # declares the policy (paragraph-level, path may wrap to next line).
        declaration_re = re.compile(r"^(?:\*\*|__|\*)?TEST_POLICY(?:\*\*|__|\*)?[ \t]*:[ \t]*(?:\*\*|__|\*)?[ \t]*(.*)$")
        mention_seen = False
        paragraph_lines: list[str] = []

        def flush_paragraph() -> str | None:
            if not paragraph_lines:
                return None
            text = " ".join(paragraph_lines)
            paragraph_lines.clear()
            found_m = re.search(
                r"(?i)\bfollows\s+the\s+test\s+policy\s+in\s+(?:`([^`]+)`|\[[^\]]*\]\(([^)]+)\))",
                text,
            )
            if not found_m:
                return None
            captured = (found_m.group(1) or found_m.group(2) or "").strip()
            if captured.startswith("<") and captured.endswith(">"):
                captured = captured[1:-1].strip()
            if not captured.lower().endswith(".md"):
                return None
            val = _clean_policy_token(captured)
            if not val:
                return None
            if "/" not in val and not (project_root / val).is_file() and (project_root / "tabilet/memory-bank" / val).is_file():
                val = f"tabilet/memory-bank/{val}"
            return val

        for _ln, _raw, stripped, _indent, fenced in _scan_fences(agents_text):
            if fenced:
                para_found = flush_paragraph()
                if para_found is not None and para_found != default_rel:
                    return para_found, True
                continue
            if re.search(r"(?i)\btest[ \t_-]*policy\b", stripped):
                mention_seen = True
            if stripped == "":
                para_found = flush_paragraph()
                if para_found is not None and para_found != default_rel:
                    return para_found, True
                continue
            paragraph_lines.append(stripped)
            line = stripped
            while True:
                list_m = re.match(r"^(?:[-+*]|[0-9]{1,9}[.)])[ \t]+", line)
                if not list_m:
                    break
                line = line[list_m.end():]
            backtick_m = re.match(r"^(`+)(.+?)\1[.,;:\s]*$", line)
            candidate = backtick_m.group(2) if backtick_m else line
            m = declaration_re.match(candidate)
            if m:
                raw_val = m.group(1).strip()
                if not raw_val:
                    continue
                raw_token = raw_val.split()[0]
                # Preserve complete `[label](target)` if spaces inside link label.
                m_full_link = re.match(r"(\[[^\]]*\]\([^)]+\)[.,;:]*)", raw_val)
                val = _clean_policy_token(m_full_link.group(1) if m_full_link else raw_token)
                if not val:
                    continue
                if val.lower() == "none":
                    return None, True
                if "/" not in val and not (project_root / val).is_file() and (project_root / "tabilet/memory-bank" / val).is_file():
                    val = f"tabilet/memory-bank/{val}"
                return val, True
            if re.match(r"(?i)^test[ \t]+policy\b", line):
                m_path = re.search(r"\]\(([^)]*test-policy[^)]*\.md)\)|`([^`]*test-policy[^`]*\.md)`", line)
                if m_path:
                    found = _clean_policy_token(m_path.group(1) or m_path.group(2))
                    if "/" not in found and not (project_root / found).is_file() and (project_root / "tabilet/memory-bank" / found).is_file():
                        found = f"tabilet/memory-bank/{found}"
                    if found != default_rel:
                        return found, True
        para_found = flush_paragraph()
        if para_found is not None and para_found != default_rel:
            return para_found, True
        if (project_root / default_rel).is_file():
            return default_rel, False
        if mention_seen:
            print(
                "WARNING: AGENTS.md mentions a test policy outside code, but no policy path resolves; "
                "continuing without a test policy",
                file=sys.stderr,
            )
        return None, False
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


def _validate_source_inside_project(project_root: pathlib.Path, rel_path: str, root_real: pathlib.Path | None = None) -> pathlib.Path:
    """Resolve a source path (symlinks included) and require it inside the project root."""
    root = root_real or project_root.resolve()
    cand = pathlib.Path(rel_path)
    full = cand if cand.is_absolute() else (project_root / cand)
    resolved = full.resolve()
    if not _inside(resolved, root):
        raise BuildError(f"Source path {rel_path!r} resolves outside project root {root}")
    return resolved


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
        with os.fdopen(fd, "wb") as handle:
            handle.write(content.encode("utf-8"))
        os.replace(tmp_name, dest)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_manifest(manifest_path: pathlib.Path | None, milestone_id: str, *, required: bool = False) -> tuple[dict[str, Any], str | None]:
    if manifest_path is None:
        return {}, None
    if not manifest_path.is_file():
        if required:
            raise BuildError(f"Missing manifest file: {manifest_path}")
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
    files_val = data.get("files")
    if files_val is not None:
        if not isinstance(files_val, dict):
            raise BuildError(f"Manifest {manifest_path}: 'files' must be an object mapping source paths to section selections")
        for rel_key, cfg_val in files_val.items():
            if not isinstance(cfg_val, dict):
                raise BuildError(f"Manifest {manifest_path}: files[{rel_key!r}] must be an object with include/exclude/primary lists")
            for sel_key in ("include", "exclude", "primary"):
                if sel_key in cfg_val:
                    sel_val = cfg_val[sel_key]
                    if not isinstance(sel_val, list) or not all(isinstance(x, str) for x in sel_val):
                        raise BuildError(
                            f"Manifest {manifest_path}: files[{rel_key!r}].{sel_key} must be a list of heading selector strings"
                        )
    findings_val = data.get("findings")
    if findings_val is not None and (not isinstance(findings_val, list) or not all(isinstance(x, str) for x in findings_val)):
        raise BuildError(f"Manifest {manifest_path}: 'findings' must be a list of finding ID strings")
    for path_key in ("test_policy", "status_file"):
        if path_key in data and data[path_key] is not None and not isinstance(data[path_key], str):
            raise BuildError(f"Manifest {manifest_path}: {path_key!r} must be a string path or null")
    return data, _sha256_bytes(raw)


def discover_sources(
    project_root: pathlib.Path,
    milestone_id: str,
    manifest: dict[str, Any],
) -> tuple[list[tuple[str, bool]], str, str | None]:
    """Return (ordered [(rel_path, required)], status_file, resolved_test_policy)."""
    required_files = [
        "tabilet/memory-bank/product.md",
        "tabilet/memory-bank/architecture.md",
        "tabilet/memory-bank/tech-stack.md",
        "tabilet/memory-bank/milestone.md",
    ]
    sources: list[tuple[str, bool]] = [(p, True) for p in required_files]

    resolved_tp: str | None = None
    if "test_policy" in manifest:
        tp = manifest["test_policy"]
        if tp is None or (isinstance(tp, str) and tp.strip().lower() == "none"):
            resolved_tp = None
        elif isinstance(tp, str) and tp.strip():
            resolved_tp = tp.strip()
            sources.insert(3, (resolved_tp, True))
        else:
            raise BuildError(f"Invalid manifest test_policy value: {tp!r}")
    else:
        tp_rel, tp_declared = resolve_test_policy_path(project_root)
        resolved_tp = tp_rel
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

    # A declared policy that is already a fixed source must not be counted
    # twice in source_bytes (finding 6).
    deduped: list[tuple[str, bool]] = []
    seen_sources: set[str] = set()
    for rel_path, required_flag in sources:
        if rel_path in seen_sources:
            continue
        seen_sources.add(rel_path)
        deduped.append((rel_path, required_flag))
    sources = deduped

    # Every source path (AGENTS.md TEST_POLICY, manifest test_policy/files
    # keys, fixed layout paths) must stay inside the project (finding 13).
    root_real = project_root.resolve()
    for rel_path, _required in sources:
        _validate_source_inside_project(project_root, rel_path, root_real)
    _validate_source_inside_project(project_root, status_file, root_real)

    return sources, status_file, resolved_tp


def _resolve_parent_spec(
    ms_rel: str,
    ms_info: dict[str, Any],
    parent_id: str,
    project_root: pathlib.Path | None = None,
) -> tuple[Heading | None, str | None]:
    """Resolve active parent H2 or fallback retired parent record path (finding 5)."""
    pat = milestone_heading_re(parent_id)
    matches = [h for h in ms_info["headings"] if h.level == 2 and pat.match(h.title)]
    if len(matches) > 1:
        lines_list = ", ".join(f"L{h.line_start}" for h in matches)
        raise BuildError(f"{ms_rel}: multiple H2 headings match {parent_id!r} ({lines_list})")
    if len(matches) == 1:
        return matches[0], None
    retired = f"tabilet/docs/history/status-{parent_id}.md"
    if project_root is not None and not (project_root / retired).is_file():
        raise BuildError(f"Parent milestone {parent_id!r} not found in {ms_rel} and no retired record at {retired}")
    return None, retired


def format_stub(rel_path: str, output_rel: str, title: str, start: int, end: int, byte_len: int, char_len: int, note: str = "") -> str:
    out_dir = pathlib.PurePosixPath(output_rel).parent
    link_target = os.path.relpath(rel_path, str(out_dir) or ".").replace(os.sep, "/")
    label = title.lstrip("#").strip() or "(section)"
    extra = f" — {note}" if note else ""
    return f"- [{label}]({link_target}#L{start}-L{end}) (lines {start}–{end}, {byte_len:,} B, {_est_tokens_range(char_len)} tok){extra}\n"


def _unit_display_start(unit: LeafUnit) -> int:
    return unit.display_line_start if unit.display_line_start is not None else unit.line_start


def _unit_display_end(unit: LeafUnit) -> int:
    return unit.display_line_end if unit.display_line_end is not None else unit.line_end


def _apply_section_selection(
    rel_path: str,
    units: list[LeafUnit],
    headings: list[Heading],
    file_cfg: dict[str, Any],
    auto_anchors: set[str],
    output_rel: str,
    default_keep_fn=None,
    selector_fallback_headings: list[Heading] | None = None,
) -> None:
    """Apply manifest include/exclude/primary and anchor-primary flags to leaf units."""
    includes = file_cfg.get("include") or []
    excludes = file_cfg.get("exclude") or []
    primaries = file_cfg.get("primary") or []

    def _match(sel: str, *, is_exclude: bool) -> Heading | None:
        try:
            return match_selector(rel_path, headings, sel)
        except BuildError:
            if selector_fallback_headings:
                fallback_matched = False
                try:
                    match_selector(rel_path, selector_fallback_headings, sel)
                    fallback_matched = True
                except BuildError:
                    pass
                if fallback_matched and is_exclude:
                    # Heading exists in the original child file but was
                    # already stripped as mutable; excluding it is satisfied.
                    return None
            raise

    include_spans = [h for h in (_match(s, is_exclude=False) for s in includes) if h is not None]
    exclude_spans = [h for h in (_match(s, is_exclude=True) for s in excludes) if h is not None]
    primary_spans = [h for h in (_match(s, is_exclude=False) for s in primaries) if h is not None]

    def in_spans(unit: LeafUnit, spans: list[Heading]) -> bool:
        return any(h.line_start <= unit.line_start <= h.section_end for h in spans)

    for unit in units:
        if primary_spans and in_spans(unit, primary_spans):
            unit.primary = True
        elif unit.heading:
            slug = unit.heading.slug.lower()
            eid = (unit.heading.explicit_id or "").lower()
            if slug in auto_anchors or (eid and eid in auto_anchors):
                unit.primary = True

        if include_spans:
            if in_spans(unit, include_spans) or unit.primary:
                unit.included = True
            else:
                unit.included = False
                unit.stub_reason = "omitted (outside manifest include)"
        elif default_keep_fn is not None:
            keep, reason = default_keep_fn(unit)
            unit.included = keep
            if not keep:
                unit.stub_reason = reason

        if exclude_spans and in_spans(unit, exclude_spans):
            unit.included = False
            unit.stub_reason = "omitted (manifest exclude)"
            unit.primary = False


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
                    display_line_start=_unit_display_start(u),
                    display_line_end=_unit_display_end(units[j - 1]),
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
    manifest_required: bool = False,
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

    manifest, manifest_sha = load_manifest(manifest_path, milestone_id, required=manifest_required)
    sources, status_file, resolved_tp = discover_sources(project_root, milestone_id, manifest)

    child_rel_expected = None
    if is_child_milestone(milestone_id):
        child_rel_expected = next(
            p for p, _ in sources
            if p.startswith("tabilet/memory-bank/") and (f"amend-{milestone_id}" in p or f"option-{milestone_id}" in p)
        )

    loaded_files: dict[str, dict[str, Any]] = {}
    missing_optional: list[str] = []
    source_bytes = 0
    for rel_path, required in sources:
        full_path = _validate_source_inside_project(project_root, rel_path)
        if not full_path.is_file():
            if required:
                raise BuildError(f"Missing required source file: {rel_path}")
            missing_optional.append(rel_path)
            continue
        raw = full_path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BuildError(f"{rel_path}: source is not valid UTF-8 ({exc})") from exc
        raw_units, _raw_h, _raw_l = build_leaf_units(rel_path, text)
        child_line_map: list[int] | None = None
        if rel_path == child_rel_expected:
            render_text, child_line_map = _strip_child_mutable_rows_with_map(text, rel_path)
            units, headings, lines = build_leaf_units(rel_path, render_text)
            for u in units:
                if child_line_map and 1 <= u.line_start <= len(child_line_map):
                    u.display_line_start = child_line_map[u.line_start - 1]
                if child_line_map and 1 <= u.line_end <= len(child_line_map):
                    u.display_line_end = child_line_map[u.line_end - 1]
        else:
            render_text = text
            units, headings, lines = raw_units, _raw_h, _raw_l
        source_bytes += len(raw)
        loaded_files[rel_path] = {
            "raw": raw,
            "text": text,
            "render_text": render_text,
            "bytes": len(raw),
            "sha256": _sha256_bytes(raw),
            "lines": lines,
            "headings": headings,
            "units": units,
            "raw_units": raw_units,
            "raw_headings": _raw_h,
            "line_map": child_line_map,
            "raw_line_count": len(_raw_l),
        }

    # Validate milestone specs & findings register up front (structural checks apply in all tiers).
    ms_rel = "tabilet/memory-bank/milestone.md"
    ms_info = loaded_files[ms_rel]
    child_rel: str | None = child_rel_expected
    parent_id: str | None = None
    retired_parent_rel: str | None = None
    retired_parent_sha: str | None = None
    if is_child_milestone(milestone_id):
        assert child_rel is not None
        parent_id = parse_parent_id(milestone_id, loaded_files[child_rel]["text"])
        target_h, retired_parent_rel = _resolve_parent_spec(ms_rel, ms_info, parent_id, project_root)
        if target_h is not None:
            spec_text = loaded_files[child_rel]["render_text"] + "\n" + "".join(ms_info["lines"][target_h.line_start - 1: target_h.section_end])
        else:
            assert retired_parent_rel is not None
            rp_file = _validate_source_inside_project(project_root, retired_parent_rel)
            retired_parent_sha = _sha256_bytes(rp_file.read_bytes()) if rp_file.is_file() else None
            spec_text = loaded_files[child_rel]["render_text"]
    else:
        target_h = find_milestone_heading(ms_rel, ms_info["headings"], milestone_id)
        spec_text = "".join(ms_info["lines"][target_h.line_start - 1: target_h.section_end])

    # Auto-primary anchor detection from target spec (+ parent spec).
    anchor_map = extract_anchor_targets(spec_text, ms_rel)
    if child_rel:
        for k, v in extract_anchor_targets(loaded_files[child_rel]["render_text"], child_rel).items():
            anchor_map.setdefault(k, set()).update(v)
    anchor_warnings: list[str] = []
    for rel_path, info in loaded_files.items():
        file_anchors = anchor_map.get(rel_path, set())
        if not file_anchors:
            continue
        matched_headings: list[Heading] = []
        for anchor in sorted(file_anchors):
            exact = _exact_anchor_headings(info["headings"], anchor)
            if exact:
                matched_headings.extend(exact)
                continue
            suffix_heading = _resolve_anchor_suffix(info["headings"], anchor)
            if suffix_heading is not None:
                matched_headings.append(suffix_heading)
                continue
            anchor_warnings.append(f"WARNING: Spec anchor #{anchor} does not match any heading in {rel_path}")
        for h in matched_headings:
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
    warnings.extend(anchor_warnings)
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
        info_v = loaded_files[rel_path]
        if rel_path == child_rel:
            # Child selectors validate against original headings: mutable
            # task/check/review headings are stripped from the render view but
            # still listed by outline. Excluding a stripped section is
            # satisfied; including/marking it primary fails in every tier
            # with the real reason (finding 12).
            render_headings = info_v["headings"]
            raw_headings = info_v.get("raw_headings") or render_headings
            for key in ("include", "exclude", "primary"):
                for sel in cfg.get(key, []) or []:
                    try:
                        match_selector(rel_path, render_headings, sel)
                        continue
                    except BuildError:
                        pass
                    match_selector(rel_path, raw_headings, sel)
                    if key != "exclude":
                        raise BuildError(
                            f"{rel_path}: selector {sel!r} names a section that is never copied into the brief "
                            f"because it holds live task state (mutable tasks, checks and review notes are "
                            f"stripped from child files; read {rel_path} directly)"
                        )
            continue
        headings = info_v["headings"]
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
            for u in info["raw_units"]
        }
        meta_sources[rel_path] = {
            "sha256": info["sha256"],
            "bytes": info["bytes"],
            "sections": sec_map,
        }
        table_lines.append(
            f"| `{rel_path}` | 1–{info['raw_line_count']} | `{info['sha256'][:12]}` | {len(sec_map)} |"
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
        "manifest_test_policy_set": "test_policy" in manifest,
        "resolved_test_policy": resolved_tp,
        "retired_parent": (
            {"id": parent_id, "path": retired_parent_rel, "sha256": retired_parent_sha}
            if retired_parent_rel else None
        ),
        "missing_optional": sorted(missing_optional),
        "brief_sha256": "0" * 64,
        "sources": meta_sources,
    }

    def _encode_meta(payload: dict[str, Any]) -> str:
        raw_json = json.dumps(payload, sort_keys=True)
        # Escape `<` and `>` so headings or strings containing `-->` never close the HTML comment early.
        safe_json = raw_json.replace(">", "\\u003e").replace("<", "\\u003c")
        return f"{META_PREFIX}{safe_json}{META_SUFFIX}"

    def assemble(b_val: int, c_val: int, tier_val: str, body_val: str) -> tuple[str, str]:
        meta_payload["tier"] = tier_val
        meta_payload["brief_sha256"] = "0" * 64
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
        prefix = header + "\n---\n\n" + body_val + "\n"
        meta_payload["brief_sha256"] = _sha256_text(prefix)
        return prefix, prefix + _encode_meta(meta_payload) + "\n"

    _p0, _d0 = assemble(999_999, 999_999, "tier3-index-stub", "")
    overhead_bytes = len(_d0.encode("utf-8"))

    # Tier 1: Passthrough
    tier = "tier1-passthrough"
    rendered_sections: list[str] = []
    if source_bytes <= threshold:
        for rel_path, info in loaded_files.items():
            body = info["render_text"]
            rewritten = rewrite_relative_links(body, rel_path, output_rel)
            src_dir = pathlib.PurePosixPath(rel_path).parent.as_posix()
            extra_note = ""
            if rel_path == child_rel and retired_parent_rel:
                out_dir = pathlib.PurePosixPath(output_rel).parent
                rp_link = os.path.relpath(retired_parent_rel, str(out_dir) or ".").replace(os.sep, "/")
                extra_note = f"> Retired parent `{parent_id}`: see [{retired_parent_rel}]({rp_link}) (frozen history).\n\n"
            rendered_sections.append(
                f"## Source: `{rel_path}` (full, {info['bytes']:,} B, {_est_tokens_range(len(info['text']))} tok)\n\n"
                f"> Base path for relative links in this file: `{src_dir}/`\n\n"
                + extra_note
                + f"{rewritten.rstrip()}\n"
            )
    else:
        # Tier 2: Deterministic subtraction (with Tier 3 fallback if still > threshold)
        tier, rendered_sections = _render_tier2_and_tier3(
            loaded_files=loaded_files,
            milestone_id=milestone_id,
            parent_id=parent_id,
            target_h=target_h,
            retired_parent_rel=retired_parent_rel,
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
            resolved_tp=resolved_tp,
        )

    body_text = "\n---\n\n".join(rendered_sections).rstrip() + "\n"

    _p, draft = assemble(0, 0, tier, body_text)
    for _ in range(3):
        _p, draft = assemble(len(draft.encode("utf-8")), len(draft), tier, body_text)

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
    target_h: Heading | None,
    retired_parent_rel: str | None,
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
    resolved_tp: str | None = None,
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
            if cfg.get("include"):
                _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel, selector_fallback_headings=info.get("raw_headings"))
                for u in units:
                    if u.included:
                        u.primary = True
            else:
                for u in units:
                    u.primary = True
                    u.included = True
                _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel, selector_fallback_headings=info.get("raw_headings"))
            continue

        if resolved_tp is not None and rel_path == resolved_tp:
            if cfg.get("include"):
                _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)
                for u in units:
                    if u.included:
                        u.primary = True
            else:
                for u in units:
                    u.primary = True
                _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)
            continue

        if rel_path == ms_rel:
            # Mark target spec (and findings register) primary BEFORE include/exclude so
            # manifest `include` on milestone.md cannot accidentally drop them.
            for u in units:
                if target_h is not None and target_h.line_start <= u.line_start <= target_h.section_end:
                    u.primary = True
                if reg_heading and reg_heading.line_start <= u.line_start <= reg_heading.section_end:
                    u.primary = True

            ms_primary_headings = [match_selector(ms_rel, headings, s) for s in (cfg.get("primary") or [])]

            def _in_ms_primary(unit: LeafUnit) -> bool:
                return any(h.line_start <= unit.line_start <= h.section_end for h in ms_primary_headings)

            def ms_default_keep(unit: LeafUnit) -> tuple[bool, str]:
                if unit.heading is None:
                    return True, ""
                enclosing_h2 = None
                for h in headings:
                    if h.level == 2 and h.line_start <= unit.line_start <= h.section_end:
                        enclosing_h2 = h
                        break
                check_h = enclosing_h2 or unit.heading
                title_lower = unit.heading.title.strip().lower()
                enc_lower = check_h.title.strip().lower()
                if target_h is not None and check_h.line_start == target_h.line_start:
                    return True, ""
                if reg_heading and check_h.line_start == reg_heading.line_start:
                    return True, ""
                # Manifest `primary` keeps a section (finding 3). An explicit
                # manifest exclude still wins in _apply_section_selection.
                if _in_ms_primary(unit):
                    return True, ""
                if check_h.level == 2 and ROOT_HEADING_PREFIX_RE.match(check_h.title) and not target_pat.match(check_h.title):
                    # A spec link to another milestone's section may stay a
                    # stub (dependency links are common) unless the manifest
                    # lists it as primary (handled above).
                    return False, "omitted (other milestone)"
                if title_lower in MILESTONE_BOILERPLATE_TITLES or enc_lower in MILESTONE_BOILERPLATE_TITLES:
                    # Spec-linked (anchor-primary) boilerplate is kept.
                    return (True, "") if unit.primary else (False, "omitted (milestone boilerplate)")
                return True, ""

            _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel, ms_default_keep)
            continue

        if rel_path == "tabilet/memory-bank/lessons.md":
            # If no manifest config and <= SMALL_LESSONS_BYTES, keep verbatim in Tier 2;
            # if larger without config, keep in Tier 2 so Tier 3 stubs heaviest entries if needed.
            if not cfg and info["bytes"] <= SMALL_LESSONS_BYTES:
                for u in units:
                    u.primary = True
            _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)
            continue

        _apply_section_selection(rel_path, units, headings, cfg, set(), output_rel)

    def render_unit(rel_path: str, kind: str, u: LeafUnit) -> str:
        if kind == "stub":
            return format_stub(rel_path, output_rel, u.title, _unit_display_start(u), _unit_display_end(u), u.byte_len, len(u.text), u.stub_reason)
        if rel_path == ms_rel and reg_heading and reg_heading.line_start <= u.line_start <= reg_heading.section_end:
            return _render_filtered_findings_unit(u, reg_rows, reg_tbl_start, reg_tbl_end, selected_fnd_ids, output_rel)
        return rewrite_relative_links(u.text, rel_path, output_rel).rstrip() + "\n"

    def build_all_sections() -> tuple[list[str], int]:
        sections: list[str] = []
        total_b = 0
        for rel_path, info in loaded_files.items():
            cfg = files_cfg.get(rel_path, {})
            items = _collapse_excluded_h2_stubs(info["units"], cfg)
            parts: list[str] = []
            if rel_path == child_rel and retired_parent_rel:
                out_dir = pathlib.PurePosixPath(output_rel).parent
                rp_link = os.path.relpath(retired_parent_rel, str(out_dir) or ".").replace(os.sep, "/")
                parts.append(f"> Retired parent `{parent_id}`: see [{retired_parent_rel}]({rp_link}) (frozen history).\n")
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
                f"{u.rel_path}#L{_unit_display_start(u)}-L{_unit_display_end(u)} ({u.byte_len:,} B, {_est_tokens_range(len(u.text))} tok)"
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
        if tbl_start <= ln <= tbl_end and ln in row_lines:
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


def check_brief(
    project_root: pathlib.Path,
    brief_path: pathlib.Path,
    manifest_override: pathlib.Path | None = None,
    threshold_override: int | None = None,
    expected_milestone: str | None = None,
) -> tuple[int, str]:
    """Verify freshness of a generated brief against disk in <1s.

    Exit codes: 0 = fresh, 1 = stale, 2 = missing or malformed brief.
    """
    resolved = brief_path if brief_path.is_absolute() else (project_root / brief_path)
    if not resolved.is_file():
        return 2, f"Missing working-memory brief: {brief_path}"

    text = resolved.read_bytes().decode("utf-8", errors="replace")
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
    if expected_milestone and milestone_id != expected_milestone:
        reasons.append(f"milestone mismatch (brief is for {milestone_id!r}, requested {expected_milestone!r})")

    recorded_brief_sha = meta.get("brief_sha256")
    if not recorded_brief_sha or _sha256_text(text[:start_idx]) != recorded_brief_sha:
        reasons.append("brief content was modified after generation")

    recorded_threshold = meta.get("threshold_bytes")
    if threshold_override is not None and recorded_threshold != threshold_override:
        reasons.append(f"threshold changed ({recorded_threshold} -> {threshold_override})")

    # Check manifest presence & hash.
    recorded_manifest_rel = meta.get("manifest_path")
    recorded_manifest_sha = meta.get("manifest_sha256")
    default_manifest = project_root / f"tmp/context-{milestone_id}.manifest.json"
    if manifest_override is not None:
        active_manifest = manifest_override if manifest_override.is_absolute() else (project_root / manifest_override)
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
            reasons.append(f"manifest disappeared after build: {recorded_manifest_rel or active_manifest}")
        else:
            cur_m_sha = _sha256_bytes(active_manifest.read_bytes())
            if cur_m_sha != recorded_manifest_sha:
                reasons.append(f"manifest modified: {recorded_manifest_rel}")

    # Check missing optional sources that may have appeared.
    for opt_rel in meta.get("missing_optional", []):
        if (project_root / opt_rel).is_file():
            reasons.append(f"optional source appeared after build: {opt_rel}")

    # Validate manifest if present.
    manifest_data = {}
    if active_manifest is not None and active_manifest.is_file():
        try:
            manifest_data, _ = load_manifest(active_manifest, milestone_id)
        except BuildError as exc:
            reasons.append(str(exc))

    # Whole-file hash check across all recorded sources, plus section diagnostics.
    recorded_sources: dict[str, Any] = meta.get("sources", {})
    for rel_path, rec in recorded_sources.items():
        try:
            full_path = _validate_source_inside_project(project_root, rel_path)
        except BuildError:
            reasons.append(f"source outside project root: {rel_path}")
            continue
        if not full_path.is_file():
            reasons.append(f"source disappeared: {rel_path}")
            continue
        raw = full_path.read_bytes()
        cur_sha = _sha256_bytes(raw)
        if cur_sha != rec.get("sha256"):
            sec_notes = _diagnose_section_changes(rel_path, raw.decode("utf-8", errors="replace"), rec.get("sections", {}))
            detail = f" ({'; '.join(sec_notes)})" if sec_notes else ""
            reasons.append(f"source modified: {rel_path}{detail}")

    # Check retired parent record if recorded.
    retired_parent = meta.get("retired_parent")
    if isinstance(retired_parent, dict):
        rp_rel = retired_parent.get("path", "")
        rec_rp_sha = retired_parent.get("sha256")
        try:
            rp_path = _validate_source_inside_project(project_root, rp_rel) if isinstance(rp_rel, str) and rp_rel else None
        except BuildError:
            reasons.append(f"retired parent record outside project root: {rp_rel}")
            rp_path = None
        if rp_path is not None:
            if rec_rp_sha is None:
                if rp_path.is_file():
                    reasons.append(f"retired parent record appeared: {retired_parent.get('path')}")
            elif not rp_path.is_file():
                reasons.append(f"retired parent record disappeared: {retired_parent.get('path')}")
            elif _sha256_bytes(rp_path.read_bytes()) != rec_rp_sha:
                reasons.append(f"retired parent record modified: {retired_parent.get('path')}")

    # Check resolved test_policy drift in both directions (appeared, disappeared/none, changed).
    if not meta.get("manifest_test_policy_set"):
        cur_tp_rel, _ = resolve_test_policy_path(project_root)
        if cur_tp_rel != meta.get("resolved_test_policy"):
            reasons.append(
                f"resolved test policy changed ({meta.get('resolved_test_policy')!r} -> {cur_tp_rel!r})"
            )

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
    tp_rel, _tp_declared = resolve_test_policy_path(project_root)
    if tp_rel and tp_rel not in candidates:
        candidates.insert(3, tp_rel)

    rows = ["| File | Heading | Lines | Bytes | Est. Tokens |", "| --- | --- | ---: | ---: | ---: |"]
    for rel in candidates:
        full = _validate_source_inside_project(project_root, rel)
        if not full.is_file():
            continue
        text = full.read_bytes().decode("utf-8", errors="replace")
        units, _, _ = build_leaf_units(rel, text)
        for u in units:
            rows.append(
                f"| `{rel}` | `{u.title}` | L{u.line_start}–L{u.line_end} | {u.byte_len:,} | {_est_tokens_range(len(u.text))} |"
            )
    return "\n".join(rows)


def _unique_selector_for_heading(rel_path: str, headings: list[Heading], heading: Heading) -> str | None:
    """Return heading selector string if unique in rel_path, else None."""
    candidate = f"{'#' * heading.level} {heading.title}"
    try:
        matched = match_selector(rel_path, headings, candidate)
        if matched.line_start == heading.line_start:
            return candidate
    except BuildError:
        return None
    return None


def emit_starter_manifest(project_root: pathlib.Path, milestone_id: str, exclude_min_bytes: int = 8_192) -> dict[str, Any]:
    """Generate a valid starter manifest JSON dict for milestone_id without reading full code."""
    if not MILESTONE_ID_RE.fullmatch(milestone_id):
        raise BuildError(f"Invalid milestone ID {milestone_id!r} (expected e.g. M01, M02, or M53-01)")
    sources, status_file, resolved_tp = discover_sources(project_root, milestone_id, {})
    child_rel: str | None = None
    if is_child_milestone(milestone_id):
        child_rel = next(p for p, _ in sources if f"amend-{milestone_id}" in p or f"option-{milestone_id}" in p)

    loaded: dict[str, dict[str, Any]] = {}
    for rel_path, required in sources:
        full = _validate_source_inside_project(project_root, rel_path)
        if not full.is_file():
            if required:
                raise BuildError(f"Missing required source file: {rel_path}")
            continue
        try:
            text = full.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BuildError(f"{rel_path}: source is not valid UTF-8 ({exc})") from exc
        render_text = strip_child_mutable_rows(text, rel_path) if rel_path == child_rel else text
        units, headings, lines = build_leaf_units(rel_path, render_text)
        loaded[rel_path] = {"text": text, "render_text": render_text, "units": units, "headings": headings, "lines": lines}

    ms_rel = "tabilet/memory-bank/milestone.md"
    ms_info = loaded[ms_rel]
    parent_id: str | None = None
    if is_child_milestone(milestone_id):
        assert child_rel is not None
        parent_id = parse_parent_id(milestone_id, loaded[child_rel]["text"])
        target_h, _retired = _resolve_parent_spec(ms_rel, ms_info, parent_id, project_root)
        if target_h is not None:
            spec_text = loaded[child_rel]["render_text"] + "\n" + "".join(ms_info["lines"][target_h.line_start - 1: target_h.section_end])
        else:
            spec_text = loaded[child_rel]["render_text"]
    else:
        target_h = find_milestone_heading(ms_rel, ms_info["headings"], milestone_id)
        spec_text = "".join(ms_info["lines"][target_h.line_start - 1: target_h.section_end])

    anchor_map = extract_anchor_targets(spec_text, ms_rel)
    if child_rel:
        for k, v in extract_anchor_targets(loaded[child_rel]["render_text"], child_rel).items():
            anchor_map.setdefault(k, set()).update(v)
    for rel_path in sorted(anchor_map):
        if rel_path not in loaded:
            continue
        for anchor in sorted(anchor_map[rel_path]):
            heads = loaded[rel_path]["headings"]
            if not _exact_anchor_headings(heads, anchor) and _resolve_anchor_suffix(heads, anchor) is None:
                print(f"WARNING: Spec anchor #{anchor} does not match any heading in {rel_path}", file=sys.stderr)
    _reg_h, _reg_rows, _s, _e = parse_findings_register(ms_info["text"], ms_info["headings"], ms_info["lines"])
    # Owner-matched rows are selected at build time by Fix owner, so the
    # starter lists none: a listed row removed at closure would hard-fail
    # later builds (finding 10).
    findings: list[str] = []

    files_cfg: dict[str, Any] = {}
    for rel_path, info in loaded.items():
        if rel_path == ms_rel or rel_path == resolved_tp:
            continue
        if rel_path == child_rel:
            continue
        file_anchors = anchor_map.get(rel_path, set())
        headings: list[Heading] = info["headings"]
        primaries: list[str] = []
        excludes: list[str] = []
        primary_spans: list[Heading] = []
        for h in headings:
            if h.level == 1:
                continue
            if h.slug.lower() in file_anchors or (h.explicit_id and h.explicit_id.lower() in file_anchors):
                primary_spans.append(h)
                sel = _unique_selector_for_heading(rel_path, headings, h)
                if sel and sel not in primaries:
                    primaries.append(sel)
        for anchor in sorted(file_anchors):
            if _exact_anchor_headings(headings, anchor):
                continue
            suffix_heading = _resolve_anchor_suffix(headings, anchor)
            if suffix_heading is None or suffix_heading.level == 1:
                continue
            if suffix_heading not in primary_spans:
                primary_spans.append(suffix_heading)
            sel = _unique_selector_for_heading(rel_path, headings, suffix_heading)
            if sel and sel not in primaries:
                primaries.append(sel)

        for u in info["units"]:
            if not u.heading or u.heading.level == 1 or u.byte_len < exclude_min_bytes:
                continue
            if any(u.heading.line_start <= ph.section_end and ph.line_start <= u.heading.section_end for ph in primary_spans):
                continue
            sel = _unique_selector_for_heading(rel_path, headings, u.heading)
            if sel and sel not in excludes and sel not in primaries:
                excludes.append(sel)

        entry: dict[str, Any] = {}
        if primaries:
            entry["primary"] = primaries
        if excludes:
            entry["exclude"] = excludes
        if entry:
            files_cfg[rel_path] = entry

    return {
        "schema": MANIFEST_SCHEMA,
        "milestone": milestone_id,
        "status_file": status_file,
        "findings": findings,
        "files": files_cfg,
    }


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
    p_outline.add_argument("--emit-manifest", action="store_true", help="Emit a starter manifest JSON to stdout")
    p_outline.add_argument("--exclude-min-bytes", type=int, default=8_192, help="Size threshold for starter exclude candidates")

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
        if args.emit_manifest:
            if not args.milestone:
                print("outline --emit-manifest requires --milestone", file=sys.stderr)
                return 2
            try:
                starter = emit_starter_manifest(project_root, args.milestone, args.exclude_min_bytes)
            except BuildError as exc:
                print(f"ERROR: {exc}", file=sys.stderr)
                return 1
            print(json.dumps(starter, indent=2))
            return 0
        try:
            print(outline_sources(project_root, args.milestone))
        except BuildError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.command == "check":
        brief = args.brief
        if brief is None:
            if not args.milestone:
                print("check requires --brief or --milestone", file=sys.stderr)
                return 2
            brief = pathlib.Path(f"tmp/context-{args.milestone}.md")
        manifest_arg = None
        if args.manifest is not None:
            manifest_arg = args.manifest if args.manifest.is_absolute() else (project_root / args.manifest)
        code, msg = check_brief(
            project_root,
            brief,
            manifest_arg,
            args.threshold,
            expected_milestone=args.milestone,
        )
        stream = sys.stdout if code == 0 else sys.stderr
        print(msg, file=stream)
        return code

    if args.command == "build":
        manifest_explicit = args.manifest is not None
        if manifest_explicit:
            manifest = args.manifest if args.manifest.is_absolute() else (project_root / args.manifest)
        else:
            candidate = project_root / f"tmp/context-{args.milestone}.manifest.json"
            manifest = candidate if candidate.is_file() else None
        output = args.output or pathlib.Path(f"tmp/context-{args.milestone}.md")
        try:
            result = build_brief(
                project_root,
                args.milestone,
                manifest,
                output,
                args.threshold,
                manifest_required=manifest_explicit,
            )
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
