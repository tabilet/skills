"""Pinned coverage and removed-rule evidence for consolidation review."""
import hashlib
import os
import re
import stat
from bisect import bisect_right

from batch_checks import knowledge_files, markdown_inventory, markdown_lines, project_path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def coverage(data, sections, rules):
    if rules["before_sha256"] != digest(data):
        raise ValueError("coverage rules are stale")
    by_line = {section["line"]: section for section in sections}
    lines = list(by_line)
    positions = {line: i for i, line in enumerate(lines)}
    assignments = {}
    for rule in rules["assignments"]:
        section = by_line.get(rule["line"])
        if not section or not all(isinstance(rule[k], str) and rule[k].strip() for k in ("batch", "chapter")):
            raise ValueError("unknown section or empty assignment")
        if type(rule.get("subtree", False)) is not bool:
            raise ValueError("subtree must be a boolean")
        end = section["subtree_end_line"] if rule.get("subtree") else section["end_line"]
        for line in lines[positions[section["line"]]:bisect_right(lines, end)]:
            if line in assignments:
                raise ValueError("overlapping chapter or batch assignments")
            assignments[line] = dict(batch=rule["batch"], chapter=rule["chapter"])
    overridden = set()
    for override in rules.get("overrides", []):
        line = override["line"]
        if (line in overridden or line not in assignments or override["sha256"] != by_line[line]["sha256"]
                or not all(isinstance(override[k], str) and override[k].strip() for k in ("reason", "chapter", "batch"))):
            raise ValueError("duplicate, unassigned or stale override")
        overridden.add(line)
        assignments[line] = {k: override[k] for k in ("batch", "chapter", "reason")}
    if assignments.keys() != by_line.keys():
        raise ValueError("coverage gap: each direct section needs a batch and chapter")
    return [dict(section, **assignments[section["line"]], override=section["line"] in overridden)
            for section in sections]


def current_homes(root):
    bank = root / "tabilet/memory-bank"
    return {path.relative_to(root).as_posix(): data for _, path, data in knowledge_files(bank)}


def quoted_sections(data):
    headings = []
    markdown_inventory(data, headings=headings)
    lines = data.decode().splitlines(keepends=True)
    sections = {"(preamble)": "".join(lines[:headings[0][0]-1] if headings else lines)}
    for index, (start, _, _, _, anchor) in enumerate(headings):
        end = headings[index + 1][0] - 1 if index + 1 < len(headings) else len(lines)
        sections[anchor] = "".join(lines[start-1:end])
    return sections


def sentence_ranges(data):
    """Preserve wrapped prose as raw sentences and Markdown structural lines as units."""
    paragraph = []
    cursor = 0
    start = 0

    def sentences():
        offset = start
        text = b"".join(paragraph).decode()
        for match in re.finditer(r".+?(?:[.!?]+(?=\s|$)|[。！？]+|\Z)", text, re.S):
            raw = match[0].encode()
            first = offset + len(raw) - len(raw.lstrip())
            offset += len(raw)
            last = offset - len(raw) + len(raw.rstrip())
            if first < last:
                yield first, last

    for _, kind, raw in markdown_lines(data):
        structural = kind != "prose" or re.match(rb"\s*(?:[#|><]|(?:[-*+]|[0-9]+[.)])\s)", raw)
        if structural or not raw.strip():
            yield from sentences()
            paragraph.clear()
        if structural and raw.strip():
            yield cursor + len(raw) - len(raw.lstrip()), cursor + len(raw.rstrip())
        elif raw.strip():
            if not paragraph:
                start = cursor
            paragraph.append(raw)
        cursor += len(raw)
    yield from sentences()


def supporting_quotation(root, path, quotation):
    """Find an exact quote across read boundaries and validate the whole evidence file."""
    file = project_path(root, path)
    if not file.is_file():
        raise ValueError("expected a regular evidence file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(file, flags), encoding="utf-8", newline="") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("expected a regular evidence file")
        tail = ""
        found = False
        for chunk in iter(lambda: stream.read(65536), ""):
            if "\x00" in chunk:
                raise ValueError("expected UTF-8 text evidence")
            if not found:
                window = tail + chunk
                found = quotation in window
                tail = window[max(0, len(window) - len(quotation) + 1):]
    return found


def removed_rules(root, before, plan, sections):
    source = plan["source"]
    project_path(root, source)
    baseline = digest(before)
    if plan["before_sha256"] != baseline:
        raise ValueError("removed-rule baseline digest differs")
    ranges = []
    for edit in plan["edits"]:
        start, end = edit["start"], edit["end"]
        if not (type(start) is int and type(end) is int and 0 <= start <= end <= len(before)
                and (not ranges or start >= ranges[-1][1])):
            raise ValueError("invalid baseline edit range")
        if start < end:
            ranges.append((start, end))
    homes = {path: quoted_sections(data) for path, data in current_homes(root).items()}
    dispositions = {}
    for item in plan.get("dispositions", []):
        if item["id"] in dispositions:
            raise ValueError(f"duplicate disposition {item['id']}")
        dispositions[item["id"]] = item
    table = []
    problems = []
    # Inspect every sentence/line touched, including table cells, diagram labels
    # and historical paragraphs. Normative keywords alone miss live constraints.
    cursor = 0
    parents = []
    for section in sections:
        while parents and parents[-1]["level"] >= section["level"]:
            parents.pop()
        if section["level"]:
            parents.append(section)
        span = before[section["start"]:section["end"]]
        for first, last in sentence_ranges(span):
            start, end = section["start"] + first, section["start"] + last
            while cursor < len(ranges) and ranges[cursor][1] <= start:
                cursor += 1
            if start >= end or cursor == len(ranges) or ranges[cursor][0] >= end:
                continue
            quote = before[start:end].decode()
            identity = digest(f"{source}\0{baseline}\0{start}:{end}".encode())
            hits = [dict(path=p, anchor=a) for p, anchors in homes.items() for a, body in anchors.items() if quote in body]
            row = dict(id=identity, start=start, end=end, scope=section["heading"], quotation=quote,
                       scope_path=[p["heading"] for p in parents], current_matches=hits)
            item = dispositions.pop(identity, {})
            outcome = item.get("outcome")
            evidence = item.get("evidence", {})
            row.update(outcome=outcome, evidence=evidence)
            table.append(row)
            if outcome not in ("kept at a quoted equal-strength home", "restored", "proven superseded", "historical with evidence"):
                problems.append(f"{identity}: missing or invalid disposition")
                continue
            if not isinstance(evidence, dict):
                problems.append(f"{identity}: expected an evidence object")
                continue
            path, anchor, citation = (evidence.get(k) for k in ("path", "anchor", "quote"))
            reason = evidence.get("reason")
            if not isinstance(citation, str) or not citation.strip() or not isinstance(reason, str) or not reason.strip():
                problems.append(f"{identity}: supply a quotation and scope/strength rationale")
                continue
            if outcome.startswith("kept") or outcome == "restored":
                body = homes.get(path, {}).get(anchor, "") if isinstance(path, str) and isinstance(anchor, str) else ""
                if citation not in body or outcome == "restored" and quote not in citation:
                    problems.append(f"{identity}: current-home quotation is missing or stale")
            else:
                try:
                    if not supporting_quotation(root, path, citation):
                        problems.append(f"{identity}: supporting evidence is stale")
                except (ValueError, OSError) as error:
                    problems.append(f"{identity}: invalid supporting evidence: {error}")
    problems.extend(f"{key}: stale disposition" for key in dispositions)
    return dict(source=source, before_sha256=baseline, dispositions=table, problems=problems)
