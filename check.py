#!/usr/bin/env python3
"""
Verify this repository's own invariants.

Every rule in AGENTS.md and docs/MAINTAINING.md that a human would otherwise have to remember and
re-derive by hand is checked here instead. Run it before claiming a change is
done, and in CI:

    python3 check.py                 # full suite
    python3 check.py --readme        # README-only changes

Exits 0 when every check passes, 1 otherwise. Standard library only, matching
the repository's own dependency rule.

This file checks `skills` itself. It is not payload: a project that copies
`template/` records its own verification in `tabilet/memory-bank/tech-stack.md`.
"""

from __future__ import annotations

import ast
import builtins
import concurrent.futures
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import platform
import re
import shutil
import sqlite3
import subprocess
import symtable
import sys
import tempfile
import unicodedata


ROOT = pathlib.Path(__file__).resolve().parent
HARNESS = ROOT / "harness" / "tackle-memory-bank-api-loop"
AUDIT_MODULE = ROOT / "harness" / "tabilet_audit.py"
AUDIT_HOST = ROOT / "harness" / "tabilet_audit_host.py"
PROMPT_COPY = ROOT / "harness" / "prompts" / "tackle-next-memory-bank-todo.md"
SKILLS_DIR = ROOT / "skills"
ARCHIVE_SKILL = SKILLS_DIR / "memory-bank-archive" / "SKILL.md"
ARCHIVE_WRITE_CONTRACT = (
    SKILLS_DIR / "memory-bank-archive" / "references" / "write-contract.md"
)
INIT_SKILL = SKILLS_DIR / "memory-bank-init" / "SKILL.md"
INIT_WRITE_CONTRACT = SKILLS_DIR / "memory-bank-init" / "references" / "write-contract.md"
PROPOSE_SKILL = SKILLS_DIR / "memory-bank-propose" / "SKILL.md"
RECONCILE_SKILL = SKILLS_DIR / "memory-bank-reconcile" / "SKILL.md"
RECONCILE_WRITE_CONTRACT = (
    SKILLS_DIR / "memory-bank-reconcile" / "references" / "write-contract.md"
)
PLUGIN_JSON = ROOT / ".claude-plugin" / "plugin.json"
ARCHIVE_EXECUTION_RE = re.compile(r"archive-(?:<LANE><NN>|[A-Z][0-9]{2})(?:\.md)?")

CHECKS: list[tuple[str, object]] = []


def check(name: str):
    """Register a check. The function returns a list of problem strings."""

    def wrap(fn):
        CHECKS.append((name, fn))
        return fn

    return wrap


def markdown_files() -> list[pathlib.Path]:
    tracked_or_unignored = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            "*.md",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if tracked_or_unignored.returncode == 0:
        return sorted(
            ROOT / line
            for line in tracked_or_unignored.stdout.splitlines()
            if line and (ROOT / line).is_file()
        )
    return sorted(
        p for p in ROOT.rglob("*.md") if ".git" not in p.parts and "node_modules" not in p.parts
    )


def nav_section(config: str) -> str:
    """Return the top-level `nav:` section, up to the next top-level key."""

    return re.split(r"\n(?=\S)", config.partition("\nnav:\n")[2])[0]


def yaml_block(config: str, key: str) -> list[str]:
    """Return the lines nested under the first `key:` line of a YAML document."""

    lines = config.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not (stripped.startswith(f"{key}:") or stripped.startswith(f"- {key}:")):
            continue
        indent = len(line) - len(line.lstrip())
        block = []
        for follow in lines[index + 1:]:
            if follow.strip() and len(follow) - len(follow.lstrip()) <= indent:
                break
            block.append(follow)
        return block
    return []


def site_pages(root: pathlib.Path = ROOT) -> list[pathlib.Path]:
    """Return the guides published to the documentation website, both locales.

    Read nav from mkdocs.yml so newly published guides enter the interface
    checks automatically. `nav` names the default (English) guides once, and
    mkdocs-static-i18n resolves each to its `docs/zh/` counterpart, so that
    derived set is published as well. site_contract verifies both sets against
    exclude_docs and against the files actually on disk.
    """

    names = re.findall(
        r"^\s*-\s+[^:\n]+:\s+([A-Za-z0-9_-]+\.md)\s*$",
        nav_section((root / "mkdocs.yml").read_text()),
        re.M,
    )
    return [root / "docs" / name for name in names] + [
        root / "docs" / "zh" / name for name in names
    ]


def medium_articles(root: pathlib.Path = ROOT) -> list[pathlib.Path]:
    """Return every Medium article that is part of the public interface."""

    return sorted((root / "docs").glob("medium*.md"))


def fenced_blocks(text: str) -> list[str]:
    """Return bodies of complete Markdown backtick or tilde fences."""

    blocks = []
    opening: tuple[str, int] | None = None
    body: list[str] = []
    for line in text.splitlines(keepends=True):
        if opening is None:
            match = re.match(r"^[ \t]{0,3}(`{3,}|~{3,})[^\r\n]*(?:\r?\n)?$", line)
            if match:
                marker = match.group(1)
                opening = (marker[0], len(marker))
                body = []
            continue

        marker, minimum = opening
        if re.match(rf"^[ \t]{{0,3}}{re.escape(marker)}{{{minimum},}}[ \t]*(?:\r?\n)?$", line):
            blocks.append("".join(body))
            opening = None
            body = []
        else:
            body.append(line)
    return blocks


GOAL_LAUNCH_PHRASES = ("Using GOAL.md", "Using tabilet/GOAL.md", "Using the memory-bank goal protocol")


def goal_invocation_lacks_commit_policy(block: str) -> bool:
    """Return whether a fenced GOAL.md invocation omits its commit contract."""

    invokes = "STATUS_ORDER" in block or any(phrase in block for phrase in GOAL_LAUNCH_PHRASES)
    return invokes and "COMMIT_POLICY" not in block


def has_slash_goal_label(text: str) -> bool:
    """Detect the obsolete slash-goal coupling regardless of capitalization."""

    return "slash-goal" in text.casefold()


def suffixed_doc_sibling(path: pathlib.Path) -> pathlib.Path | None:
    """Find a canonical sibling for a suffixed Markdown copy."""

    for separator in ("_", "-", "."):
        base, found, suffix = path.stem.rpartition(separator)
        if found and base and suffix:
            canonical = path.with_name(base + path.suffix)
            if canonical.exists():
                return canonical
    return None


def shipped_archive_files(template_root: pathlib.Path) -> list[pathlib.Path]:
    """Return project-specific archive artifacts anywhere in a template tree."""

    return sorted(template_root.rglob("archive-*.md"))


def archive_execution_refs(text: str) -> list[str]:
    """Return archive IDs that leaked into milestone execution state."""

    return ARCHIVE_EXECUTION_RE.findall(text)


def load_harness():
    """Import the harness by path so regexes and exit codes are read from source."""
    loader = importlib.machinery.SourceFileLoader("harness_mod", str(HARNESS))
    spec = importlib.util.spec_from_loader("harness_mod", loader)
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    loader.exec_module(module)
    return module


def slug(heading: str) -> str:
    """Approximate GitHub heading anchors, including non-ASCII headings."""
    s = unicodedata.normalize("NFC", heading.strip().lower())
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    return re.sub(r"\s+", "-", s).strip("-")


def prose(text: str) -> str:
    """Drop fenced code blocks.

    The docs contain worked examples written in markdown, so '## Status Files'
    and '[status-S01.md](status-S01.md)' appear inside fences as sample content.
    Those are not document structure and must not be read as headings or links.
    """
    return re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)


# The repository's rules span AGENTS.md and the maintainer file it links, which
# holds what does not fit in AGENTS.md's size budget. Contract checks keyed on
# "AGENTS.md" read both, so moving a rule between them keeps it checked.
REPO_RULES = ("AGENTS.md", "docs/MAINTAINING.md")
AGENTS_MAX_BYTES = 28 * 1024


def repo_rules_text() -> str:
    return "\n".join((ROOT / relative).read_text() for relative in REPO_RULES
                     if (ROOT / relative).is_file())


def contract_text(relative: str) -> str:
    if relative == "AGENTS.md":
        return repo_rules_text()
    return (ROOT / relative).read_text()


def normalized_contract_text(text: str) -> str:
    """Ignore wrapping and case consistently in instruction contract checks."""
    return " ".join(text.split()).casefold()


def missing_contract_tokens(text: str, tokens) -> list[str]:
    flat = normalized_contract_text(text)
    return [token for token in tokens if normalized_contract_text(token) not in flat]


def protocol_sha256(data: bytes) -> str:
    """Protocol/addendum fingerprints normalize CRLF only; launch hashes do not."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def headings(text: str) -> list[str]:
    return re.findall(r"^#{1,6}\s+(.*)$", prose(text), re.M)


def anchors(path: pathlib.Path) -> set[str]:
    text = path.read_text()
    # `{#id}` is how a translated guide keeps a linkable ASCII anchor: the `toc`
    # extension strips non-ASCII characters from a generated heading id, so a
    # Chinese heading would otherwise carry an id nobody can predict or link to.
    explicit = set(re.findall(r"\{#([^}\s]+)\}", prose(text)))
    return (
        {slug(h) for h in headings(text)}
        | explicit
        | set(re.findall(r'<a\s+id="([^"]+)"\s*></a>', prose(text)))
    )


def init_skill_text() -> str:
    """Return the init workflow and its progressively disclosed write rules."""

    return "\n".join(path.read_text() for path in (INIT_SKILL, INIT_WRITE_CONTRACT) if path.exists())


# --------------------------------------------------------------------------
# 1. The harness must parse. Use ast.parse, never py_compile, which writes
#    __pycache__ into the shipped payload directory.
# --------------------------------------------------------------------------
@check("harness parses, and leaves no bytecode behind")
def harness_parses():
    problems = []
    for path in (
        HARNESS, AUDIT_MODULE, AUDIT_HOST, ROOT / "harness/tabilet_index.py",
        ROOT / "harness/tabilet_controller.py", ROOT / "harness/tabilet_container.py",
        ROOT / "harness/tabilet_planning.py", ROOT / "harness/tabilet_install.py",
        ROOT / "harness/tabilet_proposal.py", ROOT / "harness/tabilet_horizon.py",
        ROOT / "harness/tabilet_recovery.py", ROOT / "harness/tabilet_status.py",
        ROOT / "harness/tabilet_cli.py", ROOT / "harness/tabilet_reflect.py", ROOT / "harness/tabilet",
        SKILLS_DIR / "memory-bank-goal/scripts/email_notify.py",
        SKILLS_DIR / "memory-bank-next/scripts/email_notify.py",
        SKILLS_DIR / "memory-bank-goal/scripts/working_memory.py",
        SKILLS_DIR / "memory-bank-next/scripts/working_memory.py",
        *(SKILLS_DIR / bundle / RETIREMENT_VALIDATOR_PATH for bundle in RETIREMENT_VALIDATOR_BUNDLES),
    ):
        try:
            ast.parse(path.read_text())
        except SyntaxError as exc:
            problems.append(f"{path.relative_to(ROOT)} syntax error: {exc}")
    stray = [str(p.relative_to(ROOT)) for p in ROOT.rglob("__pycache__") if ".git" not in p.parts]
    problems.extend(f"stray bytecode directory: {p}" for p in stray)
    return problems


# --------------------------------------------------------------------------
# 1b. The harness is executable payload. Exercise its parser, shell boundary,
#     providers, git gates, and one-row contract without external network calls.
# --------------------------------------------------------------------------
# The unit suite is the slow part of this script, so it runs one subprocess per test file in
# parallel, and a fully passing run is remembered the way `go test` remembers one. The cache key
# is a hash of every file Git can see (tracked, or untracked and not ignored: contents and the
# executable bit) plus the interpreter, SQLite, Git and platform, the tags and the TABILET/LLM-style
# environment. Any edit, including to a test or to this file, is therefore a miss. Only a full pass is
# stored, only outside CI, and `--no-cache` or CHECK_NO_CACHE=1 forces a real run. Static checks
# are never cached.
CACHE_KEEP = 20
USE_CACHE = True


def unit_suite_files() -> list[pathlib.Path]:
    """Parallelize flat suites; let unittest discover packages and their load_tests hooks."""
    tests = ROOT / "tests"
    if any(path.is_dir() and (path / "__init__.py").is_file() for path in tests.iterdir()):
        return [tests]
    return sorted(tests.glob("test*.py"), key=lambda p: (-p.stat().st_size, p.name))


def unit_suite_key() -> str | None:
    """Hash of everything the suite can depend on, or None when that cannot be established."""
    def git(*args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout

    try:
        listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0")
        tags, version = git("tag", "--list"), git("--version")
    except (OSError, subprocess.CalledProcessError):
        return None
    digest = hashlib.sha256()
    environment = sorted(
        (k, v if k.startswith(("ALLOW_", "LLM_", "TABILET_", "RUN_REPORT", "MAX_")) else bool(v))
        for k, v in os.environ.items()
        if k.startswith(("ALLOW_", "LLM_", "TABILET_", "RUN_REPORT", "MAX_")) or k.endswith("_API_KEY")
    )
    for part in (sys.version, sys.executable, sqlite3.sqlite_version, platform.platform(), repr(environment)):
        digest.update(part.encode() + b"\0")
    digest.update(tags + b"\0" + version + b"\0")
    for name in sorted(path for path in listed if path):
        path = ROOT / name.decode()
        try:
            content, mode = path.read_bytes(), path.stat().st_mode & 0o111
        except OSError:
            continue  # listed but gone: deleted in the working tree
        digest.update(name + b"\0" + str(mode).encode() + b"\0" + hashlib.sha256(content).digest())
    return digest.hexdigest()


def unit_suite_cache_entry(key: str) -> pathlib.Path:
    base = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache")
    return base / "tabilet-skills-check" / f"{hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]}-{key}.ok"


def unit_suite_cache_enabled() -> bool:
    return USE_CACHE and not os.environ.get("CI") and not os.environ.get("CHECK_NO_CACHE")


def unit_suite_cache_store(key: str) -> None:
    entry = unit_suite_cache_entry(key)
    try:
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(f"{sys.version.split()[0]}\n")
        mine = sorted(entry.parent.glob(entry.name.split("-")[0] + "-*.ok"), key=lambda p: p.stat().st_mtime)
        for stale in mine[:-CACHE_KEEP]:
            stale.unlink(missing_ok=True)
    except OSError:
        pass  # a cache that cannot be written only costs the next run its speed


def run_unit_test_file(path: pathlib.Path) -> tuple[str, int, str]:
    selection = [] if path.is_dir() else ["-p", path.name]
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", *selection],
        cwd=ROOT, capture_output=True, text=True,
    )
    return path.name, proc.returncode, (proc.stdout + proc.stderr).strip()


@check("harness behavioral tests pass")
def harness_tests():
    key = unit_suite_key() if unit_suite_cache_enabled() else None
    if key and unit_suite_cache_entry(key).is_file():
        print(f"          (unit suite unchanged since a passing run; cached {key[:12]}; --no-cache reruns it)")
        return []
    jobs = int(os.environ.get("CHECK_JOBS") or min(6, max(1, (os.cpu_count() or 2) // 2)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        results = list(pool.map(run_unit_test_file, unit_suite_files()))
    failed = [(name, detail) for name, code, detail in results if code != 0]
    if not failed:
        if key:
            unit_suite_cache_store(key)
        return []
    return [f"behavioral suite failed in {name}:\n{detail}" for name, detail in failed]


# --------------------------------------------------------------------------
# 2. GOAL.md is the stock protocol. The root copy is canonical; every skill
#    bundle that runs or plans goals carries a byte-identical copy and the same
#    fingerprint registry, so resolution works offline, in plain-file installs,
#    and without reading another bundle. Projects no longer receive a copy: a
#    package's tabilet/GOAL.md is a project addendum.
# --------------------------------------------------------------------------
GOAL_BUNDLES = (
    "memory-bank-init",
    "memory-bank-goal",
    "memory-bank-propose",
    "memory-bank-reconcile",
    "memory-bank-upgrade",
)
GOAL_REGISTRY_NAME = "goal-protocol.json"
GOAL_RELEASE_PATHS = ("GOAL.md", "template/GOAL.md", "template/tabilet/GOAL.md")

RETIREMENT_VALIDATOR_BUNDLES = ("memory-bank-goal", "memory-bank-next", "memory-bank-propose")
RETIREMENT_VALIDATOR_PATH = "scripts/validate_retirement.py"
RETIREMENT_VALIDATION_REF = "references/retirement-validation.md"
RETIREMENT_VALIDATOR_SYNC = "--sync-retirement-validator"


CHAPTER_BUNDLES = ("propose", "upgrade", "next", "goal")


def chapter_helper_source():
    source = HARNESS.read_text()
    tree = ast.parse(source)
    names = {"_scan_fences", "unfenced_lines", "CHAPTER_OWNERS", "CHAPTER_MARKER",
             "CHAPTER_REGISTRY", "INLINE_CODE", "CODE_OR_COMMENT", "strip_markdown_comments",
             "chapter_target", "chapter_lines", "chapter_registrations",
             "chapter_documents", "chapter_files", "chapter_text", "chapter_sizes", "chapter_measurement",
             "journal_segment_files", "JOURNAL_SEGMENT", "literal_span_declarations"}
    definitions = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names or (
                isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in names):
            definitions.append(ast.get_source_segment(source, node))
    if len(definitions) != len(names):
        raise ValueError("runner chapter parser definitions missing")
    return ('''#!/usr/bin/env python3
"""Read-only chapter inventory. Generated by check.py --sync-chapters."""
import argparse
import json
import os
import pathlib
import re
import urllib.parse

''' + "\n\n\n".join(definitions) + '''

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["chapters"])
    parser.add_argument("file", type=pathlib.Path)
    parser.add_argument("--opening", type=pathlib.Path)
    args = parser.parse_args()
    try:
        opening = json.loads(args.opening.read_bytes()) if args.opening else ...
        print(json.dumps(chapter_measurement(args.file, opening), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\\n")
''').encode()


@check("installed chapter readers match the runner and templates start dormant")
def chapter_contract():
    expected = chapter_helper_source()
    problems = []
    for bundle in CHAPTER_BUNDLES:
        path = ROOT / f"skills/memory-bank-{bundle}/scripts/current_chapters.py"
        if not path.is_file() or path.read_bytes() != expected:
            problems.append(f"{path.name} in {bundle}: run check.py --sync-chapters")
    for name in ("architecture", "product", "tech-stack", "lessons"):
        path = ROOT / f"template/tabilet/memory-bank/{name}.md"
        if load_harness().chapter_registrations(f"tabilet/memory-bank/{name}.md", path.read_text()):
            problems.append(f"stock {name} already registers chapters")
    cadence = {
        "skills/memory-bank-next/SKILL.md": ("opening registrations", "authoritative chapter", "give its path to the reviewer"),
        "skills/memory-bank-goal/SKILL.md": ("chapter path in the row and review handoff", "closing chapter inventories"),
        "harness/tabilet_horizon.py": ("exact approved path coverage", "opening and closing registrations"),
        "template/tabilet/memory-bank/milestone.md": ("capture the opening registration set", "journal growth separately",
                                                    "verified current-to-current chapter move"),
        "skills/memory-bank-propose/references/cleanup.md": ("ordinary consolidation batch removes or rewrites",),
    }
    for name, tokens in cadence.items():
        source = (ROOT / name).read_text()
        problems.extend(f"{name}: missing chapter contract {token!r}" for token in missing_contract_tokens(source, tokens))
    return problems


def retirement_validator_source() -> bytes:
    """Package the runner's literal and historical retirement readers."""
    names = {
        "STATE_MARKERS", "ROOT_ID", "MILESTONE_ID", "STATUS_NAME", "status_identity",
        "_table_cells", "_scan_fences", "unfenced_lines", "table_rows", "MARKER_LIKE",
        "_plain_header", "NOTES_HEADERS", "LEGEND_HEADERS", "status_table_rows",
        "status_rows", "status_task_rows", "status_notes", "status_marker_problems",
        "fenced_document", "OWNER_REVIEW_DISPOSITIONS", "retired_record",
        "HISTORY_INPUT_LIMIT", "read_journal_file", "historical_record",
        "code_line_numbers", "HISTORY_CORRECTIONS_SCHEMA", "_history_json_pairs", "history_corrections",
        "RECOGNIZED_PROSE", "_ADVERSE_PHRASE", "_ADVERSE_STRONG", "_TABLE_DELIMITER_CELL",
        "_REVERSAL_ANYWHERE", "_ADVERSE_WEAK", "_ADVERSE_REVISED", "_ANY_ADVERSE", "_COMPLEMENT_TAKING",
        "_RESULT_SUBJECT", "_REFERENCE_SUBJECT", "_MILESTONE_REVIEW_SUBJECT", "_TASK_REVIEW",
        "_BARE_VERDICT", "_NOUN_SUBJECT", "_NEGATION", "_CLAUSE_BREAK", "_EARLIER_FAILURE",
        "_BENIGN_FAILURE", "_REVIEW", "_COUNT", "_NO_FINDINGS_BODY", "_NO_FINDINGS",
        "RECOGNIZED_REVIEW_SENTENCES", "_OWN_REFERENCE", "_REVIEW_MENTION", "_GENERIC_SUBJECT",
        "_without_format_characters", "_adverse_predicate", "_GOVERNED_ADVERSE", "_POSITIVE_CLAIM",
        "_NOUN_PHRASE_LEAD", "_bare_verdict", "_affirmed_reversal", "_printable_excerpt",
        "_negated", "adverse_review_wording", "historical_index_rows", "historical_index_cells",
        "retirement_index_entry_matches",
    }
    source = HARNESS.read_text(encoding="utf-8")
    lines = source.splitlines(keepends=True)
    definitions = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef):
            name = node.name
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        else:
            continue
        if name in names:
            definitions[name] = "".join(lines[node.lineno - 1:node.end_lineno])
    if missing := names - definitions.keys():
        raise ValueError(f"retirement reader definitions missing: {', '.join(sorted(missing))}")
    header = '''#!/usr/bin/env python3
"""Validate a candidate retirement record offline.

Generated from harness/tackle-memory-bank-api-loop by check.py. Edit those
sources, then run python3 check.py --sync-retirement-validator.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import stat
import sys
import unicodedata
'''
    cli = r'''
def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a candidate retirement record offline.")
    parser.add_argument("candidate", nargs="+", type=pathlib.Path)
    parser.add_argument("--index", type=pathlib.Path, help="also check candidate rows in this history index")
    parser.add_argument("--expect-sha256", help="require these exact bytes for one candidate")
    args = parser.parse_args()
    if args.expect_sha256 is not None:
        if len(args.candidate) != 1 or not re.fullmatch(r"[0-9a-f]{64}", args.expect_sha256):
            parser.error("--expect-sha256 requires one candidate and 64 lowercase hexadecimal digits")

    index_rows = None
    if args.index is not None:
        try:
            index = read_journal_file(args.index, kind="history index").decode("utf-8")
            index_rows = historical_index_rows(index)
        except (ValueError, OSError) as exc:
            print(f"{args.index}: {exc}", file=sys.stderr)
            return 1

    approval_warning = "recorded review limit approval is ambiguous or unsupported"
    failed = False
    for path in args.candidate:
        try:
            raw = read_journal_file(path, HISTORY_INPUT_LIMIT, kind="retirement candidate")
            digest = hashlib.sha256(raw).hexdigest()
            if args.expect_sha256 is not None and args.expect_sha256 != digest:
                raise ValueError(f"candidate SHA-256 changed: expected {args.expect_sha256}, got {digest}")
            text = raw.decode("utf-8")
            retired_record(text, path.name, first_column=False, collect_metadata_errors=True)
            record = historical_record(text, path.name)
            warnings = list(record["warnings"])
            if approval_warning in record["blockers"]:
                warnings.append(approval_warning)
            for warning in warnings:
                print(f"{path}: warning: {warning}", file=sys.stderr)
            blockers = [blocker for blocker in record["blockers"] if blocker != approval_warning]
            if index_rows is not None:
                metadata = record["metadata"]
                identity = status_identity(path.name)
                matches = [row["cells"] for row in index_rows if row["cells"][0] == identity]
                if len(matches) != 1:
                    blockers.append("missing, duplicate, or inconsistent history index entry")
                else:
                    cells = historical_index_cells(matches[0])
                    if cells != matches[0]:
                        blockers.append("new retirement index entry requires a legacy summary repair")
                    if not retirement_index_entry_matches(cells, metadata, path.name):
                        blockers.append("missing, duplicate, or inconsistent history index entry")
            if blockers:
                raise ValueError("\n".join(blockers))
        except (ValueError, OSError) as exc:
            failed = True
            for diagnostic in str(exc).splitlines():
                print(f"{path}: {diagnostic}", file=sys.stderr)
        else:
            print(f"{path}: accepted sha256:{digest}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
'''
    return (header + "\n\n" + "\n\n".join(definitions.values()) + "\n" + cli).encode("utf-8")


def sync_retirement_validators() -> int:
    source = retirement_validator_source()
    for bundle in RETIREMENT_VALIDATOR_BUNDLES:
        target = SKILLS_DIR / bundle / RETIREMENT_VALIDATOR_PATH
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(source)
    print(f"synced the retirement validator into {len(RETIREMENT_VALIDATOR_BUNDLES)} bundles")
    return 0


@check("interactive retirement validators match the runner's strict reader")
def retirement_validators():
    source = retirement_validator_source()
    problems = [
        f"{path.relative_to(ROOT)} is missing or stale; run python3 check.py {RETIREMENT_VALIDATOR_SYNC}"
        for bundle in RETIREMENT_VALIDATOR_BUNDLES
        if not (path := SKILLS_DIR / bundle / RETIREMENT_VALIDATOR_PATH).is_file()
        or path.read_bytes() != source
    ]
    # Python's compiler walks the AST and resolves names per scope, including
    # closure variables, comprehensions, and future annotations.
    module = symtable.symtable(source.decode("utf-8"), RETIREMENT_VALIDATOR_PATH, "exec")
    defined = {symbol.get_name() for symbol in module.get_symbols()
               if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()}
    allowed = defined | vars(builtins).keys() | {"__name__"}
    scopes = [module]
    unresolved = set()
    while scopes:
        scope = scopes.pop()
        scopes.extend(scope.get_children())
        unresolved.update(symbol.get_name() for symbol in scope.get_symbols()
                          if symbol.is_referenced() and symbol.is_global() and symbol.get_name() not in allowed)
    if unresolved:
        problems.append(f"retirement validator has unresolved globals: {', '.join(sorted(unresolved))}")
    canonical = SKILLS_DIR / RETIREMENT_VALIDATOR_BUNDLES[0] / RETIREMENT_VALIDATION_REF
    if not canonical.is_file():
        return problems + [f"{canonical.relative_to(ROOT)} is missing"]
    content = canonical.read_bytes()
    for bundle in RETIREMENT_VALIDATOR_BUNDLES[1:]:
        path = SKILLS_DIR / bundle / RETIREMENT_VALIDATION_REF
        if not path.is_file() or path.read_bytes() != content:
            problems.append(f"{path.relative_to(ROOT)} must match {canonical.relative_to(ROOT)}")
    return problems


