#!/usr/bin/env python3
"""Read-only calculations for an approved memory-bank consolidation proposal."""
import argparse
import hashlib
import json
import os
from itertools import accumulate
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys


INDEX_FILE_LIMIT = 4 * 1024 * 1024
REMOTE_TIMEOUT = 30


def section_sizes(path):
    """Count bytes once, including heading lines, preamble and original line endings."""
    sections = []
    title, size, start, level = "(preamble)", 0, 1, 0
    fence = b""
    for number, raw in enumerate(path.read_bytes().splitlines(keepends=True), 1):
        line = raw.rstrip(b"\r\n")
        if fence:
            if re.fullmatch(rb" {0,3}" + fence[:1] + rb"{" + str(len(fence)).encode() + rb",}[ \t]*", line):
                fence = b""
        else:
            marker = re.match(rb" {0,3}(`{3,}|~{3,})(.*)$", line)
            heading = re.fullmatch(rb" {0,3}(#{1,6})(?:[ \t]+(.*)|$)", line)
            if marker and (marker[1][:1] == b"~" or b"`" not in marker[2]):
                fence = marker[1]
            elif heading:
                if size:
                    sections.append(dict(line=start, end_line=number - 1, heading=title, level=level, bytes=size))
                title, size, start = line.strip().decode("utf-8"), 0, number
                level = len(heading[1])
        size += len(raw)
    if size:
        sections.append(dict(line=start, end_line=number, heading=title, level=level, bytes=size))
    parents = []
    for section in sections:
        while parents and parents[-1]["level"] >= section["level"]:
            parents.pop()
        section["subtree_bytes"] = section["bytes"]
        for parent in parents:
            parent["subtree_bytes"] += section["bytes"]
        if section["level"]:
            parents.append(section)
    return sections


def duplicate_headings(bank):
    from batch_checks import markdown_inventory
    groups = {}
    scanned = []
    for name in ("architecture.md", "product.md", "tech-stack.md", "lessons.md"):
        path = bank / name
        if not path.exists():
            continue
        data = path.read_bytes()
        scanned.append(name)
        headings = []
        markdown_inventory(data, headings=headings)
        offsets = list(accumulate(map(len, data.splitlines(keepends=True)), initial=0))
        # In reverse order the next heading at each level is already known.
        boundaries = [len(data)] * 7
        occurrences = []
        for first, last, level, title, anchor in reversed(headings):
            end = min(boundaries[1:level + 1])
            body = memoryview(data)[offsets[last]:end]
            visible = re.sub(r"\s+\{#[^}\s]+\}\s*$", "", title)
            key = " ".join(visible.casefold().split())
            occurrences.append((key, {
                "file": name, "line": first, "heading": title,
                "anchor": anchor, "body_sha256": hashlib.sha256(body).hexdigest(),
            }))
            boundaries[level] = offsets[first - 1]
        for key, occurrence in reversed(occurrences):
            groups.setdefault(key, []).append(occurrence)
    duplicates = []
    for key, matches in sorted(groups.items()):
        if len({row["file"] for row in matches}) > 1:
            identical = len({row["body_sha256"] for row in matches}) == 1
            duplicates.append(dict(heading=key, identical_bodies=identical, occurrences=matches))
    return {"scanned": scanned, "duplicates": duplicates}