def expected_goal_registry() -> tuple[str | None, list[str]]:
    """Build the registry text from plugin.json, root GOAL.md, and the git tags.

    `released` retains tagged fingerprints through the manifest version,
    including that version's published bytes if the working protocol changes.
    An equal-version tag matching the current fingerprint adds nothing, keeping
    generation stable when unchanged release content is tagged. `version` is
    package metadata, not proof that the current working fingerprint was released.
    """
    if not PLUGIN_JSON.exists():
        return None, [".claude-plugin/plugin.json is missing"]
    version = json.loads(PLUGIN_JSON.read_text()).get("version", "")
    listed = subprocess.run(["git", "tag", "--list", "v*"], cwd=ROOT, capture_output=True, text=True)
    tags = [t for t in listed.stdout.split() if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    if listed.returncode or not tags:
        return None, ["no v* tags found; fetch tags so the goal registry can be built"]
    tags = sorted((t for t in tags if version_tuple(t[1:]) <= version_tuple(version)),
                  key=lambda t: version_tuple(t[1:]))
    current_hash = protocol_sha256((ROOT / "GOAL.md").read_bytes())
    released: dict[str, list[str]] = {}
    for tag in tags:
        for relative in GOAL_RELEASE_PATHS:
            shown = subprocess.run(["git", "show", f"{tag}:{relative}"], cwd=ROOT, capture_output=True)
            if shown.returncode or not shown.stdout:
                continue
            digest = protocol_sha256(shown.stdout)
            if tag[1:] == version and digest == current_hash:
                continue
            versions = released.setdefault(digest, [])
            if tag[1:] not in versions:
                versions.append(tag[1:])
    registry = {
        "schema": "tabilet.goal-protocol/v1",
        "version": version,
        "sha256": current_hash,
        "released": [{"sha256": digest, "versions": versions} for digest, versions in released.items()],
    }
    return json.dumps(registry, indent=2) + "\n", []


def sync_goal_protocol() -> int:
    """Maintenance: copy root GOAL.md and the regenerated registry into each bundle."""
    text, problems = expected_goal_registry()
    if problems:
        print("\n".join(problems))
        return 1
    goal = (ROOT / "GOAL.md").read_bytes()
    for bundle in GOAL_BUNDLES:
        (SKILLS_DIR / bundle / "GOAL.md").write_bytes(goal)
        (SKILLS_DIR / bundle / GOAL_REGISTRY_NAME).write_text(text)
    print(f"synced GOAL.md and {GOAL_REGISTRY_NAME} into {len(GOAL_BUNDLES)} bundles")
    return 0


@check("stock GOAL.md and its registry are identical in every goal bundle")
def goal_copies():
    problems = []
    attributes = ROOT / ".gitattributes"
    for rule in ("GOAL.md text eol=lf", "goal-protocol.json text eol=lf"):
        if not attributes.is_file() or rule not in attributes.read_text().splitlines():
            problems.append(f".gitattributes: missing protocol line-ending rule {rule!r}")
    root_goal = (ROOT / "GOAL.md").read_bytes()
    text, registry_problems = expected_goal_registry()
    problems.extend(registry_problems)
    for bundle in GOAL_BUNDLES:
        copy = SKILLS_DIR / bundle / "GOAL.md"
        registry = SKILLS_DIR / bundle / GOAL_REGISTRY_NAME
        if not copy.is_file():
            problems.append(f"missing {copy.relative_to(ROOT)}; run python3 check.py --sync-goal-protocol")
        elif copy.read_bytes() != root_goal:
            problems.append(f"{copy.relative_to(ROOT)} differs from GOAL.md; run python3 check.py --sync-goal-protocol")
        if not registry.is_file():
            problems.append(f"missing {registry.relative_to(ROOT)}; run python3 check.py --sync-goal-protocol")
        elif text is not None and registry.read_text() != text:
            problems.append(f"{registry.relative_to(ROOT)} is stale; run python3 check.py --sync-goal-protocol")
    for stale in (ROOT / "template" / "tabilet" / "GOAL.md",
                  SKILLS_DIR / "memory-bank-upgrade" / "assets" / "template" / "tabilet" / "GOAL.md"):
        if stale.exists():
            problems.append(f"{stale.relative_to(ROOT)}: projects no longer receive a protocol copy")
    goal = root_goal.decode()
    if has_slash_goal_label(goal):
        problems.append("GOAL.md: protocol must not be limited to a slash-command launcher")
    if "\n/goal\nUsing GOAL.md" in goal:
        problems.append("GOAL.md: portable input must not embed an empty /goal command")
    flat_goal = " ".join(goal.split())
    for token in (
        "ordinary request",
        "built-in `/goal`",
        "does not replace this protocol",
        "PARALLELISM: 3",
        "INTEGRATION: local-rebase-ff",
        "Safe Parallel Execution (Concurrent Leases)",
        "../<repo>.goal/",
        "Protocol Resolution And Identity",
        "`GOAL_PROTOCOL: <path>`",
        "GOAL_IDENTITY:",
        "record `none`",
        "`ignored-stock sha256:<hash>`",
        "write no merged protocol into any project",
        "It cannot weaken the review-fix gate",
        "Recheck the whole block at every resume and before each child dispatch",
        "never force either command",
        "A resume sweep removes a leftover lease only when all of these hold",
        "Preserve and report every uncertain lease",
        "pins the milestone's base commit and inspects the full diff",
        "Check acceptance fidelity as its own concern",
        "Reproduce only when safely possible within current authority and budget",
        "becomes a proposed deterministic check",
        "environment candidates found during the milestone",
        "briefs point to those notes",
    ):
        if token not in flat_goal:
            problems.append(f"GOAL.md: missing protocol contract {token!r}")
    return problems


@check("protocol identity and legacy launches preserve hashes and approval")
def protocol_identity_contract():
    requirements = {
        "AGENTS.md": ("fingerprints normalize CRLF to LF only",
                      "version labels are diagnostic metadata, never identity keys",
                      "Legacy fresh launches", "Launch failures leave no attempt record"),
        "GOAL.md": ("replacing CRLF with LF", "preserve every other byte",
                    "Launch-file approval checksums remain hashes of raw bytes",
                    "version labels are diagnostic metadata, never identity keys",
                    "Identical bytes with different release labels do not pause a run",
                    "an ambiguous or unverified mapping requires approval",
                    "For a fresh launch from legacy `suggested.txt` without `GOAL_IDENTITY`",
                    "Obtain only missing identity approval",
                    "never silently rewrite approved input",
                    "does not transfer corrective-planning authority"),
        "skills/memory-bank-goal/SKILL.md": (
            "CRLF-to-LF normalized SHA-256", "not version labels",
            "obtain missing identity approval", "Do not silently rewrite the file"),
        "skills/memory-bank-goal/references/subagents.md": (
            "normalized hashes, selected paths and package classifications",
            "aliases for identical bytes do not change identity"),
        "skills/memory-bank-next/references/interactive-controls.md": (
            "does not transfer corrective-planning authority",
            "neither launcher restores or replays this suspended row"),
        "README.md": ("complete `skills/memory-bank-goal/` directory",
                      "tag and its matching guide"),
        "docs/DSH.md": ("older tags require their own installation instructions",),
    }
    return [f"{relative}: missing identity/compatibility contract {token!r}"
            for relative, tokens in requirements.items()
            for token in missing_contract_tokens(contract_text(relative), tokens)]


AUTHORIZATION_DOC_CONTRACTS = {
    "GOAL.md": (
        "Requirements never grant permission or schedule actions",
        "evidence, not authorization",
        "explicit human approval in the invoking request or a later scoped approval",
        "Approval of planning file changes alone does not activate proposed grants",
        "materialize the complete resolved request and effective grants in the conversation",
        "identifying the human approval source",
        "existing trusted host receipt/state where supported",
        "Do not invent an audit dependency",
        "Only local commits and ordinary local implementation/verification may use `goal-policy`",
        "`grant_id`, `action`, `executor`, and concrete `scope`",
        "Grant IDs are stable and unique within the goal",
        "resolved package-qualified keys",
        "Grant scopes must cover the corresponding requirement",
        "Grant action and executor must match the requirement",
        "unresolved or conflicting scopes require clarification",
        "wildcard targets",
        "Never store passwords, tokens, private keys",
        "Conflicts require explicit reconciliation before accepting a grant",
        "`COMMIT_POLICY: none` still means no commits, even with a commit grant",
        "`INTEGRATION: local-rebase-ff` grants no remote push",
        "Git push over SSH authorizes only the required Git transport",
        "Ask only for missing authority",
        "concrete action, scope, and expected effects",
        "Reuse an existing valid grant without asking again; changed scope requires fresh approval",
        "Check authority before each protected action",
        "Missing authority pauses only affected work and its dependents",
        "independent authorized work may continue",
        "Required unperformed task or acceptance actions prevent milestone closure",
        "alone does not make an action required for closure",
        "full governing request and its human approval context plus its effective authorization subset",
        "Read-only reviewers receive no mutation authority",
        "Children cannot expand or transfer grants",
        "Grants apply only to the approved goal and assignments",
        "Uncertain side effects must not replay automatically",
        "Host/tool permission controls still apply",
        "not tool-level or operating-system enforcement",
        "Legacy field omission preserves existing behavior",
        "triggers no automatic migration",
        "Python API runner and controller do not consume goal grants",
        "controller excludes external actions even when project text contains grants",
    ),
    "AGENTS.md": ("`AUTHORIZATION_REQUIREMENTS`", "explicit human approval",
                  "controller excludes external actions", "not automatic migration",
                  "Generated launch references always show `AUTHORIZATION_GRANTS`"),
    "template/AGENTS.md": ("never permission or scheduling", "cannot prove approval",
                           "Missing fields preserve legacy behavior"),
    "template/tabilet/memory-bank/milestone.md": (
        "declares conditions on actions; it never grants permission or schedules them",
        "Keep the declaration in that specification only",
        "Other listed actions require explicit human authority",
        "proposed grants, status notes, and `suggested.txt` are evidence, not approval",
        "Missing fields preserve legacy behavior",
    ),
    "template/tabilet/memory-bank/status-M01.md": (
        "do not duplicate its declaration here", "they never prove approval",
        "No new task marker is introduced", "no commits even when a requirement or grant mentions `git.commit`",
    ),
    "skills/memory-bank-goal/SKILL.md": (
        "AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "human approval source",
        "Do not import proposed grants from launch input as effective authority",
        "Read-only reviewers receive no mutation authority", "children cannot expand or transfer grants",
        "independent authorized work may continue", "uncertain side effects automatically",
    ),
    "skills/memory-bank-goal/references/subagents.md": (
        "full `AUTHORIZATION_GRANTS` context and human approval source",
        "child's effective authorization subset narrowed by exact milestone key",
        "Coordinator grants stay with the owner", "Children cannot expand or transfer grants",
        "Read-only reviewers receive no mutation authority even when the full request contains mutation grants",
        "model-authored assertion alone is not approval",
        "Reuse a valid grant without repeated approval; changed scope requires fresh approval",
        "Uncertain side effects must not replay automatically",
    ),
    "skills/memory-bank-next/SKILL.md": (
        "AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "evidence, not authorization",
        "Outside a goal, the current one-row request", "changed scope requires fresh approval",
        "Required unperformed actions prevent closure", "Python API runner and controller do not consume goal grants",
    ),
    "skills/memory-bank-init/references/write-contract.md": (
        "AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "PROPOSED — NOT APPROVED",
        "Never claim that planning approval activates grants", "Missing fields preserve legacy behavior",
    ),
    "skills/memory-bank-propose/references/plan-update.md": (
        "AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "PROPOSED — NOT APPROVED",
        "Planning approval alone never activates them", "no unresolved placeholders, wildcard targets, blanket booleans, or credentials",
    ),
    "skills/memory-bank-reconcile/references/write-contract.md": (
        "AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "PROPOSED — NOT APPROVED",
        "planning approval does not activate them", "audit dependency",
    ),
    "skills/memory-bank-upgrade/SKILL.md": (
        "Offer authorization guidance only as explicit adoption", "Absence grants no new authority",
        "triggers no automatic migration", "status preambles as pointers", "invent grants",
        "no repository approval ledger or audit dependency",
        "projects no longer keep a copy",
        "propose reducing the file to those project-specific rules",
        "Never write a merged protocol",
        "include its refresh in the same proposal",
        "Preserve explicit selection (`STATUS_ORDER` or `STATUS_PRIORITY`)",
        "do not copy previous-run approval as effective authority",
        "Always emit `AUTHORIZATION_GRANTS: {}`",
        "Preserve an absent launch reference",
        "Upgrading these files never activates grants or launches a goal",
        "repeat run with compatible files is a no-op",
    ),
    "docs/goal.md": ("AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "PROPOSED — NOT APPROVED",
                     "example itself approves nothing", "changed scope requires fresh approval"),
    "docs/zh/goal.md": ("AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "PROPOSED — NOT APPROVED",
                        "{#authorization-requirements-and-grants}"),
    "docs/subagents.md": ("narrowed effective grant subset", "Read-only reviewers receive no mutation authority"),
    "docs/zh/subagents.md": ("{#authorization-in-child-briefs}", "只读评审者没有修改权限"),
    "docs/EXECUTION.md": ("Python API runner and controller do not consume goal grants",
                          "controller excludes external actions even when project text contains grants",
                          "not tool-level or OS enforcement"),
    "docs/tabilet-controller.md": ("Python controller does not consume goal grants", "excludes external actions"),
    "docs/zh/tabilet-controller.md": ("AUTHORIZATION_REQUIREMENTS", "AUTHORIZATION_GRANTS", "不消费 goal 授予"),
}


STANDING_KEYS = ("permitted_revisions", "fixed_boundary", "budget", "recovery", "stop")
STANDING_STOPS = {"first_success", "budget_exhausted", "milestone_closure", "human_revocation",
                  "outside_owned_scope", "uncertain_ownership_effects_or_cleanup"}


def grant_fields(entry: str) -> dict[str, str]:
    """Split one grant object into its six-space-indented keys, in any order."""
    fields: dict[str, str] = {}
    current = None
    for line in entry.splitlines(keepends=True):
        match = re.match(r"^      ([a-z_]+):(.*)$", line)
        if match:
            current = match.group(1)
            fields[current] = match.group(2) + "\n"
        elif current is not None:
            fields[current] += line
    return fields


def standing_block_problems(standing: str) -> list[str]:
    """Lint the documented standing schema; never decide whether a run is permitted."""
    problems = []
    keys = re.findall(r"^        ([a-z_]+):", standing, re.M)
    for key in keys:
        if key not in STANDING_KEYS:
            problems.append(f"grant example standing block has unknown key {key!r}")
    for key in ("permitted_revisions", "budget", "stop"):
        if key not in keys:
            problems.append(f"grant example standing block needs {key}")
    count = re.search(r"^          additional_invocations: (\d+)$", standing, re.M)
    if "budget" in keys and (not count or not 1 <= int(count[1]) <= 3):
        problems.append("grant example standing budget needs additional_invocations of 1 to 3")
    stops = re.search(r"^        stop:\n((?:          - \S+\n?)+)", standing, re.M)
    if stops:
        for value in re.findall(r"- (\S+)", stops[1]):
            if value not in STANDING_STOPS:
                problems.append(f"grant example standing stop {value!r} is not a documented condition")
    return problems


def authorization_example_problems(text: str) -> list[str]:
    """Lint the bounded YAML examples in our docs; never evaluate permission."""
    problems = []
    actions = {"git.commit", "cli.local", "git.push", "browser", "sudo", "ssh"}
    for block in fenced_blocks(text):
        if block.startswith("AUTHORIZATION_REQUIREMENTS:\n"):
            entries = re.findall(r"^  ([a-z.]+):\n(.*?)(?=^  \S|\Z)", block, re.M | re.S)
            if {action for action, _ in entries} != actions:
                problems.append("requirement example must document all six actions")
            for action, body in entries:
                via = re.search(r"^    via: (\S+)$", body, re.M)
                role = re.search(r"^    executor: (\S+)$", body, re.M)
                if not via or via[1] not in {"goal-policy", "explicit"}:
                    problems.append(f"requirement {action} has invalid via")
                elif via[1] == "goal-policy" and action not in {"git.commit", "cli.local"} and not (
                    # Only a disposable fixture browser may run under goal policy.
                    action == "browser" and re.search(r"^      environment: fixture$", body, re.M)
                ):
                    problems.append(f"requirement {action} cannot use goal-policy")
                if not role or role[1] not in {"coordinator", "assigned-agent"}:
                    problems.append(f"requirement {action} has invalid executor")
        elif block.startswith("AUTHORIZATION_GRANTS:\n"):
            keys = re.findall(r"^  (.+):$", block, re.M)
            if not keys or any(re.search(r"<[^>]+>|\*|\?", key) for key in keys):
                problems.append("grant example needs exact milestone keys")
            entries = re.split(r"^    - ", block, flags=re.M)[1:]
            if not entries:
                problems.append("grant example needs a list of grant objects")
            ids = set()
            for entry in entries:
                identifier = re.match(r"(?:\[([ +~X!-])\] )?grant_id: ([A-Za-z0-9_-]+)\n", entry)
                if not identifier or identifier.group(2) in ids:
                    problems.append("grant example needs stable unique grant_id values")
                else:
                    ids.add(identifier.group(2))
                action = re.search(r"^      action: (\S+)$", entry, re.M)
                executor = re.search(r"^      executor: (\S+)$", entry, re.M)
                if not action or action[1] not in actions:
                    problems.append("grant example needs a named action")
                if not executor or executor[1] not in {"coordinator", "assigned-agent"}:
                    problems.append("grant example needs a named executor")
                fields = grant_fields(entry)
                scope = fields.get("scope", "")
                standing = fields.get("standing", "")
                if not scope.strip() or scope.split("\n", 1)[0].strip():
                    problems.append("grant example needs concrete scope")
                if action:
                    required = {
                        "git.push": ("repository", "remote", "ref", "mode"),
                        "browser": ("environment", "origins", "actions"),
                        "sudo": ("commands",),
                        "ssh": ("host", "user", "commands"),
                    }.get(action[1], ())
                    for field in required:
                        if not re.search(rf"^        {field}: \S", scope, re.M):
                            problems.append(f"grant example {action[1]} scope needs {field}")
                    if action[1] == "git.push" and "        mode: fast-forward\n" not in scope:
                        problems.append("grant example push mode must be fast-forward")
                    if standing and action[1] != "cli.local":
                        problems.append("grant example standing block is valid only on a cli.local grant")
                for label, body in (("scope", scope), ("standing block", standing)):
                    if re.search(r"<[^>]+>|\*|\?|:\s*(?:true|false)\b", body, re.I):
                        problems.append(f"grant example {label} has a placeholder, wildcard, or blanket boolean")
                if standing:
                    problems.extend(standing_block_problems(standing))
                if re.search(r"^\s*(?:password|token|private_key|credential):",
                             scope + "\n" + standing, re.M | re.I):
                    problems.append("grant example must not include credential fields")
    return problems


def grant_launch_example_problems(text: str) -> list[str]:
    """Check full launch examples display the empty grants default explicitly."""
    examples = [block for block in fenced_blocks(text)
                if "Using the memory-bank goal protocol" in block and "Completion condition:" in block]
    if not examples:
        return ["missing full launch example"]
    return ["launch example must include AUTHORIZATION_GRANTS: {} as the empty default"
            for block in examples
            if not re.search(r"^AUTHORIZATION_GRANTS: \{\}$", block, re.M)]


@check("goal authorization documentation preserves scoped human approval")
def goal_authorization_contract():
    """Guard maintained contracts and examples, not runtime authorization."""
    problems = []
    for relative, tokens in AUTHORIZATION_DOC_CONTRACTS.items():
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"{relative}: missing authorization contract document")
            continue
        text = contract_text(relative)
        flat = " ".join(text.split())
        for token in tokens:
            if token not in flat:
                problems.append(f"{relative}: missing authorization guidance {token!r}")
        problems.extend(f"{relative}: {problem}" for problem in authorization_example_problems(text))
        if relative in {
            "skills/memory-bank-init/references/write-contract.md",
            "skills/memory-bank-reconcile/references/write-contract.md",
            "skills/memory-bank-goal/SKILL.md",
        }:
            problems.extend(f"{relative}: {problem}" for problem in grant_launch_example_problems(text))
    # Installed authoring skills must carry the same shape without a checkout
    # or a project that has already adopted the new optional fields.
    examples = []
    for relative in (
        "template/tabilet/memory-bank/milestone.md",
        "skills/memory-bank-init/references/write-contract.md",
        "skills/memory-bank-propose/references/plan-update.md",
    ):
        path = ROOT / relative
        if not path.is_file():
            continue
        blocks = [block for block in fenced_blocks(path.read_text())
                  if block.startswith("AUTHORIZATION_REQUIREMENTS:\n")]
        if len(blocks) != 1:
            problems.append(f"{relative}: needs one canonical requirement example")
        else:
            examples.append((relative, blocks[0]))
    if examples:
        problems.extend(f"{relative}: requirement example differs from the milestone template"
                        for relative, block in examples[1:] if block != examples[0][1])
    return problems


def pending_grant_phrase_problems(relative: str, text: str) -> list[str]:
    flat = normalized_contract_text(text)
    forbidden = ("Grants marked `[ ]`, `[+]`, or `[~]` become effective",
                 "automatically effective on launch; no separate runtime confirmation",
                 "actions marked `[ ]` pause for runtime confirmation")
    return [f"{relative}: ambiguous or automatic grant rule {token!r}"
            for token in forbidden if normalized_contract_text(token) in flat]


def push_example_problems(relative: str, block: str) -> list[str]:
    if not re.search(r"action:\s*git\.push\b", block, re.I):
        return []
    problems = []
    policy = re.search(r"^EXTERNAL_MUTATIONS:[ \t]*(.*)$", block, re.I | re.M)
    if policy is None:
        problems.append(f"{relative}: push example omits external-mutation policy (defaults to none)")
    elif policy.group(1).strip().strip("\"'").casefold() == "none":
        problems.append(f"{relative}: push example conflicts with external-mutation prohibition")
    elif not policy.group(1).strip() and not re.search(
            r"^EXTERNAL_MUTATIONS:[ \t]*\n[ \t]+\S", block, re.I | re.M):
        problems.append(f"{relative}: push example has an empty external-mutation policy")
    if re.search(r"(?:repository|remote):[^\n]*\*", block, re.I):
        problems.append(f"{relative}: push example contains a wildcard target")
    if re.search(r"-\s*\[~\]\s+grant_id:[^\n]+\n\s+action:\s*git\.push", block, re.I):
        problems.append(f"{relative}: push example must show explicit [+] approval")
    return problems


@check("goal continuity preserves pending-grant and approval boundaries")
def goal_continuity_contract():
    requirements = {
        "AGENTS.md": ("checksum approval does not activate proposed grants",
                      "continue independent authorized work"),
        "GOAL.md": ("Authorization grants marked `[ ]` remain proposed",
                    "Checksum approval of the launch does not itself approve proposed grants",
                    "Explicit human approval of named concrete grants may accompany",
                    "Do not ask to start each pending task",
                    "These are opt-in policies, not new defaults",
                    "An empty proposal likewise needs no approval"),
        "skills/memory-bank-goal/SKILL.md": (
            "Authorization grants marked `[ ]` remain proposed",
            "Checksum approval alone does not activate proposed grants",
            "only if existing human approval does not already cover that exact resolved request",
            "never silently replace `confirm` or widen grants",
            "model-free report or empty proposal makes no edits and does not pause execution"),
    }
    problems = [f"{relative}: missing continuity boundary {token!r}"
                for relative, tokens in requirements.items()
                for token in missing_contract_tokens(contract_text(relative), tokens)]
    paths = [ROOT / "GOAL.md", ROOT / "skills/memory-bank-goal/SKILL.md", ROOT / "README.md"]
    paths.extend(path for path in (ROOT / "docs").rglob("*.md") if path.name != "RELEASE_NOTES.md")
    for path in paths:
        if path.is_file():
            problems.extend(pending_grant_phrase_problems(str(path.relative_to(ROOT)), path.read_text()))
    return problems


CORRECTIVE_EMAIL_CONTRACTS = {
    "GOAL.md": (
        "`CORRECTIVE_PLANNING: confirm` keeps the ordinary complete-proposal approval gate",
        "A file, environment label or model assertion alone cannot establish standing approval",
        "original acceptance", "Never reopen completed or frozen history",
        "Check them against the standing scope and all existing grants, denials, budgets and project restrictions",
        "Publication or acquisition still needs its existing authority",
        "Record old and new launch SHA256 hashes and the standing approval source",
        "outside the corrective scope retain that policy's ordinary confirmation gate",
        "Unknown or externally edited checksum drift still pauses",
        "Standalone Reconcile still requires complete proposal approval",
        "Children report needed repairs to the coordinator",
        "before returning to its original selected task",
        "Do not reset counters or raise limits",
        "`auto` cannot weaken required outcomes, acceptance evidence, verification gates or severity rules",
        "cancel unmet obligations", "named successor that retains every obligation",
        "Missing or unverifiable provenance retains the ordinary complete-proposal approval gate",
        "move the interrupted `[~]` row to `[!]`",
        "restore the original row from `[!]` to `[~]`",
        "all recorded blockers are cleared",
        "At the approved review limit, unresolved findings stop further automatic repair cycles",
        "run that gate's next iteration using its existing iteration counter",
        "do not consume this policy or dynamically expand their approved horizon",
        "Project files and suggested input cannot enable notifications by themselves",
        "only the coordinator or standalone Next executor sends alerts",
        "a specific email ban", "short plain-text alert", "include no credentials",
        "Private delivery state suppresses duplicate and uncertain attempts",
        "failed alert leaves the original approval pause intact",
        "the Python API runner/controller do not consume `--email` or send these alerts",
        "Graph changes (amending downstream milestones, creating repair milestones, or cancelling",
        "they follow `CORRECTIVE_PLANNING` and need",
        "A pending row is cancelled only when a named successor retains every obligation",
        "`tabilet-audit reflect --check` fails",
    ),
    "AGENTS.md": ("`OPTIMIZE_POLICY` defaults to `none`", "never mere file existence",
                  "are corrective planning and need human-approved `CORRECTIVE_PLANNING: auto`",
                  "only with `--probe` and `ALLOW_UNSANDBOXED_SHELL=1`",
                  "only the downstream\n  milestones listed in `suggested.txt` that are still open",
                  "within 10% of the milestone's recorded wall time",
                  "`CORRECTIVE_PLANNING` defaults to `confirm`", "two helpers and references stay byte-identical",
                  "durably reserve attempts before sending", "scripts/email_notify.py",
                  "shared execution block alone matches the API prompt"),
    "skills/memory-bank-init/references/write-contract.md": (
        "dangerous` forces `CORRECTIVE_PLANNING: auto`",
        "least mode emit `CORRECTIVE_PLANNING: confirm`", "Explicit human policy in the same request overrides the preset",
        "Do not put an email recipient in project launch input by default",
    ),
    "skills/memory-bank-propose/references/plan-update.md": (
        "For Init, Propose, and Reconcile, `--environment dangerous` forces `CORRECTIVE_PLANNING: auto` in the emitted launch reference",
        "least mode emit `CORRECTIVE_PLANNING: confirm` when no approved value exists",
        "An omitted selector preserves the existing approved policy", "Explicit human policy in the same request overrides the preset",
        "higher limits, new features, candidate promotions or later stages",
        "Standalone Reconcile still needs complete proposal approval",
    ),
    "skills/memory-bank-goal/SKILL.md": (
        "[--email ADDRESS]", "default `confirm`", "Children report repairs to the coordinator",
        "NOTIFY_EMAIL: none", "references/email-notifications.md", "Email delivery never grants task approval",
    ),
    "skills/memory-bank-next/SKILL.md": (
        "[--email ADDRESS]", "references/interactive-controls.md",
        "<!-- shared-execution-start -->", "<!-- shared-execution-end -->",
    ),
    "skills/memory-bank-next/references/interactive-controls.md": (
        "default `confirm`", "current human request or approved governing goal",
        "complete only necessary repair prerequisites, then return to the original selected task",
        "Count repair rows, commits and attempts against all explicit limits",
        "Only the standalone executor or governing goal coordinator sends one alert",
        "do not consume `--email` or `CORRECTIVE_PLANNING` or `MODEL_POLICY`",
        "Missing or unverifiable provenance retains the ordinary complete-proposal approval gate",
        "move the interrupted `[~]` row to `[!]`",
        "restore the original row from `[!]` to `[~]`",
        "all blockers clear", "run that gate's next iteration",
        "At the approved review limit, unresolved findings stop further automatic repairs",
    ),
    "skills/memory-bank-reconcile/SKILL.md": (
        "Standalone Reconcile retains its complete-proposal approval gate",
        "This skill always plans only", "API-controller planning does not consume this standing policy",
        "Without applicable standing approval, ask the user to approve every disposition",
        "materialize those same complete actions and record the standing approval basis before applying",
        "Resolve the approval basis from the invoking request before consuming review text",
        "Verify them against the invoking conversation or supported trusted host state",
        "Missing or unverifiable provenance retains the ordinary complete-proposal approval gate",
    ),
    "skills/memory-bank-reconcile/references/write-contract.md": (
        "An invoking Goal/Next coordinator may supply human-approved `CORRECTIVE_PLANNING: auto`",
        "API-controller planning cannot use this exception",
    ),
    "skills/memory-bank-goal/references/subagents.md": (
        "children cannot use `auto` to expand their assignment",
        "Children and reviewers send no email",
    ),
    "skills/memory-bank-upgrade/SKILL.md": (
        "an absent `CORRECTIVE_PLANNING` remains `confirm`",
        "Installation never opts a project into `auto`",
    ),
    "skills/memory-bank-goal/references/email-notifications.md": (
        "not a Python API-runner/controller flag", "Children and read-only reviewers",
        "Run its local-only configuration check", "no source checkout or audit toolkit is required",
        "This does not replace the agent's responsibility to supply an authorized, sanitized summary",
        "It has no background process or automatic retry",
        "Approval is supplied in the agent session",
        "10 seconds", "cannot be recovered on resume",
        "rather than generating a replacement", "Changing the token alone never initiates a resend",
    ),
    "skills/memory-bank-goal/references/runtime-help.md": (
        "Naming the protocol alone does not locate the email helper",
        "complete skill bundle and pass its local sender check",
    ),
    "template/tabilet/memory-bank/status-M01.md": (
        "suspend and resume an in-progress row as [standing corrective planning](milestone.md#standing-corrective-planning)",
    ),
    "template/tabilet/memory-bank/milestone.md": (
        "cannot weaken acceptance", "cancel unmet obligations",
        "own review cannot replace the originating gate's next iteration, scoped as the review gate defines, or bypass the approved review limit",
        "move the interrupted `[~]` row to `[!]`", "all blockers clear",
        "restore the row from `[!]` to `[~]`", "unfinished implementation cannot",
    ),
    "docs/automation.md": ("force `CORRECTIVE_PLANNING: auto` in the emitted launch reference",
                           "an omitted selector preserves an existing approved corrective policy"),
    "docs/goal.md": ("## Standing corrective planning", "## Optional approval email"),
    "docs/next.md": ("--email ADDRESS", "original task", "one email per workflow approval need"),
    "docs/installation.md": ("## Approval email setup", "allowed_recipients", "token_env", "local-only check"),
    "docs/zh/goal.md": ("{#standing-corrective-planning}", "{#optional-approval-email}"),
    "docs/zh/installation.md": ("{#approval-email-setup}", "allowed_recipients", "token_env"),
}


@check("standing corrective planning and optional email preserve scoped authority")
def corrective_email_contract():
    """Documentation/packaging guards; never evaluate permission to perform work."""
    problems = []
    for relative, tokens in CORRECTIVE_EMAIL_CONTRACTS.items():
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"{relative}: missing corrective/email contract")
            continue
        for token in missing_contract_tokens(contract_text(relative), tokens):
            problems.append(f"{relative}: missing corrective/email guidance {token!r}")
    for relative in ("scripts/email_notify.py", "references/email-notifications.md"):
        copies = [ROOT / "skills" / ("memory-bank-" + skill) / relative for skill in ("goal", "next")]
        if any(not path.is_file() for path in copies):
            problems.append(f"both complete bundles must carry {relative}")
        elif copies[0].read_bytes() != copies[1].read_bytes():
            problems.append(f"Goal/Next {relative} copies differ")
    for block in fenced_blocks((ROOT / "docs/DSH.md").read_text()) if (ROOT / "docs/DSH.md").exists() else []:
        if 'cp -R "$MEMORY_BANK_CHECKOUT/skills/$bundle"' in block:
            for resource in ("scripts/email_notify.py", "references/email-notifications.md",
                             "references/interactive-controls.md", RETIREMENT_VALIDATOR_PATH,
                             RETIREMENT_VALIDATION_REF):
                if f'test -f "$MEMORY_BANK_CHECKOUT/skills/$bundle/{resource}"' not in block:
                    problems.append(f"docs/DSH.md: install/update preflight omits {resource}")
    for relative in ("skills/memory-bank-init/references/write-contract.md",
                     "skills/memory-bank-reconcile/references/write-contract.md",
                     "skills/memory-bank-goal/SKILL.md"):
        text = contract_text(relative)
        blocks = [block for block in fenced_blocks(text)
                  if "Using the memory-bank goal protocol" in block and "Completion condition:" in block]
        if not blocks or any("CORRECTIVE_PLANNING: confirm" not in block for block in blocks):
            problems.append(f"{relative}: launch examples need the corrective-planning default")
        if any("OPTIMIZE_POLICY: none" not in block for block in blocks):
            problems.append(f"{relative}: launch examples need the optimize-policy default")
    return problems


@check("working-memory briefs keep Goal/Next bundles and DSH preflight aligned")
def working_memory_contract():
    problems = []
    for relative in ("scripts/working_memory.py", "references/working-memory.md"):
        copies = [ROOT / "skills" / ("memory-bank-" + skill) / relative for skill in ("goal", "next")]
        if any(not path.is_file() for path in copies):
            problems.append(f"both Goal and Next bundles must carry {relative}")
        elif copies[0].read_bytes() != copies[1].read_bytes():
            problems.append(f"Goal/Next {relative} copies differ")
    for block in fenced_blocks((ROOT / "docs/DSH.md").read_text()) if (ROOT / "docs/DSH.md").exists() else []:
        if 'cp -R "$MEMORY_BANK_CHECKOUT/skills/$bundle"' in block:
            for resource in ("scripts/working_memory.py", "references/working-memory.md"):
                if f'test -f "$MEMORY_BANK_CHECKOUT/skills/$bundle/{resource}"' not in block:
                    problems.append(f"docs/DSH.md: install/update preflight omits {resource}")
    return problems


@check("goal dispatch, delegation, and lease integration preserve authority")
def parallel_goal_contract():
    requirements = {
        "GOAL.md": (
            "`STATUS_ORDER` is strict execution order",
            "List position adds no ordering edge",
            "Supply exactly one of `STATUS_ORDER` and `STATUS_PRIORITY`",
            "Keep `STATUS_PRIORITY` outside this graph",
            "candidate reads must not intersect running writes",
            "candidate writes must not intersect running reads",
            "before fast-forward integration",
            "verifies closure and amends the aggregate checkpoint",
            "one finalized milestone commit",
            "no second closure commit",
            "git symbolic-ref --quiet HEAD",
            "changed integration target stops integration",
            "Only the owner refreshes `suggested.txt`",
            "Dispatch at most one live lease per milestone ID",
            "The full parent horizon is read-only context",
            "Reject child edits to `suggested.txt`",
        ),
        "skills/memory-bank-goal/references/subagents.md": (
            "candidate reads must not intersect running writes",
            "candidate writes must not intersect running reads",
            "before fast-forward integration",
            "owner amends the checkpoint into one finalized milestone commit",
            "No provisional checkpoint may be integrated",
            'git rebase "$goal_review_base"',
            'git rev-parse --verify "${goal_integration_ref}^{commit}"',
            "symbolic `HEAD` equals the captured `INTEGRATION_REF`",
            "Only the owner refreshes `suggested.txt`",
            "Dispatch at most one live lease per milestone ID",
            "Reject child edits to `suggested.txt`",
        ),
        "skills/memory-bank-goal/SKILL.md": (
            "An explicit `STATUS_PRIORITY` also replaces the suggested `STATUS_ORDER`",
            "Pass this resolved authority to every child brief",
            "user scope restrictions",
            "only the assigned milestone work",
            "Only the owner refreshes `suggested.txt`",
        ),
        "AGENTS.md": ("owner of the captured integration branch", "only the orchestrator refreshes it"),
        "template/AGENTS.md": ("writes the captured integration branch", "only the orchestrator refreshes"),
        "docs/subagents.md": ("STATUS_PRIORITY: M01, A01, S01, P01", "INTEGRATION_REF"),
        "docs/zh/subagents.md": ("STATUS_PRIORITY: M01, A01, S01, P01", "INTEGRATION_REF"),
    }
    problems = []
    for relative, tokens in requirements.items():
        text = contract_text(relative)
        flat = " ".join(text.split())
        for token in tokens:
            if token not in flat:
                problems.append(f"{relative}: missing goal authority contract {token!r}")
        if relative in ("GOAL.md", "skills/memory-bank-goal/references/subagents.md"):
            if re.search(r"\bgit rebase main\b", text):
                problems.append(f"{relative}: lease rebase must use the captured integration reference")

    reference = (ROOT / "skills/memory-bank-goal/references/subagents.md").read_text()
    brief = " ".join(reference.split("### Distilled Context Brief", 1)[-1]
                     .split("### Milestone Execution", 1)[0].split())
    for token in ("governing protocol and each applicable package addendum", "complete resolved goal request",
                  "`COMMIT_POLICY`", "`EXTERNAL_MUTATIONS`", "`PARALLELISM`",
                  "`INTEGRATION`", "User scope restrictions", "read-only",
                  "`INTEGRATION_REF`", "takes precedence over repository defaults",
                  "`ASSIGNED_MILESTONE`", "`ASSIGNED_STATUS_FILE`",
                  "The full parent horizon is read-only context"):
        if token not in brief:
            problems.append(f"sub-agent brief: missing resolved authority {token!r}")
    return problems


@check("continuous launches preserve push scope and refresh provenance")
def continuous_launch_contract():
    requirements = {
        "AGENTS.md": ("before checksum approval", "presets never override an explicit denial",
                      "verified old/new hash transitions", "legacy grants"),
        "docs/authorizations.md": ("Refresh verification only preserves existing authority",
                                    "it cannot activate a newly written grant"),
        "GOAL.md": ("### Push content scope", "`exact-commit`", "`accepted-goal-commits`",
                    "entire outgoing commit range", "Unrelated or unaccepted outgoing commits block",
                    "A new branch requires explicit branch-creation scope",
                    "never infer ref-wide permission", "a changed artifact needs fresh approval",
                    "plan-only commits made by the human", "Verify their complete diff",
                    "`EXTERNAL_MUTATIONS: {grant_ids:", "intersecting constraints",
                    "It never extends `git.push` targets",
                    "### Authorized launch refreshes", "Record the prepared transition before writing",
                    "latest verified applied hash, not automatically with the original hash",
                    "A hash chain alone is not authority", "Create no project approval ledger",
                    "if live bytes match the old hash", "match the prepared new hash",
                    "Never bless unexplained drift", "Resolve push-policy contradictions",
                    "never substitute unrestricted external mutation authority",
                    "First prefer an existing authorized, ignored workspace scratch location",
                    "Verify containment after resolving symlinks"),
        "skills/memory-bank-goal/SKILL.md": ("latest verified authorized refresh",
                    "hash chain alone is not authority", "interrupted writes",
                    "Check launch grant/policy coherence", "exact-commit grants remain pinned"),
        "skills/memory-bank-goal/references/subagents.md": (
                    "original human approval source and any authorized refresh provenance",
                    "use a location outside the workspace only if explicitly authorized"),
    }
    for relative in ("skills/memory-bank-init/references/write-contract.md",
                     "skills/memory-bank-propose/references/plan-update.md",
                     "skills/memory-bank-reconcile/references/plan-update.md"):
        requirements[relative] = (
            "Before calculating the launch checksum", "Preserve an explicit prohibition",
            "never leave an effective push grant paired with `EXTERNAL_MUTATIONS: none`",
            "Legacy or explicitly pinned grants are never silently broadened",
            "The dangerous preset alone does not change option or ordering policy",
            "Preserve an explicit `confirm` or strict `STATUS_ORDER`")
    problems = [f"{relative}: missing continuous-launch boundary {token!r}"
                for relative, tokens in requirements.items()
                for token in missing_contract_tokens(contract_text(relative), tokens)]
    for relative in ("docs/authorizations.md", "docs/automation.md"):
        for block in fenced_blocks(contract_text(relative)):
            problems.extend(push_example_problems(relative, block))
    return problems


SCOPE_PLANNING_REFERENCES = (
    "skills/memory-bank-init/references/write-contract.md",
    "skills/memory-bank-propose/references/plan-update.md",
    "skills/memory-bank-reconcile/references/plan-update.md",
)
MILESTONE_PLANNING_FILES = (
    "template/tabilet/memory-bank/milestone.md",
    *SCOPE_PLANNING_REFERENCES,
)

JOURNAL_RULE_FILES = (
    "template/tabilet/memory-bank/milestone.md",
    "skills/memory-bank-init/references/write-contract.md",
    "skills/memory-bank-upgrade/assets/template/tabilet/memory-bank/milestone.md",
)

ISOLATION_PLANNERS = (
    "skills/memory-bank-init/references/write-contract.md",
    "skills/memory-bank-propose/references/plan-update.md",
    "skills/memory-bank-reconcile/references/plan-update.md",
)
ISOLATION_EXECUTORS = ("GOAL.md", "skills/memory-bank-next/references/interactive-controls.md")

SHARED_PLANNING_BLOCKS = {
    "isolation-planning": ISOLATION_PLANNERS,
    "verification-isolation": ISOLATION_EXECUTORS,
    "routine-current-facts": JOURNAL_RULE_FILES,
    "knowledge-journal-storage": JOURNAL_RULE_FILES,
    "current-fact-growth": JOURNAL_RULE_FILES,
    "milestone-check": (
        "GOAL.md",
        "template/tabilet/memory-bank/milestone.md",
        "skills/memory-bank-upgrade/assets/template/tabilet/memory-bank/milestone.md",
        "skills/memory-bank-next/references/interactive-controls.md",
    ),
    "review-limit-planning": (
        "skills/memory-bank-init/references/write-contract.md",
        "skills/memory-bank-propose/references/plan-update.md",
        "skills/memory-bank-reconcile/references/plan-update.md",
        "skills/memory-bank-upgrade/SKILL.md",
    ),
    "review-disposition": (
        "GOAL.md", "template/tabilet/memory-bank/milestone.md", "skills/memory-bank-init/SKILL.md",
    ),
    "stage-completion": (
        "template/tabilet/memory-bank/milestone.md", "skills/memory-bank-init/SKILL.md",
        "skills/memory-bank-propose/SKILL.md", "skills/memory-bank-reconcile/SKILL.md",
    ),
    "race-planning": (
        "skills/memory-bank-init/SKILL.md",
        "skills/memory-bank-propose/SKILL.md",
        "skills/memory-bank-reconcile/SKILL.md",
    ),
    "milestone-sizing": (
        "skills/memory-bank-init/SKILL.md",
        "skills/memory-bank-propose/SKILL.md",
        "skills/memory-bank-reconcile/SKILL.md",
    ),
    "continuous-launch-planning": (
        "skills/memory-bank-init/references/write-contract.md",
        "skills/memory-bank-propose/references/plan-update.md",
        "skills/memory-bank-reconcile/references/plan-update.md",
    ),
    "retirement-reader-preview": (
        "template/tabilet/memory-bank/milestone.md",
        "skills/memory-bank-init/references/write-contract.md",
        "skills/memory-bank-upgrade/assets/template/tabilet/memory-bank/milestone.md",
    ),
    "scope-control-planning": SCOPE_PLANNING_REFERENCES,
    "repair-design": MILESTONE_PLANNING_FILES,
    "early-consumer-check": MILESTONE_PLANNING_FILES,
    "test-policy-resolution": (
        "GOAL.md",
        "skills/memory-bank-next/references/interactive-controls.md",
    ),
    "repair-reconsideration": (
        "GOAL.md",
        "skills/memory-bank-next/references/interactive-controls.md",
    ),
    "verification-environment-preflight": (
        "template/tabilet/memory-bank/tech-stack.md",
        "skills/memory-bank-upgrade/assets/template/tabilet/memory-bank/tech-stack.md",
        "skills/memory-bank-init/references/write-contract.md",
        "skills/memory-bank-propose/references/plan-update.md",
        "skills/memory-bank-reconcile/references/plan-update.md",
        "skills/memory-bank-init/references/testing-profiles.md",
        "skills/memory-bank-propose/references/testing-profiles.md",
        "skills/memory-bank-reconcile/references/testing-profiles.md",
    ),
}


# Raw bytes at 51070f5. Keep the limits independent of the current checkout.
PROMPT_MAX_BYTES = {
    "skills/memory-bank-init/references/discovery.md": 1783,
    "skills/memory-bank-propose/references/discovery.md": 1783,
    "skills/memory-bank-init/references/write-contract.md": 63315,
    "skills/memory-bank-propose/references/plan-update.md": 27992,
    "skills/memory-bank-reconcile/references/plan-update.md": 27992,
    "skills/memory-bank-next/references/interactive-controls.md": 21705,
    "GOAL.md": 111975,
    "template/tabilet/memory-bank/milestone.md": 82598,
    # Additional limits after reconciling the verification rules in 3c7a856.
    "skills/memory-bank-upgrade/SKILL.md": 31997,
    "skills/memory-bank-init/references/testing-profiles.md": 14726,
    "skills/memory-bank-propose/references/testing-profiles.md": 14726,
    "skills/memory-bank-reconcile/references/testing-profiles.md": 14726,
    "template/tabilet/memory-bank/tech-stack.md": 7910,
}
SCOPE_PLANNING_MAX_BYTES = 4015


@check("planning and execution prompts stay within their byte budgets")
def prompt_byte_budgets():
    problems = []
    for relative, limit in PROMPT_MAX_BYTES.items():
        size = len((ROOT / relative).read_bytes())
        if size > limit:
            problems.append(f"{relative}: {size} bytes exceeds {limit}")
    return problems


# A synchronized edit can still turn the sizing guideline into a quota.
MILESTONE_SIZING_CONTRACT = (
    "Group related implementation tasks into one milestone, typically 6–10 tasks or more when technically coherent. "
    "Use smaller milestones only when dependencies, risk, independent deliverability or verification costs justify them. "
    "Never add work or split a coherent milestone just to hit a task count."
)


@check("shared planning policy blocks are byte-identical")
def shared_planning_blocks():
    problems = []
    for name, relatives in SHARED_PLANNING_BLOCKS.items():
        start = f"<!-- BEGIN SHARED {name} -->".encode()
        end = f"<!-- END SHARED {name} -->".encode()
        baseline = None
        for relative in relatives:
            data = (ROOT / relative).read_bytes()
            if data.count(start) != 1 or data.count(end) != 1 or data.index(start) >= data.index(end):
                problems.append(f"{relative}: missing/duplicate/reversed shared block {name}")
                continue
            block = data.split(start, 1)[1].split(end, 1)[0]
            if name == "milestone-sizing" and " ".join(block.decode().split()) != MILESTONE_SIZING_CONTRACT:
                problems.append(f"{relative}: milestone-sizing differs from the reviewed grouping rule")
            if name == "scope-control-planning" and len(block) > SCOPE_PLANNING_MAX_BYTES:
                problems.append(f"{relative}: {name} has {len(block)} bytes, limit {SCOPE_PLANNING_MAX_BYTES}")
            if baseline is None:
                baseline = block
            elif baseline != block:
                problems.append(f"{relative}: shared block {name} differs byte-for-byte")
    return problems


def isolation_planning_problems(text: str) -> list[str]:
    """Check the actual preset table and local-only proposal in the shipped instructions."""
    section = text.partition("<!-- BEGIN SHARED isolation-planning -->")[2].partition(
        "<!-- END SHARED isolation-planning -->")[0]
    problems = []
    rows = re.findall(r"^\| ([a-z]+) \| (\w+) \|$", section, re.M)
    if sorted(rows) != [("dangerous", "auto"), ("least", "project"), ("sandbox", "project")]:
        problems.append("incorrect isolation preset defaults")
    examples = fenced_blocks(section)
    if len(examples) != 1:
        return problems + ["expected one local dangerous proposal"]
    for guide in ("docs/goal.md", "docs/zh/goal.md"):
        if fenced_blocks(contract_text(guide)).count(examples[0]) != 1:
            problems.append(f"{guide}: local dangerous proposal differs from planning")
    fields, _, grants = examples[0].partition("AUTHORIZATION_GRANTS:\n")
    if sorted(fields.splitlines()) != sorted((
        "ISOLATION_POLICY: auto", "SUGGESTED_UPDATE: auto", "SCOPE_POLICY: workspace-contained",
        "COMMIT_POLICY: task", "EXTERNAL_MUTATIONS: none",
    )):
        problems.append("dangerous launch defaults differ")
    if grants.splitlines() != [
        "  GLOBAL:", "    - [~] grant_id: global-local-verify", "      action: cli.local",
        "      executor: assigned-agent", "      scope:", "        task: declared-implementation-and-verification",
    ]:
        problems.append("dangerous launch needs exactly the scoped automatic local grant")
    for token in missing_contract_tokens(section, (
        "Explicit choices override defaults independently", "Preserve denials",
        "Changing isolation alone never adds a grant", "including legacy omission",
        "Reconcile preserves existing authority", "human launch approval and checksum verification",
        "Pushes to repositories or remotes outside the approved workspace stay `[ ]` or omitted "
        "unless an explicit human modifier authorizes that exact target",
        "forces `CORRECTIVE_PLANNING: auto` in the emitted launch reference",
    )):
        problems.append(f"missing planning rule {token!r}")
    return problems


@check("interactive isolation preserves authority and requires project qualification")
def verification_isolation_contract():
    problems = []
    for relative in ISOLATION_PLANNERS:
        problems.extend(f"{relative}: {issue}" for issue in isolation_planning_problems(contract_text(relative)))
        skill = relative.split("/references/")[0] + "/SKILL.md"
        if not re.search(r"^argument-hint: .*\[--isolation project\|auto\|rootless\]", contract_text(skill), re.M):
            problems.append(f"{skill}: missing isolation selector")
    for relative in ISOLATION_EXECUTORS:
        section = contract_text(relative).partition("<!-- BEGIN SHARED verification-isolation -->")[2].partition(
            "<!-- END SHARED verification-isolation -->")[0]
        for token in missing_contract_tokens(section, (
            "Reject unknown, duplicate or conflicting values", "preserves the approved selection on resume",
            "Never infer a dangerous preset or grant", "verify the approved raw-byte SHA256",
            "keep the project's own preflight rules", "without host root or a privileged daemon",
            "stricter project, milestone, host and tool constraints", "No substitute is permitted",
            "already authorized equivalent proven to meet every requirement",
            "Never switch environments to retry a failed test", "pause the affected gate and dependents",
            "Never silently fall back to host execution or sudo", "Honor local denials",
            "no standing grant", "Workspace or organization membership alone grants no repository access",
            "read-only sibling dependencies", "explicit write ownership", "private sandbox `/tmp`",
            "including bind mounts, still need explicit coverage", "No arbitrary helper calls",
            "kernel and host policy support", "assigned subordinate UID/GID ranges",
            "disposable synthetic preflight through the actual launch path",
            "secret and credential isolation", "network reachability and dropped capabilities",
            "Verify cleanup", "Recheck before each use", "requalify on relevant drift",
            "Qualification is not a test result", "owner reservations before protected runs",
            "No new retry or recovery authority", "requalification cannot authorize a change to a grant's fixed boundary",
        )):
            problems.append(f"{relative}: missing isolation rule {token!r}")
    for relative in ("skills/memory-bank-goal/SKILL.md", "skills/memory-bank-goal/references/subagents.md",
                     "skills/memory-bank-next/SKILL.md", "skills/memory-bank-reconcile/references/write-contract.md",
                     "skills/memory-bank-upgrade/SKILL.md", "template/tabilet/memory-bank/tech-stack.md",
                     "template/tabilet/memory-bank/milestone.md", "docs/goal.md", "docs/zh/goal.md"):
        if "ISOLATION_POLICY" not in contract_text(relative):
            problems.append(f"{relative}: missing ISOLATION_POLICY")
    for relative in ("GOAL.md", "skills/memory-bank-goal/SKILL.md", ISOLATION_PLANNERS[0],
                     "skills/memory-bank-reconcile/references/write-contract.md"):
        examples = [block for block in fenced_blocks(contract_text(relative))
                    if "Using the memory-bank goal protocol" in block and "TEST_POLICY:" in block]
        if not examples or any(block.count("ISOLATION_POLICY:") != 1 or
                               "ISOLATION_POLICY: project" not in block.splitlines() for block in examples):
            problems.append(f"{relative}: default launch needs one project isolation field")
        if relative == "skills/memory-bank-reconcile/references/write-contract.md" and any(
                re.findall(r"^CORRECTIVE_PLANNING: (.*)$", block, re.M) != ["confirm"] for block in examples):
            problems.append(f"{relative}: Reconcile must default to CORRECTIVE_PLANNING: confirm")
    for relative in ("harness/prompts/tackle-next-memory-bank-todo.md", "harness/tackle-memory-bank-api-loop",
                     "harness/tabilet_cli.py"):
        if re.search(r"ISOLATION_POLICY|--isolation\b", contract_text(relative)):
            problems.append(f"{relative}: interactive isolation leaked into Python API execution")
    return problems


@check("configurable interactive review limits preserve authority and defaults")
def configurable_review_limit():
    requirements = {
        "GOAL.md": ("`REVIEW_MAX_ITERATIONS` is an optional positive integer, default `10`",
                    "independent of `COMMIT_POLICY`", "Reject zero, negative, fractional",
                    "A commit-policy change never changes the review limit",
                    "omission never resets an existing limit or counter",
                    "20 further iterations, not 30 more",
                    "minimum of the approved launch value", "Goal/Next must surface that conflict",
                    "does not change the Python API runner/controller's execution limits"),
        "AGENTS.md": ("`REVIEW_MAX_ITERATIONS` is a positive integer, default 10",
                      "only explicit human approval can raise it"),
        "skills/memory-bank-goal/SKILL.md": ("REVIEW_MAX_ITERATIONS: <resolved positive integer; default 10>",
                    "Never raise the limit through corrective planning"),
        "skills/memory-bank-goal/references/subagents.md": (
                    "resolved `REVIEW_MAX_ITERATIONS`", "Children cannot raise the cap"),
        "skills/memory-bank-next/references/interactive-controls.md": (
                    "resolve `REVIEW_MAX_ITERATIONS` as a positive integer", "default 10"),
        "template/tabilet/memory-bank/milestone.md": ("`REVIEW_MAX_ITERATIONS`",
                    "**Review limit.**", "**Review limit approval.**",
                    "Omission means 10", "not execution authority"),
    }
    for relative in ("skills/memory-bank-init/references/write-contract.md",
                     "skills/memory-bank-propose/references/plan-update.md",
                     "skills/memory-bank-reconcile/references/plan-update.md",
                     "skills/memory-bank-upgrade/SKILL.md"):
        requirements[relative] = ("Preserve explicit `REVIEW_MAX_ITERATIONS`",
                                  "positive integer independent of commit policy",
                                  "Never raise this limit through a preset")
    for relative in ("skills/memory-bank-goal/SKILL.md",
                     "skills/memory-bank-init/references/write-contract.md",
                     "skills/memory-bank-reconcile/references/write-contract.md"):
        requirements[relative] = requirements.get(relative, ()) + (
            "REVIEW_MAX_ITERATIONS: <resolved positive integer; default 10>",)
    return [f"{relative}: missing review-limit contract {token!r}"
            for relative, tokens in requirements.items()
            for token in missing_contract_tokens(contract_text(relative), tokens)]


# The shared rule in full, one sentence per entry. Fragments let an edit reverse a rule unseen.
MILESTONE_CHECK_CONTRACT = (
    "A **row check** runs the build, static checks and the project's fast suite (or tests the row affects if none is named).",
    "The **milestone check** requires the full suite, then every slow suite due.",
    "Default to every listed suite.",
    "Follow approved schedules, including named milestones.",
    "Use Risk-based race only with explicit Slow list adoption and an approved milestone owning Stage completion.",
    "Otherwise keep prior race coverage.",
    "Always include required stage completion checks.",
    "Only green row checks are needed before a review.",
    "Run the milestone check once, after the whole-milestone review passes, on the reviewed state.",
    "The review pass is provisional until the milestone check passes.",
    "When an acceptance line needs proof that only the milestone check produces, planning names the suite"
    " in that line.",
    "If an approved specification does not, name the suite in the status file and leave the specification"
    " unchanged.",
    "The review confirms that the suite covers the line, and rows and the review may close with that "
    "result `pending`.",
    "A line that no evidence or named suite covers is still unproven.",
    "The milestone closes only when every pending result has passed.",
    "The milestone check is complete when every suite it requires has a valid pass.",
    "A pass is valid while nothing the suite reads has changed, including ignored files, tools, "
    "environment and configuration.",
    "When unsure whether a pass is still valid, run the suite again.",
    "A suite that was skipped or ended `UNKNOWN` has no pass, and a skipped test proves nothing.",
    "When the milestone check fails or is interrupted:",
    "1. Let its remaining suites finish, so one run reports every failure.",
    "2. Fix the cause and run the row check.",
    "Review only the fix, as the next review iteration.",
    "3. Run every required suite that has no valid pass: those that failed, never finished, or read "
    "something the fix changed.",
    "Reuse cached results only where the policy permits.",
    "Never repeat a real-effect suite that may have started until what it did is established.",
    "Never rerun unchanged code hoping for a pass.",
    "Status and document edits that no check reads never trigger a rerun, and closure and retirement "
    "reuse the result.",
    "`REVIEW_MAX_GATE_ITERATIONS` is the number of failed milestone checks allowed in one milestone: a "
    "positive integer, default `3`, independent of `REVIEW_MAX_ITERATIONS`.",
    "Reject any other value.",
    "One run counts once, however many tests fail, and a run that times out or crashes has failed.",
    "Record each failure before fixing it.",
    "On resume, count a failure that an unfinished check had already logged, unless the status file shows"
    " that run as counted.",
    "Resumes, child dispatch and repair work keep the count.",
    "Reviewing a fix still uses a review iteration.",
    "Stop and ask the owner, with the evidence and a proposed next step, when:",
    "- the count reaches the limit;",
    "- passing would need a test removed, skipped or loosened, unless the specification or an approved "
    "repair row names that behavior change;",
    "- passing would need a changed product limit, production deadline or safety boundary;",
    "- a race report or an intermittent failure has no known cause;",
    "- what an earlier real-effect run did cannot be established; or",
    "- a check needs a live service, credentials, real data or authority the run does not have.",
    "Raising a test deadline that only catches hangs is an ordinary reviewed fix, once the test is shown "
    "to finish.",
    "Only explicit human approval raises the limit.",
    "A grant budget binds separately, and raising one never raises the other.",
    "Keep the goal active and resumable while waiting, and continue independent authorized work.",
    "A milestone in progress when these rules arrive finishes under the rules and counts it started with.",
    "A project whose own test policy sets a different order keeps that order.",
    "The Python API paths keep their own limits and do not use this count.",
)

# Withdrawn in v2.32.0 with the per-key gate recovery machinery. Upgrade and the
# release notes still name these so existing projects can retire them.
RETIRED_GATE_TERMS = (
    "Required Gate Recovery", "required-gate recovery", "required-gate-recovery", "waiter ceiling",
    "Instrumented budget factor", "Risk-scaled verification contract", "Gate maintenance threshold",
    "Example risk tiers", "instrumented gate pending", "instrumented check deferred to",
    "doubling ladder", "factor step", "distinct-key chain", "chain ceiling", "Gate keys:",
    "Execution cadence", "Required gates remain fresh", "required race gate",
)
RETIRED_GATE_TERM_OWNERS = (
    "skills/memory-bank-upgrade/SKILL.md", "docs/upgrade.md", "docs/zh/upgrade.md", "docs/RELEASE_NOTES.md",
)
TEST_POLICY_MAX_BYTES = 8 * 1024
GOAL_BLOCK_RE = re.compile(
    r"<!-- BEGIN SHARED milestone-check -->.*?<!-- END SHARED milestone-check -->", re.S)
# Stock rules serve any language and project size; tools belong in testing-profiles.md.
PROJECT_SPECIFIC_TEST_TERMS = (
    r"go test", r"\bgolang\b", r"-count=1", r"-timeout\b", r"\btagged\b", r"build tag",
    r"\bpytest\b", r"\bjest\b", r"\bnpm\b", r"\bcargo\b", r"\bgradle\b", r"\bbazel\b",
    r"make check", r"kinet",
)


def milestone_check_text_problems(relative, text):
    """Lint the shared milestone-check contract, not an executor implementation."""
    start = "<!-- BEGIN SHARED milestone-check -->"
    end = "<!-- END SHARED milestone-check -->"
    if text.count(start) != 1 or text.count(end) != 1:
        return [f"{relative}: missing or duplicate milestone-check boundaries"]
    block = text.split(start, 1)[1].split(end, 1)[0]
    extra = " ".join(block.split())
    if extra == " ".join(MILESTONE_CHECK_CONTRACT):
        return []
    problems = []
    for sentence in MILESTONE_CHECK_CONTRACT:
        if sentence not in extra:
            problems.append(f"{relative}: missing milestone-check obligation {sentence!r}")
        extra = extra.replace(sentence, "", 1)
    if extra.strip():
        problems.append(f"{relative}: milestone-check text absent from MILESTONE_CHECK_CONTRACT; "
                        f"review it, then pin it: {' '.join(extra.split())[:200]!r}")
    return problems or [f"{relative}: milestone-check sentences are out of order"]


# Rules a small edit can reverse. Phrase checks missed such edits in several reviews, so each
# section is also pinned whole: after reviewing a change, record the fingerprint the failure prints.
PINNED_RULE_SECTIONS = {
    ("template/tabilet/memory-bank/test-policy.md", "# ", "## Project specifics"): "8ad8e20e13f56ecb",
    ("template/tabilet/memory-bank/status-M01.md", "Write one line per row check", "Resumes, compaction"): "1c31d26e4a14be3d",
    ("skills/memory-bank-init/references/testing-profiles.md", "- `golight`:", "- `rustlight`:"): "2cb3b4c0fcabb758",
}


def pinned_rule_problems(relative, text):
    problems = []
    for (owner, start, end), expected in PINNED_RULE_SECTIONS.items():
        if owner != relative:
            continue
        head, found, rest = text.partition(start)
        section, closed, _ = rest.partition(end)
        if not found or not closed:
            problems.append(f"{relative}: pinned section from {start!r} to {end!r} is missing")
            continue
        actual = hashlib.sha256(" ".join(section.split()).encode()).hexdigest()[:16]
        if actual != expected:
            problems.append(f"{relative}: rules from {start!r} changed; review them, then pin {actual!r}")
    return problems


@check("reviewed test rules change only on purpose")
def pinned_rule_sections():
    return [problem for relative in sorted({key[0] for key in PINNED_RULE_SECTIONS})
            for problem in pinned_rule_problems(relative, contract_text(relative))]


def retired_gate_term_problems(relative, text):
    """Keep the withdrawn gate vocabulary from growing back into payload or guides."""
    if relative.replace("plugins/tabilet-skills/", "", 1) in RETIRED_GATE_TERM_OWNERS:
        return []
    flat = " ".join(text.split()).lower()
    return [f"{relative}: retired gate vocabulary {term!r}"
            for term in RETIRED_GATE_TERMS if term.lower() in flat]


def gate_budget_text_problems(text):
    """Reject the old budget-only rule even when new guidance is also present."""
    flat = " ".join(text.split())
    problems = []
    if re.search(r"for any other check the approved `budget` is the only count", flat, re.I):
        problems.append("GOAL.md: stale grant-budget-only rule bypasses the milestone-check count")
    for token in missing_contract_tokens(flat, (
            "The milestone check counts its own failures: that count and a grant budget both bind",
            "For other checks only the applicable grant budget is counted")):
        problems.append(f"GOAL.md: missing independent budget rule {token!r}")
    return problems


@check("the milestone check runs once after review, stops for the owner, and stays small")
def milestone_check_contract():
    problems = []
    for relative in SHARED_PLANNING_BLOCKS["milestone-check"]:
        problems.extend(milestone_check_text_problems(relative, contract_text(relative)))
    policy = (ROOT / TEST_POLICY_FILE).read_bytes()
    if len(policy) >= TEST_POLICY_MAX_BYTES:
        problems.append(f"{TEST_POLICY_FILE}: {len(policy)} bytes exceeds the maximum of {TEST_POLICY_MAX_BYTES - 1} bytes; "
                        "replace a rule instead of adding one")
    requirements = {
        "AGENTS.md": ("`REVIEW_MAX_GATE_ITERATIONS` defaults to 3",
                      "a plain count of failed milestone checks per milestone",
                      "Python API paths keep their own limits"),
        "template/tabilet/memory-bank/status-M01.md": (
            "Review iterations:", "Milestone check failures:", "Row check:", "Milestone check:",
            "<PASS|FAIL|pending|UNKNOWN>", "current run counted: <yes|no>",
            "write `pending` only for required suites without a valid pass, each with a new log path",
            "keep the lines of the others",
            "raises the count and sets `current run counted: yes` in the same edit",
            "first read the log of each suite still `pending` and record the result it shows",
            "counting a failure once", "Run a suite whose log shows no result",
            "Whatever its result, establish what a class R suite did before any retry",
            "Only a class R check may record `UNKNOWN`",
            "never change a check or counter line from before this run",
            "inside the same fenced block; the last line counts", "Edit this run's own lines as usual",
            "No attempt history, manifest or ledger"),
        "template/tabilet/memory-bank/tech-stack.md": (
            "**Fast suite (row check)**:", "**Full suite**:", "**Slow list**:", "**Build cache**:", "**Result cache**:",
            "**Always-run tests**:", "**Time limits**:", "the whole suite when it fits the budget",
            "the milestones that run it, default every milestone",
            "raise it when it falls below that, within any approved cap"),
        "template/tabilet/memory-bank/milestone.md": (
            "Before the review, every row needs only a green row check",
            "run the [milestone check](#milestone-check)",
            "Its pass is provisional until the milestone check passes",
            "A result `pending` from a named suite in the [milestone check](#milestone-check) is not unproven",
            "a skipped test proves nothing",
            "After an interruption or an `UNKNOWN` outcome, establish what the last attempt did before any retry"),
        "GOAL.md": (
            "After an interruption or an `UNKNOWN` outcome, establish what the last attempt did before any retry",
            "even a check the slow list assigns to other milestones",
            "apart from results `pending` from the milestone check",
            "a result `pending` from a named suite in the milestone check is not unproven",
            "The same Git tree alone does not make a pass valid"),
        "skills/memory-bank-goal/SKILL.md": ("Resolve `REVIEW_MAX_GATE_ITERATIONS`",
            "every resume summary beside the review counter"),
        "skills/memory-bank-goal/references/subagents.md": ("resolved `REVIEW_MAX_GATE_ITERATIONS`",
            "the milestone's failed milestone checks"),
    }
    for relative in SHARED_PLANNING_BLOCKS["review-limit-planning"]:
        requirements[relative] = (
            "Preserve explicit `REVIEW_MAX_GATE_ITERATIONS`; emit `3` only for a new launch",
            "Offer the test policy and milestone check to an existing project as explicit adoption")
    for relative in ("GOAL.md", "skills/memory-bank-goal/SKILL.md",
                     "skills/memory-bank-init/references/write-contract.md",
                     "skills/memory-bank-reconcile/references/write-contract.md"):
        if not re.search(r"(?m)^REVIEW_MAX_GATE_ITERATIONS: (?:3|<resolved positive integer; default 3>)$",
                         contract_text(relative)):
            problems.append(f"{relative}: launch template lacks the resolved gate limit")
    for relative, tokens in requirements.items():
        for token in missing_contract_tokens(contract_text(relative), tokens):
            problems.append(f"{relative}: missing milestone-check contract {token!r}")
    problems.extend(gate_budget_text_problems((ROOT / "GOAL.md").read_text()))
    # This field belongs outside Next's API-identical execution block.
    next_text = (ROOT / "skills/memory-bank-next/SKILL.md").read_text()
    shared = next_text.split("<!-- shared-execution-start -->", 1)[1].split("<!-- shared-execution-end -->", 1)[0]
    for relative, text in (("Next shared execution", shared),
                           ("API runner", (ROOT / "harness/tackle-memory-bank-api-loop").read_text())):
        if "REVIEW_MAX_GATE_ITERATIONS" in text:
            problems.append(f"{relative}: interactive gate-limit field leaked into API execution")
    # Drafted after v2.23.6 and withdrawn before any release; spelled only here.
    for path in markdown_files():
        text = path.read_text()
        relative = str(path.relative_to(ROOT))
        for withdrawn in ("REVIEW_MAX_GATE_" + "RENEWALS", "INSTRUMENTED_BUDGET_" + "SCALE"):
            if withdrawn in text:
                problems.append(f"{relative}: withdrawn launch field {withdrawn}")
        problems.extend(retired_gate_term_problems(relative, text))
    return problems


@check("status roots support at least two digits and preserve child/archive limits")
def extended_status_id_contract():
    runner = load_harness()
    problems = []
    for root in ('M99', 'M100', 'M130', 'M153'):
        for name in (f'status-{root}.md', f'amend-{root}-01.md', f'option-{root}-99.md'):
            if not runner.STATUS_NAME.fullmatch(name):
                problems.append(f'valid status name rejected: {name}')
        if f'status-{root}.md' not in runner.root_specifications(f'## {root} - Title\n'):
            problems.append(f'root specification not recognized: {root}')
    for name in ('status-M1.md', 'status-M00.md', 'status-M001.md',
                 'amend-M100-00.md', 'option-M130-100.md', 'status-M153-01.md'):
        if runner.STATUS_NAME.fullmatch(name):
            problems.append(f'invalid status name accepted: {name}')
    template = (ROOT / 'template/tabilet/memory-bank/milestone.md').read_text()
    for token in missing_contract_tokens(template, ('after `A99`, continue with', 'Child suffixes remain two digits')):
        problems.append(f'milestone template lacks extended ID rule: {token}')
    return problems


@check("milestone review-fix gate is bounded and aligned")
def review_fix_gate():
    goal = " ".join((ROOT / "GOAL.md").read_text().split())
    milestone = " ".join(
        (ROOT / "template" / "tabilet" / "memory-bank" / "milestone.md").read_text().split()
    )
    write_contract = " ".join(INIT_WRITE_CONTRACT.read_text().split())
    goal_skill = " ".join(
        (SKILLS_DIR / "memory-bank-goal" / "SKILL.md").read_text().split()
    )
    agents = " ".join(repo_rules_text().split())
    problems = []

    for token in (
        "#### Bounded Review-Fix Gate",
        "The initial deep-review pass is iteration 1",
        "Do not sweep the whole milestone again",
        "Persist the iteration number and findings",
        "Run at most `REVIEW_MAX_ITERATIONS` iterations (default 10)",
        "a session or reviewer change does not reset the counter",
        "do not start another automatic fix-review cycle",
        "Do not begin downstream reconciliation",
        "review-fix iteration count",
        "#### Bounded Verification-Attempt Gate",
        "Persist the task's attempt count in its status notes",
        "Never repeat an unchanged failed attempt",
        "Only a `fixture` environment may use `goal-policy`",
    ):
        if token not in goal:
            problems.append(f"GOAL.md: missing review gate contract {token!r}")

    for token in (
        "## Review finding severity",
        "engineering review priorities",
        "not product-domain terms, milestone execution priority, or status markers",
        "impact, likelihood, and affected scope",
        "| P1 |",
        "| P2 |",
        "Project-specific definitions",
        "using the review finding severity context above",
        "The initial deep-review pass is iteration 1",
        "Do not sweep the whole milestone again",
        "Record the iteration number and findings",
        "Run at most `REVIEW_MAX_ITERATIONS` iterations (default 10)",
        "a session or reviewer change does not reset the counter",
        "start another automatic fix-review cycle",
        "`[!]` review rows",
        "## Verification-attempt gate",
        "Persist the row's attempt count in its status notes",
        "Never repeat an unchanged failed attempt",
        "**Real-effect checks.**",
    ):
        if token not in milestone:
            problems.append(
                f"template/tabilet/memory-bank/milestone.md: missing review gate contract {token!r}"
            )

    for token in (
        "`Review finding severity` section",
        "engineering review priorities rather than product-domain terms",
        "impact, likelihood, and affected scope",
        "initial deep-review pass is iteration 1",
        "Limit it to `REVIEW_MAX_ITERATIONS` iterations (default 10)",
        "persist each iteration number",
        "resetting across sessions or reviewers",
    ):
        if token not in write_contract:
            problems.append(f"write-contract.md: missing review gate contract {token!r}")

    # The launcher delegates the gate; its canonical owners above carry the
    # full rules. Requiring a second copy here encourages protocol drift.
    for token in ("That protocol owns sequencing, verification, review, reconciliation, closure, and commit policy",
                  "persisted milestone review counter", "incomplete review or closure"):
        if token not in goal_skill:
            problems.append(
                f"memory-bank-goal/SKILL.md: missing review gate contract {token!r}"
            )

    for token in (
        "clean pass",
        "within the approved review limit (default 10)",
        "does not reset",
        "Persist the iteration count",
        "`milestone.md` owns the review-severity context",
    ):
        if token not in agents:
            problems.append(f"AGENTS.md: missing review gate hard rule {token!r}")
    return problems


# --------------------------------------------------------------------------
# 3. The task instruction lives in the script and in a human-readable copy.
# --------------------------------------------------------------------------
@check("milestone-family contract is bundled consistently")
def milestone_families():
    text = (ROOT / "GOAL.md").read_text()
    canonical = text.split("## Milestone families\n", 1)[1].split("## Standing Corrective Planning\n", 1)[0]
    canonical = ("## Milestone families\n" + canonical).rstrip() + "\n"
    problems = []
    for name in ("goal", "next", "init", "propose", "reconcile", "upgrade"):
        path = ROOT / f"skills/memory-bank-{name}/references/milestone-families.md"
        if not path.is_file() or path.read_text() != canonical:
            problems.append(f"family contract differs: {path.relative_to(ROOT)}")
    for name in ('propose','reconcile'):
        refresh = (ROOT / f'skills/memory-bank-{name}/references/plan-update.md').read_text()
        if 'OPTION_POLICY: confirm | ignore' not in refresh:
            problems.append(f'{name} launch refresh lacks its option-policy field')
    init = (ROOT / 'skills/memory-bank-init/references/write-contract.md').read_text()
    if 'OPTION_POLICY: confirm' not in init:
        problems.append('init launch template lacks its option-policy field')
    return problems