def journal_size(history):
    """Measure the root without reading its contents or following a journal symlink."""
    if history.is_symlink():
        raise ValueError("expected a regular history directory")
    try:
        info = (history / "knowledge.md").lstat()
    except FileNotFoundError:
        size = 0
    else:
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("expected a regular root journal")
        size = info.st_size
    return dict(root_bytes=size, index_limit_bytes=INDEX_FILE_LIMIT,
                warn=size >= INDEX_FILE_LIMIT * 3 // 4)


def segment_path(history, entry_bytes, limit, group=""):
    """Keep the complete next entry together, including any separator bytes."""
    if limit <= 0 or entry_bytes <= 0:
        raise ValueError("entry size and rollover size must be positive")
    if limit >= INDEX_FILE_LIMIT:
        raise ValueError("rollover size must be below the stock 4 MiB index limit")
    if entry_bytes > INDEX_FILE_LIMIT:
        raise ValueError("entry exceeds the stock 4 MiB index limit; retain the source pending a revised proposal")
    root_bytes = journal_size(history)["root_bytes"]
    if root_bytes > INDEX_FILE_LIMIT:
        raise ValueError("root journal already exceeds the stock 4 MiB index limit")
    if group and not re.fullmatch(r"STG-[0-9]{2,}|[0-9]{4}", group):
        raise ValueError("expected a stage ID or four-digit year")
    prefix = (group + "-" if group else "") + "part-"
    directory = history / "knowledge"
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise ValueError("expected a journal directory")
    latest = 0
    for path in directory.glob(prefix + "*.md"):
        match = re.fullmatch(re.escape(prefix) + r"([1-9][0-9]*)\.md", path.name)
        if match:
            if path.is_symlink() or not path.is_file():
                raise ValueError("expected a regular journal segment")
            latest = max(latest, int(match[1]))
    current = directory / f"{prefix}{latest}.md"
    if latest:
        size = current.stat().st_size
        if size == 0 or size + entry_bytes <= limit:
            return current
    part = directory / f"{prefix}{latest + 1}.md"
    link_bytes = len(f"- [{part.name}](knowledge/{part.name})\n".encode())
    if root_bytes:
        with (history / "knowledge.md").open("rb") as root:
            root.seek(-1, os.SEEK_END)
            if root.read(1) != b"\n":
                link_bytes += 1
    if root_bytes + link_bytes > INDEX_FILE_LIMIT:
        raise ValueError("root journal has insufficient room for the new segment link")
    return part


def remote_refs(command, env):
    """Query the remote without an interactive terminal and bound the lifetime of its transport."""
    posix = os.name == "posix"
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env=env, start_new_session=posix,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
        try:
            output, _ = process.communicate(timeout=REMOTE_TIMEOUT)
        except subprocess.TimeoutExpired:
            if posix:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                try:
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], timeout=5,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                finally:
                    process.kill()
            raise
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command)
        return output