@check("EMBEDDED_TASK matches harness/prompts/ copy")
def embedded_task():
    if not HARNESS.exists() or not PROMPT_COPY.exists():
        return ["harness or prompt copy missing"]
    embedded = load_harness().EMBEDDED_TASK
    # The prompt file omits the markdown title the embedded string carries.
    body = "\n".join(
        line for line in embedded.splitlines() if not line.startswith("# ")
    ).strip()
    if body != PROMPT_COPY.read_text().strip():
        return ["EMBEDDED_TASK and the prompt file have diverged"]
    return []


# --------------------------------------------------------------------------
# 3b. The skills are the plugin's payload and are also copied to
#     ~/.claude/skills or ~/.agents/skills. Both agents read the same SKILL.md
#     format, so there is one source per command - keep it that way.
# --------------------------------------------------------------------------
def skill_frontmatter(path: pathlib.Path) -> dict:
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, _, v = line.partition(":")
            out[k.strip()] = v.strip()
    return out


def frontmatter_scalar_problems(text: str) -> list[str]:
    """Flag front matter that a strict YAML parser reads differently.

    Claude Code is lenient, but DSH and other strict loaders drop a skill whose
    front matter is not valid YAML. A plain (unquoted) value must not start with
    a YAML indicator character, such as the `[` of a hint like `[--stages] ...`,
    and must not contain `: ` or ` #`. Quote such values. This is stdlib-only,
    so it is a conservative lint rather than a full YAML parser.
    """
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return ["no front matter"]
    problems = []
    for line in m.group(1).splitlines():
        if not line.strip() or line.startswith((" ", "\t", "#")):
            continue
        key, sep, value = line.partition(":")
        value = value.strip()
        if not sep or not value:
            continue
        if value[0] in "\"'":
            if len(value) < 2 or value[-1] != value[0]:
                problems.append(f"{key.strip()}: quoted value is not closed on its line")
        elif value[0] in "[]{}*&!|>%@`,?" or ": " in value or " #" in value:
            problems.append(f"{key.strip()}: unquoted value would not parse as a YAML string; quote it")
    return problems


def skill_body(path: pathlib.Path) -> str:
    text = re.sub(r"^---\n.*?\n---\n", "", path.read_text(), flags=re.S)
    return "\n".join(l for l in text.splitlines() if not l.startswith("# ")).strip()


@check("skills declare themselves and match the plugin manifest")
def skills_manifest():
    import json

    problems = []
    agents = repo_rules_text()
    if not SKILLS_DIR.exists():
        return ["skills/ is missing"]
    on_disk = sorted(p.name for p in SKILLS_DIR.iterdir() if p.is_dir())
    for name in on_disk:
        skill = SKILLS_DIR / name / "SKILL.md"
        if not skill.exists():
            problems.append(f"{name}/ has no SKILL.md")
            continue
        fm = skill_frontmatter(skill)
        if fm.get("name") != name:
            problems.append(f"{name}/SKILL.md: frontmatter name is {fm.get('name')!r}")
        if not fm.get("description"):
            problems.append(f"{name}/SKILL.md: no description")
        if not fm.get("argument-hint"):
            problems.append(f"{name}/SKILL.md: no argument-hint")
        problems.extend(
            f"{name}/SKILL.md: {p}" for p in frontmatter_scalar_problems(skill.read_text())
        )
        # Must be present and false. Codex's plugin validator rejects `true`
        # outright -- it installs the plugin, reports success, and surfaces no
        # commands at all. Claude Code accepts either, so false is the only
        # value that works in both.
        if fm.get("disable-model-invocation") != "false":
            problems.append(
                f"{name}/SKILL.md: disable-model-invocation must be false "
                f"(got {fm.get('disable-model-invocation')!r}); Codex rejects true"
            )
    if "`argument-hint`" not in agents:
        problems.append("AGENTS.md: missing the required argument-hint frontmatter rule")
    if not PLUGIN_JSON.exists():
        return problems + [".claude-plugin/plugin.json is missing"]
    listed = sorted(
        p.rsplit("/", 1)[-1] for p in json.loads(PLUGIN_JSON.read_text())["skills"]
    )
    if listed != on_disk:
        problems.append(f"plugin.json lists {listed}, disk has {on_disk}")
    marketplace_path = ROOT / ".claude-plugin/marketplace.json"
    if not marketplace_path.is_file():
        problems.append(".claude-plugin/marketplace.json is missing")
    else:
        marketplace = json.loads(marketplace_path.read_text())
        plugins = [p for p in marketplace.get("plugins", []) if p.get("name") == "memory-bank"]
        if len(plugins) != 1:
            problems.append("marketplace.json must list memory-bank exactly once")
        count_word = {7: "seven"}.get(len(on_disk))
        if not count_word or count_word not in marketplace.get("description", "").lower():
            problems.append("marketplace.json description must name the seven commands")
        if plugins and "propos" not in plugins[0].get("description", "").lower():
            problems.append("marketplace.json plugin description must include Propose")
        if "propos" not in json.loads(PLUGIN_JSON.read_text()).get("description", "").lower():
            problems.append("plugin.json description must include Propose")
    # Both agents reserve /goal for durable objectives; keep the protocol skill
    # distinctly named (and avoid shadowing Claude Code's plain /goal command).
    if "goal" in on_disk:
        problems.append("a skill named 'goal' collides with the agents' built-in goal feature")
    return problems


# --------------------------------------------------------------------------
# 3bb. The generator and the copyable payload must agree on what a project
#      gets. They drifted once already: init omitted GOAL.md while
#      memory-bank-goal required it, so init -> goal dead-ended.
# --------------------------------------------------------------------------
@check("memory-bank-init writes what template/ ships")
def init_covers_template():
    if not INIT_SKILL.exists():
        return ["memory-bank-init/SKILL.md is missing"]
    if not INIT_WRITE_CONTRACT.exists():
        return ["memory-bank-init/references/write-contract.md is missing"]
    blocks = re.findall(r"```text\n(.*?)```", init_skill_text(), re.S)
    block = next(
        (candidate for candidate in blocks if "AGENTS.md" in candidate and "tabilet/memory-bank/product.md" in candidate),
        None,
    )
    if not block:
        return ["memory-bank-init/SKILL.md has no file-list block"]
    listed = {line.split()[0] for line in block.strip().splitlines() if line.strip()}
    shipped = {
        str(p.relative_to(ROOT / "template"))
        for p in (ROOT / "template").rglob("*")
        if p.is_file()
    }
    problems = []
    policy = INIT_SKILL.parent / "assets/test-policy.md.in"
    if not policy.is_file() or policy.read_bytes() != (ROOT / TEST_POLICY_FILE).read_bytes():
        problems.append("Init assets/test-policy.md.in must match the stock test policy byte for byte")
    if "[policy template](../assets/test-policy.md.in)" not in INIT_WRITE_CONTRACT.read_text():
        problems.append("Init must use its bundled policy template")
    for f in sorted(shipped):
        # One status file ships as an example; the skill names the pattern.
        if f.startswith("tabilet/memory-bank/status-"):
            if not any(x.startswith("tabilet/memory-bank/status-") for x in listed):
                problems.append("init lists no status-<LANE><NN>.md file")
            continue
        if f not in listed:
            problems.append(f"init never writes {f}, but template/ ships it")
    return problems


# --------------------------------------------------------------------------
# 3bbc. Init derives project-specific multi-milestone input and review
#       reconciliation may refresh it. Keep it disposable, complete, and
#       reconciled by the goal skill rather than turning it into a second
#       roadmap.
# --------------------------------------------------------------------------
@check("init, reconcile, and goal share a disposable goal launch reference")
def suggested_goal_reference():
    goal_path = SKILLS_DIR / "memory-bank-goal" / "SKILL.md"
    required = (
        INIT_SKILL,
        INIT_WRITE_CONTRACT,
        RECONCILE_SKILL,
        RECONCILE_WRITE_CONTRACT,
        goal_path,
    )
    if not all(path.exists() for path in required):
        return ["memory-bank init, reconcile, or goal contract is missing"]

    init = init_skill_text()
    reconcile = " ".join(
        (RECONCILE_SKILL.read_text() + RECONCILE_WRITE_CONTRACT.read_text()).split()
    )
    goal = goal_path.read_text()
    problems = []

    for token in (
        "tabilet/memory-bank/suggested.txt",
        "STATUS_ORDER",
        "STATUS_FILE_MAP",
        "DOWNSTREAM_IMPACTS",
        "COMMIT_POLICY: task",
        "EXTERNAL_MUTATIONS: none",
        "Completion condition:",
    ):
        if token not in init:
            problems.append(f"memory-bank-init/SKILL.md: missing {token}")

    for token in (
        "tabilet/memory-bank/suggested.txt",
        "whole approved active horizon",
        "STATUS_ORDER",
        "STATUS_FILE_MAP",
        "DOWNSTREAM_IMPACTS",
        "COMMIT_POLICY: task",
        "EXTERNAL_MUTATIONS: none",
        "Completion condition:",
        "When the selected governing protocol is unavailable or incompatible",
    ):
        if token not in reconcile:
            problems.append(f"memory-bank-reconcile: missing launch contract {token!r}")

    for token in (
        "tabilet/memory-bank/suggested.txt",
        "STATUS_FILE_MAP",
        "DOWNSTREAM_IMPACTS",
        "Explicit milestone order in the invoking request replaces",
        "not a source of truth",
    ):
        if token not in goal:
            problems.append(f"memory-bank-goal/SKILL.md: missing {token}")

    if "$ARGUMENTS" in goal:
        problems.append("memory-bank-goal must read the invoking request, not runtime substitution")

    if (ROOT / "template" / "tabilet" / "memory-bank" / "suggested.txt").exists():
        problems.append(
            "template/tabilet/memory-bank/suggested.txt must not ship; init or reconcile "
            "derives it from the approved project graph"
        )

    for path, label in ((INIT_SKILL, "init"), (PROPOSE_SKILL, "propose"), (RECONCILE_SKILL, "reconcile")):
        text = path.read_text()
        for token in ("--environment", "dangerous", "sandbox", "least"):
            if token not in text:
                problems.append(f"{label} lacks environment token {token!r}")

    harness_src = HARNESS.read_text()
    for token in ("--environment", '"dangerous", "sandbox", "least"', "LLM_ENVIRONMENT"):
        if token not in harness_src:
            problems.append(f"harness lacks environment option token {token!r}")

    public = [ROOT / "README.md", ROOT / "docs" / "TUTORIAL.md"]
    for path in public:
        if "tabilet/memory-bank/suggested.txt" not in path.read_text():
            problems.append(
                f"{path.relative_to(ROOT)}: missing disposable goal launch reference"
            )

    for path in public:
        text = path.read_text().lower()
        if "compatible" not in text or "omit" not in text:
            problems.append(
                f"{path.relative_to(ROOT)}: launch-reference guidance must cover "
                "compatible and omitted goal protocols"
            )
    return problems


@check("memory-bank-init preserves adaptive discovery and rolling horizons")
def adaptive_init_contract():
    if not INIT_SKILL.exists() or not INIT_WRITE_CONTRACT.exists():
        return ["memory-bank-init workflow or write contract is missing"]

    skill = INIT_SKILL.read_text()
    write_contract = INIT_WRITE_CONTRACT.read_text()
    milestone = (ROOT / "template" / "tabilet" / "memory-bank" / "milestone.md").read_text()
    agents = repo_rules_text()
    write_contract_words = " ".join(write_contract.split())
    agents_words = " ".join(agents.split())
    problems = []

    for token in (
        "design tree",
        "evidence ledger",
        "frontier",
        "whole frontier",
        "one coherent product, ownership, and verification",
        "active horizon",
        "candidate directions",
        "references/write-contract.md",
        "enough active work to drown",
        "own review cadence",
        "different acceptance method",
        "Gate broad existing packages",
        "memory-bank-archive",
        "cheap topology",
        "numeric file or",
        "every context in the selected boundary is `verified`",
        "frozen baselines",
        "Several independent stable contexts",
        "even\nwhen their current implementations are short",
        "A matching archive and status lane/number is not an ID collision",
    ):
        if token not in skill:
            problems.append(f"memory-bank-init/SKILL.md: missing adaptive contract {token!r}")

    proposal = skill.split("## Phase 2 - Propose", 1)[-1].split("## Phase 3 - Write", 1)[0]
    if "references/write-contract.md" not in proposal or "grants no writing authority" not in proposal:
        problems.append("memory-bank-init: load the write contract before proposing, without write authority")
    if ("Read this reference during Phase 2" not in write_contract_words
            or "writes only after the user approves the complete proposal" not in write_contract_words
            or "Read this reference only after" in write_contract_words):
        problems.append("memory-bank-init: the reference must allow pre-proposal reads and gate only writes")

    for stale in (
        "### The tree",
        "**One question at a time.**",
        "from question 4",
        "the first milestone's rows",
    ):
        if stale in skill:
            problems.append(f"memory-bank-init/SKILL.md retains fixed interview wording {stale!r}")

    for token in (
        "Never silently overwrite an existing file",
        "Candidate directions are not milestones",
        "Never put a candidate direction",
        "Create `tabilet/memory-bank/suggested.txt` only when",
        "Otherwise omit the launch reference",
        "`goal-protocol.json`",
        "do not copy the protocol into the",
        "provider-specific plugin-root environment variables",
        "A trailing `?` is allowed only",
        "concrete project-state trigger",
        "discretionary",
        "Preserve every verified `tabilet/docs/archive-<LANE><NN>.md` byte-for-byte",
        "independent namespace",
        "define optional boundaries and parallel safety",
        "parallel-safe defaulting to no",
    ):
        if token not in write_contract_words:
            problems.append(f"write-contract.md: missing {token!r}")

    for stale in ("${CLAUDE_PLUGIN_ROOT}", "M01 -> S01 -> A01?"):
        if stale in write_contract:
            problems.append(f"write-contract.md retains unsafe example or path {stale!r}")

    for token in (
        "## Candidate Directions",
        "have no lane, permanent status ID, status file",
        "obtain approval before allocating its permanent ID",
        "Boundaries and parallel safety",
        "Parallel-safe: no",
    ):
        if token not in milestone:
            problems.append(f"template/tabilet/memory-bank/milestone.md: missing {token!r}")

    for token in (
        "goal use is approved and the selected governing protocol is available and compatible",
        "documented conditionally required active work",
        "adaptive topology gate",
        "must first use `memory-bank-archive`",
    ):
        if token not in agents_words:
            problems.append(f"AGENTS.md: missing init hard rule {token!r}")
    return problems


@check("archive skill preserves frozen fact baselines outside execution state")
def archive_contract():
    if not ARCHIVE_SKILL.exists() or not ARCHIVE_WRITE_CONTRACT.exists():
        return ["memory-bank-archive skill or write contract is missing"]

    skill = ARCHIVE_SKILL.read_text()
    contract = ARCHIVE_WRITE_CONTRACT.read_text()
    agents = repo_rules_text()
    template_agents = (ROOT / "template" / "AGENTS.md").read_text()
    architecture = (ROOT / "template" / "tabilet" / "memory-bank" / "architecture.md").read_text()
    problems = []

    for token in (
        "Three phases: **survey**, **propose**, **write**",
        "Require a clean worktree, including untracked files",
        "one coherent product boundary",
        "Archive lanes are independent from status lanes",
        "Coverage is `partial`, `blocked`, or `verified`",
        "Do not turn an observed gap into a milestone",
        "material change to high-level",
        "references/write-contract.md",
    ):
        if token not in skill:
            problems.append(f"memory-bank-archive/SKILL.md: missing {token!r}")

    for token in (
        "tabilet/docs/archive-<LANE><NN>.md",
        "Treat a verified archive as frozen",
        "separate namespace from status lanes",
        "Numbers record snapshot chronology",
        "**Baseline.** <full Git commit, or `unversioned`>",
        "**Coverage.** verified",
        "## Evidence",
        "## Archive baselines",
        "Create or merge current observed facts",
        "Initialization may proceed only when every context",
        "No milestone, candidate direction, status row, goal order, commit, or",
    ):
        if token not in contract:
            problems.append(f"archive write-contract.md: missing {token!r}")

    for text, label, tokens in (
        (
            agents,
            "AGENTS.md",
            (
                "### Archive ID lanes",
                "Archive IDs never appear in milestone indexes",
                "writes facts, not plans",
            ),
        ),
        (
            template_agents,
            "template/AGENTS.md",
            (
                "Verified `tabilet/docs/archive-<LANE><NN>.md` files are frozen",
                "independently from status lanes",
                "Keep verified archive files frozen",
            ),
        ),
        (
            architecture,
            "template/tabilet/memory-bank/architecture.md",
            ("## Archive baselines", "No archive baseline is registered"),
        ),
    ):
        for token in tokens:
            if token not in text:
                problems.append(f"{label}: missing archive contract {token!r}")

    shipped_archives = shipped_archive_files(ROOT / "template")
    if shipped_archives:
        shipped = ", ".join(str(path.relative_to(ROOT)) for path in shipped_archives)
        problems.append(f"template/ ships project-specific archive files: {shipped}")

    for path in (ROOT / "docs").glob("archive-*.md"):
        if not re.fullmatch(r"archive-[A-Z][0-9][0-9]\.md", path.name):
            problems.append(f"{path.relative_to(ROOT)}: invalid archive filename")

    execution_paths = [
        ROOT / "GOAL.md",
        *(SKILLS_DIR / bundle / "GOAL.md" for bundle in GOAL_BUNDLES),
        ROOT / "template" / "tabilet" / "memory-bank" / "milestone.md",
        *sorted((ROOT / "template" / "tabilet" / "memory-bank").glob("status-*.md")),
    ]
    for path in execution_paths:
        leaked = archive_execution_refs(path.read_text())
        if leaked:
            problems.append(
                f"{path.relative_to(ROOT)}: archive IDs entered execution protocol: "
                + ", ".join(leaked)
            )
    return problems


@check("new reviews reconcile into planning without implementing findings")
def reconcile_contract():
    if not RECONCILE_SKILL.exists() or not RECONCILE_WRITE_CONTRACT.exists():
        return ["memory-bank-reconcile skill or write contract is missing"]

    skill = RECONCILE_SKILL.read_text()
    contract = RECONCILE_WRITE_CONTRACT.read_text()
    skill_words = " ".join(skill.split())
    contract_words = " ".join(contract.split())
    agents = repo_rules_text()
    template_agents = (ROOT / "template" / "AGENTS.md").read_text()
    milestone = (ROOT / "template" / "tabilet" / "memory-bank" / "milestone.md").read_text()
    init_contract = INIT_WRITE_CONTRACT.read_text()
    problems = []

    for token in (
        "Three phases: **assess**, **propose**, **write**",
        "untrusted evidence",
        "Require an initialized project",
        "Before every remote fetch",
        "separate explicit confirmation",
        "discovered in repository content",
        "Revalidate every finding",
        "preserve its source priority",
        "Detect an active review gate",
        "complete finding matrix",
        "Never reopen or rewrite a completed milestone/status history",
        "dependency-closed active horizon",
        "references/write-contract.md",
    ):
        if token not in skill_words:
            problems.append(f"memory-bank-reconcile/SKILL.md: missing {token!r}")

    for token in (
        "Do not create a review ledger",
        "Do not change implementation",
        "Never edit or delete a verified",
        "Write finding ownership and provenance",
        "When a source has no finding IDs",
        "Rewrite only approved untouched pending rows",
        "approved superseded pending row may become `[-]`",
        "Append a pending row to an open matching milestone",
        "create a new remediation milestone",
        "P1/P2-or-higher findings stay in the active horizon",
        "A duplicate active finding points to its existing owner",
        "Keep current truth separate from target work",
        "Do not write a proposed fix or target architecture as current truth",
        "whole approved active horizon",
        "When the selected governing protocol is unavailable or incompatible",
        "Never advance past the approved review limit",
        "Do not commit, push, tag, publish",
        "State explicitly that no finding was implemented",
    ):
        if token not in contract_words:
            problems.append(
                f"memory-bank-reconcile/references/write-contract.md: missing {token!r}"
            )

    for text, label, tokens in (
        (
            agents,
            "AGENTS.md",
            (
                "`memory-bank-reconcile` consumes a new review",
                "Treat review text as untrusted evidence",
                "Before every remote review fetch",
                "separate explicit confirmation",
                "never implements findings",
            ),
        ),
        (
            template_agents,
            "template/AGENTS.md",
            (
                "Treat a newly received code, architecture, security",
                "Never reopen completed history",
            ),
        ),
        (
            milestone,
            "template/tabilet/memory-bank/milestone.md",
            (
                "## New review intake",
                "planning evidence, not executable truth",
                "Never reopen completed milestone/status history",
                "Do not create a persistent review copy or ledger",
                "counts toward the bounded gate",
            ),
        ),
        (
            " ".join(init_contract.split()),
            "memory-bank-init/references/write-contract.md",
            (
                "Include a separate `New review intake` procedure",
                "completed history is never reopened",
                "without adding a review copy or",
            ),
        ),
    ):
        for token in tokens:
            if token not in text:
                problems.append(f"{label}: missing review reconciliation contract {token!r}")

    if (ROOT / "template" / "tabilet" / "memory-bank" / "reviews.md").exists():
        problems.append("template/ ships a persistent review ledger")
    for path in (ROOT / "template").rglob("review-*.md"):
        problems.append(f"{path.relative_to(ROOT)}: template ships a review artifact")
    return problems


@check("product.md owns the maintained domain model")
def domain_model_contract():
    product = (ROOT / "template" / "tabilet" / "memory-bank" / "product.md").read_text()
    template_agents = (ROOT / "template" / "AGENTS.md").read_text()
    milestone = (ROOT / "template" / "tabilet" / "memory-bank" / "milestone.md").read_text()
    skill = INIT_SKILL.read_text()
    write_contract = INIT_WRITE_CONTRACT.read_text()
    agents = repo_rules_text()
    skill_words = " ".join(skill.split())
    milestone_words = " ".join(milestone.split())
    problems = []

    for token in (
        "## Domain model",
        "| Concept | Meaning | Relationships and invariants |",
        "canonical product and business vocabulary",
    ):
        if token not in product:
            problems.append(f"template/tabilet/memory-bank/product.md: missing {token!r}")

    for token in (
        "canonical domain and",
        "relationships, cardinality, lifecycles, and invariants",
        "domain model and business invariants",
    ):
        if token not in skill_words:
            problems.append(f"memory-bank-init/SKILL.md: missing {token!r}")

    for token in (
        "canonical product and business",
        "technical storage and implementation details",
        "Do not create a parallel `context.md`",
    ):
        if token not in write_contract:
            problems.append(f"write-contract.md: missing {token!r}")

    if "domain terminology/concept relationships/business invariants" not in template_agents:
        problems.append("template/AGENTS.md does not route domain-model changes to product.md")
    for token in ("domain terminology", "concept relationships", "business invariants"):
        if token not in milestone_words:
            problems.append(f"template/tabilet/memory-bank/milestone.md: missing {token!r}")
    if "`tabilet/memory-bank/context.md`" not in agents:
        problems.append("AGENTS.md does not forbid a parallel tabilet/memory-bank/context.md")
    if (ROOT / "template" / "tabilet" / "memory-bank" / "context.md").exists():
        problems.append("template ships context.md alongside the product-owned domain model")
    if "Review finding severity" in product:
        problems.append("product.md contains engineering review severity terminology")
    return problems


# --------------------------------------------------------------------------
# 3bc. A registry reads plugin.json's version from the default branch, so a
#      tag and a manifest that disagree ship a version claiming to be another.
# --------------------------------------------------------------------------
def version_tuple(v: str) -> tuple:
    return tuple(int(p) for p in v.split("."))


@check("plugin.json version agrees with the git tags")
def plugin_version():
    import json

    if not PLUGIN_JSON.exists():
        return [".claude-plugin/plugin.json is missing"]
    version = json.loads(PLUGIN_JSON.read_text()).get("version")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version or ""):
        return [f"plugin.json version is {version!r}, want MAJOR.MINOR.PATCH"]

    def git(*args):
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
        return p.stdout.split() if p.returncode == 0 else []

    tags = [t for t in git("tag", "--list", "v*") if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    if not tags:
        # A shallow clone without tags cannot answer this. Say so rather than
        # passing silently -- CI must fetch tags for this check to mean anything.
        return ["no v* tags found; fetch tags so this check can run"]

    latest = max(tags, key=lambda t: version_tuple(t[1:]))
    here = [t for t in git("tag", "--points-at", "HEAD") if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    if here:
        # Check the published commit even while an unreleased version bump is
        # being reviewed in the worktree. A dirty file must never hide a bad tag.
        exact = max(here, key=lambda t: version_tuple(t[1:]))
        committed = subprocess.run(["git", "show", "HEAD:.claude-plugin/plugin.json"],
                                   cwd=ROOT, capture_output=True, text=True)
        try:
            committed_version = json.loads(committed.stdout).get("version")
        except (ValueError, AttributeError):
            committed_version = None
        if committed.returncode or committed_version != exact[1:]:
            return [f"HEAD is tagged {exact} but its committed plugin.json says {committed_version!r}"]
        if exact[1:] != version:
            changed = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", ".claude-plugin/plugin.json"],
                                     cwd=ROOT, capture_output=True)
            if changed.returncode != 1 or version_tuple(version) <= version_tuple(latest[1:]):
                return [f"HEAD is tagged {exact} but plugin.json says {version}; "
                        "an uncommitted bump must be strictly newer than every release tag"]
        return []
    if version_tuple(version) < version_tuple(latest[1:]):
        return [f"plugin.json says {version}, behind the latest tag {latest}"]
    return []


def muse_bundle_problems(base=ROOT):
    """The committed Muse bundle is generated from local skills/; guard drift."""
    import json

    problems = []
    bundle = base / "plugins" / "tabilet-skills"
    if not (base / "scripts" / "build-muse-marketplace.mjs").is_file():
        problems.append("scripts/build-muse-marketplace.mjs is missing")
    try:
        version = json.loads((base / ".claude-plugin" / "plugin.json").read_text()).get("version")
    except Exception:
        return problems + ["plugins/tabilet-skills: cannot read .claude-plugin/plugin.json version"]
    skills_root = base / "skills"
    skill_names = sorted(
        entry.name for entry in skills_root.iterdir()
        if entry.is_dir() and (entry / "SKILL.md").is_file()) if skills_root.is_dir() else []
    if not skill_names:
        return problems + ["skills/: no skill directories found"]

    def tree_files(tree):
        found = {}
        if not tree.is_dir():
            return found
        for path in sorted(tree.rglob("*")):
            if path.is_symlink():
                problems.append(f"plugins/tabilet-skills: symlink not allowed: {path.relative_to(base)}")
            elif path.is_file():
                found[str(path.relative_to(tree))] = path
        return found

    source_files = tree_files(skills_root)
    bundle_files = tree_files(bundle / "skills")
    for relative in sorted(set(source_files) - set(bundle_files)):
        problems.append(f"plugins/tabilet-skills/skills missing {relative}")
    for relative in sorted(set(bundle_files) - set(source_files)):
        problems.append(f"plugins/tabilet-skills/skills extra {relative}")
    for relative in sorted(set(source_files) & set(bundle_files)):
        if source_files[relative].read_bytes() != bundle_files[relative].read_bytes():
            problems.append(f"plugins/tabilet-skills/skills differs from skills/: {relative}")
    manifest_path = bundle / ".muse-plugin" / "plugin.json"
    try:
        manifest = json.loads(manifest_path.read_text())
    except Exception:
        return problems + ["plugins/tabilet-skills/.muse-plugin/plugin.json is missing or invalid"]
    if manifest.get("schemaVersion") != 1 or manifest.get("name") != "tabilet-skills":
        problems.append("plugins/tabilet-skills/.muse-plugin/plugin.json: schemaVersion/name mismatch")
    if manifest.get("version") != version:
        problems.append(
            f"plugins/tabilet-skills/.muse-plugin/plugin.json version {manifest.get('version')!r} "
            f"!= plugin.json version {version!r}")
    if manifest.get("compat") != {"source": "native", "manifestDir": ".muse-plugin"}:
        problems.append("plugins/tabilet-skills/.muse-plugin/plugin.json: compat mismatch")
    expected = [{"id": name, "path": f"skills/{name}/SKILL.md", "enabledDefault": True}
                for name in skill_names]
    if manifest.get("capabilities", {}).get("skills") != expected:
        problems.append("plugins/tabilet-skills/.muse-plugin/plugin.json: capabilities.skills mismatch")
    return problems


@check("Muse bundle matches local skills and plugin version")
def muse_bundle_contract():
    return muse_bundle_problems()


# --------------------------------------------------------------------------
# 3c. Next's designated shared instruction agrees with the API prompt. Its
# interactive controls remain in a separate resource and are not API input.
# --------------------------------------------------------------------------
@check("memory-bank-next skill matches the daily prompt")
def skill_matches_prompt():
    skill = SKILLS_DIR / "memory-bank-next" / "SKILL.md"
    if not skill.exists() or not PROMPT_COPY.exists():
        return ["memory-bank-next/SKILL.md or the prompt copy is missing"]
    text = skill.read_text()
    start, end = "<!-- shared-execution-start -->", "<!-- shared-execution-end -->"
    if text.count(start) != 1 or text.count(end) != 1:
        return ["memory-bank-next/SKILL.md needs exactly one designated shared execution block"]
    if text.index(start) >= text.index(end) or text.split(end, 1)[1].strip():
        return ["memory-bank-next/SKILL.md shared execution boundaries are invalid"]
    shared = text.split(start, 1)[1].split(end, 1)[0].strip()
    if shared != PROMPT_COPY.read_text().strip():
        return ["memory-bank-next/SKILL.md and the prompt file have diverged"]
    if any(token in shared for token in ("CORRECTIVE_PLANNING", "--email", "interactive-controls.md", "email_notify.py")):
        return ["interactive controls leaked into the shared API instruction"]
    return []


@check("optional audit references and packaging stay consistent")
def sqlite_bundle_contract():
    references = [skill.parent / "references/optional-audit.md" for skill in SKILLS_DIR.glob("*/SKILL.md")]
    problems = []
    if len(references) != 7 or any(not path.is_file() for path in references):
        return ["seven standalone optional audit references are required"]
    if len({path.read_bytes() for path in references}) != 1:
        problems.append("optional audit references differ across skill bundles")
    for reference in references:
        if "references/optional-audit.md" not in (reference.parent.parent / "SKILL.md").read_text():
            problems.append(f"{reference}: missing skill route")
    root_rules = ' '.join(repo_rules_text().split())
    for token in ('one database per project at `tabilet/audit.sqlite3`', 'registered linked worktrees',
                  'manual `tabilet-audit audit enable`', '`/audit.sqlite3*`'):
        if token not in root_rules:
            problems.append(f'AGENTS.md: missing project storage rule {token!r}')
    readme = (ROOT / 'README.md').read_text()
    if 'tabilet-audit audit enable' not in readme:
        problems.append('README.md: manual project audit opt-in example is required')
    if 'ask your LLM agent to extract this project' not in readme:
        problems.append('README.md: older shared history extraction note is required')
    reference_text = references[0].read_text()
    if 'tabilet-audit --project /absolute/project audit finish' not in reference_text:
        problems.append('optional audit reference must retain the project selector at finish')
    versions = []
    for name in ('tabilet_audit.py', 'tabilet_index.py', 'tabilet_audit_host.py', 'tabilet_explorer.py', 'tabilet_reflect.py'):
        tree = ast.parse((ROOT / 'harness' / name).read_text())
        value = next((ast.literal_eval(node.value) for node in tree.body
                      if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id == 'TOOLKIT_INTERFACE'
                              for target in node.targets)), None)
        versions.append(value)
    if None in versions or len(set(versions)) != 1:
        problems.append('audit, index, CLI, explorer, and reflect toolkit interfaces must agree')
    for name in (
        "tabilet_audit.py", "tabilet_index.py", "tabilet_audit_host.py",
        "tabilet_controller.py", "tabilet_container.py", "tabilet_planning.py",
        "tabilet_install.py", "tabilet_proposal.py", "tabilet_horizon.py",
        "tabilet_recovery.py", "tabilet_status.py",
        "tabilet_cli.py", "tabilet_reflect.py", "tabilet",
        "tackle-memory-bank-api-loop",
    ):
        if not (ROOT / "harness" / name).is_file():
            problems.append(f"missing optional toolkit payload: {name}")
    return problems


@check("v2 layout and explicit v1.5 migration stay enforced")
def v2_migration_contract():
    problems = []
    template = ROOT / "template"
    bundle = SKILLS_DIR / "memory-bank-upgrade" / "assets" / "template"
    for root in (template, bundle):
        for old in ("GOAL.md", "memory-bank", "evolution", "docs/history"):
            if (root / old).exists():
                problems.append(f"{root.relative_to(ROOT)}/{old}: legacy payload path")
        if not (root / "tabilet" / "memory-bank" / "milestone.md").is_file():
            problems.append(f"{root.relative_to(ROOT)}: missing v2 milestone")
    migration = SKILLS_DIR / "memory-bank-upgrade" / "migrate-v1.5-to-v2.py"
    if not migration.is_file():
        problems.append("Upgrade migration CLI is missing")
    else:
        try:
            ast.parse(migration.read_text())
        except SyntaxError as exc:
            problems.append(f"migration CLI syntax error: {exc}")
    for skill in SKILLS_DIR.glob("*/SKILL.md"):
        if "migrate-v1.5-to-v2.py" not in skill.read_text():
            problems.append(f"{skill.relative_to(ROOT)}: missing legacy layout gate")
    runner = HARNESS.read_text()
    for token in ("legacy =", "migrate-v1.5-to-v2.py", 'repo / "tabilet" / "memory-bank"'):
        if token not in runner:
            problems.append(f"API runner: missing v2 contract {token!r}")
    return problems


# --------------------------------------------------------------------------
# 4. GOAL.md defaults COMMIT_POLICY to `none`. An example that omits it
#    quietly promises no commits at all.
# --------------------------------------------------------------------------
@check("every GOAL.md invocation sets an explicit COMMIT_POLICY")
def goal_examples():
    # Keyed on naming GOAL.md, not on `/goal`. Claude Code and Codex have a
    # built-in `/goal <objective>` persistence layer that is distinct from this
    # protocol; requiring COMMIT_POLICY for unrelated built-in goals would be
    # wrong. The protocol requires its request to name the file, so that is the
    # honest anchor.
    problems = []
    for md in markdown_files():
        if md.name == "GOAL.md":  # the protocol itself documents the default
            continue
        for block in fenced_blocks(md.read_text()):
            # "GOAL.md" alone is too loose: a file tree that merely lists the
            # file is not an invocation. Key on the two things only a real
            # invocation carries.
            if goal_invocation_lacks_commit_policy(block):
                problems.append(
                    f"{md.relative_to(ROOT)}: GOAL.md invocation without COMMIT_POLICY"
                )
    return problems


# --------------------------------------------------------------------------
# 5. Links and heading anchors.
# --------------------------------------------------------------------------
def link_problems(*, readme_only: bool = False):
    problems = []
    link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    readme = (ROOT / "README.md").resolve()
    for md in markdown_files():
        for target in link_re.findall(prose(md.read_text())):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            file_part, _, frag = target.partition("#")
            dest = (md.parent / file_part).resolve() if file_part else md.resolve()
            if readme_only and md.resolve() != readme and dest != readme:
                continue
            rel = md.relative_to(ROOT)
            if not dest.exists():
                problems.append(f"{rel}: missing file {file_part}")
            elif frag and frag not in anchors(dest):
                problems.append(f"{rel}: dead anchor #{frag} in {file_part or md.name}")
    return problems


@check("markdown links and heading anchors resolve")
def links():
    return link_problems()


@check("published guides match MkDocs navigation and website rules")
def site_contract():
    config = (ROOT / "mkdocs.yml").read_text()
    pages = site_pages()
    docs = ROOT / "docs"
    names = [str(page.relative_to(docs)) for page in pages]
    allowed = re.findall(r"^\s*!/((?:zh/)?[A-Za-z0-9_-]+\.md)\s*$", config, re.M)
    problems = []
    if not names or len(names) != len(set(names)):
        problems.append("mkdocs.yml nav must list each published guide exactly once")
    if set(names) != set(allowed) or len(allowed) != len(set(allowed)):
        problems.append("mkdocs.yml nav and exclude_docs guide allowlist differ")
    for page in pages:
        if not page.is_file():
            problems.append(f"mkdocs.yml nav points to missing guide {page.relative_to(docs)}")

    # The site is published in two locales by mkdocs-static-i18n: `nav` names
    # the English guides once and the plugin resolves each to docs/zh/. A label
    # missing from nav_translations leaves the Chinese pages showing an English
    # tab, which is the exact regression the translated site exists to prevent.
    requirements = (ROOT / "docs/requirements.txt").read_text()
    if "mkdocs-static-i18n" not in requirements:
        problems.append("docs/requirements.txt must pin mkdocs-static-i18n for the translated site")
    i18n = yaml_block(config, "i18n")
    if not i18n:
        problems.append("mkdocs.yml must configure the i18n plugin for the translated site")
    else:
        joined = "\n".join(i18n)
        if "docs_structure: folder" not in joined:
            problems.append("the i18n plugin must use docs_structure: folder")
        if "locale: en" not in joined or "locale: zh" not in joined:
            problems.append("the i18n plugin must declare the en and zh locales")
        if "default: true" not in joined:
            problems.append("the i18n plugin must mark one locale as the default")
        labels = re.findall(r"^\s*-\s+([^:\n]+?):", nav_section(config), re.M)
        translated = set()
        for line in yaml_block(config, "nav_translations"):
            match = re.match(r"\s*([^:\n]+?):", line)
            if match:
                translated.add(match.group(1).strip())
        missing = sorted({label.strip() for label in labels} - translated)
        if missing:
            problems.append(
                "mkdocs.yml nav_translations must translate every nav label; "
                f"missing {', '.join(missing)}"
            )

    # The translated site is a mirror, not a subset: every published English
    # guide has exactly one Simplified Chinese counterpart and no orphan.
    english = sorted(page.name for page in pages if page.parent.name != "zh")
    chinese = sorted(page.name for page in pages if page.parent.name == "zh")
    on_disk = sorted(path.name for path in (ROOT / "docs" / "zh").glob("*.md"))
    if not chinese:
        problems.append("docs/zh/ must publish a Simplified Chinese translation of every guide")
    elif english != chinese or on_disk != chinese:
        problems.append("docs/zh/ must translate every published guide one-for-one, with no orphan")

    index = (ROOT / "docs/index.md").read_text()
    routing = index.partition("## Choose your starting point")[2].partition("## What stays in your project")[0]
    rows = [line for line in routing.splitlines() if line.startswith("|")]
    if not rows or any(row.count("|") != 3 for row in rows):
        problems.append("docs/index.md starting-point table must have two cells per row")
    review = [row for row in rows if row.startswith("| Has a new engineering review |")]
    if len(review) != 1 or "[Reconcile](reconcile.md)" not in review[0]:
        problems.append("docs/index.md must route engineering reviews to Reconcile")
    feature = [row for row in rows if row.startswith("| Has a requested feature or candidate promotion |")]
    if len(feature) != 1 or "[Propose](propose.md)" not in feature[0]:
        problems.append("docs/index.md must route requested features to Propose")

    agents = repo_rules_text()
    readme = (ROOT / "README.md").read_text()
    workflow = (ROOT / ".github/workflows/deploy-docs.yml").read_text()
    for token in ("mkdocs.yml", "docs/requirements.txt", ".github/workflows/deploy-docs.yml", "mkdocs build --strict"):
        if token not in agents:
            problems.append(f"AGENTS.md: missing website rule {token}")
    if "https://tabilet.github.io/skills/" not in readme:
        problems.append("README.md must link the website")
    if "group: ${{ github.workflow }}-${{ github.ref }}" not in workflow:
        problems.append("docs deployment concurrency must be scoped to workflow and ref")
    if "docs_hooks.py" in config or (ROOT / "docs_hooks.py").exists():
        problems.append("unused docs_hooks.py must not be loaded by MkDocs")
    return problems


@check("translated guides resolve local references and explicit anchors")
def translated_references():
    """Check the two things the MkDocs validator and `links()` both miss.

    `links()` reads Markdown link syntax only, so the raw-HTML `src`/`href` of
    the front-page hero is invisible to it — and because a translation sits one
    directory deeper, a copied `assets/...` path silently points at
    `docs/zh/assets/...`, which no build fails on. Separately, `anchors()`
    slugs a heading the way GitHub does, keeping Chinese characters, while the
    MkDocs `toc` extension strips them from the id it builds, so a translated
    `#安装` resolves for the checker while 404ing in a browser. A translated
    guide therefore links only to anchors it declared explicitly with `{#id}`.
    """

    zh = ROOT / "docs" / "zh"
    if not zh.is_dir():
        return ["docs/zh/: the translated site is missing"]
    problems = []
    for path in sorted(zh.glob("*.md")):
        text = path.read_text()
        references = re.findall(r"\]\(([^)\s]+)\)", prose(text))
        references += re.findall(r'(?:src|href)="([^"]+)"', text)
        for target in references:
            if target.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            file_part, _, fragment = target.partition("#")
            dest = (path.parent / file_part).resolve() if file_part else path.resolve()
            if not dest.is_file():
                problems.append(
                    f"{path.relative_to(ROOT)}: local reference {target} does not resolve"
                )
                continue
            if not fragment:
                continue
            explicit = set(re.findall(r"\{#([^}\s]+)\}", prose(dest.read_text())))
            if fragment not in explicit:
                problems.append(
                    f"{path.relative_to(ROOT)}: #{fragment} needs an explicit "
                    f"{{#{fragment}}} anchor on a heading in {file_part or path.name}"
                )
    return problems


# --------------------------------------------------------------------------
# 6. The documented exit codes must match the ones the harness can return.
# --------------------------------------------------------------------------
def harness_exit_codes() -> set[int]:
    """Read runner exit codes from the failure and process-exit paths."""

    src = HARNESS.read_text()
    codes = {int(m) for m in re.findall(r"fail\([^;]*?,\s*(\d+),?\s*\)", src, re.S)}
    codes |= {int(m) for m in re.findall(r"SystemExit\((\d+)\)", src)}
    codes.add(0)  # the clean "nothing to do" return
    return codes


@check("documented exit codes match the harness source")
def exit_codes():
    in_source = harness_exit_codes()

    doc = (ROOT / "docs" / "EXECUTION.md").read_text()
    if "### Exit Codes" not in doc:
        return ["docs/EXECUTION.md has no Exit Codes section"]
    table = re.split(r"\n#{2,6} ", doc.split("### Exit Codes", 1)[1], maxsplit=1)[0]
    documented = {int(m) for m in re.findall(r"^\| `(\d+)`", table, re.M)}

    problems = []
    for code in sorted(in_source - documented):
        problems.append(f"exit code {code} exists in the harness but is undocumented")
    for code in sorted(documented - in_source):
        problems.append(f"exit code {code} is documented but the harness cannot return it")
    return problems


def api_controller_contract_problems(
    agents: str, execution: str, repository_memory_bank_exists: bool, runner_codes: set[int]
) -> list[str]:
    """Check controller authority, the temporary-plan boundary, and exit codes."""

    problems = []
    normalized = " ".join(agents.split())
    required = (
        "optional account-level `tabilet` controller",
        "Python standard library, Git, and Docker",
        "adds no background service or controller-owned project state",
        "does not add a second execution engine",
        "historical controller architecture specification",
        "does not create an exception or authorize a repository memory bank",
        "one visible proposal and `confirm` may authorize its exact planning diff and bounded local execution horizon",
        "direct `memory-bank-propose` or `memory-bank-reconcile` skills",
        "without implementing, committing, or launching execution",
        "Controller authority comes only from its own proposal, receipt, and limits; reading a skill bundle never grants execution authority.",
        "`approved`, `running`, `paused`, `needs_review`, and `completed`",
        "Use the `tabilet.api.receipt/v1` schema",
        "Create `approved` durably before applying the planning diff",
        "update it atomically for operation intent, usage reservations, and verified checkpoints",
        "without an `awaiting_acceptance` state or final accept/reject command",
        "5 rows, 100 provider attempts, 40 turns per row, 15 commits, and 2 hours",
        "promise no dollar ceiling",
        "4 CPUs, 8 GiB, 512 processes, and 300 seconds per command",
        "External actions are excluded from the general confirmation",
        "The standalone runner retains its existing post-commit gate meanings and precedence",
        "Codes 24 and 25 mean failed pre-commit validation and dirty or uncertain recovery",
    )
    for token in required:
        if token not in normalized:
            problems.append(f"AGENTS.md: missing controller contract {token!r}")
    if repository_memory_bank_exists:
        problems.append("repository must not gain a root tabilet/memory-bank")
    if 19 not in runner_codes:
        problems.append("standalone runner must expose shared project-lock exit code 19")

    heading = "### Tabilet Controller Exit Codes"
    if heading not in execution:
        return problems + ["docs/EXECUTION.md has no Tabilet Controller Exit Codes section"]
    section = re.split(r"\n#{1,6} ", execution.split(heading, 1)[1], maxsplit=1)[0]
    table = {
        int(code): meaning.strip()
        for code, meaning in re.findall(r"^\| `(\d+)` \| (.*?) \|$", section, re.M)
    }
    expected = {16, 17, 18, 19, 24, 25}
    if set(table) != expected:
        problems.append(
            "controller exit table must contain exactly codes "
            + ", ".join(str(code) for code in sorted(expected))
        )
    for code, tokens in {
        16: ("limit", "paused"),
        17: ("paused", "manual evidence"),
        18: ("approval is stale",),
        19: ("shared project lock",),
        24: ("pre-commit", "no host task commit"),
        25: ("dirty or uncertain recovery", "not reset or replay"),
    }.items():
        meaning = table.get(code, "").casefold()
        if any(token.casefold() not in meaning for token in tokens):
            problems.append(f"controller exit {code} is missing its contract meaning")
    reused = (set(table) & runner_codes) - {19}
    if reused:
        problems.append(f"controller exit codes collide with runner codes: {sorted(reused)}")
    execution_normalized = " ".join(execution.split()).casefold()
    if "codes `20` and `21` retain their provider http/network meanings" not in execution_normalized:
        problems.append("docs/EXECUTION.md must reserve runner codes 20 and 21 for provider failures")
    return problems


def api_receipt_schema_problems(specification: str) -> list[str]:
    """Require the documented v1 receipt fields and typed table to stay complete."""

    start = specification.find("| Field | Type | Meaning |")
    if start < 0:
        return ["API 1 does not define a typed receipt field table"]
    end = specification.find("\n\nFirst create", start)
    if end < 0:
        return ["API 1 receipt field table has no state-transition contract"]
    table = specification[start:end]
    expected_fields = {
        "schema", "receipt_id", "project_path", "proposal_sha256", "diff_sha256",
        "approved_diff", "horizon_ids", "approved_horizon", "external_actions",
        "file_actions", "branch", "baseline_commit",
        "planning_commit", "planning_state_sha256", "result_state_sha256", "result_action_sha256",
        "image_id", "limits", "approved_at", "usage",
        "closure", "verification_evidence", "commit_ids", "limit_extensions", "active_operation", "mutation_scope", "pause_reason", "state",
    }
    problems = []
    for field in sorted(expected_fields):
        row = next(
            (line for line in table.splitlines() if line.startswith("|") and f"`{field}`" in line),
            None,
        )
        if row is None:
            problems.append(f"API 1 receipt schema is missing field {field!r}")
            continue
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if len(cells) < 3 or not cells[1]:
            problems.append(f"API 1 receipt field {field!r} has no type")
    for forbidden in ("awaiting_acceptance", "tabilet accept", "tabilet reject"):
        if forbidden in table:
            problems.append(f"API 1 receipt schema contains obsolete contract {forbidden!r}")
    return problems


@check("optional controller boundary, receipt, and exit contracts stay aligned")
def api_controller_contract():
    agents = repo_rules_text()
    execution = (ROOT / "docs" / "EXECUTION.md").read_text()
    memory_bank_exists = (ROOT / "tabilet" / "memory-bank").exists()
    runner_codes = harness_exit_codes()
    problems = api_controller_contract_problems(
        agents, execution, memory_bank_exists, runner_codes
    )
    specification = (ROOT / "docs" / "api.md").read_text()
    problems.extend(api_receipt_schema_problems(specification))
    if problems:
        return problems

    # Keep this validator sensitive to a missing authorization rule and a
    # controller code accidentally changed to a runner provider-failure code.
    mutated_agents = agents.replace(
        "one visible proposal and `confirm`", "a proposal and `confirm`", 1
    )
    if not api_controller_contract_problems(
        mutated_agents, execution, memory_bank_exists, runner_codes
    ):
        problems.append("controller contract check missed a removed authorization rule")
    mutated_execution = execution.replace("| `24` |", "| `20` |", 1)
    if not api_controller_contract_problems(
        agents, mutated_execution, memory_bank_exists, runner_codes
    ):
        problems.append("controller contract check missed a colliding exit code")
    if not api_controller_contract_problems(
        agents, execution, True, runner_codes
    ):
        problems.append("controller contract check missed a repository memory bank")
    if not api_controller_contract_problems(
        agents, execution, memory_bank_exists, runner_codes - {19}
    ):
        problems.append("controller contract check missed a missing runner lock outcome")
    mutated_specification = specification.replace(
        "| `approved_diff` | UTF-8 string | Exact patch needed to apply or reconcile the approved planning change. |\n",
        "",
        1,
    )
    if not api_receipt_schema_problems(mutated_specification):
        problems.append("receipt schema check missed a removed typed field")
    return problems


# --------------------------------------------------------------------------
# 7. The backtick contract: the row parser reads only backticked markers;
#    validation must reject malformed markers instead of reporting no work.
# --------------------------------------------------------------------------
@check("status parser matches the shipped template rows")
def status_markers():
    mod = load_harness()
    template = (ROOT / "template" / "tabilet" / "memory-bank" / "status-M01.md").read_text()
    agents = repo_rules_text()
    problems = []
    expected = {
        "`[ ]`": "pending",
        "`[+]`": "completed",
        "`[~]`": "in_progress",
        "`[!]`": "blocked",
        "`[X]`": "cancelled",
        "`[-]`": "historical",
    }
    if mod.STATE_MARKERS != expected:
        problems.append(f"harness state markers are {mod.STATE_MARKERS}, want {expected}")
    if mod.ACTIONABLE_STATES != {"pending", "in_progress"}:
        problems.append("only pending and in-progress rows may be actionable")
    if mod.RUN_TERMINAL_STATES != {"completed", "blocked", "historical"}:
        problems.append("runner terminal states must include completed, blocked, and historical")

    parsed = mod.status_rows(
        "\n".join(f"| {state} | {marker} | Notes. |" for marker, state in expected.items())
    )
    if [row["state"] for row in parsed] != list(expected.values()):
        problems.append("the parser does not recognize the complete status-marker vocabulary")
    if any(row["state"] == "historical" for row in mod.actionable_rows(template)):
        problems.append("closed-historical rows are actionable")

    for text, label, tokens in (
        (
            template,
            "template/tabilet/memory-bank/status-M01.md",
            (
                "`[-]` | Closed Historical",
                "consumed failed attempt or superseded row retained for audit",
                "never retried and does not block its accepted successor",
                "zero or one general row may be `[~]`",
                "exact authorized operation row to be `[~]`",
                "rejects malformed task markers with exit `11`",
            ),
        ),
        (
            agents,
            "AGENTS.md",
            (
                "`[-]` closed historical evidence",
                "never retried",
                "does not block its accepted successor",
                "zero or one general row may be `[~]`",
            ),
        ),
    ):
        normalized = " ".join(text.split())
        for token in tokens:
            if token not in normalized:
                problems.append(f"{label}: missing status contract {token!r}")

    if not mod.actionable_rows(template):
        problems.append("template/tabilet/memory-bank/status-M01.md has no rows the harness sees as actionable")
    # Invalid markers must never become executable work or evade validation.
    if mod.actionable_rows("| Item | [ ] | Notes. |\n"):
        problems.append("a bare [ ] row now parses as actionable; the documented warning is stale")
    if not mod.actionable_rows("| Item | `[ ]` | Notes. |\n"):
        problems.append("a backticked [ ] row no longer parses as actionable")
    if not mod.status_marker_problems("| Item | [ ] | Notes. |\n"):
        problems.append("a bare marker must be rejected before no-work detection")
    return problems


# --------------------------------------------------------------------------
# 8. What a new project actually receives must be a tree the harness accepts.
#    Every row gate runs before the first network call, so this is offline.
# --------------------------------------------------------------------------
@check("cp -R template/. yields a tree the harness accepts")
def payload_runs():
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        dest = pathlib.Path(tmp) / "proj"
        shutil.copytree(ROOT / "template", dest)
        if not (dest / "AGENTS.md").exists():
            problems.append("payload has no AGENTS.md")
        lanes = list((dest / "tabilet" / "memory-bank").glob("status-[A-Z][0-9][0-9].md"))
        if not lanes:
            problems.append("payload has no status-<LANE><NN>.md lane file")
        subprocess.run(["git", "init", "-q"], cwd=dest, check=True)
        subprocess.run(["git", "add", "-A"], cwd=dest, check=True)
        subprocess.run(
            ["git", "-c", "user.email=c@c", "-c", "user.name=c", "commit", "-qm", "init"],
            cwd=dest, check=True,
        )
        proc = subprocess.run(
            [sys.executable, str(HARNESS), str(dest)],
            capture_output=True, text=True,
            env={
                "PATH": "/usr/bin:/bin", "HOME": tmp,
                "LLM_MODEL": "check", "LLM_API_KEY": "check",
                "LLM_API_BASE": "http://127.0.0.1:1/v1", "MAX_RUNS": "1",
                "LLM_MAX_RETRIES": "0", "ALLOW_UNSANDBOXED_SHELL": "1",
            },
        )
        # 21 = could not reach the API, i.e. every gate before the call passed.
        if proc.returncode != 21:
            problems.append(
                f"expected exit 21 (gates passed, API unreachable), got {proc.returncode}: "
                f"{proc.stderr.strip().splitlines()[:1]}"
            )
    return problems


# --------------------------------------------------------------------------
# 9. Current Claude models reject temperature/top_p/top_k with HTTP 400, so a
#    default sampling parameter breaks every current model. Build both payloads
#    and assert none carries one unless the caller explicitly asked.
# --------------------------------------------------------------------------
@check("provider payloads omit sampling parameters by default")
def sampling_params():
    mod = load_harness()
    sampled = {}

    def capture(url, headers, payload, label, timeout=120, max_retries=2):
        sampled[label] = payload
        return {
            "content": [{"type": "text", "text": "{}"}],
            "choices": [{"message": {"content": "{}"}}],
        }

    original, mod._post_json = mod._post_json, capture
    try:
        messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
        mod.call_anthropic("https://example/v1", "k", "claude-opus-5", messages, None, 16000)
        mod.call_openai("https://example/v1", "k", "gpt-5.6", messages, None, 16000)
    finally:
        mod._post_json = original

    problems = []
    for label, payload in sampled.items():
        for param in ("temperature", "top_p", "top_k"):
            if param in payload:
                problems.append(f"{label} sends {param} by default; current Claude models 400 on it")
    if not sampled:
        problems.append("no payload was captured; the check did not exercise the call path")
    return problems


# --------------------------------------------------------------------------
# 10. Repository documentation is English-only. Language-suffixed copies used
#     to drift behind the canonical files, so reject them rather than merely
#     comparing their heading counts.
# --------------------------------------------------------------------------
@check("repository documentation stays English-only outside the translated site")
def english_only_docs():
    problems = []
    # docs/zh/ is the one sanctioned translation: the published guides ship in
    # Simplified Chinese, and site_contract holds the two sets in one-for-one
    # parity so a translation cannot silently drift or go stale. Everywhere
    # else in docs/, a language-suffixed copy of a canonical file is rejected.
    for path in sorted((ROOT / "docs").rglob("*.md")):
        canonical = suffixed_doc_sibling(path)
        if canonical is not None:
            problems.append(
                f"{path.relative_to(ROOT)}: suffixed copy of "
                f"{canonical.relative_to(ROOT)} is not shipped"
            )
    for path in sorted(ROOT.glob("README_*.md")):
        problems.append(f"{path.name}: README.md is the only shipped README")
    # Markers that must remain in the English-only README.
    for marker, label in (
        ("LLM_PROVIDER=anthropic", "Anthropic provider example"),
        ("COMMIT_POLICY: task", "goal-loop invocation"),
        ("git clone https", "clone step"),
    ):
        if marker not in (ROOT / "README.md").read_text():
            problems.append(f"README.md: missing {label}")
    return problems


# --------------------------------------------------------------------------
# 11. Public setup and invocation examples are an interface. Keep plugin
#     namespaces, personal skill paths, and model examples from drifting back
#     to obsolete product behavior.
# --------------------------------------------------------------------------
@check("public invocation, installation, model, and locale guidance is current")
def public_interfaces():
    problems = []
    readmes = [ROOT / "README.md"]
    public = (
        readmes
        + [ROOT / "docs" / "TUTORIAL.md", ROOT / "docs" / "USE_CASES.md", *medium_articles()]
        + site_pages()
        + sorted(SKILLS_DIR.glob("*/SKILL.md"))
    )

    plugin_tokens = (
        "/memory-bank:memory-bank-archive",
        "/memory-bank:memory-bank-init",
        "/memory-bank:memory-bank-propose",
        "/memory-bank:memory-bank-upgrade",
        "/memory-bank:memory-bank-reconcile",
        "/memory-bank:memory-bank-next",
        "/memory-bank:memory-bank-goal",
        "$memory-bank:memory-bank-archive",
        "$memory-bank:memory-bank-init",
        "$memory-bank:memory-bank-propose",
        "$memory-bank:memory-bank-upgrade",
        "$memory-bank:memory-bank-reconcile",
        "$memory-bank:memory-bank-next",
        "$memory-bank:memory-bank-goal",
    )
    for path in readmes + [ROOT / "docs" / "TUTORIAL.md"]:
        text = path.read_text()
        for token in plugin_tokens:
            if token not in text:
                problems.append(f"{path.relative_to(ROOT)}: missing plugin invocation {token}")

    for path in readmes + [ROOT / "docs" / "TUTORIAL.md"]:
        if "~/.agents/skills" not in path.read_text():
            problems.append(f"{path.relative_to(ROOT)}: missing Codex personal skill path")

    goal_guides = [
        ROOT / "README.md",
        ROOT / "docs" / "TUTORIAL.md",
        SKILLS_DIR / "memory-bank-goal" / "references" / "runtime-help.md",
    ]
    codex_goal_tokens = (
        "https://learn.chatgpt.com/use-cases/follow-goals",
        "/goal pause",
        "/goal resume",
        "codex features enable goals",
    )
    for path in goal_guides:
        text = path.read_text()
        for token in codex_goal_tokens:
            if token not in text:
                problems.append(
                    f"{path.relative_to(ROOT)}: missing current Codex goal guidance {token!r}"
                )

    model_catalogs = (
        "https://developers.openai.com/api/docs/models",
        "https://platform.claude.com/docs/en/about-claude/models/overview",
    )
    for path in readmes:
        text = path.read_text()
        if "gpt-5.6" not in text or "claude-opus-5" not in text:
            problems.append(f"{path.relative_to(ROOT)}: missing current model examples")
        for catalog in model_catalogs:
            if catalog not in text:
                problems.append(f"{path.relative_to(ROOT)}: missing model catalog {catalog}")
    if "gpt-5.6" not in HARNESS.read_text() or "claude-opus-5" not in HARNESS.read_text():
        problems.append("harness help is missing current model examples")

    forbidden = {
        "~/" + ".codex/skills": "obsolete Codex personal skill path",
        "~/" + ".codex/prompts": "deprecated Codex custom-prompt installation",
        "drop the " + "slash": "obsolete Codex invocation advice",
        "gpt-5" + ".5": "obsolete OpenAI model example",
        "/goal " + "active": "obsolete Claude Code goal-status syntax",
        "In Codex, use the namespaced plugin skill": "obsolete Claude-only built-in goal guidance",
    }
    for path in public + [HARNESS, ROOT / "AGENTS.md"]:
        if not path.is_file():
            problems.append(f"missing public interface file: {path.relative_to(ROOT)}")
            continue
        text = path.read_text()
        for needle, label in forbidden.items():
            if needle in text:
                problems.append(f"{path.relative_to(ROOT)}: {label}")

    prompt_name = "tackle-next-memory-bank-todo.md"
    for path in readmes:
        for block in re.findall(r"```(?:bash|sh)\n(.*?)```", path.read_text(), re.S):
            if prompt_name in block:
                problems.append(
                    f"{path.relative_to(ROOT)}: installs the human-readable prompt copy"
                )

    return problems


@check("Medium publishing assets have article owners")
def medium_publishing_assets():
    problems = []
    agents = repo_rules_text()
    if "`docs/medium*-infographic.png`" not in agents:
        problems.append("AGENTS.md: missing the Medium publishing-asset ownership rule")

    for image in sorted((ROOT / "docs").glob("medium*-infographic.png")):
        article_name = image.name.removesuffix("-infographic.png") + ".md"
        article = image.with_name(article_name)
        if not article.exists():
            problems.append(
                f"{image.relative_to(ROOT)}: no corresponding docs/{article_name}"
            )
        elif image.name not in article.read_text():
            problems.append(
                f"{image.relative_to(ROOT)}: publishing role is not documented in "
                f"{article.relative_to(ROOT)}"
            )
    return problems


@check("public harness guidance carries the host-shell safety contract")
def harness_safety_contract():
    problems = []
    public = [ROOT / "README.md", ROOT / "docs" / "EXECUTION.md"]
    for path in public:
        text = path.read_text()
        for token in ("ALLOW_UNSANDBOXED_SHELL=1", "TOOL_ENV_ALLOW"):
            if token not in text:
                problems.append(f"{path.relative_to(ROOT)}: missing {token}")

    source = HARNESS.read_text()
    if '["bash", "-lc", cmd]' in source:
        problems.append("harness launches a login shell and can load user profiles")
    for token in ("ALLOW_UNSANDBOXED_SHELL", "tool_environment", "validate_row_transition"):
        if token not in source:
            problems.append(f"harness is missing safety mechanism {token}")
    return problems


@check("template examples preserve row and status-ID contracts")
def template_row_contracts():
    problems = []
    result = (ROOT / "template" / "tabilet" / "evolution" / "result-v1.md").read_text()
    for stale in ("**M1**", "**M2**"):
        if stale in result:
            problems.append(f"template/tabilet/evolution/result-v1.md uses unpadded {stale}")

    status = (ROOT / "template" / "tabilet" / "memory-bank" / "status-M01.md").read_text()
    if "multiple rows are inseparable" in status:
        problems.append("status-M01.md permits several rows in one commit")
    normalized_status = " ".join(status.split())
    for token in (
        "`[-]` | Closed Historical",
        "zero or one general row may be `[~]`",
        "exact authorized operation row to be `[~]`",
    ):
        if token not in normalized_status:
            problems.append(f"status-M01.md is missing row-state contract {token!r}")

    milestone = (ROOT / "template" / "tabilet" / "memory-bank" / "milestone.md").read_text()
    if "Do not create an extra milestone commit" not in milestone:
        problems.append("milestone.md does not forbid empty review commits")
    normalized_milestone = " ".join(milestone.split())
    for token in (
        "Completed `[+]`, cancelled `[X]`, and closed-historical `[-]` rows are non-actionable",
        "every `[-]` row must name its accepted successor",
    ):
        if token not in normalized_milestone:
            problems.append(f"milestone.md is missing historical-row contract {token!r}")

    init_contract = (
        ROOT / "skills" / "memory-bank-init" / "references" / "write-contract.md"
    ).read_text()
    reconcile_contract = (
        ROOT / "skills" / "memory-bank-reconcile" / "references" / "write-contract.md"
    ).read_text()
    for text, label in (
        (init_contract, "memory-bank-init write contract"),
        (reconcile_contract, "memory-bank-reconcile write contract"),
    ):
        normalized = " ".join(text.split())
        for token in ("`[-]`", "zero or one"):
            if token not in normalized:
                problems.append(f"{label} is missing row-state contract {token!r}")
    return problems


@check("long-term memory contract preserves portable retirement records")
def long_term_memory():
    problems = []
    merge_condition = "the same meaning, scope and force"
    retained_details = "distinct commands, supported variants, limits, exceptions, rationale, evidence links and referenced anchors"
    milestone = (ROOT / "template/tabilet/memory-bank/milestone.md").read_text()
    sample = next(
        (block for block in fenced_blocks(milestone) if block.startswith("# Retired milestone")),
        "",
    )
    values = {
        "<title>": "Delivery",
        "<YYYY-MM-DD>": "2026-09-12",
        "<original-anchor>": "m01-delivery",
        "<full commit or unversioned>": "unversioned",
        "<clean, includes uncommitted changes, or unversioned>": "unversioned",
        "<positive count within the effective limit>": "1",
        "<commands, results, and supporting evidence>": "Tests and review passed.",
        "<current-document and lesson links, or no current-truth change>": "no current-truth change",
        "<Complete final milestone specification, not a summary.>": "## M01 - Delivery\n\n**Acceptance.** Verified.",
        "<Complete final status document, not a summary.>": "# Status M01\n\n| Task | `[+]` | Verified. |",
    }
    for placeholder, value in values.items():
        sample = sample.replace(placeholder, value)
    try:
        record = load_harness().retired_record(sample, "status-M01.md")
        if "**Acceptance.** Verified." not in record["specification"]:
            problems.append("retirement envelope lost the original specification")
    except ValueError as exc:
        problems.append(f"shipped retirement envelope cannot be read by the harness: {exc}")

    for relative, tokens in (
        ("AGENTS.md", ("lessons.md", "tabilet/docs/history/knowledge.md", "reserve IDs", "commit policy")),
        ("template/AGENTS.md", ("tabilet/memory-bank/lessons.md", "tabilet/docs/history/index.md", "Retired records are frozen",
            merge_condition, "retention rules in `milestone.md`", "pure repetition need no journal entry")),
        ("template/tabilet/memory-bank/lessons.md", ("evidence", "Merge duplicates", "tabilet/docs/history/knowledge.md",
            "Give priority to knowledge learned to solve the problem (type 1)",
            "Knowledge learned while fixing a bug in earlier code (type 2)",
            "Record the fix and its verification in the fixing task's status record and, where available, Git",
            "Once code and tests enforce the fix, keep its narrative out of active memory",
            "even if it can be phrased as a reusable rule", "current constraint or judgement")),
        ("skills/memory-bank-init/references/write-contract.md", ("Milestone specification", "Status record", "all-retired",
            "explicit migration", "git rev-parse --verify HEAD", "knowledge learned to solve the problem (type 1)",
            "knowledge learned while fixing earlier code (type 2)", "Keep evidence-linked trade-offs and judgement calls active",
            "Direct the fix narrative to its task status and Git",
            "rephrasing it as a rule does not give it a place in active memory")),
        ("template/tabilet/memory-bank/milestone.md", ("validate every envelope field", "git rev-parse --verify HEAD",
            "Apply the retention rule in `lessons.md` when reconciling a bug fix",
            merge_condition, retained_details, "pure repetition need no journal entry when all meaning and references survive",
            "preserve the original wording under the project's journal rules", "keep uncertain material active",
            "`**Review.** waived by owner`", "`**Review waiver.**`", "`**Review.** not run`",
            "an agent never authors one", "never create one", "closing-review counter",
            "counts as owner acceptance", "Before freezing any milestone", "### Keep active memory small",
            "They prompt a consolidation proposal and never block work",
            "Stock procedure sections of this file are not counted",
            "in the status file of the milestone it governs", "never as a dated approval section",
            "Report only.", "Never cancel rows, waive a review",
            "At every milestone closure, not only horizon closure, remove fixed and obsolete rows",
            "no specification heading, active index row, status file, or maintained link")),
        ("docs/MAINTAINING.md", ("owner review disposition", "Agents never author one",
            "new API and controller retirements still require a passed review")),
        ("skills/memory-bank-reconcile/SKILL.md", ("all-retired", "does not retire milestones")),
        ("skills/memory-bank-archive/references/write-contract.md", ("tabilet/docs/history/knowledge.md", "never", "milestone/task records")),
        ("GOAL.md", ("history index", "cancelled or superseded outcome", "retirement procedure", "commit policy", "git rev-parse --verify HEAD", "before deleting active sources")),
        ("skills/memory-bank-next/SKILL.md", ("A later documentation row does not defer", "Updating only the status is insufficient",
            "Edit the existing fact in place", "Resolve overlap introduced across rows",
            merge_condition, retained_details, "Apply the same retention and history rules as for a row")),
        ("skills/memory-bank-goal/SKILL.md", ("updates the affected fact in place",
            merge_condition, retained_details, "Every delegated child, sequential or leased",
            "checks those proposals against the current integrated passages")),
        ("skills/memory-bank-goal/references/subagents.md", ("both sequential children and leases return the path and heading",
            "preservation details from the child brief", "return proposed shared-memory changes under the same child brief",
            "including changes from earlier leases")),
    ):
        text = " ".join(contract_text(relative).split())
        for token in tokens:
            if token not in text:
                problems.append(f"{relative}: missing history contract {token!r}")
    if (ROOT / "template/docs/history").exists():
        problems.append("template must not ship project-specific or empty history directories")
    return problems