def git_reference(path, first, last, commit, remote, ref, working_lines=None):
    """Prove the exact raw line span is recoverable through an advertised ref."""
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit):
        raise ValueError("expected a full commit ID")
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid source")
    if not ref.startswith(("refs/heads/", "refs/tags/")) or remote.startswith("-"):
        raise ValueError("expected a named remote and full branch or tag ref")
    path = path.resolve()
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE=os.devnull,
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        # Arguments and remote diagnostics may contain private locations.
        return subprocess.run(["git", "-C", str(path.parent), *args], env=dict(env, GIT_ALLOW_PROTOCOL=""),
                              check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=30).stdout

    git("check-ref-format", ref)
    if remote.encode() not in git("remote").splitlines():
        raise ValueError("unknown remote")
    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").rstrip(b"\n")))
    relative = path.relative_to(root).as_posix()
    if git("cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("expected a commit object")
    blob = git("cat-file", "blob", f"{commit}:{relative}")
    from batch_checks import raw_line_span
    source = raw_line_span(path.read_bytes(), *(working_lines or (first, last)))
    if source != raw_line_span(blob, first, last):
        raise ValueError("source differs from the committed excerpt")
    env.update(SSH_ASKPASS_REQUIRE="never", SSH_ASKPASS="", GIT_ASKPASS="", GCM_INTERACTIVE="never")
    if "GIT_SSH_COMMAND" not in env and "GIT_SSH" not in env:
        default_ssh = "ssh -o BatchMode=yes -o StrictHostKeyChecking=yes"
        env["GIT_SSH_COMMAND"] = os.fsdecode(git("config", "--default", default_ssh,
                                                 "--get", "core.sshCommand")).rstrip("\n")
    advertised = {}
    query = ["git", "-C", str(path.parent), "ls-remote", "--exit-code", remote, ref, ref + "^{}"]
    for line in remote_refs(query, env).splitlines():
        object_id, name = line.split(b"\t")
        advertised[name] = object_id
    tip = advertised.get(ref.encode())
    if tip is None:
        raise ValueError("remote did not advertise this ref")
    tip = advertised.get((ref + "^{}").encode(), tip)
    git("merge-base", "--is-ancestor", commit, tip.decode("ascii"))
    return dict(remote=remote, ref=ref, tip=tip.decode("ascii"), commit=commit,
                path=relative, first_line=first, last_line=last, sha256=hashlib.sha256(source).hexdigest())


def main():
    # Loading bundled helpers during a preview must not create a checkout or bundle cache.
    sys.dont_write_bytecode = True
    import batch_checks
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    sections = actions.add_parser("sections")
    sections.add_argument("file", type=Path)
    duplicates = actions.add_parser("duplicates", help="compare headings across the four current-fact files")
    duplicates.add_argument("bank", type=Path)
    verify = actions.add_parser("verify", help="compare a batch with its approved edit plan")
    verify.add_argument("file", type=Path)
    verify.add_argument("plan", type=Path)
    verify.add_argument("--root", type=Path, default=Path.cwd(), help="project root of paths in the plan")
    anchors = actions.add_parser("anchors", help="inventory anchor identities and compare counts")
    anchors.add_argument("file", type=Path)
    for action in (verify, anchors):
        baseline = action.add_mutually_exclusive_group(required=action is verify)
        baseline.add_argument("--base", help="local source commit")
        baseline.add_argument("--before", type=Path, help="exact saved before-image")
    links = actions.add_parser("links", help="compare project-local Markdown link occurrences")
    links.add_argument("root", type=Path)
    baseline = links.add_mutually_exclusive_group(required=True)
    baseline.add_argument("--base", help="local source commit")
    baseline.add_argument("--before-dir", type=Path, help="saved before-image of the project tree")
    size = actions.add_parser("journal-size")
    size.add_argument("history", type=Path)
    segment = actions.add_parser("segment")
    segment.add_argument("history", type=Path)
    segment.add_argument("entry_bytes", type=int)
    segment.add_argument("limit", type=int)
    segment.add_argument("--group", default="")
    reference = actions.add_parser("reference")
    reference.add_argument("file", type=Path)
    reference.add_argument("first", type=int)
    reference.add_argument("last", type=int)
    reference.add_argument("commit")
    reference.add_argument("remote")
    reference.add_argument("ref")
    reference.add_argument("--working-lines", nargs=2, type=int, metavar=("FIRST", "LAST"),
                           help="current working-file span if it differs from the committed span")
    args = parser.parse_args()
    failed = False
    try:
        if args.action == "verify":
            before = batch_checks.before_bytes(args.file, args.base, args.before)
            result = batch_checks.verify_batch(args.root.resolve(), args.file,
                                               json.loads(args.plan.read_bytes()), before)
        elif args.action == "anchors":
            before = batch_checks.before_bytes(args.file, args.base, args.before) if args.base or args.before else None
            result = batch_checks.anchor_report(args.file.read_bytes(), before)
            failed = bool(result.get("removed"))
        elif args.action == "links":
            result = batch_checks.link_report(args.root.resolve(), args.base, args.before_dir)
            failed = bool(result["newly_unresolved"])
        elif args.action == "reference":
            result = git_reference(args.file, args.first, args.last, args.commit, args.remote, args.ref,
                                   args.working_lines)
        elif args.action == "duplicates":
            result = duplicate_headings(args.bank)
        elif args.action == "journal-size":
            result = journal_size(args.history)
        elif args.action == "segment":
            result = str(segment_path(args.history, args.entry_bytes, args.limit, args.group))
        else:
            result = section_sizes(args.file)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        if args.action == "reference":
            sys.exit("Reference unverified. Keep the excerpt verbatim.")
        sys.exit(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