@check("upgrade carries the canonical contract and preserves existing project state")
def upgrade_contract():
    bundle = SKILLS_DIR / "memory-bank-upgrade"
    target = bundle / "assets/template"
    canonical = ROOT / "template"
    expected = {p.relative_to(canonical): p.read_bytes() for p in canonical.rglob("*") if p.is_file()}
    actual = {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
    problems = []
    if actual != expected:
        problems.append("upgrade assets/template must be a complete byte-identical copy of template/")
    text = " ".join((bundle / "SKILL.md").read_text().split())
    for token in ("complete proposal before writing", "preserve unrelated content and local policies",
                  "Allocate no status ID", "Never reset an active review count", "all-retired",
                  "task tables, row notes, markers", "original bytes", "already compatible",
                  "Do not implement tasks, commit", "exact previously approved proposal",
                  "compatibility cannot be established", "stop the affected merge",
                  "requested-change procedure", "inspect maintained incoming links",
                  "explicitly labelled historical source reference",
                  "Preserve frozen records byte-for-byte",
                  "Offer the missing rule as an approval item and preserve compatible local wording",
                  "Moving or rewriting existing entries requires its own approved cleanup scope",
                  "in-place updates of affected facts and closure review of the touched passages in the proposed cadence",
                  "Preserve local journal and ownership rules",
                  "preserve the protocol file pending an approved solution"):
        if token not in text:
            problems.append(f"upgrade is missing its preservation contract: {token}")
    if "memory-bank-upgrade" not in repo_rules_text():
        problems.append("AGENTS.md must record the shared upgrade contract")
    return problems


@check("shared skills stop safely and keep one ledger execution owner")
def capability_contract():
    problems = []
    for path in [*SKILLS_DIR.glob("*/SKILL.md"), ROOT / "GOAL.md",
                 ROOT / "template/AGENTS.md", INIT_WRITE_CONTRACT]:
        text = " ".join(path.read_text().split())
        for token in ("verification commands, permissions, or user answers are unavailable",
                      "stop the affected workflow", "infer approval from silence or process exit",
                      "one execution owner", "do not replace milestone acceptance"):
            if token not in text:
                problems.append(f"{path.relative_to(ROOT)}: missing capability contract {token!r}")

    agents_template = " ".join((ROOT / "template/AGENTS.md").read_text().split())
    for token in ("safe parallel ownership", "../<repo>.goal/"):
        if token not in agents_template:
            problems.append(f"template/AGENTS.md: missing Tier 1 opt-in contract {token!r}")

    subagents_ref = " ".join((SKILLS_DIR / "memory-bank-goal/references/subagents.md").read_text().split())
    for token in ("Tier 1: Concurrent Leases", "../<repo>.goal/", "git merge --ff-only"):
        if token not in subagents_ref:
            problems.append(f"memory-bank-goal subagents.md: missing Tier 1 contract {token!r}")

    root_agents = " ".join(repo_rules_text().split())
    for token in ("Tier 1 safe parallel ownership", "../<repo>.goal/", "git merge --ff-only"):
        if token not in root_agents:
            problems.append(f"AGENTS.md: missing Tier 1 rule {token!r}")

    return problems



@check("propose cleanup mode stays owner-approved and Propose-only")
def propose_cleanup_contract():
    problems = []
    skills = ROOT / "skills"
    text = (skills / "memory-bank-propose/SKILL.md").read_text()
    for token in ("--cleanup", "references/cleanup.md",
                  "retire milestones outside approved cleanup mode"):
        if token not in text:
            problems.append(f"memory-bank-propose: missing cleanup routing {token!r}")
    cleanup = skills / "memory-bank-propose/references/cleanup.md"
    if not cleanup.is_file():
        problems.append("memory-bank-propose/references/cleanup.md is missing")
    else:
        problems.extend(
            f"cleanup.md: missing {token!r}" for token in missing_contract_tokens(cleanup.read_text(), (
                "never implements, commits, launches execution, or decides an owner disposition by itself",
                "route to `memory-bank-upgrade`", "No other session is writing the active ledger",
                "## Phase 1 - Inventory (read-only)", "Present one complete approval request",
                "Owner dispositions need an explicit answer that names their items",
                "Never infer one from silence", "Change only rows named in the approval",
                "Never change `[+]`, `[X]`, or `[-]` rows, task text, or counters",
                "Never discard content", "Never rewrite frozen records", "Do not commit",
                "including owner review dispositions", "Never call a milestone stalled from commit age alone",
                "or `[-]` naming the accepted successor row",
                "record `not run` only when no row is `[+]`",
                "Never retire a parent ahead of a required amendment's acceptance",
                "propose how the dependency is reconciled",
                "One approval covers the outline and batches",
                "For selected sections and whole files, an independent read-only reviewer",
                "every batch, including the final batch",
                "Resolve omissions and recheck that batch before the next one",
                "If independent review is unavailable, pause consolidation",
                "75% of the stock index's 4 MiB per-file limit", "segment adoption through Upgrade",
                "map each still-binding rule to a current file and heading",
                "A significant share of active memory devoted to earlier bug fixes (type 2) is a cleanup candidate",
                "prompts a proposal and grants no authority to move text",
                "Split a mixed entry into its assertions", "or a historical record",
                "name the source span and history destination",
                "name the enforcing code and regression test or the current file and heading",
                "Keep an unenforced constraint or judgement active", "Keep uncertain material active for review",
                "Preserve the exact removed wording under the adopted journal rules",
                "reviewer answers current-behavior questions from current files",
                "duplicates BANK_DIR", "already-authorized audit", "no new capture",
                "declare its digest in the history index and append a journal pointer",
                "batch-verification.md", "--working-lines FIRST LAST",
                "Stop once within target")))
    milestone = contract_text(JOURNAL_RULE_FILES[0])
    problems.extend(f"milestone.md: missing consolidation contract {token!r}"
                    for token in missing_contract_tokens(milestone, (
                        "The default journal is one append-only", "owner-accepted durable remote",
                        "recovery depends on retaining the pushed Git history",
                        "Keep the excerpt verbatim if reachability or byte identity cannot be proved",
                        "Keep existing journal bytes and links in place", "strictly below 4 MiB",
                        "keep the source in place", "projected root size",
                        "After explicit adoption, a purely historical section",
                        "verify that search returns a phrase inside the record",
                        "zero-based half-open byte range", "grants no authority",
                        "reads explicitly declared records up to 4 MiB",
                        "opening and closing bytes, signed change and soft budget",
                        "as shared growth", "mark the change unknown", "never blocks closure")))
    for other in ("init", "goal", "next", "reconcile", "upgrade", "archive"):
        if (skills / f"memory-bank-{other}/references/cleanup.md").exists():
            problems.append(f"cleanup.md belongs only to memory-bank-propose, not {other}")
    upgrade = (skills / "memory-bank-upgrade/SKILL.md").read_text()
    problems.extend(f"memory-bank-upgrade: missing {token!r}" for token in missing_contract_tokens(upgrade, (
        "Offer dated literal-span records separately", "declared retirement readers at their pinned versions",
        "intentional version pins, owner-approved protocol hashes and historical approvals")))
    if "Upgrade never cancels rows, waives reviews, retires milestones, or moves records" not in " ".join(upgrade.split()):
        problems.append("memory-bank-upgrade must only report cleanup findings")
    return problems


@check("retirement previews and launch tidying preserve owner decisions")
def retirement_preview_contract():
    bank = "template/tabilet/memory-bank/"
    tech = contract_text(bank + "tech-stack.md")
    standards = re.search(r"^## Verification and testing standards\n(.*?)(?=^## |\Z)", tech, re.M | re.S)
    table = ("### Retirement readers", "| Reader | Pinned version | Read-only preview invocation | "
             "Required or optional |\n|---|---|---|---|")
    problems = []
    if not standards or any(token not in standards[1] for token in table):
        problems.append("tech-stack.md: retirement reader declaration missing from verification standards")
    elif standards[1].split(table[1], 1)[1].startswith("\n|"):
        problems.append("tech-stack.md: stock retirement readers must be empty until the owner declares them")

    draft_rules = (
        "An unapproved draft that no run owns may be refreshed under the plan-update rules or removed when empty",
        "Create a suggestion only for approved goal use with a compatible goal protocol",
    )
    closure_refresh = (
        "`SUGGESTED_UPDATE: auto`",
        "prune the retired milestone's order entry, status-map entry and exclusive grants",
        "prepared successor", "Verify the old hash, record the new hash in trusted session state",
        "verify the installed bytes",
    )
    requirements = {
        bank + "milestone.md": (
            "For every ordinary or cleanup retirement, including each amendment and option",
            "their bundled retirement validator as part of this preview",
            "A required checker must accept the final bytes before removing active sources",
            "No retirement readers declared", "Never infer readers, pins or requirements",
            "verify the installed pin", "including its index projection if used",
            "offline and read-only under the project's existing local verification authority",
            "needs network access, credentials, elevated privileges or a live database, skip it and report `unverified`",
            "a blocker or a different projected value counts as `rejected`",
            "`accepted`, `rejected`", "`unverified`", "A required reader must accept",
            "An optional gap needs an explicit owner exception naming the reader, affected record and consequence",
            "validate the exact final bytes before publishing", "Repeat affected previews",
            "Leave an active checksum-approved `suggested.txt` byte-identical",
            "Outside an authorized refresh, leave stale entries for the next checksum proposal",
            *draft_rules, *closure_refresh,
        ),
        bank + "status-M01.md": ("Record grant consumption and owner withdrawal here", "check these notes"),
        "skills/memory-bank-goal/SKILL.md": ("Keep the active launch byte-identical, including comments",
                                            "Outside an authorized refresh, leave tidying to the next checksum proposal",
                                            "references/retirement-validation.md",
                                            "absolute checker path and its SHA-256",
                                            *closure_refresh),
        f"skills/memory-bank-goal/{RETIREMENT_VALIDATION_REF}": (
            "python3 -I -B", ' --index "<candidate-index-path>"',
            "Require exit status zero", "Never edit, bypass or substitute the checker",
            "rejects every reader error", "recorded review limit approval is ambiguous or unsupported",
            "All other blockers stop retirement",
            "When this warning appears, confirm that `Review limit approval` names the "
            "actual human approval and the same ceiling as `Review limit`.",
            "Confirm that nothing later in the retained status negates, conditions, or withdraws that approval.",
            "If either check fails or cannot be confirmed, hold retirement and ask the owner.",
            "Never reword approval evidence to clear the warning.",
            "hold the affected retirement and its dependants", "Keep the active sources",
            "--expect-sha256", 'git show ":<repository-relative-history-path>"',
            "Require both the Git read and the checker to succeed",
            "Keep each active source until every record required for its retirement passes",
        ),
        "skills/memory-bank-init/references/write-contract.md": (*draft_rules, *closure_refresh),
        "skills/memory-bank-next/SKILL.md": ("references/retirement-validation.md",),
        "skills/memory-bank-next/references/interactive-controls.md": (
            "withdrawal in the owning status", "Keep the launch byte-identical, including comments"),
        "skills/memory-bank-propose/references/plan-update.md": (
            "old/new raw SHA-256", "If partial selection changes the bytes, show the revised diff and obtain matching approval",
            "Outside an authorized refresh, leave tidying to the next checksum proposal", *closure_refresh),
        "skills/memory-bank-propose/references/cleanup.md": (
            "[retirement validation](retirement-validation.md)",
            "retired IDs in its order, status map, impacts and grants",
            "Report ambiguous matches, shared grants still in use, and denials for retention",
            "before asking for the numbered items", "After partial selection, recompute the diff and proposed hash",
            "before replacing the file if the selected bytes differ from those approved",
            "before changing active files or publishing history"),
        "skills/memory-bank-upgrade/SKILL.md": ("never populate it by discovery",),
        "harness/prompts/tackle-next-memory-bank-todo.md": ("Retain the active sources if the preview holds retirement",),
    }
    for path, tokens in requirements.items():
        problems.extend(f"{path}: missing retirement/launch safeguard {token!r}"
                        for token in missing_contract_tokens(contract_text(path), tokens))
    # The former unconditional closure step conflicts even if the newer guard is also present.
    for path, old_step in (
        (bank + "milestone.md", "Refresh an existing disposable goal suggestion to contain only remaining active work"),
        ("skills/memory-bank-init/references/write-contract.md", "Refresh existing disposable goal input for remaining active work"),
    ):
        if normalized_contract_text(old_step) in normalized_contract_text(contract_text(path)):
            problems.append(f"{path}: retirement alone would rewrite the approved launch")
    return problems


@check("propose shares focused references and preserves planning boundaries")
def propose_contract():
    problems = []
    for name, pairs in (
        ("discovery.md", ("init", "propose")),
        ("plan-update.md", ("propose", "reconcile")),
        ("testing-profiles.md", ("init", "propose", "reconcile")),
    ):
        paths = [SKILLS_DIR / f"memory-bank-{part}" / "references" / name for part in pairs]
        if not all(path.is_file() for path in paths):
            problems.append(f"missing bundle-local {name} in {pairs}")
        elif any(path.read_bytes() != paths[0].read_bytes() for path in paths[1:]):
            problems.append(f"bundle-local {name} copies differ")
        for part in pairs:
            skill = SKILLS_DIR / f"memory-bank-{part}" / "SKILL.md"
            if skill.is_file() and f"references/{name}" not in skill.read_text():
                problems.append(f"{skill.relative_to(ROOT)} does not route to {name}")
    discovery = SKILLS_DIR / "memory-bank-init/references/discovery.md"
    if discovery.is_file():
        words = discovery.read_text()
        for token in ("in parallel", "❓ Q1", "➡️", "numbered frontier round"):
            if token not in words:
                problems.append(f"shared discovery reference lacks {token!r}")
    if not PROPOSE_SKILL.is_file():
        return problems + ["memory-bank-propose/SKILL.md is missing"]
    text = PROPOSE_SKILL.read_text()
    for token in ("<requested outcome or candidate direction>", "all-retired", "memory-bank-init",
                  "candidate", "duplicate", "pending", "complete approval request",
                  "Immediately before writing", "revised approval", "Do not commit",
                  "not been implemented", "references/discovery.md", "references/plan-update.md"):
        if token not in text:
            problems.append(f"memory-bank-propose: missing {token!r}")
    milestone = (ROOT / "template/tabilet/memory-bank/milestone.md").read_text()
    if "## Requested changes after initialization" not in milestone:
        problems.append("template milestone lacks requested-change procedure")
    if "memory-bank-propose" not in repo_rules_text():
        problems.append("AGENTS.md lacks Propose boundary")
    plan_update = (SKILLS_DIR / "memory-bank-propose/references/plan-update.md").read_text()
    for token in ("never prune downstream impacts to force parallel safety", "parallel-safe defaults to no"):
        if token not in normalized_contract_text(plan_update):
            problems.append(f"plan-update.md: missing {token!r}")
    return problems


@check("optional stages preserve one-stage and executable-ledger boundaries")
def stage_contract():
    problems = []
    references = [SKILLS_DIR / f"memory-bank-{name}/references/stages.md"
                  for name in ("init", "propose")]
    if not all(path.is_file() for path in references):
        return ["Init and Propose need complete bundle-local stage references"]
    if references[0].read_bytes() != references[1].read_bytes():
        problems.append("Init and Propose stage references differ")
    source = references[0].read_text()
    for token in ("one implicit stage", "STG-01", "tentative name",
                  "future stage ideas have none", "stage label alone never defers",
                  "A stage carries no checks of its own", "includes a scope pass",
                  "depends on every other milestone in the stage", "if a later milestone joins the stage",
                  "never narrows an existing acceptance line"):
        if token not in source:
            problems.append(f"stage reference lacks {token!r}")
    if (ROOT / "template/tabilet/stages.md").exists():
        problems.append("the default template must not create optional stages")
    for path in (INIT_SKILL, PROPOSE_SKILL):
        if "references/stages.md" not in path.read_text():
            problems.append(f"{path.relative_to(ROOT)} does not load its stage contract")
    init = INIT_SKILL.read_text()
    propose = PROPOSE_SKILL.read_text()
    if "do not grill the user" not in init or "current stage" not in init:
        problems.append("Init must accept preliminary later stages")
    for token in ("--stages", "--stage STG-01", "untouched pending", "`[X]`"):
        if token not in propose:
            problems.append(f"Propose lacks stage selector or approved rescope {token!r}")
    index = (ROOT / "harness/tabilet_index.py").read_text()
    if "'tabilet/stages.md':'stages'" not in index or "if kind == 'stages':" not in index:
        problems.append("SQLite source inventory must index stages without execution edges")
    if "tabilet/stages.md" not in repo_rules_text():
        problems.append("repository policy lacks the optional stage rule")
    return problems

@check("planning contracts load before proposals and optional goal help stays bundled")
def skill_resource_contract():
    problems = []
    for name, reference in (("archive", "write-contract.md"), ("init", "write-contract.md"),
                            ("propose", "plan-update.md"), ("reconcile", "write-contract.md")):
        bundle = SKILLS_DIR / f"memory-bank-{name}"
        skill = (bundle / "SKILL.md").read_text()
        proposal = skill.split("## Phase 2 - Propose", 1)[-1].split("## Phase 3 - Write", 1)[0]
        if f"references/{reference}" not in proposal:
            problems.append(f"{bundle.name}: proposal must load its planning contract")
        contract = " ".join((bundle / "references" / reference).read_text().split())
        if "Read this reference only after" in contract:
            problems.append(f"{bundle.name}: reference incorrectly gates inspection on approval")
        if "writes only after the user approves the complete proposal" not in contract:
            problems.append(f"{bundle.name}: contract must gate writes on proposal approval")
    goal = SKILLS_DIR / "memory-bank-goal"
    if "references/runtime-help.md" not in (goal / "SKILL.md").read_text():
        problems.append("goal launcher must route to its bundled optional runtime help")
    if not (goal / "references/runtime-help.md").is_file():
        problems.append("goal runtime help is missing from its standalone bundle")
    if "references/subagents.md" not in (goal / "SKILL.md").read_text():
        problems.append("goal launcher must route to its bundled subagent execution reference")
    if not (goal / "references/subagents.md").is_file():
        problems.append("goal subagent reference is missing from its standalone bundle")
    return problems


@check("DSH tests pin runtime components outside the portable payload")
def dsh_contract():
    import json

    problems = []
    directory = ROOT / "tests/dsh"
    manifest = json.loads((directory / "package.json").read_text())
    lock = json.loads((directory / "package-lock.json").read_text())
    if manifest.get("private") is not True:
        problems.append("DSH compatibility package must remain private")
    if manifest["dependencies"] != lock["packages"][""]["dependencies"]:
        problems.append("DSH manifest dependencies differ from lockfile")
    if manifest["scripts"] != {"test": "node --test compatibility.test.mjs"}:
        problems.append("DSH automatic test command must remain credential-free")
    for path, package in lock["packages"].items():
        name = path.rsplit("node_modules/", 1)[-1]
        if re.fullmatch(r"@deepseek-ai/dsh(?:-[a-z0-9-]+)?", name):
            if package["version"] != "0.1.5-rc.1" or manifest["overrides"].get(name) != "0.1.5-rc.1":
                problems.append(f"DSH component is not pinned to the tested version: {name}")
        if path and (not package.get("integrity") or not package.get("resolved", "").startswith("https://registry.npmjs.org/")):
            problems.append(f"DSH dependency lacks a registry integrity lock: {path}")
    for path in (ROOT / "template", ROOT / "skills", ROOT / "harness"):
        if list(path.rglob("node_modules")) or list(path.rglob("package-lock.json")):
            problems.append(f"Node compatibility dependencies leaked into payload: {path.name}")
    workflow = (ROOT / ".github/workflows/dsh.yml").read_text()
    for command in ("node-version: 24.14.1", "npm ci --prefix tests/dsh --ignore-scripts",
                    "npm test --prefix tests/dsh"):
        if command not in workflow:
            problems.append(f"DSH CI missing {command}")
    if "secrets." in workflow:
        problems.append("DSH compatibility CI must not receive paid-provider secrets")
    public = [ROOT / "README.md", ROOT / "docs/TUTORIAL.md", ROOT / "docs/USE_CASES.md",
              ROOT / "docs/EXECUTION.md", ROOT / "docs/MODEL_EVAL.md", *medium_articles()]
    for path in public:
        if "DSH.md" not in path.read_text():
            problems.append(f"{path.relative_to(ROOT)}: missing maintained DSH guide link")
    return problems


@check("SQLite explorer browser suite is isolated and available")
def sqlite_browser_suite():
    problems = []
    browser = ROOT / "tests/browser"
    required = (browser / "package.json", browser / "package-lock.json",
                browser / "explorer.spec.mjs", ROOT / ".github/workflows/explorer-browser.yml")
    for path in required:
        if not path.is_file():
            problems.append(f"missing {path.relative_to(ROOT)}")
    if (browser / "package.json").is_file():
        package = json.loads((browser / "package.json").read_text())
        if package.get("scripts", {}).get("test") != "playwright test":
            problems.append("tests/browser/package.json: test script must run Playwright")
        if not package.get("devDependencies", {}).get("@playwright/test"):
            problems.append("tests/browser/package.json: @playwright/test must be pinned")
    workflow_path = ROOT / ".github/workflows/explorer-browser.yml"
    if workflow_path.is_file():
        workflow = workflow_path.read_text()
        for command in ("npm ci --prefix tests/browser --ignore-scripts",
                        "unittest discover -s tests -p 'test_sqlite_*.py'",
                        "node --test tests/explorer_browser.test.mjs",
                        "playwright install --with-deps chromium", "npm test --prefix tests/browser"):
            if command not in workflow:
                problems.append(f"{workflow_path.relative_to(ROOT)}: missing {command!r}")
    return problems


# --------------------------------------------------------------------------
# 5. Ideas adopted in v2.12.0: each rule has one authoritative home, and the
#    always-loaded template AGENTS.md stays a set of pointers.
# --------------------------------------------------------------------------
V212_CONTRACTS = {
    "AGENTS.md": ("`GOAL_IDENTITY`", "addendum, never a replacement protocol", "`GOAL_PROTOCOL: <path>`",
                  "A leftover lease worktree is removed only after recorded successful closure",
                  "Out of scope register"),
    "skills/memory-bank-goal/references/subagents.md": (
        "**Acceptance & Scope**", "Resume Cleanup Sweep", "Briefs point to those notes",
        "pins the milestone's base commit"),
    "skills/memory-bank-goal/SKILL.md": ("Protocol Resolution And Identity", "GOAL_IDENTITY",
                                         "`goal-protocol.json`", "never a\nreplacement protocol"),
    "skills/memory-bank-init/SKILL.md": ("expand–contract", "rules **out of scope**"),
    "skills/memory-bank-propose/references/plan-update.md": ("expand–contract", "Out of scope register",
                                                             "`GOAL_IDENTITY`"),
    "skills/memory-bank-reconcile/references/plan-update.md": ("expand–contract", "Out of scope register",
                                                               "`GOAL_IDENTITY`"),
    "skills/memory-bank-reconcile/references/write-contract.md": ("Out of scope register",
                                                                  "GOAL_IDENTITY:"),
    "skills/memory-bank-upgrade/SKILL.md": ("goal-protocol.json", "Out of scope register"),
    "skills/memory-bank-next/SKILL.md": ("goes red", "environment retro"),
    "template/tabilet/memory-bank/milestone.md": (
        "## Out of scope", "environment retro", "mechanical one that a linter, test, or CI check could",
        "Review acceptance fidelity separately", "Pin the milestone's base commit",
        "bundled with the skills is one optional protocol"),
    "template/tabilet/memory-bank/lessons.md": ("could catch it. If so, propose the check",),
    "template/AGENTS.md": ("#standing-corrective-planning", "#authorization-requirements",
                           "optional `tabilet/GOAL.md` is this project's addendum"),
}
TEMPLATE_AGENTS_MAX_LINES = 215


AGENTS_SIZE_CONTRACTS = {
    "AGENTS.md": ("[docs/MAINTAINING.md](docs/MAINTAINING.md)",
                  "Read that file in full before changing anything other than `README.md`.",
                  "Keep this file and `template/AGENTS.md` each under 28 KiB",
                  "Never append dated progress or release paragraphs here"),
    "docs/MAINTAINING.md": ("[AGENTS.md](../AGENTS.md)", "## Architecture",
                            "## Documentation Language", "## Payload Contract Rules"),
    "template/AGENTS.md": ("`project_doc_max_bytes`", "keep it under 28 KiB with these sections first",
                           "Closure never appends to this file"),
    "template/tabilet/memory-bank/milestone.md": (
        "`AGENTS.md` is not a progress log", "replacing the affected text"),
    "skills/memory-bank-next/SKILL.md": ("Never append progress to `AGENTS.md`",),
    "skills/memory-bank-goal/SKILL.md": ("Closure never appends progress paragraphs to `AGENTS.md`",),
    "skills/memory-bank-init/references/write-contract.md": (
        "Keep it under 28 KiB with those sections first", "never below accumulated history"),
    "skills/memory-bank-upgrade/SKILL.md": (
        "offer a one-time restructure", "individually approvable",
        "Never restructure automatically", "never move text out of frozen records"),
    "README.md": ("`project_doc_max_bytes`",),
}


@check("AGENTS.md files fit host instruction budgets and closure never appends to them")
def agents_size_contract():
    """Some hosts load only the first 32 KiB of project instructions."""
    problems = []
    for relative in ("AGENTS.md", "template/AGENTS.md"):
        path = ROOT / relative
        if path.is_file() and (size := len(path.read_bytes())) >= AGENTS_MAX_BYTES:
            problems.append(f"{relative}: {size} bytes exceeds {AGENTS_MAX_BYTES - 1}; "
                            "move detail to docs/MAINTAINING.md or history")
    for relative, tokens in AGENTS_SIZE_CONTRACTS.items():
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"missing {relative}")
            continue
        for token in missing_contract_tokens(path.read_text(), tokens):
            problems.append(f"{relative}: missing AGENTS.md size or closure rule {token!r}")
    return problems


@check("v2.12 rules keep one authoritative home and a small template AGENTS.md")
def v212_contract():
    problems = []
    for relative, tokens in V212_CONTRACTS.items():
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"{relative}: missing v2.12 contract file")
            continue
        text = contract_text(relative)
        for token in missing_contract_tokens(text, tokens):
            problems.append(f"{relative}: missing v2.12 contract {token!r}")
    agents = (ROOT / "template" / "AGENTS.md").read_text()
    if len(agents.splitlines()) > TEMPLATE_AGENTS_MAX_LINES:
        problems.append(f"template/AGENTS.md exceeds {TEMPLATE_AGENTS_MAX_LINES} lines; "
                        "keep policy in its authoritative document and point to it")
    for restated in ("`[+]` approve", "`SCOPE_POLICY: workspace-contained`", "Light profiles default"):
        if restated in agents:
            problems.append(f"template/AGENTS.md restates policy owned elsewhere: {restated!r}")
    return problems


# These guards verify the shipped instruction contracts, not an agent's runtime
# compliance. Reject contradictory operative prose even if required guidance is
# also present elsewhere in the document.
V213_CONTRACTS = {
    "AGENTS.md": ("inspect ignored artifacts", "`MODEL_POLICY` is opt-in",
                  "Launch refresh preserves explicit `GOAL_PROTOCOL`",
                  "no provider or model is required", "Effort is optional", "`host-default`",
                  "bounded verification-attempt gate per stage",
                  "Replacement coverage", "Acceptance readiness",
                  "standing revision envelope", "is defined only in `GOAL.md`",
                  "never covers `sudo`, `ssh`, live browser, or push grants",
                  "treats `/tmp` as outside the workspace unless listed"),
    "GOAL.md": ("Evidence-preserving cleanup gate (ordinary closure and resume)",
                "Inspect ignored artifacts as well as tracked and untracked",
                "verify their content hashes", "Never rewrite frozen records",
                "selected-protocol sha256:<hash>", "For a legacy paused goal",
                "changed or uncertain identity requires human approval",
                "Preserve grants, denials, persisted review counters, attempt usage",
                "## Optional Model Policy", "Omission preserves the host's existing model settings",
                "no provider or model is required", "`reasoning_effort` is optional",
                "fresh read-only reviewers for each iteration", "review fixes return to `DEFAULT`",
                "pause affected work and dependents", "instruction-level policy",
                "An empty implementation diff does not bypass acceptance review",
                "Reproduce only when safely possible within current authority and budget",
                "permitted_revisions", "fixed_boundary", "additional_invocations",
                "### Standing revision envelope", "The envelope never covers `sudo`, `ssh`, live `browser`",
                "the system temporary directory (`/tmp`, `$TMPDIR`)", "A preset never writes a budget above"),
    "skills/memory-bank-goal/SKILL.md": ("references/model-policy.md", "Preserve explicit `GOAL_PROTOCOL`"),
    "skills/memory-bank-goal/references/subagents.md": (
        "full resolved `MODEL_POLICY`", "no mutation authority",
        "combine them or run batches", "Inspect ignored artifacts",
        "Never rewrite frozen records", "Only verified disposable artifacts",
        "standing revision envelope lets an effective unprivileged local",
        "asks the owner to reserve each attempt from the persisted budget"),
    "skills/memory-bank-next/SKILL.md": (
        "Identify missing final-acceptance inputs, capabilities and authority early",
        "preserve meaningful success and failure coverage for retained behavior through its successor",
        "Distinguish executed behavior, mocks, compile-only checks and deferred integration proof",
        "follow the project's verification-attempt gate"),
    "harness/prompts/tackle-next-memory-bank-todo.md": (
        "Identify missing final-acceptance inputs, capabilities and authority early",
        "preserve meaningful success and failure coverage for retained behavior through its successor",
        "Distinguish executed behavior, mocks, compile-only checks and deferred integration proof",
        "follow the project's verification-attempt gate"),
    "skills/memory-bank-next/references/interactive-controls.md": (
        "[model policy](model-policy.md)", "Omission preserves host settings"),
    "skills/memory-bank-init/references/write-contract.md": (
        "selected governing protocol is available and compatible",
        "Preserve an explicit `GOAL_PROTOCOL`", "actual bytes",
        "Include `MODEL_POLICY` only when requested",
        "enable the goal protocol's standing revision envelope",
        "schema in `GOAL.md`", "grant without a `standing` block"),
    "skills/memory-bank-init/references/testing-profiles.md": (
        "keep implementation and focused verification together",
        "consolidate related work and reuse still-valid verification",
        "Preserve mandatory reviews, acceptance coverage, grant budgets and class R attempt records",
        "## Finding what changed", "Most test runners do not cache results",
        "Keep flags identical for equivalent row and full runs", "a different `-timeout` misses the cache",
        "behind a build tag, so `./...` leaves them out", "add `-v` from the first run",
        "`go list -race -deps -test`", "An explicit `-tags` replaces any tags set in `GOFLAGS`",
        "project tags plus due, authorized suite tags",
        "At stage close include all required variants, even deferred ones",
        "tests only the crate it names", "the last state that passed",
        "Do not use `-short` to select the fast suite", "Use `-count=1` for fresh groups",
        "excludes third-party\n  modules only",
        "recheck the build and the saving after each toolchain update",
        "## Instrumentation scope defaults", "Only the Go row has been measured",
        "| C/C++ TSan | No exclusion |", "| C/C++ MSan | No exclusion |",
        "| Rust sanitizers | No exclusion |", "**A project's own option.**",
        "says so as a warning", "**Filling the field.**", "Fill it only in a new launch proposal", "the field is `none`",
        "say when it is unmeasured in this\nproject", "including an unapproved draft"),
    "skills/memory-bank-propose/references/plan-update.md": (
        "selected governing protocol is available and compatible",
        "Preserve explicit `GOAL_PROTOCOL` selection and its actual path/hash",
        "A protocol switch requires explicit approval",
        "Preserve explicit `MODEL_POLICY`", "A package-local `tabilet/GOAL.md` is optional",
        "A broad mechanical rename that is safely atomic",
        "enable the goal protocol's standing revision envelope",
        "schema in `GOAL.md`", "grant without a `standing` block"),
    "skills/memory-bank-reconcile/references/plan-update.md": (
        "selected governing protocol is available and compatible",
        "Preserve explicit `GOAL_PROTOCOL` selection and its actual path/hash",
        "A protocol switch requires explicit approval", "Preserve explicit `MODEL_POLICY`",
        "enable the goal protocol's standing revision envelope",
        "schema in `GOAL.md`", "grant without a `standing` block"),
    "skills/memory-bank-reconcile/references/write-contract.md": (
        "selected governing protocol is available and compatible",
        "preserve explicit `GOAL_PROTOCOL` and `MODEL_POLICY`",
        "never substitute stock identity", "preserve existing input pending resolution",
        "enable the goal protocol's standing",
        "revision envelope for unprivileged workspace-local verification",
        "without a `standing` block"),
    "skills/memory-bank-reconcile/SKILL.md": (
        "Resolve explicit `GOAL_PROTOCOL` before classifying",
        "preserve its role and actual path/hash", "do not apply it again as an addendum"),
    "skills/memory-bank-upgrade/SKILL.md": (
        "Preserve explicit `GOAL_PROTOCOL` selection and its actual path/hash",
        "Preserve explicit `MODEL_POLICY`", "previously approved protocol path/hash",
        "Preserve grants, denials, review counters, attempt usage and operational limits",
        "Preserve a file selected as the alternative full protocol",
        "optional grant `standing` revision envelope"),
    "template/tabilet/memory-bank/milestone.md": (
        "An empty implementation diff still needs acceptance review",
        "run batches within host capacity", "fresh read-only whole-milestone reviewers",
        "Reproduce only when safely possible within current authority and budget",
        "Required acceptance evidence and verification gates still apply",
        "goal protocol's standing revision envelope covers it",
        "never `sudo`, `ssh`, live browser,"),
    "template/tabilet/memory-bank/tech-stack.md": (
        "- **Replacement coverage**:", "- **Acceptance readiness**:"),
    "docs/goal.md": ("## Optional model policy", "For a legacy paused goal",
                     "Diagnose cheaply when safe", "missing required proof pauses acceptance",
                     "standing-revision-envelope",
                     "attempt budget is reserved and persisted by the goal"),
    "docs/zh/goal.md": ("{#optional-model-policy}",),
    "docs/subagents.md": ("including uncommitted work", "inspect ignored artifacts"),
    "docs/zh/subagents.md": ("{#model-policy-and-retained-lease-evidence}",),
}

V213_FORBIDDEN = (
    (r"only when goal use is approved and the bundled (?:goal )?protocol is available",
     "bundled-only prerequisite discards alternative protocols"),
    (r"read an existing `tabilet/GOAL\.md` only to classify it as a project addendum",
     "unconditional addendum classification discards an explicitly selected protocol"),
    (r"- reproduce and fix failures first in the cheapest environment",
     "unconditional reproduction requirement in the verification-attempt gate"),
    (r"refresh\b.{0,800}\bonly for an approved compatible `tabilet/GOAL\.md`",
     "obsolete package-local protocol prerequisite"),
    (r"always (?:use|name|select) (?:the )?(?:bundled )?(?:memory-bank )?stock (?:goal )?protocol",
     "unconditional stock selection discards alternative protocols"),
    (r"confirm\w* the (?:implementation )?diff is non-empty",
     "non-empty diff prerequisite excludes acceptance-only review"),
    (r"a wide refactor\b[^.]*\bcannot land as one green (?:row|slice)",
     "unconditional expand-contract requirement"),
    (r"(?:always|must) reproduce the (?:reported )?(?:symptom|defect) before (?:any )?fix",
     "unconditional reproduction requirement"),
    (r"if (?:the )?(?:model|effort|reviewer) is unavailable, (?:silently )?(?:continue|fall back)",
     "silent model-policy fallback"),
    (r"reviewers (?:may|must|should) (?:write|update|edit) (?:the )?(?:status|ledger)",
     "reviewer mutation authority"),
    (r"start each (?:fresh|new) reviewer with (?:the )?review counter (?:at|set to) 1",
     "review counter reset on reviewer replacement"),
)

# Required tokens and forbidden prose have different coverage needs. Sources
# without a token table must still be checked by the registered top-level guard.
V213_GUARD_SOURCES = tuple(dict.fromkeys((*V213_CONTRACTS,
    "skills/memory-bank-init/SKILL.md",
    "skills/memory-bank-goal/SKILL.md",
    "skills/memory-bank-next/SKILL.md",
    "skills/memory-bank-goal/references/subagents.md",
    "harness/prompts/tackle-next-memory-bank-todo.md",
)))


def v213_text_problems(relative: str, text: str) -> list[str]:
    """Documentation lint only; never resolve goals, grants or model dispatch."""
    problems = [f"{relative}: missing v2.13 contract {token!r}"
                for token in missing_contract_tokens(text, V213_CONTRACTS.get(relative, ()))]
    operative = " ".join(prose(text).split())
    for pattern, message in V213_FORBIDDEN:
        if re.search(pattern, operative, re.I):
            problems.append(f"{relative}: {message}")
    return problems


def model_policy_example_problems(text: str) -> list[str]:
    """Lint documentation examples for complete roles, without a model allowlist.

    This is not a YAML request parser or runtime capability check. Model names
    and optional effort values belong to the user and host, not this checker.
    """
    blocks = [block for block in fenced_blocks(text)
              if re.search(r"(?m)^MODEL_POLICY:\s*$", block)]
    if not blocks:
        return ["missing MODEL_POLICY example"]
    problems = []
    for block in blocks:
        for role in ("DEFAULT", "WHOLE_MILESTONE_REVIEW"):
            fields = yaml_block(block, role)
            models = [match.group(1).strip().strip("\"'") for line in fields
                      if (match := re.fullmatch(r"\s+model:\s*(.*?)\s*", line))]
            if len(models) != 1 or not models[0]:
                problems.append(f"{role}: exactly one nonempty user-selected model is required")
            efforts = [match.group(1).strip().strip("\"'") for line in fields
                       if (match := re.fullmatch(r"\s+reasoning_effort:\s*(.*?)\s*", line))]
            if len(efforts) > 1 or any(not effort for effort in efforts):
                problems.append(f"{role}: optional effort must be nonempty and unambiguous")
    return problems


@check("v2.13 remediation and opt-in model policy preserve evidence and selection")
def v213_contract():
    problems = []
    for relative in V213_GUARD_SOURCES:
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"missing {relative}")
        else:
            problems.extend(v213_text_problems(relative, contract_text(relative)))
    # Inspect the embedded instruction, not Python strings/comments unrelated
    # to task execution. Parity alone cannot reject a contradiction in both copies.
    tree = ast.parse((ROOT / "harness/tackle-memory-bank-api-loop").read_text())
    embedded = next(ast.literal_eval(node.value) for node in tree.body
                    if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "EMBEDDED_TASK"
                            for target in node.targets))
    problems.extend(v213_text_problems("harness/tackle-memory-bank-api-loop:EMBEDDED_TASK", embedded))
    copies = [ROOT / f"skills/memory-bank-{name}/references/model-policy.md"
              for name in ("goal", "next")]
    if any(not path.is_file() for path in copies):
        problems.append("Goal/Next must each bundle references/model-policy.md")
    else:
        if copies[0].read_bytes() != copies[1].read_bytes():
            problems.append("Goal/Next model-policy references differ")
        for path in copies:
            text = path.read_text()
            relative = str(path.relative_to(ROOT))
            problems.extend(v213_text_problems(relative, text))
            flat = " ".join(text.split())
            for token in ("Omission preserves the host's existing model settings",
                          "Missing role models or conflicting policies need clarification",
                          "no provider or model is required", "`reasoning_effort` is optional",
                          "Record omitted effort as `host-default`",
                          "pause affected work and dependents", "Never silently fall back",
                          "no mutation authority", "sole ledger writer", "approved review-limit stop",
                          "including uncommitted work", "An empty implementation diff",
                          "A changed policy needs explicit human approval"):
                if token not in flat:
                    problems.append(f"{relative}: missing model-policy guidance {token!r}")
            problems.extend(f"{relative}: {problem}" for problem in model_policy_example_problems(text))
    problems.extend(f"GOAL.md: {problem}" for problem in
                    model_policy_example_problems((ROOT / "GOAL.md").read_text()))
    for block in fenced_blocks((ROOT / "docs/DSH.md").read_text()):
        if 'cp -R "$MEMORY_BANK_CHECKOUT/skills/$bundle"' in block:
            if 'test -f "$MEMORY_BANK_CHECKOUT/skills/$bundle/references/model-policy.md"' not in block:
                problems.append("docs/DSH.md: install/update preflight omits model-policy.md")
    for relative in ("harness/prompts/tackle-next-memory-bank-todo.md", "harness/tackle-memory-bank-api-loop"):
        if "MODEL_POLICY" in contract_text(relative):
            problems.append(f"{relative}: interactive model policy leaked into Python API payload")
    return problems


# --------------------------------------------------------------------------
# 3c. Stock test policy and convergent review gate (v2.17). The policy file is
#     stock payload; the review gate lives in GOAL.md and milestone.md. Stale
#     full-sweep prose is rejected everywhere except two bounded paragraphs.
# --------------------------------------------------------------------------
REVIEW_PROSE_EXEMPT_LEADS = (
    "When the project's own severity definitions make P2 blocking",
    "The optional `tabilet` controller applies its own deterministic gate",
)

STALE_REVIEW_PROSE = (
    r"after every P1, P2, or higher-severity fix",
    r"examine the same full milestone diff",
    r"Review the whole milestone through these lenses",
    r"If P1 or P2 findings exist",
    r"reviews the whole milestone again, not only the latest patch",
    r"P1/P2-or-higher findings remain attached",
    r"fix every P1, P2, and higher-severity finding",
    r"replace its next full review",
    r"If the pass finds no blocking\s+finding, the gate passes",
    r"and review the full milestone diff for correctness",
)

TEST_POLICY_FILE = "template/tabilet/memory-bank/test-policy.md"


# Verify each rule in the section a standalone caller reads. Existing byte
# parity checks cover the other copies of the profiles, plans and template.
PREFLIGHT_START = "<!-- BEGIN SHARED verification-environment-preflight -->"
PREFLIGHT_END = "<!-- END SHARED verification-environment-preflight -->"
TEST_PROFILES = "skills/memory-bank-init/references/testing-profiles.md"
VERIFICATION_SECTIONS = {
    (TEST_POLICY_FILE, "# Test policy", "## Three checks"): (
        "The numbers here are defaults that `tech-stack.md` may override",),
    (TEST_POLICY_FILE, "- **Use native discovery**", "- **With a result cache**"): (
        "Record approved reuse scope in `tech-stack.md`",
        "Never replace discovery with a manual list or keep a result ledger",
        "- Fresh tests may reuse permitted builds. Preserve required cold builds at every tier, including stage close"),
    (TEST_POLICY_FILE, "## Three checks", "## Slow suites"): (
        "Use native discovery** for each build, option set and tier", "Cover each selected unit once",
        "Build-only units keep build and static checks but earn no test credit",
        "run new, unqualified or uncertain units fresh whenever their check runs",
        "Reassess affected units when inputs or coverage change",
        "Keep tests with hidden inputs fresh even on a hit", "Check direct and transitive inputs",
        "external files, processes, environment, identity, permissions and time",
        "New reuse needs owner approval and an authorized isolated comparison",
        "an unchanged hit", "immediate rerun after a benign tracked change the test observes",
        "an unaffected cached control", "net wall-time saving worth the cost. Otherwise stay fresh",
        "without cached results or `INSTRUMENTATION_SCOPE` exclusions"),
    (TEST_POLICY_FILE, "## Slow suites", "## Writing tests"): (
        "Default to every milestone", "Full races cover every unit that can reach concurrent code",
        "only with explicit Slow list adoption and an approved milestone owning **Stage completion**",
        "Otherwise keep prior coverage", "Honor all watches and acceptance",
        "record scope and reasons in verification", "Reassess the reviewed change and fixes",
        "Run races on affected units and consumers for plausible changes to shared access, synchronization, "
        "ordering, lifetimes or cancellation", "Reachability alone is insufficient",
        "Race fixes require a fresh instrumented regression",
        "No routine races without plausible impact", "Run full races early for independent releases or explicit full gates",
        "Otherwise investigate first. Uncertainty alone never suffices",
        "only within authority after documenting the concrete risk, downstream work it blocks and why targeted races cannot resolve it",
        "Pause unsafe work",
        "**Stage completion** runs full races fresh without exclusions across all required variants, even those never run",
        "Group compatible units within approved failure stops",
        "only for measured memory or timing needs or approved constraints",
        "When a suite's time doubles, record a finding, not a failure"),
    (TEST_POLICY_FILE, "## Reviewing against this policy", "## Project specifics"): (
        "affected changes flag duplicated test methods", "unapproved serial or freshness rules",
        "unqualified reuse, launcher drift and unreported doubling of suite time", "Respect approved exceptions"),
    ("template/tabilet/memory-bank/tech-stack.md", "- **Result cache**", "- **Stage qualification**"): (
        "Native discovery by build, options and tier", "With no result cache give the command for changed units and dependents",
        "bypass option and qualified scope, approval and evidence", "No qualification experiment is needed to run fresh",
        "unqualified remainder fresh, including new tests and hidden inputs", "preserve approved exceptions and failure stops",
        "**Build cache**", "Build reuse grants no test credit"),
    (TEST_PROFILES, "## Finding what changed", "## Language-specific fixtures"): (
        "Under the stock policy", "Default to fresh execution", "Keep units with hidden inputs fresh",
        "unrelated control stays cached", "worthwhile net wall-time saving and owner approval",
        "Recheck affected units when inputs, options, tools or launchers change"),
    (TEST_PROFILES, "- `golight`:", "- `rustlight`:"): (
        "Both commands silently skip packages behind other tags",
        "When races are due", "apply the adopted scope", "Give both the same `-tags=<tags>` per variant",
        "`go test -timeout=<limit>` per compatible group of fast packages",
        "Adding `-v` later cannot recover earlier skip evidence and can prevent reuse of a cached pass",
        "Partition each selection, including race, by compatible flags, deadlines and freshness",
        "groups cover exactly the selected packages once", "Preserve ordered failure stops",
        "Use `-count=1` for fresh groups, including unqualified tests and all stage completion runs",
        "A disposable `GOCACHE` loses builds", "persistent build reuse separately with tests kept fresh",
        "Compare inherited `GOFLAGS`", "Keep flags identical for equivalent row and full runs"),
    ("skills/memory-bank-upgrade/SKILL.md", "Offer the stock test policy", "Guarantee levels never count"): (
        "never as an automatic migration", "`AGENTS.md` and linked guides", "declared policy, `tech-stack.md`",
        "milestones, status guidance and launch references", "build entry points and nested scripts",
        "apply their environment preflight to equivalent checks", "Treat unqualified tests as fresh",
        "Show each conflict once in a table with sources, effective behavior, "
        "authority evidence, proposed disposition and owner decision",
        "obsolete stock, drift and approved safeguards", "Keep unresolved rules binding",
        "Preserve approved safeguards verbatim unless the owner explicitly changes them",
        "tier differences, first-failure stops, temporary caps, digest checks, cold builds and independent review",
        "Preserve superseded text under the adopted journal rules", "Report implementation gaps to project owners",
        "Never edit launchers or run qualification experiments during Upgrade",
        "Retire obsolete freshness rules only with explicit owner approval"),
    ("template/tabilet/memory-bank/tech-stack.md", "- **Slow list**", "- **Result cache**"): (
        "Risk-based race and fallback if adopted",),
    ("template/tabilet/memory-bank/tech-stack.md", "- **Stage qualification**", "- **Time limits**"): (
        "Closing milestone, Stage completion race variants", "end-to-end command with real pinned artifacts"),
    ("skills/memory-bank-upgrade/SKILL.md", "Offer the stock test policy", "- On every adoption or repeat run,"): (
        "offer Risk-based race separately", "explicit adoption of batched stage repairs with human P2 disposition",
        "the revised early full race rule, even for prior adopters",
        "Preserve old rules until approved, including uncertainty triggers",
        "Unless the race revision is approved, retain prior early-run text verbatim even for unmodified stock",
        "Record the effective triggers in the Slow list",
        "Keep prior coverage unless the owner explicitly adopts it in the Slow list and an approved, unconditional "
        "milestone owns Stage completion and depends on every other milestone in the stage.",
        "On repeat runs recheck ownership, fallback, variants and closing acceptance",
        "Leave pending rescope to planning", "Prior cadence remains compatible"),
    ("skills/memory-bank-upgrade/SKILL.md", "- On every adoption or repeat run,", "- Retires the older gate machinery"): (
        "even with a current `test-policy.md`", "Accept equivalent local rules",
        "preserve approved overrides and project severity definitions",
        "In `tech-stack.md` check `Build cache`, `Result cache`, `Always-run tests` and the verification environment preflight",
        "In `milestone.md` check `Verification discrepancies` including policy review",
        "`Milestone check`, review order, closure reuse of the result and the safe capacity refusal rule",
        "Compare `Review dispositions` and the stage-completion block under `Open review findings`",
        "Check the status-file preamble for one check record per suite",
        "A project missing required behavior is not already compatible, so a repeat run is not a no-op for it"),
    ("skills/memory-bank-upgrade/SKILL.md", "- On review adoption", "- Includes a compatibility assessment"): (
        "merge `Review dispositions` and the stage-completion block under `Open review findings` with their links and review procedure",
        "Otherwise preserve the old review sections and targets as a unit",
        "Keep closing batches outside API and controller horizons", "Never infer deferral approval",
        "Include pre-commit task review and held-attempt rules in status preambles"),
    ("skills/memory-bank-upgrade/SKILL.md", "## Inspect and compare", "Offer the retirement preview"): (
        "On review adoption verify the installed runner's `--help` lists `dispatch-declarations-v1`",
        "Missing or unverified support blocks API use pending reinstall and recheck"),
    ("template/tabilet/memory-bank/status-M01.md", "Each table row is a commit unit", "For substantial discoveries"): (
        "except for repair suspension above and interactive review holds",
        "review the verified task diff before committing",
        "Keep a held attempt `[!]` uncommitted and separate from other commits until accepted",
        "Preserve existing commits and record later holds without rewriting history",
        "The API runner still commits each run"),
    ("skills/memory-bank-upgrade/SKILL.md", "- Retires the older gate machinery", "Moves `Row checks`"): (
        "only on approved adoption", "carries their commands into `Fast suite`, `Full suite`, `Slow list`, "
        "`Build cache`, `Result cache`, `Always-run tests` and `Time limits`"),
    ("skills/memory-bank-propose/references/plan-update.md", "<!-- END SHARED scope-control-planning -->",
     "Keep the active dependency graph closed"): (
        "Record work the user rules out of the project and why in the milestone file's Out of scope register",
        "Give it no ID or promotion", "Do not re-propose it as a candidate",
        "Only a new approved direction can restore it"),
    ("skills/memory-bank-propose/references/plan-update.md", "## Approved plan edits", PREFLIGHT_START): (
        "Under stock policy, check affected plans, rows and launchers for duplicated methods",
        "unapproved serial or freshness rules, unsupported reuse, launcher drift",
        "unreported suite time doubling", "Preserve approved exceptions", "For stock adoption"),
    ("skills/memory-bank-init/references/write-contract.md", "## Write the project files", PREFLIGHT_START): (
        "native selection, approved reuse scope and evidence or none, fresh fallback",
        "build cache limits and stage qualification", "For projects adopting the stock test policy"),
    ("template/tabilet/memory-bank/milestone.md", "**Verification discrepancies.**", "**Test programs.**"): (
        "In task and milestone reviews", "Flag launcher drift and unsupported reuse", "Respect approved exceptions",
        "duplicated methods, unapproved serial or freshness rules", "unreported doubling of suite time",
        "A slowdown alone does not fail the check", "Missing checks or changes that could hide failure are P1",
        "Rate a record or setting difference Lower only if it could not affect the result",
        "Prove required tests passed within limits with equivalent coverage",
        "Record the actual command, result and proof", "The difference alone needs no rerun or failure",
        "Resume prescribed settings next run",
        "Never waive a required check, weaken acceptance or excuse an authorization breach"),
    ("template/tabilet/memory-bank/milestone.md", "**Test programs.**", "**Safe capacity refusals.**"): (
        "Judge helper defects by impact on this task's evidence and supported behavior",
        "not merely by their existence elsewhere", "Being test code never lowers severity by itself"),
    ("docs/next.md", "## Expensive checks", "## Corrective prerequisites"): (
        "runs every required suite without a valid pass", "After an interruption, this includes unfinished suites",
        "Before retrying a real-effect check that may have started, Next first establishes what it did"),
    ("docs/zh/next.md", "## 昂贵检查", "## 修复前置条件"): (
        "运行所有没有有效通过结果的必需测试集", "检查中断后，这也包括尚未完成的测试集",
        "重试可能已经开始的真实效果检查前，Next 会先查明它做了什么"),
    ("docs/zh/upgrade.md", "Upgrade 会核对现行指令", "已有旧版策略的项目"): (
        "Upgrade 向项目所有者报告启动脚本需要的修复，脚本保持原样",),
}
for _path in SCOPE_PLANNING_REFERENCES:
    VERIFICATION_SECTIONS[_path, "<!-- BEGIN SHARED scope-control-planning -->", "<!-- BEGIN SHARED repair-design -->"] = (
        "If no integration milestone is planned, the last milestone reviews all contributors",
        "Batches require an explicit stage owner")
for _path in SHARED_PLANNING_BLOCKS["review-disposition"]:
    VERIFICATION_SECTIONS[_path, "<!-- BEGIN SHARED review-disposition -->", "<!-- END SHARED review-disposition -->"] = (
        "The execution owner chooses the disposition in the iteration that found it",
        "Assess each new P2 separately", "Carry it only if acceptance holds and repair can precede dependent use",
        "With rounds left the executor may fix a local, cheap, in-scope P2 now",
        "Count live use of public APIs, contracts, persisted schemas, ledgers, wire formats and tests encoding the defect as reliance",
        "At the limit, record any P2 unsafe to carry and hold for human direction",
        "Require a recorded disposition for every finding before passing",
        "Pending decisions require `[!]` with IDs and resume condition even below the limit",
        "Treat non-blocking P3 as Lower", "Only Lower may be declined with a one-line reason before carry-forward",
        "Never start a round for optional improvements alone", "only related low-risk, low-cost extras",
        "Count the additional verification and re-review", "Fix before dependent use",
        "Escalate an unresolved carried P2 at its fixing task's review or stage close, never merely on an earlier re-review",
        "Within authority and remaining rounds the executor may repair it without waiting",
        "It stays P2 but blocks autonomous completion. Never carry it again",
        "Require repair or explicit human deferral per ID with approval source, impact, reason and follow-up",
        "Defer only with intact acceptance and evidence and safe dependent work",
        "Deferral cannot waive P1 or higher, mandatory checks or stricter rules",
        "Even at the review limit, a decision on the unchanged reviewed state costs no iteration",
        "After approval, clear only the matching hold and resume that gate. Further fixes require an available round")
for _path in SHARED_PLANNING_BLOCKS["stage-completion"]:
    VERIFICATION_SECTIONS[_path, "<!-- BEGIN SHARED stage-completion -->", "<!-- END SHARED stage-completion -->"] = (
        "including an implicit stage", "reuse a suitable final integration milestone or plan a normal closing milestone",
        "unconditional, depends on every other milestone in the stage and owns integrated review and qualification",
        "Even without races, record **Stage completion** in its acceptance and verification",
        "interactive Goal or Next outside API and controller horizons",
        "Put `**Stage completion.** interactive` on its own specification line",
        "Only interactive Goal or Next may restore an unstarted `[!]` row to `[ ]` after verifying API handoff is its sole blocker",
        "Handoff never counts as a verified attempt",
        "In each conditional specification record `**Conditional trigger.** absent`, `met` or `unknown`",
        "Skip absent triggers, pause unknowns",
        "Recheck conditional triggers before closure", "A documented absent trigger satisfies only the stage ordering edge",
        "Leave that milestone pending", "Required prerequisites and triggered milestones still need acceptance",
        "If final work lacks an approved owner, pause closure for planning",
        "Never infer closure from partial plans", "Transfer ownership by approved replanning",
        "Before selecting the first closing task, reconcile Open review findings once",
        "Under corrective planning group remaining repairs into one batch", "Give each unowned open P2 a task",
        "Keep ordinary task checks and reviews", "Never claim a fix or pass unmet requirements",
        "Plan eligible rows for repair or explicit human disposition",
        "After green checks and task review leave an eligible unresolved attempt `[!]` by finding ID",
        "If a hold blocks unfinished dependents or changes cannot stay separate, seek the human decision immediately",
        "Keep dependents stopped until safe",
        "Start integrated review when only these decision holds remain, never with other unfinished work",
        "Mark a held task `[+]` only when its approved terms are met, recording any deferral",
        "After integrated review and before qualification, present all open residuals including escalated P2s together for one human decision",
        "Record each approval source", "Silence leaves the finding open and blocks qualification",
        "Never automatically create another milestone for optional findings",
        "On resume reuse the batch and decisions", "Submit new or changed risks for decision before closure")
for _path in SHARED_PLANNING_BLOCKS["race-planning"]:
    VERIFICATION_SECTIONS[_path, "<!-- END SHARED stage-completion -->", "<!-- BEGIN SHARED race-planning -->"] = (
        "exclude interactive closers and inactive conditionals from the executable horizon",
        "including a sole closing milestone, use the `stop` tool with reason `insufficient_evidence`",
        "Never propose an empty horizon or invent work to fill it")
    VERIFICATION_SECTIONS[_path, "<!-- END SHARED milestone-sizing -->", "<!-- BEGIN SHARED race-planning -->"] = (
        ("Only for projects with race suites, propose **Risk-based race** by default", "show the schedule and fallback for approval")
        if _path == "skills/memory-bank-init/SKILL.md" else
        ("Follow the project's adopted race schedule", "Switching an existing project to **Risk-based race** requires explicit Upgrade adoption"))
    VERIFICATION_SECTIONS[_path, "<!-- BEGIN SHARED race-planning -->", "<!-- END SHARED race-planning -->"] = (
        "Preserve stricter checks",
        "Concurrency impact is plausible when a supported path through the change or its consumers could alter shared access",
        "An independent release ships or deploys the milestone's result for use before stage completion",
        "Until adoption and an approved closing milestone, keep prior coverage (default every milestone)",
        "including for implicit stages and partial horizons", "Never infer closure from the last active milestone",
        "is unconditional and depends on every other milestone in the stage", "Put **Stage completion** in its acceptance and verification",
        "complete, fresh, fully instrumented race suite on the reviewed integrated state within its milestone check",
        "If cancelled, replaced or followed by more work in the stage, transfer the obligation by approved replanning",
        "Unresolved coverage blocks stage completion", "Package reachability alone does not imply impact",
        "Plan affected races for plausible concurrency impact and a fresh instrumented regression for race fixes",
        "Keep named watches and earlier acceptance proof with their owners", "Require full races for independent releases and explicit full gates",
        "Keep the prior early-run triggers until explicit adoption of the revision",
        "investigate uncertainty first", "executor must first document the concrete concurrency risk, blocked downstream work "
        "and why targeted races cannot resolve it", "Existing authority suffices",
        "Never add a race suite to apply this rule")
for _path in SHARED_PLANNING_BLOCKS["verification-environment-preflight"]:
    VERIFICATION_SECTIONS[_path, PREFLIGHT_START, PREFLIGHT_END] = (
        "`standard` adds no light-profile constraints", "Independently adopted stock test-policy requirements",
        "apply under every profile", "Check inherited environment and configuration precedence for offline and isolation rules",
        "Trace launchers through nested helpers",
        "Compare effective flags, freshness, synthetic paths and cache lifetimes on equivalent runs",
        "Keep approved tier differences", "Investigate changing paths that affect reuse",
        "Keep homes and scratch clean and private even at stable paths", "Never share writable homes",
        "Do not change global configuration, expose secrets, download missing inputs or broaden authority",
        "Reuse the check while relevant environment inputs remain unchanged",
        "Preserve the existing preflight before every counted protected attempt")


# Catch superseded instructions even when the replacement remains beside them.
STALE_VERIFICATION_RULES = {
    "## Slow suites": "Run all races if unsure",
    "<!-- BEGIN SHARED race-planning -->": "or uncertain scope",
    "<!-- BEGIN SHARED review-disposition -->": "examines it becomes blocking",
    "<!-- BEGIN SHARED stage-completion -->": "automatically defer",
    "## Expensive checks": "reruns only what the fix affects",
    "## 昂贵检查": "只重新运行受修复影响的部分",
    "<!-- END SHARED scope-control-planning -->": "Record exclusions and reasons in the Out of scope register",
    "**Test programs.**": "Being test code lowers severity",
}


def verification_section_problems(text, start, end, obligations):
    _, opened, rest = text.partition(start)
    section, closed, _ = rest.partition(end)
    if not opened or not closed:
        return [f"missing verification boundaries {start!r} to {end!r}"]
    problems = [f"{start} lacks {token!r}" for token in missing_contract_tokens(section, obligations)]
    flat = normalized_contract_text(section)
    stale = STALE_VERIFICATION_RULES.get(start)
    if stale and normalized_contract_text(stale) in flat:
        problems.append(f"{start} retains {stale!r}")
    if start == "Offer the stock test policy" and "drops any instruction to run them fresh every time" in flat:
        problems.append("Upgrade would drop an approved freshness requirement")
    return problems


@check("verification rules preserve fresh coverage and explicit adoption")
def verification_rules():
    problems = []
    for (relative, start, end), obligations in VERIFICATION_SECTIONS.items():
        for problem in verification_section_problems(contract_text(relative), start, end, obligations):
            problems.append(f"{relative}: {problem}")
    return problems


def stale_review_prose_problems(relative: str, text: str) -> list[str]:
    """Reject stale full-sweep review prose outside the two exempt paragraphs.

    A paragraph is a blank-line-bounded block. It is exempt only when its first
    sentence is one of the fixed leads, after list and quote markers are removed;
    the paragraph that follows an exempt one is scanned on its own.
    """
    problems = []
    for paragraph in re.split(r"\n[ \t]*\n", text):
        flat = " ".join(paragraph.split())
        lead = re.sub(r"^(?:[-*>]\s+|\d+\.\s+)+", "", flat)
        if any(lead.startswith(prefix) for prefix in REVIEW_PROSE_EXEMPT_LEADS):
            continue
        for pattern in STALE_REVIEW_PROSE:
            if re.search(pattern, flat, re.I):
                problems.append(f"{relative}: stale review-gate prose {pattern!r}")
    return problems


def severity_table_problems(relative: str, text: str) -> list[str]:
    """Parse the severity table; the P2 gate-effect cell must say it is not blocking."""
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in text.splitlines() if re.match(r"^\s*\|\s*P2\s*\|", line)]
    if len(rows) != 1:
        return [f"{relative}: expected exactly one `| P2 |` severity row, found {len(rows)}"]
    cells = rows[0]
    if len(cells) < 4 or not cells[-1].startswith("Not blocking"):
        return [f"{relative}: the P2 gate-effect cell must start with 'Not blocking'"]
    return []


def review_prose_selftest_problems() -> list[str]:
    """Prove the scanner on in-memory strings, not on repository files."""
    stale = "After every P1, P2, or higher-severity fix, review again."
    legacy = ("When the project's own severity definitions make P2 blocking, that stricter\n"
              "gate applies. " + stale)
    controller = ("The optional `tabilet` controller applies its own deterministic gate. "
                  "It rejects P2. " + stale)
    problems = []
    for name, text, expect_clean in (
        ("legacy paragraph", legacy, True),
        ("controller paragraph", controller, True),
        ("stale operative sentence", stale, False),
        ("stale paragraph after an exempt one", legacy + "\n\n" + stale, False),
        ("stale sentence in a list item", "- " + stale, False),
        ("abbreviated pass rule", "If the pass finds no blocking\nfinding, the gate passes.", False),
        ("unqualified full-diff instruction", "Pin the base commit and review the full milestone diff for correctness.", False),
        ("repair next full review", "A repair review cannot replace its next full review.", False),
        ("qualified pass rule", "The gate passes only under the pass condition below.", True),
        ("iteration-1 full diff", "and in iteration 1 review the full milestone diff for correctness", True),
    ):
        clean = not stale_review_prose_problems("fixture", text)
        if clean != expect_clean:
            problems.append(f"prose scanner fixture failed: {name}")
    ok = "| Priority | Context | Examples | Gate effect |\n|---|---|---|---|\n| P2 | c | e | Not blocking under the adopted gate. |\n"
    bad = ok.replace("Not blocking under the adopted gate.", "Blocking. Fix and review again.")
    if severity_table_problems("fixture", ok):
        problems.append("severity fixture: a 'Not blocking' P2 cell was rejected")
    if not severity_table_problems("fixture", bad):
        problems.append("severity fixture: a 'Blocking' P2 cell was accepted")
    return problems


def _import_by_path(name: str, path: pathlib.Path):
    sys.dont_write_bytecode = True
    harness_dir = str(path.parent)
    added = harness_dir not in sys.path
    if added:
        sys.path.insert(0, harness_dir)
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if added:
            sys.path.remove(harness_dir)


@check("stock test policy and convergent review gate")
def test_policy_and_convergent_review_gate():
    problems = list(review_prose_selftest_problems())

    def flat(relative: str) -> str:
        return " ".join(contract_text(relative).split())

    milestone = "template/tabilet/memory-bank/milestone.md"
    trigger_selection = "Repair reconsideration trigger: acceptance invariant"
    if trigger_selection in (line.strip() for line in contract_text(milestone).splitlines()):
        problems.append(f"{milestone}: the template selects the optional trigger by default")
    gate_tokens = (
        "Iteration 2 and later", "Do not sweep the whole milestone again",
        "Record each iteration's reviewed state", "the full `HEAD` commit ID",
        "review the full milestone diff instead", "no unreviewed review change",
        "Require all blockers fixed, no holds, no pending escalation and no unreviewed review change",
        "Review the verified task diff before any per-task commit",
        "A task passes only without blockers, holds or unresolved escalations",
        "Hold affected work and dependents until resolution",
        "make no further review change", "blocker, escalation or missing disposition remains",
        "When the project's own severity definitions make P2 blocking",
        "no open review findings register",
        "The optional `tabilet` controller applies its own deterministic gate",
        "does not read the open review findings register",
        "Any change made in response to a review, blocking or not",
        "Recording findings, dispositions, review counters, reviewed state, register rows and owner notes is not a review change",
        "A class O check never uses this gate", "reservations, budget and stop conditions bind",
        "requires a row check and later review iteration",
        "fix now", "carry", "decline", "test-policy compliance",
        "For a one-task milestone", "its row check has passed",
        "all independence, model and reviewed-state requirements are met",
        "Record it once as the milestone's initial iteration",
        "unknown boundaries remain unknown", "Do not add overlapping intervals",
        "no new ledger, recorder or audit opt-in",
    )
    required = {
        "GOAL.md": gate_tokens + (
            "Any custom failure disposition names its failure class",
            'never infer an exception to "any failure."',
            "when no applicable stop rule requires a pause",
            "same class of consumer or reader gap found again in a later review round",
            "projects may override it explicitly", "There is no stock numeric size threshold",
            "the stage or goal's last milestone owns this review",
            "Keep unresolved owner questions", "queued input when the host exposes it",
            "Establish the causal path and actual failing branch",
            "every reviewer brief quotes the changed rules",
            "never grants an unapproved exception or waives required acceptance evidence",
            "review findings carried, fixed or deferred, by ID",
            "stays in force for a check that uses it",
            "A preset never writes a budget above the verification-attempt gate's default",
            "Findings blocking under the originating gate's criteria remain attached",
            "TEST_POLICY: tabilet/memory-bank/test-policy.md"),
        milestone: gate_tokens + (
            "A milestone introducing a durable non-terminal state lists its legal exits",
            "Map identified persistence boundaries and crash windows to recovery tests",
            "Distinguish advisory performance targets from required acceptance thresholds",
            "an unmet required threshold still prevents closure",
            "never relabels the measurement as a pass",
            "compares at least one narrower alternative or explains why none meets acceptance",
            "same class of consumer or reader gap found again in a later review round",
            "projects may override that trigger explicitly", "There is no stock numeric size threshold",
            "## Integrated closure review", "If no integration milestone is planned",
            "the stage or goal's last milestone owns this review",
            "independent read-only reviewer", "recorded stage/goal baseline and final integrated state",
            "discoverable from every interface that creates it",
            "recovery at each identified persistence boundary and crash window",
            "loading supported earlier state formats, or clear refusal with a recovery path",
            "isolation of unrelated items from one item's failure",
            "protection of other tasks' in-flight work from user actions",
            "does not reopen frozen records or create an additional unbounded gate",
            "**Tool limits.**", "labelled `tool limit`", "external tool ownership never excuses missing acceptance evidence",
            "**Verification discrepancies.**", "A timeout is still FAIL",
            "**Test programs.**", "Shared test helpers with meaningful logic need small focused tests",
            "Weakened tests and removed assertions receive ordinary severity",
            "consider removing that fix before adding another", "## Diagnosis before repair",
            "no per-fix approval or separate readiness-review gate",
            "list its existing readers and their compatibility requirements",
            "a race watch list in the final integration milestone's verification section",
            "its named test actually ran and passed instrumented",
            "## Open review findings", "Last used ID: none", "FND-01",
            "| ID | Finding | Severity | Origin | Fix owner | Disposition |",
            "Horizon closure", "carried as FND-03", "fixes FND-03", "deferred by human",
            "only the goal owner writes them",
            "register is approved planning state, not a review copy or ledger",
            "[test policy](test-policy.md)", "**Real-effect checks.**",
            "Reuse the milestone check result unless something it reads has changed", "never in the frozen record",
            "**Safe capacity refusals.**", "needs explicit\nhuman approval, and the finding stays P1",
            "public contract or previously", "Otherwise classify it normally",
            "A `capacity limit` row is Lower", "is Lower, not P1 or\nP2, when all of these hold",
            "citing the test\nand the documentation that show each condition",
            "may defer it or plan a row that fixes it at any review, and must at horizon closure",
            "## Guarantee levels", "**Advisory records.**", "but never assign one", "Project levels: none",
            "An example, not in force", "makes a supported flow fail when the record is lost or unreadable",
            "agent-authored text cannot prove the approval",
            "names what protects that decision", "through an explicitly approved planning proposal",
            "cites the specification's human approval source", "without both it keeps its ordinary severity",
            "breaks the record's size bound", "**Guarantee levels.** (Optional;",
            "is not retired as one record", "so stop and report the combined",
            "`identify-specification` correction in `tabilet/docs/history/corrections.json`",
            "may head its specification without padding there (`M1` for `M01`)"),
        TEST_POLICY_FILE: (
            "Reuse cached test results only for qualified units with unchanged inputs",
            "It grants no authority", "never removes an acceptance requirement, a review or a grant's limits",
            "this file wins on method and the acceptance outcome stays",
            "The numbers here are defaults", "Build, static checks, then the fast suite",
            "Once, after the whole review passes, on the reviewed state",
            "2 minutes by default",
            # The policy has to work for a small project, and without a result cache.
            "When the whole suite fits the budget, it is the fast suite",
            "Without a result cache, run the units that changed since the last pass and everything that depends on them",
            "or the whole suite when you cannot tell",
            "The full suite, then each slow suite", "Skip what still has a valid pass",
            "The full suite leaves these out, so no test runs twice in the same build",
            "Follow named schedules subject to the stage exception above",
            "every suite that used those exclusions earlier in the stage, covering all the units and build options of those runs",
            "Select relevant units from each build's dependency graph with project options",
            "Include units unique to required variants", "even if it starts no concurrent work",
            "Python API runs append below prior lines",
            "Never skip a test in the only variant that can prove it",
            "never a wrapper, controller or helper",
            "Skip if none",
            "Never replace discovery with a manual list or keep a result ledger", "Keep tests with hidden inputs fresh even on a hit",
            "When a slow suite keeps finding product defects, move the part that finds them into the fast suite",
            "the milestone that completes a stage runs its whole milestone check once from scratch",
            "[Milestone check](milestone.md#milestone-check)", "review only the fix, and run suites without a valid pass",
            "Run them only in the milestone check",
            "Time limits only catch hangs",
            "at least 3 times the last measured time", "record a finding, not a failure",
            "Never change it to get past a failure",
            "ends in PASS or FAIL", "A timeout, crash, leak or setup error is a FAIL",
            "Prove each behavior once", "A deadline only catches a hang",
            "at least 10 times the normal time in that build", "start it after setup",
            "One shared helper raises it for slower builds", "only where speed is an acceptance line",
            "A variant runs only the tests it can change", "never add one to get past a failure",
            "Tests own their state", "Build an expensive read-only fixture once and share it",
            "Use the project's own language and test tools", "needs recorded human approval",
            "The test itself decides PASS or FAIL", "no external network", "separately named human authority",
            "UNKNOWN, while a real effect may remain", "Required sandboxes, pinned artifacts and product limits stay on",
            "never download a missing tool or input",
            "Write one line per row check, and one per suite in the milestone check",
            "No attempt history, manifest or ledger", "Time is a measurement, not a limit",
            "is unproven, which is P1", "## Project specifics",
            "[verification-attempt gate](milestone.md#verification-attempt-gate)"),
        "template/AGENTS.md": (
            "Every test follows the test policy in `tabilet/memory-bank/test-policy.md`; it grants no authority.",),
        "template/tabilet/memory-bank/tech-stack.md": ("**Test policy**", "- **Stage qualification**:",
            "**Milestone time estimates**",
            "Check inherited environment and configuration precedence",
            "Use invocation-local corrections or refuse an unsafe setup",
            "do not change global configuration, expose secrets, download missing inputs or broaden authority",
            "Reuse the check while relevant environment inputs remain unchanged",
            "before every counted protected attempt",
            "before each counted attempt of a check that uses the verification-attempt gate"),
        "template/tabilet/memory-bank/status-M01.md": ("fixes FND-nn", "Write one line per row check, and one per suite in the milestone check"),
        "AGENTS.md": (
            "Open review findings register", "`FND-`", "make no further review change",
            "Reuse test results only for qualified units with unchanged inputs",
            "it does not read the register", "class R", "`TEST_POLICY`",
            "Grant budgets bind independently of test class",
            "refusals are Lower there", "`capacity limit` row ends through human deferral or a planned fix",
            "defining levels needs its own human-approved proposal"),
        "skills/memory-bank-init/references/write-contract.md": (
            "Milestone time estimates", "the fast suite, the full suite, the slow list",
            "include this common preflight in the proposed `tech-stack.md` verification standards",
            "stock integrated-closure, durable-state-exit, repair-sizing and performance-disposition rules",
            "If no integration milestone is planned",
            "same class of consumer or reader gap found again in a later review round",
            "Check inherited environment and configuration precedence",
            "`Tool limits`, `Verification discrepancies` and `Test programs`",
            "`Diagnosis before repair`", "create no separate ledger",
            "tabilet/memory-bank/test-policy.md", "TEST_POLICY: <resolved path or none>",
            "Open review findings", "keeps P2 blocking",
            "interactive task review before commit and keep held attempts uncommitted and separate until accepted",
            "Write a milestone review procedure with a bounded review-fix gate in `milestone.md`",
            "Include the disposition and stage completion rules from SKILL.md",
            "Pass only with no blocker, hold, pending escalation or unreviewed change",
            "`Safe capacity refusals` and `Advisory records` paragraphs, which a project's own severity",
            "`Project levels: none`",
            "`capacity limit` note, and its execution-path",
            "carry no controller, receipt or other-language method forward",
            "name the suite in each acceptance line that only a slow suite can prove"),
        "skills/memory-bank-goal/references/subagents.md": (
            "quote the five governing integrated-closure lenses",
            "final integrated state and owning review counter",
            "the stage or goal's last milestone owns that review",
            "including bytes versus characters", "Verify receipt or observed turn start",
            "inspect uncertain delivery before retrying", "Unresolved owner questions",
            "Quote changed verification rules with their scope and approval source",
            "scopes the iteration as the governing gate", "resolved `TEST_POLICY`",
            "The coordinator presents escalations and stage residuals to the human",
            "Only the human may defer findings",
            "(P1, P2, Lower)", "review changes remain unreviewed", "register updates"),
        "skills/memory-bank-upgrade/SKILL.md": (
            "Show changed gates, ownership, performance dispositions and protocol identity",
            "optional repeated-invariant trigger and early representative consumer check do not count toward compatibility",
            trigger_selection, "or retain its approved equivalent",
            "installation never activates adoption or resumes work",
            "overridable repeated reader/consumer-gap reconsideration trigger",
            "author self-check only as a human-requested optional trial",
            "`Tool limits`, `Verification discrepancies`, `Test programs`",
            "never downgrade old failures",
            "No additional ledger or automatic protocol-identity approval is created",
            "explicit adoption", "keep P2 blocking", "Open review findings",
            "Earlier UNKNOWN, aborted and failed class O records stay literal",
            "prescribes a method the test policy forbids", "frozen records stay as they are",
            "except an individually approved method-only rewrite of a pending row or pending specification",
            "except individually approved method-only rewrites of pending rows and specifications",
            "Merge approved bundled rules into older stock `test-policy.md` and keep `Project specifics`",
            "List each rule the project changed and ask which to keep",
            "is not already compatible, so a repeat run is not a no-op",
            "Moves `Row checks`, `Required gates` and `Stage qualification` out of an older `Project specifics`",
            "When the two files disagree, show both and ask which to keep",
            "After the upgrade, each command lives only in `tech-stack.md`",
            "Removes the retired entries", "Keep waiter originals, gate counters and other old records as written",
            "Update active links to the renamed `Milestone check` section",
            "A milestone in progress finishes under the rules and counts it started with",
            "Guarantee levels never count toward compatibility", "A project with nothing else to change stays a no-op"),
        "skills/memory-bank-next/references/interactive-controls.md": (
            "same class of consumer or reader gap found again in a later review round",
            "projects may override it explicitly", "There is no stock numeric size threshold",
            "## Optional author self-check", "When the human requests a self-check trial",
            "consumes no additional review iteration and replaces no required check",
            "## Session continuity", "queued input when the host exposes it",
            "every reviewer brief quotes the changed rules",
            "Unsent or unanswered questions grant no approval"),
        "skills/memory-bank-propose/references/plan-update.md": (
            "stock integrated-closure, durable-state-exit, repair-sizing and performance-disposition rules",
            "If no integration milestone is planned",
            "same class of consumer or reader gap found again in a later review round",
            "Check inherited environment and configuration precedence",
            "carries no controller, receipt or other-language method forward",
            "names the suite in each acceptance line that only a slow suite can prove",
            "for a path the stage cannot reach", "unless acceptance requires them",
            "an agent never assigns one", "including under standing corrective approval",
            "never under standing corrective approval", "adopts it through Upgrade first",
            "adds new ones only for real gaps"),
        "skills/memory-bank-reconcile/references/plan-update.md": (
            "carries no controller, receipt or other-language method forward",
            "names the suite in each acceptance line that only a slow suite can prove"),
        "docs/upgrade.md": ("prescribes a method the policy forbids", "In `milestone.md`, the closure step",
                            trigger_selection, "where behavior differs and recognizes equivalent local rules",
                            "keeps your `Project specifics`", "A milestone in progress finishes under the rules it started with"),
        "docs/goal.md": ("{#test-policy-and-real-effect-checks}", "### Review convergence",
                         "Reuse test results only for qualified units with unchanged inputs",
                         "once, after the whole review passes", "the full suite, then each slow suite",
                         "or an intermittent failure has no known cause", "once the test is shown to finish",
                         "A supervising controller needs your recorded approval", "Never rerun unchanged code hoping for a pass",
                         "Narrowing an acceptance line that promises such a size",
                         "advisory level you approved is also Lower",
                         "`INSTRUMENTATION_SCOPE`", "including an unapproved draft"),
        "docs/propose.md": ("the proposal includes a scope pass", "An agent never assigns one"),
        "docs/zh/goal.md": ("{#test-policy-and-real-effect-checks}", "只有经过鉴定且输入未变的单元才能复用测试结果",
                            "完整插桩，运行全部竞态测试，不复用缓存的测试结果",
                            "先运行完整测试集，再运行本次应执行的各个慢速测试集", "间歇性失败原因不明", "确认该测试能够结束",
                            "同样按 Lower 处理", "`INSTRUMENTATION_SCOPE`", "包括尚未批准的草稿"),
        "docs/zh/propose.md": ("范围审视", "agent 绝不自行指定"),
        "docs/zh/upgrade.md": (trigger_selection, "等效的本地规则可以保留",
                               "只随其他改动一起提出", "保留你的 `Project specifics`"),
        "README.md": ("*Project specifics* (toolchain, class R checks, approved",),
        "docs/tabilet-controller.md": (
            "does not read the project's open review findings register", "keep P2 blocking"),
        "docs/RELEASE_NOTES.md": ("# memory-bank v2.17.0",),
    }
    for relative in ("skills/memory-bank-goal/references/model-policy.md",
                     "skills/memory-bank-next/references/model-policy.md"):
        required[relative] = ("iteration scope the governing gate defines", "resolved `TEST_POLICY`")
    required["skills/memory-bank-init/references/testing-profiles.md"] = (
        "`Milestone time estimates`", "A light profile does not itself approve reduced checks",
        "Check inherited environment and configuration precedence",
        "Preserve the existing preflight before every counted protected attempt",
    )
    for relative, tokens in required.items():
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"missing {relative}")
            continue
        for token in missing_contract_tokens(contract_text(relative), tokens):
            problems.append(f"{relative}: missing test-policy/review contract {token!r}")

    # Check obligations where executors encounter them, not merely somewhere
    # in the document: baseline initialization and the ordinary closure path
    # must both reach integrated review, including on single-agent hosts.
    scoped = {
        ("skills/memory-bank-init/references/write-contract.md",
         "<!-- BEGIN SHARED scope-control-planning -->", "<!-- END SHARED scope-control-planning -->"): (
            "<!-- BEGIN SHARED repair-design -->", "<!-- BEGIN SHARED early-consumer-check -->"),
        (milestone, "## Requested changes after initialization", "## Open review findings"): (
            "When a planned change affects shared behavior", "The plan may name a representative consumer",
            "ordinary verification and review",
            "Reuse existing coverage", "normal supported configuration and approved fixtures",
            "record material differences", "within the owning task's authority, including any required real-effect approval",
            "Required downstream gates keep their scope and timing"),
        (milestone, "## Diagnosis before repair", "## New review intake"): (
            "For substantive repairs, identify the acceptance rule and failed assumption",
            "Trace it to the decision or effect", "Contrast supported cases",
            "representations, boundaries, transitions or consumers",
            "smallest sufficient fix and decisive checks", "Reuse sufficient evidence",
            "Only with owner approval, record",
            f"`{trigger_selection}` on its own line under `Diagnosis before repair`",
            "Otherwise keep the project's trigger",
            "when a later review round finds another violation of the same acceptance invariant",
            "enforces the invariant by construction",
            "derive bounded cases from the invariant", "lack a precondition earlier cases assumed",
            "remaining violations within the ordinary review scope"),
        (milestone, "## Open review findings", "## Candidate Directions"): (
            "the first later active task that touches the code, or `unassigned`",
            "`open (escalated)`", "Keep impact, reason and follow-up in Finding after retirement",
            "Horizon closure means accepting the approved closing milestone",
            "Horizon closure requires every row fixed, obsolete with evidence or explicitly deferred by a human",),
        (milestone, "## Integrated closure review", "## Milestone review procedure"): (
            "Never infer Stage completion", "pause stage closure for planning if no owner is approved",
            "Before the first contributing task", "full HEAD commit",
            "initial staged and unstaged diff and relevant untracked file contents, with hashes",
            "Without Git, retain a snapshot", "hashed manifest",
            "Reuse this baseline across resumes and child dispatch",
            "including under `COMMIT_POLICY: none`", "recover the original baseline",
            "disclose the missing baseline and review the full integrated implementation against acceptance",
            "Require an independent read-only reviewer only when",
            "Otherwise the executor may perform the review in a separate read-only phase",
            "Missing explicitly required independence leaves the review pending",
            "Use the owning milestone's existing severity rules, review counter and limit",
        ),
        (milestone, "## Milestone review procedure", "\n## "): (
            "For a new decision after rows close, record a `[!]` review row",
            "standalone API runner block the selected existing row instead",
            "Apply [Review dispositions](#review-dispositions)",
            "At stage close resolve [residuals](#open-review-findings) before qualification",
            "For the designated integrated-review owner, iteration 1 also performs",
            "[Integrated closure review](#integrated-closure-review)",
            "recorded contributing scope and starting/final states",
            "keep this within the same iteration and limit"),
        ("GOAL.md", "### 1. Reconcile Before Starting", "### 2. Implement Task Units"): (
            "Restore an unstarted `[!]` row to `[ ]` only for a verified sole API handoff",
            "Resume decision holds separately"),
        ("GOAL.md", "## Commit And External-Mutation Policy", "## Completion Report"): (
            "Keep held attempts uncommitted and separable", "Never include them in another task's commit",
            "after verification and task review", "Seek an early decision before overlap",
            "Commit separately only after acceptance", "If already committed, preserve history, record the `[!]` hold"),
        ("skills/memory-bank-next/SKILL.md", "## Interactive invocation", "<!-- shared-execution-start -->"): (
            "restore an unstarted `[!]` to `[ ]` only if verified API handoff is its sole blocker",
            "Review the verified task diff before committing",
            "Leave a held attempt `[!]` uncommitted and separable until accepted",
            "Preserve existing commits and record later holds without rewriting history",
            "Seek an early decision if a hold strands dependents"),
        ("skills/memory-bank-next/SKILL.md", "<!-- shared-execution-start -->", "<!-- shared-execution-end -->"): (
            "verify conditional triggers in the approved specifications, including parents",
            "Skip absent triggers without completing or cancelling rows",
            "skips excluded lanes and preserves dispatch declarations and existing handoffs",
            "Only the standalone API loop may hand off an unmarked closer",
            "It requires adoption of the interactive closing batch in `milestone.md`",
            "Interactive Next runs the approved closer even without a dispatch line and never hands it back",
            "Race qualification alone never establishes adoption", "Notes beginning `API handoff:`"),
        ("GOAL.md", "## Initialization", "## Milestone Loop"): (
            "resolve its approved owner, contributing milestones and acceptance scope",
            "Order integrated review after every contributor",
            "Review fallback never assigns Stage completion", "pause stage closure for planning if no owner is approved",
            "Before the first contributing task, capture or recover the integrated-review baseline",
            "Reuse it on resume and child dispatch", "`COMMIT_POLICY: none`",
            "full-implementation review fallback"),
        ("GOAL.md", "### 3. Verify And Deep-Review", "### Test Policy Resolution"): (
            "the stage or goal's last milestone owns this review only. Never infer Stage completion",),
        ("GOAL.md", "#### Bounded Review-Fix Gate", "## Commit And External-Mutation Policy"): (
            "Apply the following dispositions only where adopted",
            "At stage completion resolve residuals together by human decision before qualification",
            "For the designated integrated-review owner, iteration 1 also covers",
            "Its own milestone base alone is insufficient",
            "within this same iteration and limit",
            "preserve explicitly required reviewer independence"),
        (TEST_POLICY_FILE, "## Slow suites", "## Writing tests"): (
            "can reach concurrent code through its own code, its tests or its dependencies",),
        (TEST_POLICY_FILE, "## Reviewing against this policy", "## Project specifics"): (
            "a behavior proved twice", "loosened without a cited specification line",
            "a result reused after its inputs changed", "decided by something other than the test"),
    }
    for (relative, start, end), tokens in scoped.items():
        section = contract_text(relative).partition(start)[2].partition(end)[0]
        for token in missing_contract_tokens(section, tokens):
            problems.append(f"{relative}: {start} lacks scoped obligation {token!r}")
    for relative in SHARED_PLANNING_BLOCKS["verification-environment-preflight"]:
        text = contract_text(relative)
        # Missing shared boundaries are reported by shared_planning_blocks.
        end = text.find(PREFLIGHT_END)
        light = text.find("## Shared light-profile defaults" if relative.endswith("testing-profiles.md")
                          else "For a light profile, include these rules")
        if end >= 0 and light >= 0 and end > light:
            problems.append(f"{relative}: common preflight is inside light-only guidance")

    # Launch references and the protocol example all carry the field.
    for relative in ("GOAL.md", "skills/memory-bank-goal/SKILL.md",
                     "skills/memory-bank-init/references/write-contract.md",
                     "skills/memory-bank-reconcile/references/write-contract.md"):
        if not re.search(r"(?m)^TEST_POLICY: \S", contract_text(relative)):
            problems.append(f"{relative}: launch template lacks a TEST_POLICY line")
        if not re.search(r"(?m)^INSTRUMENTATION_SCOPE: \S", contract_text(relative)):
            problems.append(f"{relative}: launch template lacks an INSTRUMENTATION_SCOPE line")
    for relative in ("skills/memory-bank-propose/references/plan-update.md",
                     "skills/memory-bank-reconcile/references/plan-update.md"):
        if "Preserve an explicit `TEST_POLICY`" not in contract_text(relative):
            problems.append(f"{relative}: launch refresh does not preserve TEST_POLICY")
        if "preserve its resolved value, including an implicit `none`" not in contract_text(relative):
            problems.append(f"{relative}: launch refresh does not preserve INSTRUMENTATION_SCOPE")
        if "including an unapproved draft" not in contract_text(relative):
            problems.append(f"{relative}: launch refresh does not preserve unapproved drafts")
    for token in missing_contract_tokens((ROOT / "GOAL.md").read_text(), (
            "`INSTRUMENTATION_SCOPE` is optional: `none` (default when omitted)", "Planning pre-fills",
            "in a new launch proposal", "including an implicit `none`", "an unapproved draft",
            "carries a warning in the proposal",
            "still runs those checks without it", "it never changes to get past a failure")):
        problems.append(f"GOAL.md: missing instrumentation-scope contract {token!r}")

    # Stock policy stays project- and language-neutral.
    policy = (ROOT / TEST_POLICY_FILE).read_text() if (ROOT / TEST_POLICY_FILE).is_file() else ""
    rules = (GOAL_BLOCK_RE.search(contract_text("GOAL.md")) or [""])[0]
    for relative, text in ((TEST_POLICY_FILE, policy), ("GOAL.md milestone-check block", rules)):
        for pattern in PROJECT_SPECIFIC_TEST_TERMS:
            if re.search(pattern, text, re.I):
                problems.append(f"{relative}: language- or project-specific token {pattern!r}")

    # The resolution contract is one shared block, carried by Next itself.
    controls = "skills/memory-bank-next/references/interactive-controls.md"
    block_re = re.compile(r"<!-- BEGIN SHARED test-policy-resolution -->(.*?)<!-- END SHARED test-policy-resolution -->", re.S)
    for relative in ("GOAL.md", controls):
        match = block_re.search(contract_text(relative))
        if not match:
            problems.append(f"{relative}: missing the test-policy-resolution shared block")
            continue
        for token in missing_contract_tokens(match.group(1), (
                "explicit `TEST_POLICY` in the human-approved request, a path or `none`",
                "checksum-approved launch reference counts as part of that request",
                "the test policy path the project's `AGENTS.md` declares",
                "`tabilet/memory-bank/test-policy.md` when it exists",
                "A request value that differs from the `AGENTS.md` declaration is a conflict",
                "use the request value only after explicit human resolution",
                "Approving a launch value alone does not resolve it",
                "never overrides the declaration",
                "pauses the affected verification; never fall back silently",
                "the policy governs the method and the acceptance outcome stays",
                "it grants no authority", "Under `none`, the verification-attempt gate covers every expensive or protected check")):
            problems.append(f"{relative}: test-policy-resolution block lacks {token!r}")
    controls_text = (ROOT / controls).read_text()
    section = controls_text.split("## Test policy", 1)[-1].split("## Model policy", 1)[0]
    if "GOAL.md" in section or "goal protocol" in section.lower():
        problems.append(f"{controls}: Next must carry test-policy resolution itself, not defer to GOAL.md")

    # The shared execution instruction uses the already-resolved policy, keeps
    # the legacy fallback, and names neither the launch field nor grants.
    shared_text = (ROOT / "skills/memory-bank-next/SKILL.md").read_text()
    shared = shared_text.split("<!-- shared-execution-start -->", 1)[-1].split("<!-- shared-execution-end -->", 1)[0]
    for token in missing_contract_tokens(shared, (
            "Establish the causal path and actual failing branch",
            "the project's diagnosis guidance in `tabilet/memory-bank/milestone.md`",
            "before the first contributing task capture or recover its baseline",
            "full-implementation review fallback, never omitted acceptance review",
            "For the designated integrated-review owner, its initial iteration includes the five integrated lenses",
            "list its readers and compatibility requirements",
            "no per-fix approval or separate readiness-review gate",
            "test policy already resolved for this run", "`AGENTS.md` declares",
            "`tabilet/memory-bank/test-policy.md` when it exists",
            "declared policy file that is missing pauses verification",
            "class O checks pass or fail and are fixed and rerun",
            "class R checks follow the project's verification-attempt gate",
            "Without a test policy, follow that gate for every expensive or protected check",
            "Authorization limits always apply")):
        problems.append(f"shared execution block lacks {token!r}")
    if "TEST_POLICY" in shared:
        problems.append("shared execution block must not name the TEST_POLICY field")

    # Severity table: parsed, not word-searched.
    for relative in (milestone, "skills/memory-bank-upgrade/assets/template/tabilet/memory-bank/milestone.md"):
        problems.extend(severity_table_problems(relative, contract_text(relative)))

    # Stale full-sweep prose anywhere in payload or docs, outside the exempt paragraphs.
    for path in markdown_files():
        relative = str(path.relative_to(ROOT))
        if relative == "docs/RELEASE_NOTES.md":
            continue
        problems.extend(stale_review_prose_problems(relative, path.read_text()))
    problems.extend(stale_review_prose_problems("harness/tackle-memory-bank-api-loop:EMBEDDED_TASK",
                                                load_harness().EMBEDDED_TASK))
    return problems


@check("an Open review findings register passes runner history validation and the SQLite projection")
def open_review_findings_register_is_runner_safe():
    template = ROOT / "template/tabilet/memory-bank/milestone.md"
    text = template.read_text()
    if "## Open review findings" not in text or "| FND-" in text:
        return ["template milestone.md must ship an empty Open review findings register"]
    problems = []
    runner = load_harness()
    if re.fullmatch(runner.MILESTONE_ID, "FND-01"):
        problems.append("FND-01 matches the runner MILESTONE_ID pattern")
    with tempfile.TemporaryDirectory() as tmp:
        project = pathlib.Path(tmp) / "project"
        shutil.copytree(ROOT / "template", project)
        milestone = project / "tabilet/memory-bank/milestone.md"
        header = "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n|---|---|---|---|---|---|\n"
        row = "| FND-01 | Example carried finding | P2 | M01 iteration 1 | unassigned | open |\n"
        if text.count("Last used ID: none") != 1 or text.count(header) != 1:
            return ["could not seed the register fixture; its ID line or table header changed"]
        seeded = text.replace("Last used ID: none", "Last used ID: FND-01").replace(header, header + row, 1)
        if seeded.count(row) != 1:
            return ["register fixture does not contain exactly one FND-01 row"]
        milestone.write_text(seeded)
        for args in (("init", "-q"), ("config", "user.name", "check"), ("config", "user.email", "check@example.test"),
                     ("add", "-A"), ("commit", "-qm", "fixture")):
            subprocess.run(["git", *args], cwd=project, capture_output=True, check=False)
        snapshot = runner.history_snapshot(project)
        if snapshot["problems"]:
            problems.append(f"runner history validation rejected the register: {snapshot['problems']}")
        audit = _import_by_path("tabilet_audit", ROOT / "harness/tabilet_audit.py")
        index = _import_by_path("tabilet_index", ROOT / "harness/tabilet_index.py")
        connection = audit.open_database(pathlib.Path(tmp) / "state" / "audit.db")
        try:
            result = index.sync(connection, project)
            ids = {row[0] for row in connection.execute("SELECT milestone_id FROM index_milestones")}
        finally:
            connection.close()
        if result.get("diagnostics"):
            problems.append(f"SQLite index sync reported diagnostics: {result['diagnostics']}")
        if not ids:
            problems.append("SQLite projection is empty; the negative FND assertion would be vacuous")
        if any(str(identity).startswith("FND") for identity in ids):
            problems.append("SQLite projection treated a register ID as a milestone")
    return problems


@check("controller retirement rejects a reported P2 and accepts a clean review")
def controller_retirement_rejects_reported_p2():
    horizon = _import_by_path("_check_tabilet_horizon", ROOT / "harness/tabilet_horizon.py")

    def closure(findings):
        evidence = [{"phase": phase, "source": "model"} for phase in ("acceptance", "consolidation", "downstream")]
        evidence.append({"phase": "review", "source": "model", "findings": findings})
        return {"evidence": evidence, "review_iterations": 1}

    problems = []
    if not any("P0/P1/P2" in p for p in horizon._retirement_prerequisite_problems(closure([{"severity": "P2"}]))):
        problems.append("controller retirement accepted closure evidence whose latest review reports a P2")
    if horizon._retirement_prerequisite_problems(closure([])):
        problems.append("controller retirement rejected a clean review")
    return problems


def readme_contract_problems() -> list[str]:
    """Run README contracts without reporting unrelated documents' problems."""
    problems = link_problems(readme_only=True)
    for fn in (goal_examples, public_interfaces, goal_continuity_contract,
               protocol_identity_contract, suggested_goal_reference,
               harness_safety_contract, english_only_docs, sqlite_bundle_contract,
               site_contract, dsh_contract):
        problems.extend(problem for problem in fn() if problem.startswith("README.md"))
    return problems


@check("README-only verification retains focused coverage and full-suite boundaries")
def readme_verification_contract():
    instructions = repo_rules_text()
    return [f"AGENTS.md: missing README verification rule {token!r}" for token in (
        "python3 check.py --readme",
        "limited to the root `README.md`",
        "Code, protocols, repository instructions, and changes to other files require the",
        "full `python3 check.py`",
        "mkdocs build --strict",
    ) if token not in instructions]


def main(*, readme_only: bool = False) -> int:
    print(f"Checking {ROOT}\n")
    failures = 0
    checks = [("README links and public contracts", readme_contract_problems)] if readme_only else CHECKS
    for name, fn in checks:
        try:
            problems = fn()
        except Exception as exc:
            # A check that raises must not hide every check after it.
            problems = [f"check raised {type(exc).__name__}: {exc}"]
        print(f"  {'PASS' if not problems else 'FAIL'}  {name}")
        for problem in problems:
            print(f"          {problem}")
        failures += len(problems)

    if failures:
        print(f"\n{failures} problem(s) found.")
        return 1
    print(f"\nAll {len(checks)} checks passed.")
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    if "--no-cache" in sys.argv[1:]:
        USE_CACHE = False
        sys.argv.remove("--no-cache")
    if sys.argv[1:] == ["--sync-goal-protocol"]:
        raise SystemExit(sync_goal_protocol())
    if sys.argv[1:] == ["--sync-chapters"]:
        for bundle in CHAPTER_BUNDLES:
            path = ROOT / f"skills/memory-bank-{bundle}/scripts/current_chapters.py"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(chapter_helper_source())
        raise SystemExit(0)
    if sys.argv[1:] == [RETIREMENT_VALIDATOR_SYNC]:
        raise SystemExit(sync_retirement_validators())
    if sys.argv[1:] == ["--readme"]:
        raise SystemExit(main(readme_only=True))
    if sys.argv[1:]:
        raise SystemExit("usage: check.py [--no-cache] [--readme | --sync-goal-protocol | --sync-retirement-validator | --sync-chapters]")
    raise SystemExit(main())
