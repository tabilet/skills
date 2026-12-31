from __future__ import annotations

import contextlib
import hashlib
import http.server
import importlib.machinery
import importlib.util
import itertools
import json
import os
import pathlib
import shutil
import subprocess
import sqlite3
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
HARNESS = ROOT / "harness" / "tackle-memory-bank-api-loop"
CONTROLLER = ROOT / "harness" / "tabilet_controller.py"
BACKTICK = chr(96)
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("harness_under_test", str(HARNESS))
spec = importlib.util.spec_from_loader("harness_under_test", loader)
harness = importlib.util.module_from_spec(spec)
loader.exec_module(harness)
controller_loader = importlib.machinery.SourceFileLoader("controller_under_test", str(CONTROLLER))
controller_spec = importlib.util.spec_from_loader("controller_under_test", controller_loader)
controller = importlib.util.module_from_spec(controller_spec)
controller_loader.exec_module(controller)


def run(*cmd: str, cwd: pathlib.Path, env: dict[str, str] | None = None):
    return subprocess.run(
        list(cmd),
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def enable_audit(repo):
    sys.path.insert(0, str(HARNESS.parent))
    import tabilet_audit as audit
    database = audit.default_database_path(project_root=repo)
    with contextlib.closing(audit.open_database(database, project_roots=[repo])) as connection:
        audit.ensure_project_ignore(repo, database)
        audit.set_audit_enabled(connection, repo, True)
    run('git', 'add', 'tabilet/.gitignore', cwd=repo)
    result = run('git', 'commit', '-qm', 'Enable optional audit ignore rules', cwd=repo)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return database


def marker(value: str) -> str:
    return BACKTICK + value + BACKTICK


def make_repo(root: pathlib.Path, state: str | None = None) -> pathlib.Path:
    state = state or marker("[ ]")
    (root / "tabilet/memory-bank").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Agent guide\n", encoding="utf-8")
    (root / "tabilet/memory-bank" / "milestone.md").write_text(
        "# Milestone\n\n## M01 - Delivery\n\n**Acceptance.** Feature works.\n", encoding="utf-8"
    )
    (root / "tabilet/memory-bank" / "status-M01.md").write_text(
        "# Status\n\n| Item | State | Notes |\n|---|---|---|\n"
        f"| Implement feature | {state} | Keep this note. |\n",
        encoding="utf-8",
    )
    run("git", "init", "-q", cwd=root)
    run("git", "config", "--local", "user.name", "Harness Test", cwd=root)
    run("git", "config", "--local", "user.email", "harness@example.test", cwd=root)
    run("git", "add", "-A", cwd=root)
    run(
        "git",
        "-c",
        "user.name=Harness Test",
        "-c",
        "user.email=harness@example.test",
        "commit",
        "-qm",
        "initial",
        cwd=root,
    )
    return root


class QueueHandler(http.server.BaseHTTPRequestHandler):
    responses: list[tuple[int, dict[str, str], dict]] = []
    requests: list[dict] = []

    def do_POST(self) -> None:
        size = int(self.headers.get("Content-Length", "0"))
        self.__class__.requests.append(json.loads(self.rfile.read(size)))
        status, headers, body = self.__class__.responses.pop(0)
        encoded = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format: str, *args: object) -> None:
        return


@contextlib.contextmanager
def fake_api(responses):
    QueueHandler.responses = list(responses)
    QueueHandler.requests = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QueueHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", QueueHandler
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def harness_env(tmp: str, **extra: str) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": tmp,
        "LLM_MODEL": "test-model",
        "LLM_MAX_RETRIES": "0",
        "MAX_RUNS": "1",
    }
    env.update(extra)
    return env


def openai_response(content: str, finish_reason: str = "stop") -> dict:
    return {
        "choices": [{"message": {"content": content}, "finish_reason": finish_reason}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 4},
    }


def retirement_text(status: str, milestone_id: str = "M01", **fields: str) -> str:
    metadata = {
        "Milestone": milestone_id,
        "Outcome": "completed",
        "Retired": "2026-09-12",
        "Source status": f"tabilet/memory-bank/status-{milestone_id}.md",
        "Source specification": f"tabilet/memory-bank/milestone.md#{milestone_id.lower()}-delivery",
        "Evidence": "unversioned",
        "Worktree": "unversioned",
        "Review": "passed",
        "Review iterations": "2",
        "Verification": "tests passed; review found no blocking issues",
        "Consolidated into": "no current-truth change",
    }
    metadata.update(fields)
    specification = (
        f"## {milestone_id} - Delivery\n\n**Acceptance.** Feature works.\n\n"
        # A task-looking row in a spec is not executable state.
        f"Example only:\n| Not a task | {marker('[ ]')} | Example |\n"
        "```text\n## Status record\n```\n"
    )
    fence = BACKTICK * 5
    return (
        f"# Retired milestone {milestone_id}\n\n"
        + "\n".join(f"**{key}.** {value}" for key, value in metadata.items())
        + f"\n\n## Milestone specification\n\n{fence}markdown\n"
        + specification
        + f"{fence}\n\n## Status record\n\n{fence}markdown\n"
        + status
        + f"{fence}\n"
    )


def retire_fixture(repo: pathlib.Path, milestone_id: str = "M01", **fields: str) -> pathlib.Path:
    source = repo / "tabilet/memory-bank" / f"status-{milestone_id}.md"
    history = repo / "tabilet" / "docs" / "history"
    history.mkdir(parents=True, exist_ok=True)
    destination = history / source.name
    destination.write_text(retirement_text(source.read_text(), milestone_id, **fields))
    source.unlink()
    index = history / "index.md"
    previous = index.read_text() if index.exists() else (
        "# History\n\n| Milestone | Outcome | Retired | Record | Summary |\n"
        "|---|---|---|---|---|\n"
    )
    index.write_text(
        previous + f"| {milestone_id} | {fields.get('Outcome', 'completed')} | 2026-09-12 | "
        f"[{milestone_id}](status-{milestone_id}.md) | Delivery |\n"
    )
    (repo / "tabilet/memory-bank" / "milestone.md").write_text(
        "# Milestones\n\n[History](../docs/history/index.md)\n"
    )
    return destination


class RetirementValidatorTests(unittest.TestCase):
    command = (sys.executable, "-I", "-B", str(ROOT / "skills/memory-bank-goal/scripts/validate_retirement.py"))

    def test_installed_validators_accept_clean_envelope_and_report_p20_fields(self) -> None:
        status = "# Status P23\n\nReview gate iterations: 4\n\n| Task | `[+]` | Verified. |\n"
        clean = retirement_text(status, "P23", **{
            "Evidence": "a" * 40, "Worktree": "includes uncommitted changes", "Review iterations": "4",
        })
        annotated = retirement_text(status.replace("P23", "P20"), "P20", **{
            "Evidence": "a" * 40 + " (review-4 records commit " + "b" * 40 + ")",
            "Worktree": "includes untracked suggested.txt (SHA-256 recorded)",
            "Review": "PASS at iteration 4/10 (result link)", "Review iterations": "4",
        })
        with self.assertRaisesRegex(ValueError, "evidence must be a full commit or unversioned"):
            harness.retired_record(annotated, "status-P20.md", first_column=False)
        for name in ("goal", "next", "propose"):
            with self.subTest(skill=name), tempfile.TemporaryDirectory() as tmp:
                directory = pathlib.Path(tmp)
                script = directory / "scripts/validate_retirement.py"
                script.parent.mkdir()
                shutil.copyfile(ROOT / "skills" / f"memory-bank-{name}" / "scripts" / script.name, script)
                passing = directory / "status-P23.md"
                failing = directory / "status-P20.md"
                passing.write_bytes(clean.encode().replace(b"\n", b"\r\n"))
                failing.write_text(annotated, encoding="utf-8")
                digest = hashlib.sha256(passing.read_bytes()).hexdigest()
                result = run(sys.executable, "-I", "-B", str(script), "--", str(passing), cwd=directory)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("accepted sha256:" + digest, result.stdout)
                result = run(sys.executable, "-I", "-B", str(script), "--", str(failing), str(passing), cwd=directory)
                self.assertEqual(result.returncode, 1)
                self.assertIn("accepted sha256:" + digest, result.stdout)
                for message in (
                    "Evidence must be a full Git commit",
                    "Worktree must be clean, includes uncommitted changes, or unversioned",
                    "Review must say passed with a positive Review iterations count",
                ):
                    self.assertIn("status-P20.md: " + message, result.stderr)
                self.assertEqual(failing.read_text(encoding="utf-8"), annotated)

    def test_metadata_diagnostics_preserve_strict_parser_decisions(self) -> None:
        delivered = "# Status\n\n| Task | `[+]` | Verified. |\n"
        cancelled = delivered.replace("`[+]`", "`[X]`")
        cases = [
            ("status-M01.md", "M01", delivered, {}),
            ("amend-M01-01.md", "M01-01", delivered, {"Source status": "tabilet/memory-bank/amend-M01-01.md"}),
            ("status-M01.md", "M01", cancelled, {
                "Outcome": "cancelled", "Review": "not run", "Review iterations": "0", "Disposition": "Owner withdrew",
            }),
            ("status-M01.md", "M01", cancelled, {
                "Outcome": "superseded", "Review": "not run", "Review iterations": "0",
                "Disposition": "Owner selected the replacement", "Successor": "M02",
            }),
            ("option-M01-01.md", "M01-01", "# Deferred option\n", {
                "Source status": "tabilet/memory-bank/option-M01-01.md",
                "Outcome": "cancelled", "Review": "not applicable", "Review iterations": "0", "Disposition": "Owner declined",
            }),
            ("status-M01.md", "M01", delivered, {
                "Review": "waived by owner", "Review iterations": "12", "Review limit": "12",
                "Review limit approval": "Owner approved 12", "Review waiver": "Owner accepted without review",
            }),
            ("status-M01.md", "M01", delivered, {
                "Review": "legacy", "Review iterations": "not recorded", "Legacy closure": "Predates the review gate",
            }),
        ]
        for name, identity, status, fields in cases:
            with self.subTest(name=name, fields=fields):
                candidate = retirement_text(status, identity, **fields)
                accepted = harness.retired_record(candidate, name, first_column=False)
                self.assertEqual(harness.retired_record(
                    candidate, name, first_column=False, collect_metadata_errors=True), accepted)
        for evidence, worktree, review, iterations, limit in itertools.product(
            ("unversioned", "a" * 40, "annotated", ""),
            ("unversioned", "clean", "dirty", ""),
            ("passed", "legacy", "not run", "waived by owner", "PASS note", ""),
            ("0", "2", "11", "not recorded", ""),
            ("10", "11", "bad"),
        ):
            candidate = retirement_text(delivered, **{
                "Evidence": evidence, "Worktree": worktree, "Review": review,
                "Review iterations": iterations, "Review limit": limit,
            })
            with self.subTest(evidence=evidence, worktree=worktree, review=review, count=iterations, limit=limit):
                try:
                    accepted = harness.retired_record(candidate, "status-M01.md", first_column=False)
                except ValueError:
                    with self.assertRaises(ValueError):
                        harness.retired_record(candidate, "status-M01.md", first_column=False,
                                               collect_metadata_errors=True)
                else:
                    self.assertEqual(harness.retired_record(
                        candidate, "status-M01.md", first_column=False, collect_metadata_errors=True), accepted)

    def test_first_error_and_collected_metadata_messages(self) -> None:
        delivered = "# Status M01\n\n| Task | `[+]` | Verified. |\n"
        with self.assertRaises(ValueError) as calendar_error:
            harness.datetime.date.fromisoformat("2026-02-31")
        cases = (
            ({"Evidence": ""}, "missing retirement metadata", "missing retirement fields: Evidence"),
            ({"Milestone": "M02"}, "retired milestone ID does not match its filename", "Milestone must be M01"),
            ({"Source status": "elsewhere.md"}, "source status path does not match the retired ID",
             "Source status must be tabilet/memory-bank/status-M01.md or memory-bank/status-M01.md"),
            ({"Source specification": "elsewhere.md"}, "missing original milestone specification anchor",
             "Source specification must be [tabilet/]memory-bank/milestone.md#<anchor>"),
            ({"Outcome": "stopped"}, "invalid retirement outcome", "Outcome must be completed, cancelled, or superseded"),
            ({"Retired": "12/23/2026"}, "retirement date must use YYYY-MM-DD", "Retired must use YYYY-MM-DD"),
            ({"Retired": "2026-02-31"}, str(calendar_error.exception),
             "Retired must be a valid calendar date in YYYY-MM-DD form"),
            ({"Evidence": "a" * 8}, "evidence must be a full commit or unversioned",
             "Evidence must be a full Git commit (40 or 64 lowercase hexadecimal digits) or unversioned"),
            ({"Worktree": "dirty"}, "invalid worktree provenance",
             "Worktree must be clean, includes uncommitted changes, or unversioned"),
            ({"Worktree": "clean"}, "inconsistent unversioned provenance",
             "Evidence and Worktree must both say unversioned when Git is absent"),
            ({"Review": "legacy"}, "legacy retirement requires a completed outcome, 'not recorded' iterations, and a Legacy closure note",
             "Review: legacy retirement requires a completed outcome, 'not recorded' iterations, and a Legacy closure note"),
            ({"Review limit": "eleven"}, "retirement review limit must be a positive integer",
             "Review limit must be a positive integer"),
            ({"Review limit": "11"}, "retirement above the default review limit needs approval provenance",
             "Review limit approval must identify the human approval for a limit above 10"),
            ({"Review": "waived by owner", "Review waiver": "Owner approved", "Review iterations": "11"},
             "owner review disposition needs the recorded closing-review counter within its limit",
             "Review iterations must be the recorded closing-review count within the approved limit"),
            ({"Review": "not run", "Review iterations": "0"},
             "a review that was not run needs a cancelled or superseded outcome, 0 iterations, and no delivered row",
             "Review: a review that was not run needs a cancelled or superseded outcome, 0 iterations, and no delivered row"),
            ({"Review": "waived by owner"}, "a completed retirement with a waived review needs its Review waiver source",
             "Review waiver must identify the owner approval for a waived completed retirement"),
            ({"Review iterations": "11"}, "retirement requires a passed review within its recorded limit (default 10)",
             "Review must say passed with a positive Review iterations count within its limit (default 10), "
             "or use an applicable owner disposition, legacy closure, or rowless option form"),
            ({"Outcome": "cancelled"}, "cancellation or supersession needs its authorized disposition",
             "Disposition must identify the owner decision for cancellation or supersession"),
            ({"Outcome": "superseded", "Disposition": "Owner approved"}, "supersession needs its accepted successor",
             "Successor must name the accepted replacement"),
        )
        for fields, first_error, diagnostic in cases:
            candidate = retirement_text(delivered, **fields)
            with self.subTest(fields=fields):
                with self.assertRaises(ValueError) as caught:
                    harness.retired_record(candidate, "status-M01.md", first_column=False)
                self.assertEqual(str(caught.exception), first_error)
                with self.assertRaises(ValueError) as caught:
                    harness.retired_record(candidate, "status-M01.md", first_column=False, collect_metadata_errors=True)
                self.assertEqual(str(caught.exception).splitlines(), [diagnostic])

    def test_default_structural_error_messages(self) -> None:
        status = "# Status M01\n\n| Task | `[+]` | Verified. |\n"
        text = retirement_text(status)
        cases = (
            ("other.md", text, "invalid retired status ID or child suffix"),
            ("status-M01.md", text.replace("## Status record\n\n`````markdown", "## Ledger\n\n`````markdown"),
             "expected Milestone specification and Status record sections"),
            ("status-M01.md", text.replace("**Review.** passed", "**Review.** passed\n**Review.** passed"),
             "duplicate retirement field: Review"),
            ("status-M01.md", text.replace("## Status record\n\n`````markdown", "## Status record\n\n`````text"),
             "expected one fenced markdown document"),
            ("status-M01.md", text + "Prose after the closing fence.\n", "document fence closes early or is missing"),
            ("status-M01.md", retirement_text("\n"), "retired source documents are empty"),
            ("status-M01.md", text.replace("## M01 - Delivery", "## M02 - Delivery"),
             "retired specification does not match its milestone ID"),
            ("status-M01.md", text.replace("| `[+]` | Verified.", "| `[x]` | Verified."),
             "retired task has an line 3: unknown or non-backticked state marker"),
            ("status-M01.md", text.replace("| `[+]` | Verified.", "| `[ ]` | Verified."),
             "retired status must contain only closed task rows"),
            ("status-M01.md", text.replace("| `[+]` | Verified.", "| `[-]` | Verified."),
             "closed-historical row has no named successor"),
        )
        for name, candidate, message in cases:
            with self.subTest(message=message), self.assertRaises(ValueError) as caught:
                harness.retired_record(candidate, name, first_column=False)
            self.assertEqual(str(caught.exception), message)

    def test_collect_reports_missing_fields_malformed_fields_and_fence(self) -> None:
        text = retirement_text("# Status M01\n\n| Task | `[+]` | Verified. |\n", **{
            "Evidence": "", "Verification": "", "Worktree": "dirty",
            "Review": "PASS at iteration 2/10 (review result)",
        }).replace("## Status record\n\n`````markdown", "## Status record\n\n`````text")
        with self.assertRaises(ValueError) as caught:
            harness.retired_record(text, "status-M01.md", first_column=False, collect_metadata_errors=True)
        lines = str(caught.exception).splitlines()
        self.assertEqual(lines[:3], [
            "missing retirement fields: Evidence, Verification",
            "Worktree must be clean, includes uncommitted changes, or unversioned",
            "Status record: expected one fenced markdown document",
        ])
        self.assertTrue(lines[3].startswith("Review must say passed"))
        text = retirement_text("| Task | `[+]` | Verified. |\n", **{"Review": "", "Review iterations": "unknown"})
        with self.assertRaises(ValueError) as caught:
            harness.retired_record(text, "status-M01.md", collect_metadata_errors=True)
        self.assertEqual(str(caught.exception).splitlines(), [
            "missing retirement fields: Review",
            "Review iterations must be a nonnegative integer or not recorded for a legacy closure",
        ])

    def test_reader_errors_and_review_conflicts_fail_but_warnings_pass(self) -> None:
        clean = "# Status P23\n\n| Task | `[+]` | Verified. |\n"
        cases = (
            (clean.replace("# Status P23", "# Status P22"), "2", ("historical status identity does not match the record",)),
            (clean + "\n**Review gate iterations.** 1\n", "2", ("retained review counter conflicts with retirement metadata",)),
            (clean.replace("| Task", (
                "**Verification.** Whole review `1/10 PASS` and cited live run `1/3 PASS`.\n\n"
                "The review result was later invalidated after Whole review 1/3 PASS.\n\n| Task"
            )), "1", ("conflicting whole review result", "ambiguous recorded review-result reference")),
        )
        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp)
            candidate = directory / "status-P23.md"
            for status, iterations, diagnostics in cases:
                with self.subTest(diagnostics=diagnostics):
                    record = retirement_text(status, "P23", **{"Review iterations": iterations})
                    harness.retired_record(record, candidate.name, first_column=False)
                    candidate.write_text(record, encoding="utf-8")
                    result = run(*self.command, "--", str(candidate), cwd=directory)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(result.stdout, "")
                    for diagnostic in diagnostics:
                        self.assertIn(diagnostic, result.stderr)
            candidate.write_text(retirement_text(
                clean + "\n## Review\n\nReview: passed\nThe review took two hours.\n", "P23"), encoding="utf-8")
            result = run(*self.command, "--", str(candidate), cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('warning: unrecognized review wording: "The review took two hours"', result.stderr)
            self.assertIn("accepted sha256:", result.stdout)

    def test_extended_review_approval_warns_without_hiding_other_blockers(self) -> None:
        template = ROOT / "template/tabilet/memory-bank/status-M01.md"
        status = template.read_text(encoding="utf-8").replace('| `[ ]` | [Notes.] |', '| `[+]` | Verified. |')
        fields = {
            "Review iterations": "11",
            "Review limit": "12",
            "Review limit approval": "The owner approved the review limit increase to 12.",
        }
        approval_warning = "recorded review limit approval is ambiguous or unsupported"
        counter_conflict = "retained review counter conflicts with retirement metadata"
        contradictory = "\n## Review\n\nReview: passed\nThe review took two hours.\n\n**Review gate iterations.** 10\n"
        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp)
            candidate = directory / "status-M01.md"
            for extra, blockers in (("", []), (contradictory, [counter_conflict])):
                with self.subTest(blockers=blockers):
                    text = retirement_text(status + extra, **fields)
                    historical = harness.historical_record(text, candidate.name)
                    self.assertEqual(historical["blockers"], [approval_warning, *blockers])
                    candidate.write_text(text, encoding="utf-8")
                    result = run(*self.command, "--", str(candidate), cwd=directory)
                    self.assertEqual(result.returncode, int(bool(blockers)), result.stderr)
                    self.assertEqual(result.stderr.count(f"{candidate}: warning: {approval_warning}\n"), 1)
                    if blockers:
                        self.assertIn(f"{candidate}: {counter_conflict}\n", result.stderr)
                        self.assertIn('warning: unrecognized review wording: "The review took two hours"', result.stderr)
                        self.assertEqual(result.stdout, "")
                    else:
                        self.assertIn("accepted sha256:", result.stdout)

            for override, diagnostic in (
                ({"Review limit approval": ""}, "Review limit approval must identify"),
                ({"Review iterations": "13"}, "Review must say passed"),
            ):
                with self.subTest(override=override):
                    candidate.write_text(retirement_text(status, **{**fields, **override}), encoding="utf-8")
                    result = run(*self.command, "--", str(candidate), cwd=directory)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn(diagnostic, result.stderr)
                    self.assertNotIn(approval_warning, result.stderr)

    def test_index_preview_checks_identity_shape_and_exact_outcome(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp)
            candidate, index = directory / "status-M01.md", directory / "index.md"
            text = retirement_text("| Task | `[+]` | Verified. |\n")
            candidate.write_text(text, encoding="utf-8")
            header = "| Milestone | Outcome | Retired | Record | Summary |\n|---|---|---|---|---|\n"
            valid = "| M01 | completed | 2026-09-12 | [M01](status-M01.md) | Delivered |\n"
            for row, diagnostic in (
                (valid, ""),
                (valid + valid, "missing, duplicate, or inconsistent history index entry"),
                (valid.replace("completed", "superseded"), "missing, duplicate, or inconsistent history index entry"),
                (valid.replace("status-M01.md", "status-M02.md"), "missing, duplicate, or inconsistent history index entry"),
                (valid.replace("Delivered", "`old | summary`"), "new retirement index entry requires a legacy summary repair"),
            ):
                with self.subTest(row=row):
                    index.write_text(header + row, encoding="utf-8")
                    result = run(*self.command, "--index", str(index), "--", str(candidate), cwd=directory)
                    self.assertEqual(result.returncode, bool(diagnostic), result.stderr)
                    if diagnostic:
                        self.assertIn(diagnostic, result.stderr)
            candidate.write_text(text.replace("**Milestone.** M01\n", "**Milestone.** M01  \n"), encoding="utf-8")
            index.write_text(header + valid, encoding="utf-8")
            result = run(*self.command, "--index", str(index), "--", str(candidate), cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("accepted sha256:", result.stdout)

    def test_cli_usage_and_invalid_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp)
            candidate = directory / "status-M01.md"
            link = directory / "status-M02.md"
            link.symlink_to(candidate)
            for args in ((), ("--expect-sha256", "A" * 64, "--", candidate),
                         ("--expect-sha256", "a" * 64, "--", candidate, link)):
                with self.subTest(args=args):
                    result = run(*self.command, *map(str, args), cwd=directory)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("usage:", result.stderr)
            for path in (candidate, link):
                result = run(*self.command, "--", str(path), cwd=directory)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"expected a regular retirement candidate: {path.name}", result.stderr)
            candidate.write_text(retirement_text("| Task | `[+]` | Verified. |\n"), encoding="utf-8")
            result = run(*self.command[:3], "-OO", self.command[3], "--", str(candidate), cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_recheck_rejects_changed_destination_and_staged_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = pathlib.Path(tmp)
            directory = scratch / "repo"
            directory.mkdir()
            self.assertEqual(run("git", "init", "-q", cwd=directory).returncode, 0)
            history = directory / "history/status-M01.md"
            active = directory / "active/status-M01.md"
            for path in (history, active):
                path.parent.mkdir()
            original_status = b"# Status M01\n\n| Task | `[+]` | Verified. |\n"
            active.write_bytes(original_status)
            original = retirement_text(original_status.decode()).encode()
            history.write_bytes(original)
            digest = hashlib.sha256(original).hexdigest()
            command = (*self.command, "--expect-sha256", digest, "--")
            self.assertEqual(run(*command, str(history), cwd=directory).returncode, 0)

            history.write_bytes(original.replace(b"tests passed", b"tests passed again"))
            changed = run(*command, str(history), cwd=directory)
            self.assertEqual(changed.returncode, 1)
            self.assertIn("candidate SHA-256 changed", changed.stderr)
            self.assertEqual(run("git", "add", "history/status-M01.md", cwd=directory).returncode, 0)
            history.write_bytes(original)
            staged = scratch / history.name
            staged.write_bytes(subprocess.check_output(
                ["git", "show", ":history/status-M01.md"], cwd=directory))
            changed = run(*command, str(staged), cwd=directory)
            self.assertEqual(changed.returncode, 1)
            self.assertIn("candidate SHA-256 changed", changed.stderr)
            self.assertEqual(active.read_bytes(), original_status)
            self.assertEqual(history.read_bytes(), original)

            self.assertEqual(run("git", "config", "core.autocrlf", "true", cwd=directory).returncode, 0)
            working = original.replace(b"\n", b"\r\n")
            history.write_bytes(working)
            self.assertEqual(run("git", "add", "history/status-M01.md", cwd=directory).returncode, 0)
            staged.write_bytes(subprocess.check_output(
                ["git", "show", ":history/status-M01.md"], cwd=directory))
            self.assertEqual(working.replace(b"\r\n", b"\n"), staged.read_bytes())
            result = run(*command, str(staged), cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"accepted sha256:{digest}", result.stdout)


class RetirementTests(unittest.TestCase):
    def test_historical_section_and_heading_variants_preserve_documents(self) -> None:
        status = f"# Status\n\n| Task | {marker('[+]')} | evidence |\n"
        original = retirement_text(status, "M153")
        text = original.replace("## M153 - Delivery", "### M153 - Delivery").replace(
            "## Status record\n\n`````markdown\n# Status", "## Final status\n\n`````markdown\n# Status")
        record = harness.retired_record(text, "status-M153.md", historical=True)
        self.assertEqual(record['status'], status)
        self.assertIn('### M153 - Delivery', record['specification'])
        with self.assertRaises(ValueError):
            harness.retired_record(text, "status-M153.md")
        with self.assertRaisesRegex(ValueError, 'specification does not match'):
            harness.retired_record(text.replace('### M153 - Delivery', '### M152 - Delivery'),
                                   'status-M153.md', historical=True)
        with self.assertRaisesRegex(ValueError, 'only closed'):
            harness.retired_record(text.replace('`[+]`', '`[ ]`'),
                                   'status-M153.md', historical=True)

    def test_review_state_table_is_not_a_task_table(self) -> None:
        status = (
            '| Item | State | Notes |\n|---|---|---|\n'
            '| Deliver | `[+]` | done |\n\n## Milestone review\n\n'
            '| Iteration | State | Findings |\n|---|---|---|\n'
            '| 1 | findings fixed | checked |\n| 2 | passed | clean |\n'
            '| 3 | `[~]` | a review marker is not an executable task |\n'
        )
        self.assertEqual(harness.status_marker_problems(status), [])
        self.assertEqual([r['item'] for r in harness.status_rows(status)], ['Deliver'])
        self.assertEqual(harness.retired_record(retirement_text(status), 'status-M01.md')['status'], status)
        # Review prose must not hide a malformed task table that follows it.
        bad = status + '\n| Task | State | Notes |\n|---|---|---|\n| Later | done | wrong |\n'
        self.assertEqual(len(harness.status_marker_problems(bad)), 1)
        with self.assertRaisesRegex(ValueError, 'non-backticked'):
            harness.retired_record(retirement_text(bad), 'status-M01.md')

    def test_retired_specification_identity_cannot_be_substituted(self) -> None:
        text = retirement_text(f"| Task | {marker('[+]')} | Verified |\n")
        with self.assertRaisesRegex(ValueError, "specification does not match"):
            harness.retired_record(text.replace("## M01 - Delivery", "## M02 - Other"), "status-M01.md")
        with self.assertRaisesRegex(ValueError, "invalid retired status ID"):
            harness.retired_record(text.replace("M01", "M00"), "status-M00.md")

    def test_fence_with_info_string_does_not_end_literal_example(self) -> None:
        text = (
            "```markdown\n```text\n"
            f"| Hidden | {marker('[ ]')} | example |\n"
            "```\n"
            f"| Real | {marker('[+]')} | evidence |\n"
        )
        self.assertEqual([row["item"] for row in harness.status_rows(text)], ["Real"])

    def test_literal_documents_and_unversioned_provenance_round_trip(self) -> None:
        status = f"# Status\n\n| Task | {marker('[+]')} | Preserve this. |\n"
        record = harness.retired_record(retirement_text(status), "status-M01.md")
        self.assertEqual(record["status"], status)
        self.assertIn("Not a task", record["specification"])
        self.assertEqual(len(harness.status_rows(record["status"])), 1)
        self.assertEqual(record["metadata"]["Evidence"], "unversioned")

    def test_invalid_closure_and_provenance_are_rejected(self) -> None:
        status = f"| Task | {marker('[+]')} | Verified |\n"
        for fields in (
            {"Review": "failed"}, {"Review iterations": "11"},
            {"Evidence": "abc123"}, {"Evidence": "a" * 40},
            {"Retired": "yesterday"}, {"Outcome": "cancelled"},
            {"Outcome": "superseded", "Disposition": "User authorized replacement"},
            {"Milestone": "M02"}, {"Verification": ""},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(status, **fields), "status-M01.md")

    def test_retirement_preserves_an_explicit_review_ceiling(self) -> None:
        status = f"| Task | {marker('[+]')} | Verified |\n"
        approved = {"Review limit": "30", "Review limit approval": "Owner approved ceiling 30 in launch request"}
        for count in ("11", "30"):
            record = harness.retired_record(
                retirement_text(status, **approved, **{"Review iterations": count}), "status-M01.md")
            self.assertEqual(record["metadata"]["Review iterations"], count)
            self.assertEqual(record["metadata"]["Review limit"], "30")
        for fields in (
            {**approved, "Review iterations": "31"},
            {**approved, "Review iterations": "11", "Review limit approval": ""},
            {"Review limit": "1", "Review iterations": "2"},
            *({"Review limit": value} for value in ("0", "-1", "1.5", "true", "unlimited")),
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(status, **fields), "status-M01.md")

    def test_extended_root_retirement_keeps_the_api_review_ceiling(self) -> None:
        for identity in ('M99', 'M100', 'M130', 'M153'):
            for iterations, limit, rejected in (('10', '10', False), ('25', '30', True)):
                with self.subTest(identity=identity, iterations=iterations), tempfile.TemporaryDirectory() as tmp:
                    repo = make_repo(pathlib.Path(tmp) / 'repo', marker('[~]'))
                    bank = repo / 'tabilet/memory-bank'
                    (bank / 'status-M01.md').rename(bank / f'status-{identity}.md')
                    milestone = bank / 'milestone.md'
                    milestone.write_text(milestone.read_text().replace('M01', identity))
                    before = harness.row_snapshot(repo)
                    status = bank / f'status-{identity}.md'
                    status.write_text(status.read_text().replace(marker('[~]'), marker('[+]')))
                    retired = retire_fixture(repo, identity, **{
                        'Review iterations': iterations, 'Review limit': limit,
                        'Review limit approval': 'agent says approved',
                    })
                    original = retired.read_bytes()
                    after = harness.row_snapshot(repo)
                    problems = harness.validate_row_transition(before, after, (status.name, 'Implement feature', 1))
                    if rejected:
                        self.assertTrue(any('fixed review limit of 10' in problem for problem in problems), problems)
                    else:
                        self.assertEqual([], problems)
                    self.assertEqual(original, retired.read_bytes())

    def test_new_api_retirement_cannot_self_authorize_a_larger_review_limit(self) -> None:
        for count, limit, rejected in (("10", "10", False), ("25", "30", True), ("2", "30", True)):
            with self.subTest(count=count, limit=limit), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
                before = harness.row_snapshot(repo)
                status = repo / "tabilet/memory-bank/status-M01.md"
                status.write_text(status.read_text().replace(marker("[~]"), marker("[+]")))
                retire_fixture(repo, **{"Review iterations": count, "Review limit": limit,
                                       "Review limit approval": "agent says owner approved"})
                problems = harness.validate_row_transition(
                    before, harness.row_snapshot(repo), ("status-M01.md", "Implement feature", 1))
                if rejected:
                    self.assertTrue(any("fixed review limit of 10" in p for p in problems), problems)
                else:
                    self.assertEqual([], problems)

    def test_owner_review_dispositions_are_readable_history(self) -> None:
        delivered = f"| Task | {marker('[+]')} | Delivered; closing review deferred |\n"
        withdrawn = f"| Task | {marker('[X]')} | Withdrawn before work started |\n"
        waiver = {"Review": "waived by owner", "Review iterations": "1",
                  "Review waiver": "Owner reply 'cleanup: yes' on 2026-12-01"}
        cancelled = {"Outcome": "cancelled", "Disposition": "Owner withdrew the milestone on 2026-12-01"}
        accepted = (
            (delivered, waiver),
            (delivered, {**waiver, "Review iterations": "0"}),
            # A cancelled or superseded record carries the waiver in its Disposition.
            (delivered, {"Review": "waived by owner", "Review iterations": "0", "Outcome": "superseded",
                         "Disposition": "Owner superseded it and waived the deferred review",
                         "Successor": "M02"}),
            (withdrawn, {**cancelled, "Review": "not run", "Review iterations": "0"}),
            # The milestone's own closing-review counter may exceed 10 only with approval.
            (delivered, {**waiver, "Review iterations": "12", "Review limit": "12",
                         "Review limit approval": "Owner approved ceiling 12"}),
        )
        for status, fields in accepted:
            with self.subTest(fields=fields):
                record = harness.retired_record(retirement_text(status, **fields), "status-M01.md")
                self.assertEqual(record["metadata"]["Review"], fields["Review"])
        rejected = (
            {**waiver, "Review waiver": ""},
            {**waiver, "Review iterations": "not recorded"},
            {**waiver, "Review iterations": "11"},
            {"Review": "not run", "Review iterations": "0"},
            # Delivered work needs an explicit waiver, never "not run".
            {**cancelled, "Review": "not run", "Review iterations": "0"},
            {**cancelled, "Review": "waived", "Review iterations": "0"},
        )
        for fields in rejected:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(delivered, **fields), "status-M01.md")
        # Undelivered rows isolate the counter rule: "not run" never ran a review.
        for count in ("1", "2"):
            with self.subTest(withdrawn_count=count), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(withdrawn, **{
                    **cancelled, "Review": "not run", "Review iterations": count}), "status-M01.md")

    def test_new_api_retirement_needs_a_passed_closing_review(self) -> None:
        for review, fields in (
            ("legacy", {"Review iterations": "not recorded", "Legacy closure": "agent says it predates the gate"}),
            ("waived by owner", {"Review iterations": "0", "Review waiver": "agent says owner waived"}),
            ("not run", {"Review iterations": "0", "Outcome": "cancelled",
                         "Disposition": "agent says owner withdrew it"}),
        ):
            with self.subTest(review=review), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
                before = harness.row_snapshot(repo)
                status = repo / "tabilet/memory-bank/status-M01.md"
                final = marker("[X]") if review == "not run" else marker("[+]")
                status.write_text(status.read_text().replace(marker("[~]"), final))
                retire_fixture(repo, Review=review, **fields)
                problems = harness.validate_row_transition(
                    before, harness.row_snapshot(repo), ("status-M01.md", "Implement feature", 1))
                self.assertTrue(any("needs a passed closing review" in p for p in problems), problems)

    def test_legacy_closure_records_no_invented_review_count(self) -> None:
        status = f"| Task | {marker('[+]')} | Closed under the earlier procedure |\n"
        legacy = {
            "Review": "legacy",
            "Review iterations": "not recorded",
            "Legacy closure": "Closed before the persisted review gate was adopted.",
        }
        record = harness.retired_record(retirement_text(status, **legacy), "status-M01.md")
        self.assertEqual(record["metadata"]["Review"], "legacy")
        self.assertEqual(record["status"], status)
        for fields in (
            {**legacy, "Review iterations": "1"},
            {"Review": "legacy", "Review iterations": "not recorded"},
            {**legacy, "Outcome": "cancelled", "Disposition": "User authorized cancellation"},
            {"Review": "passed", "Review iterations": "not recorded"},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(status, **fields), "status-M01.md")

    def test_open_rows_and_unnamed_successors_prevent_retirement(self) -> None:
        for state in ("[ ]", "[~]", "[!]", "[-]"):
            with self.subTest(state=state), self.assertRaises(ValueError):
                harness.retired_record(
                    retirement_text(f"| Task | {marker(state)} | No outcome |\n"), "status-M01.md"
                )
        record = harness.retired_record(
            retirement_text(f"| Old attempt | {marker('[-]')} | successor: M02 / Retry |\n"),
            "status-M01.md",
        )
        self.assertIn("successor: M02", record["status"])

    def test_malformed_marker_cannot_hide_an_open_retired_task(self) -> None:
        for state in ("[ ]", "`[?]`", "`[x]`", "**[ ]**", "[ ](notes.md)",
                      "[+](abc123)", "[x](red.log)", "[~][log]", "[x][]", "[!]", "[?]"):
            with self.subTest(state=state), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(
                    f"| Finished | {marker('[+]')} | Verified |\n"
                    f"| Hidden task | {state} | Invalid marker |\n\n"
                    "[log]: red.log\n[x]: red.log\n[!]: blocked\n[?]: unknown\n"
                ), "status-M01.md")

    def test_split_table_cannot_hide_an_open_retired_task(self) -> None:
        for title in ('Second', '[Second](spec.md)'):
            with self.subTest(title=title), self.assertRaisesRegex(ValueError, 'repeat the State header'):
                harness.retired_record(retirement_text(
                    '| ID | Task | State |\n|---|---|---|\n'
                    '| M01.1 | First | `[+]` |\n\n'
                    f'| M01.2 | {title} | `[ ]` |\n'), 'status-M01.md')

    def test_retirement_accepts_evidence_links_but_not_hidden_bad_markers(self) -> None:
        status = ('| Item | State | Notes |\n|---|---|---|\n'
                  '| Finished | `[+]` | Verified |\n\n'
                  '| Check | Evidence |\n|---|---|\n'
                  '| Regression | [RED](red.log) / [GREEN][pass] |\n\n'
                  '[pass]: green.log\n')
        record = harness.retired_record(retirement_text(status), 'status-M01.md')
        self.assertEqual(record['status'], status)
        self.assertEqual(len(harness.status_rows(record['status'])), 1)
        for marker_text in ('`[?]`', '[ ]', '`[x]`', '**[ ]**'):
            with self.subTest(marker=marker_text), self.assertRaises(ValueError):
                harness.retired_record(retirement_text(status.replace(
                    '[RED](red.log)', f'[RED](red.log) {marker_text}')), 'status-M01.md')

    def test_cancelled_and_superseded_records_keep_distinct_outcomes(self) -> None:
        status = f"| Old work | {marker('[X]')} | User cancelled it. |\n"
        for outcome in ("cancelled", "superseded"):
            with self.subTest(outcome=outcome):
                record = harness.retired_record(retirement_text(
                    status, Outcome=outcome, Disposition="User approved; consumers now depend on M02",
                    Successor="M02",
                ), "status-M01.md")
                self.assertEqual(record["metadata"]["Outcome"], outcome)

    def test_retirement_preserves_row_identity_and_earlier_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            source = repo / "tabilet/memory-bank" / "status-M01.md"
            source.write_text(source.read_text() + f"| Earlier | {marker('[+]')} | Evidence. |\n")
            before = harness.row_snapshot(repo)
            source.write_text(source.read_text().replace(marker("[~]"), marker("[+]")))
            retired = retire_fixture(repo)
            after = harness.row_snapshot(repo)
            self.assertEqual(harness.status_files(repo), [])
            self.assertEqual(harness.validate_row_transition(
                before, after, ("status-M01.md", "Implement feature", 1)
            ), [])
            retired.write_text(retired.read_text().replace("| Evidence. |", "| Changed old evidence. |"))
            problems = harness.validate_row_transition(before, harness.row_snapshot(repo))
            self.assertTrue(any("earlier row" in problem for problem in problems))

    def test_retirement_cannot_drop_original_status_prose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            source = repo / "tabilet/memory-bank" / "status-M01.md"
            source.write_text(source.read_text() + "\nImportant historical context.\n")
            before = harness.row_snapshot(repo)
            source.write_text(source.read_text().replace(marker("[ ]"), marker("[+]")))
            retired = retire_fixture(repo)
            retired.write_text(retired.read_text().replace("Important historical context.\n", ""))
            problems = harness.validate_row_transition(before, harness.row_snapshot(repo))
        self.assertTrue(any("discarded original status content" in problem for problem in problems))

    def test_status_template_says_how_an_api_run_updates_an_older_line(self) -> None:
        # The status template tells API runs to add below, inside the fence; keep that true.
        old = "Review iterations: 1/10; approval: default\n"
        new = old.replace("1/10", "2/10")
        fence = "```text\n%s```\n\n"
        cases = {
            "added below in the same fence": (fence % old, fence % (old + new), True),
            "changed in place": (fence % old, fence % new, False),
            "added below without a fence": (old + "\n", old + new + "\n", False),
            "written by this run": ("", fence % new, True),
        }
        for name, (start, end, accepted) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo")
                source = repo / "tabilet/memory-bank" / "status-M01.md"
                rows = source.read_text()
                source.write_text(start + rows)
                before = harness.row_snapshot(repo)
                source.write_text(end + rows.replace(marker("[ ]"), marker("[+]")))
                retire_fixture(repo)
                problems = harness.validate_row_transition(before, harness.row_snapshot(repo))
                self.assertEqual(accepted, not problems, problems)

    def test_retirement_cannot_summarize_away_the_original_specification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            before = harness.row_snapshot(repo)
            source = repo / "tabilet/memory-bank" / "status-M01.md"
            source.write_text(source.read_text().replace(marker("[ ]"), marker("[+]")))
            retired = retire_fixture(repo)
            retired.write_text(retired.read_text().replace("**Acceptance.** Feature works.", "A short summary."))
            problems = harness.validate_row_transition(before, harness.row_snapshot(repo))
        self.assertTrue(any("discarded original milestone specification" in p for p in problems))

    def test_history_index_and_active_location_must_agree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retired = retire_fixture(repo)
            self.assertEqual(harness.history_snapshot(repo)["problems"], [])
            source = repo / "tabilet/memory-bank" / "status-M01.md"
            source.write_text(f"| Duplicate | {marker('[ ]')} | New work |\n")
            self.assertTrue(any("duplicate active/retired" in p for p in harness.history_snapshot(repo)["problems"]))
            source.unlink()
            retired.unlink()
            self.assertTrue(any("missing or invalid" in p for p in harness.history_snapshot(repo)["problems"]))

    def test_retired_specification_must_leave_active_milestones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retire_fixture(repo)
            milestone = repo / "tabilet/memory-bank" / "milestone.md"
            milestone.write_text(milestone.read_text() + "\n## M01 - Delivery\n\nStill here.\n")
            problems = harness.history_snapshot(repo)["problems"]
        self.assertTrue(any("specification remains active" in p for p in problems))

    def test_existing_retired_records_and_knowledge_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retired = retire_fixture(repo)
            journal = repo / "tabilet" / "docs" / "history" / "knowledge.md"
            journal.write_text("# Retired knowledge\n\nOld lesson with source and replacement.\n")
            active = repo / "tabilet/memory-bank" / "status-M02.md"
            active.write_text(f"| New task | {marker('[ ]')} | Work |\n")
            before = harness.row_snapshot(repo)
            active.write_text(active.read_text().replace(marker("[ ]"), marker("[+]")))
            journal.write_text(journal.read_text() + "\nAnother retired lesson.\n")
            self.assertEqual(harness.validate_row_transition(before, harness.row_snapshot(repo)), [])
            retired.write_text(retired.read_text().replace("# Retired milestone", "# Rewritten milestone"))
            journal.write_text("# Erased knowledge\n")
            problems = harness.validate_row_transition(before, harness.row_snapshot(repo))
        self.assertTrue(any("previously retired record" in p for p in problems))
        self.assertTrue(any("knowledge history was rewritten" in p for p in problems))


class StatusParserTests(unittest.TestCase):
    def test_archive_and_status_ids_are_independent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "docs").mkdir()
            (repo / "tabilet/memory-bank").mkdir(parents=True)
            (repo / "tabilet" / "docs").mkdir(parents=True)
            (repo / "tabilet" / "docs" / "archive-A01.md").write_text("# Archive A01\n")
            status = repo / "tabilet/memory-bank" / "status-A01.md"
            status.write_text(f"| Item | {marker('[ ]')} | Notes |\n")
            self.assertEqual(harness.status_files(repo), [status])

    def test_parser_handles_indentation_escaped_pipes_and_fences(self) -> None:
        fence = BACKTICK * 3
        text = (
            f"  | A \\| B | {marker('[ ]')} | visible |\n"
            f"{fence}markdown\n"
            f"| Fake | {marker('[ ]')} | ignored |\n"
            f"{fence}\n"
            f"| Complete | {marker('[+]')} | visible |\n"
            f"| Historical | {marker('[-]')} | visible |\n"
        )
        rows = harness.status_rows(text)
        self.assertEqual(
            [(row["item"], row["state"]) for row in rows],
            [
                ("A | B", "pending"),
                ("Complete", "completed"),
                ("Historical", "historical"),
            ],
        )

    def test_transition_requires_one_actionable_row_to_finish_or_block(self) -> None:
        before = {
            "files": {"status-M01.md"},
            "states": {
                ("status-M01.md", "A", 1): "pending",
                ("status-M01.md", "B", 1): "completed",
            },
        }
        after = {
            "files": {"status-M01.md", "status-M02.md"},
            "states": {
                ("status-M01.md", "A", 1): "completed",
                ("status-M01.md", "B", 1): "completed",
                ("status-M02.md", "C", 1): "pending",
            },
        }
        self.assertEqual(harness.validate_row_transition(before, after), [])
        after["states"][("status-M01.md", "B", 1)] = "blocked"
        self.assertTrue(harness.validate_row_transition(before, after))

    def test_transition_accepts_historical_closure(self) -> None:
        key = ("status-M01.md", "Consumed attempt", 1)
        before = {"files": {"status-M01.md"}, "states": {key: "in_progress"}}
        after = {"files": {"status-M01.md"}, "states": {key: "historical"}}
        self.assertEqual(harness.validate_row_transition(before, after, key), [])

    def test_transition_must_close_the_preexisting_in_progress_row(self) -> None:
        active = ("status-M01.md", "Active", 1)
        other = ("status-M01.md", "Other", 1)
        before = {
            "files": {"status-M01.md"},
            "states": {active: "in_progress", other: "pending"},
        }
        after = {
            "files": {"status-M01.md"},
            "states": {active: "in_progress", other: "completed"},
        }
        problems = harness.validate_row_transition(before, after, active)
        self.assertTrue(any("pre-existing in-progress row" in problem for problem in problems))

    def test_lane_summary_counts_historical_rows_as_nonactionable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[-]"))
            summary = harness.lane_summary(repo)
        self.assertEqual(
            summary,
            [
                {
                    "file": "status-M01.md",
                    "actionable": 0,
                    "in_progress": 0,
                    "blocked": 0,
                    "historical": 1,
                }
            ],
        )

    def test_transition_rejects_removed_and_nonpending_new_rows(self) -> None:
        before = {
            "files": {"status-M01.md"},
            "states": {("status-M01.md", "A", 1): "pending"},
        }
        after = {
            "files": {"status-M02.md"},
            "states": {("status-M02.md", "New", 1): "completed"},
        }
        problems = harness.validate_row_transition(before, after)
        self.assertTrue(any("removed" in problem for problem in problems))
        self.assertTrue(any("not pending" in problem for problem in problems))


class ShellToolTests(unittest.TestCase):
    def test_tool_environment_is_minimal_and_provider_keys_never_forward(self) -> None:
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/tmp/home",
            "OPENAI_API_KEY": "provider-secret",
            "PROJECT_FLAG": "allowed",
            "UNRELATED_SECRET": "hidden",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            child = harness.tool_environment(["PROJECT_FLAG"])
        self.assertEqual(child["PROJECT_FLAG"], "allowed")
        self.assertNotIn("OPENAI_API_KEY", child)
        self.assertNotIn("UNRELATED_SECRET", child)

    def test_output_limit_is_combined_and_short_streams_are_unchanged(self) -> None:
        stdout, stderr, truncated = harness.bounded_output("o" * 80, "e" * 80, 100)
        self.assertTrue(truncated)
        self.assertLessEqual(len(stdout) + len(stderr), 100)
        self.assertEqual(harness.bounded_output("out", "err", 100), ("out", "err", False))

    def test_timeout_and_binary_output_are_json_serializable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            timed = harness.shell_tool(repo, "sleep 2", 1, 1000, False)
            binary = harness.shell_tool(repo, "printf '\\377'", 2, 1000, False)
        self.assertEqual(timed["exit_code"], 124)
        json.dumps(timed)
        json.dumps(binary)

    def test_json_extraction_accepts_braces_and_rejects_arrays(self) -> None:
        fence = BACKTICK * 3
        source = fence + "json\n" + '{"tool":"run_shell","cmd":"awk \'{print $1}\' file"}' + "\n" + fence
        self.assertEqual(harness.extract_json(source)["tool"], "run_shell")
        with self.assertRaises(ValueError):
            harness.extract_json("[]")


class ProviderTests(unittest.TestCase):
    def test_obsolete_archive_snapshot_capture_stops_before_execution(self) -> None:
        with mock.patch.object(sys, "argv", [str(HARNESS), "--model", "test"]), mock.patch.dict(
            os.environ, {}, clear=True
        ):
            args = harness.parse_args()
        self.assertFalse(args.audit_archives)
        with mock.patch.object(sys, "argv", [str(HARNESS), "--model", "test"]), mock.patch.dict(
            os.environ, {"TABILET_AUDIT_ARCHIVES": "1"}, clear=True
        ):
            with self.assertRaises(SystemExit) as stopped:
                harness.parse_args()
            self.assertEqual(stopped.exception.code, 2)

    def test_openai_retries_transient_response_and_reports_usage(self) -> None:
        responses = [
            (429, {"Retry-After": "0"}, {"error": "busy"}),
            (200, {}, openai_response('{"final":"done"}')),
        ]
        with fake_api(responses) as (base, handler):
            result = harness.call_openai(base, "secret", "model", [], None, 100, 2, 1)
        self.assertEqual(result["content"], '{"final":"done"}')
        self.assertEqual(result["usage"]["prompt_tokens"], 10)
        self.assertEqual(len(handler.requests), 2)

    def test_malformed_provider_json_has_stable_exit_code(self) -> None:
        with fake_api([(200, {}, b"not-json")]) as (base, _):
            with self.assertRaises(SystemExit) as stopped:
                harness._post_json(base + "/chat/completions", {}, {}, "Test API", 2, 0)
        self.assertEqual(stopped.exception.code, 22)

    def test_anthropic_payload_omits_sampling_by_default(self) -> None:
        body = {
            "content": [{"type": "text", "text": '{"final":"done"}'}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 8, "output_tokens": 3},
        }
        with fake_api([(200, {}, body)]) as (base, handler):
            result = harness.call_anthropic(
                base,
                "secret",
                "claude",
                [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
                None,
                100,
                2,
                0,
            )
        self.assertEqual(result["stop_reason"], "end_turn")
        self.assertNotIn("temperature", handler.requests[0])
        self.assertEqual(handler.requests[0]["system"], "s")

    def test_refusal_and_history_limit_have_stable_exit_codes(self) -> None:
        args = types.SimpleNamespace(
            max_runs=1,
            max_turns=1,
            max_history_chars=100_000,
            provider="openai",
            api_base="http://unused",
            api_key="",
            model="test",
            temperature=None,
            max_tokens=100,
            api_timeout=2,
            max_retries=0,
        )
        refusal = {
            "content": "cannot comply",
            "stop_reason": "stop",
            "refusal": "policy",
            "usage": {},
        }
        with mock.patch.object(harness, "call_llm", return_value=refusal):
            with self.assertRaises(SystemExit) as stopped:
                harness.one_agent_run(args, ROOT, 1, [], None)
        self.assertEqual(stopped.exception.code, 23)

        args.max_history_chars = 1
        with self.assertRaises(SystemExit) as stopped:
            harness.one_agent_run(args, ROOT, 1, [], None)
        self.assertEqual(stopped.exception.code, 31)


class PostRunGateTests(unittest.TestCase):
    def test_post_run_gate_precedence_is_preserved(self) -> None:
        repo = pathlib.Path("/unused")
        before_rows = {"states": {}}
        after_rows = {"states": {}}
        key = ("status-M01.md", "Implement feature", 1)

        with mock.patch.object(harness, "git_clean", return_value=False), \
                mock.patch.object(harness, "git_head") as head:
            result = harness.post_run_gates(repo, "before", "main", before_rows, after_rows, key)
        self.assertEqual(result["exit_code"], 5)
        head.assert_not_called()

        with mock.patch.object(harness, "git_clean", return_value=True), \
                mock.patch.object(harness, "git_head", return_value="before"), \
                mock.patch.object(harness, "git_branch") as branch:
            result = harness.post_run_gates(repo, "before", "main", before_rows, after_rows, key)
        self.assertEqual(result["exit_code"], 6)
        branch.assert_not_called()

        with mock.patch.object(harness, "git_clean", return_value=True), \
                mock.patch.object(harness, "git_head", return_value="after"), \
                mock.patch.object(harness, "git_branch", return_value="other"), \
                mock.patch.object(harness, "git_is_ancestor") as ancestor:
            result = harness.post_run_gates(repo, "before", "main", before_rows, after_rows, key)
        self.assertEqual(result["exit_code"], 9)
        ancestor.assert_not_called()

        with mock.patch.object(harness, "git_clean", return_value=True), \
                mock.patch.object(harness, "git_head", return_value="after"), \
                mock.patch.object(harness, "git_branch", return_value="main"), \
                mock.patch.object(harness, "git_is_ancestor", return_value=True), \
                mock.patch.object(harness, "validate_row_transition", return_value=["invalid row"]):
            result = harness.post_run_gates(repo, "before", "main", before_rows, after_rows, key)
        self.assertEqual(result["exit_code"], 8)
        self.assertEqual(result["row_problems"], ["invalid row"])


class ControllerCoreTests(unittest.TestCase):
    def controller_fixture(self, tmp: str):
        repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
        core = controller.load_runner_core()
        before_rows = core.row_snapshot(repo)
        selected = core.rows_in_state(repo, "in_progress")[0]
        before_head = core.git_head(repo)
        before_branch = core.git_branch(repo)
        args = types.SimpleNamespace(
            max_turns=3,
            max_history_chars=50000,
            provider="openai",
            api_base="https://api.example.test/v1",
            api_key="fake",
            model="fake-model",
            temperature=0,
            max_tokens=1000,
            api_timeout=5,
            max_retries=0,
            tool_timeout=5,
            max_tool_output=1000,
            allow_dangerous=False,
            tool_env={},
            max_runs=1,
        )

        def executor(target, cmd, timeout, max_output, allow_dangerous, env):
            self.assertEqual(cmd, "write selected task")
            status = target / "tabilet/memory-bank/status-M01.md"
            status.write_text(status.read_text().replace(marker("[~]"), marker("[+]")))
            (target / "feature.py").write_text("verified = True\n")
            return {"exit_code": 0, "stdout": "changed", "stderr": "", "truncated": False}

        responses = [
            {"content": json.dumps({"tool": "run_shell", "cmd": "write selected task"}),
             "stop_reason": "stop", "usage": {}},
            {"content": json.dumps({"final": "Implemented the selected task."}),
             "stop_reason": "stop", "usage": {}},
        ]
        with mock.patch.object(core, "call_llm", side_effect=responses) as provider:
            result = controller.run_controller_agent(
                core,
                args,
                repo,
                1,
                core.lane_summary(repo),
                selected,
                executor,
                "Work only on status-M01.md: Implement feature. Required checks: unit tests.",
            )
        provider.assert_called()
        after_rows = core.row_snapshot(repo)
        return repo, core, selected, before_rows, after_rows, before_head, before_branch, result

    def test_controller_model_uses_injected_executor_and_host_commit_seam(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (repo, core, selected, before_rows, after_rows,
             before_head, before_branch, result) = self.controller_fixture(tmp)
            self.assertEqual(result["final"], "Implemented the selected task.")
            self.assertIn('"tool":"run_shell"', controller.CONTROLLER_SYSTEM_PROMPT)
            self.assertIn("selected task row or closure phase", controller.CONTROLLER_SYSTEM_PROMPT)
            self.assertIn("Do not run git add, git commit", controller.CONTROLLER_SYSTEM_PROMPT)
            self.assertNotIn("Commit before returning", controller.CONTROLLER_SYSTEM_PROMPT)
            paths = ["feature.py", "tabilet/memory-bank/status-M01.md"]

            def host_commit():
                added = run("git", "add", "--", *paths, cwd=repo)
                self.assertEqual(added.returncode, 0, added.stderr)
                return run(
                    "git", "-c", "user.name=Harness Test", "-c",
                    "user.email=harness@example.test", "commit", "-qm", "complete feature",
                    cwd=repo,
                )

            committed = controller.commit_after_precommit(
                core, before_rows, after_rows, selected["key"], paths, paths,
                ["unit tests"], {"unit tests": True}, host_commit,
            )
            self.assertTrue(committed["committed"], committed["problems"])
            self.assertEqual(committed["commit_result"].returncode, 0)
            after_commit = core.row_snapshot(repo)
            gates = core.post_run_gates(
                repo, before_head, before_branch, before_rows, after_commit, selected["key"]
            )
            self.assertEqual(gates["exit_code"], 0)

    def test_failed_precommit_verification_never_calls_host_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (repo, core, selected, before_rows, after_rows,
             _, _, _) = self.controller_fixture(tmp)
            host_commit = mock.Mock()
            with self.assertRaises(SystemExit) as stopped:
                controller.commit_after_precommit(
                    core,
                    before_rows,
                    after_rows,
                    selected["key"],
                    ["feature.py", "tabilet/memory-bank/status-M01.md"],
                    ["feature.py", "tabilet/memory-bank/status-M01.md"],
                    ["unit tests"],
                    {"unit tests": False},
                    host_commit,
                )
        self.assertEqual(stopped.exception.code, 24)
        host_commit.assert_not_called()

        with tempfile.TemporaryDirectory() as tmp:
            (repo, core, selected, before_rows, after_rows,
             _, _, _) = self.controller_fixture(tmp)
            host_commit = mock.Mock()
            with self.assertRaises(SystemExit) as stopped:
                controller.commit_after_precommit(
                    core,
                    before_rows,
                    after_rows,
                    selected["key"],
                    ["feature.py", "tabilet/memory-bank/status-M01.md"],
                    ["feature.py", "tabilet/memory-bank/status-M01.md", "unapproved.py"],
                    ["unit tests"],
                    {"unit tests": True},
                    host_commit,
                )
        self.assertEqual(stopped.exception.code, 24)
        host_commit.assert_not_called()


class ProjectLockTests(unittest.TestCase):
    def test_project_lock_collides_across_canonical_aliases_and_releases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            alias = pathlib.Path(tmp) / "repo-alias"
            alias.symlink_to(repo, target_is_directory=True)
            state_home = pathlib.Path(tmp) / "state"
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(state_home)}):
                with self.assertRaises(harness.ProjectLockUnavailable):
                    with harness.project_lock(repo):
                        with harness.project_lock(alias):
                            self.fail("canonical alias unexpectedly acquired a second lock")
                with harness.project_lock(repo):
                    pass
                with self.assertRaises(SystemExit):
                    with harness.project_lock(repo):
                        raise SystemExit(7)
                with harness.project_lock(repo):
                    pass

    def test_runner_lock_collision_exits_19_before_provider_request(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, fake_api([]) as (base, api):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            state_home = pathlib.Path(tmp) / "state"
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": tmp,
                "LLM_MODEL": "test-model",
                "LLM_API_BASE": base,
                "XDG_STATE_HOME": str(state_home),
                "ALLOW_UNSANDBOXED_SHELL": "1",
                "MAX_RUNS": "1",
            }
            core = controller.load_runner_core()
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(state_home)}):
                proc = controller.run_with_project_lock(
                    core,
                    repo,
                    lambda: run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env),
                )
        self.assertEqual(proc.returncode, 19, proc.stderr)
        self.assertIn("already holds the project lock", proc.stderr)
        self.assertEqual(api.requests, [])

    def test_controller_lock_setup_failure_exits_26(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            operation = mock.Mock()
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "relative-state"}):
                with self.assertRaises(SystemExit) as stopped:
                    controller.run_with_project_lock(harness, repo, operation)
            self.assertEqual(26, stopped.exception.code)
            operation.assert_not_called()

            state_home = pathlib.Path(tmp) / "state"
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(state_home)}):
                with harness.project_lock(repo) as lock_path:
                    pass
                lock_path.unlink()
                lock_path.mkdir()
                with self.assertRaises(SystemExit) as stopped:
                    controller.run_with_project_lock(harness, repo, operation)
            self.assertEqual(26, stopped.exception.code)
            operation.assert_not_called()


class HarnessIntegrationTests(unittest.TestCase):
    def test_links_and_split_tables_cannot_hide_active_work(self) -> None:
        finished = '| Finished | `[+]` | verified |\n'
        cases = [finished + f'| Hidden | {state} | todo |\n\n'
                 '[log]: red.log\n[x]: red.log\n[!]: blocked\n[?]: unknown\n[+]: done\n'
                 for state in ('[ ](notes.md)', '[+](abc123)', '[x](red.log)', '[~][log]',
                               '[x][]', '[!]', '[?]', '[+]')]
        cases += [finished + '\n<!--\n[!]: blocked\n-->\n\n| Hidden | [!] | todo |\n',
                  '| Item | Status |\n|---|---|\n' + finished + '| Hidden | [ ](notes.md) |\n']
        cases += ['| ID | Task | State |\n|---|---|---|\n'
                  '| M01.1 | First | `[+]` |\n\n'
                  f'| M01.2 | {title} | `[ ]` |\n' for title in ('Second', '[Second](spec.md)')]
        with tempfile.TemporaryDirectory() as tmp, fake_api([]) as (base, api):
            repo = make_repo(pathlib.Path(tmp) / 'repo', marker('[+]'))
            for content in cases:
                with self.subTest(content=content):
                    (repo / 'tabilet/memory-bank/status-M01.md').write_text(content)
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT,
                               env=self.harness_env(tmp, LLM_API_BASE=base, OPENAI_API_KEY='test-only'))
                    self.assertEqual(proc.returncode, 11, proc.stderr)
                    self.assertNotIn('No actionable', proc.stdout)
            self.assertEqual(api.requests, [])

    def test_invalid_active_state_stops_before_api_or_completion(self) -> None:
        for hidden in ("[ ]", "`[?]`", "`[x]`", "**[ ]**", "pending", ""):
            with self.subTest(marker=hidden), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
                path = repo / "tabilet/memory-bank/status-M01.md"
                path.write_text(path.read_text() + f"| Hidden work | {hidden} | still pending |\n")
                proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                self.assertEqual(proc.returncode, 11, proc.stderr)
                self.assertIn("non-backticked state marker", proc.stderr)
                self.assertNotIn("No actionable", proc.stdout)

    def test_missing_or_unreadable_task_rows_are_not_completion(self) -> None:
        for content in (b"# Status\n", b"\xff"):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo")
                (repo / "tabilet/memory-bank/status-M01.md").write_bytes(content)
                proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                self.assertEqual(proc.returncode, 11, proc.stderr)

    def test_missing_project_instructions_cannot_look_like_completion(self) -> None:
        for relative, expected in (("AGENTS.md", 10), ("tabilet/memory-bank/milestone.md", 11)):
            with self.subTest(path=relative), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
                (repo / relative).unlink()
                (repo / relative).mkdir()
                proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                self.assertEqual(proc.returncode, expected, proc.stderr)

    def test_invalid_active_id_is_not_hidden_by_retired_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retire_fixture(repo)
            (repo / "tabilet/memory-bank/status-M00.md").write_text(f"| Work | {marker('[ ]')} | pending |\n")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
            self.assertEqual(proc.returncode, 11, proc.stderr)
            self.assertIn("invalid active status filename", proc.stderr)

    def harness_env(self, tmp: str, **extra: str) -> dict[str, str]:
        return harness_env(tmp, **extra)

    def test_nonactionable_gates_do_not_require_shell_acknowledgment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            done = make_repo(pathlib.Path(tmp) / "done", marker("[+]"))
            blocked = make_repo(pathlib.Path(tmp) / "blocked", marker("[!]"))
            historical = make_repo(pathlib.Path(tmp) / "historical", marker("[-]"))
            done_proc = run(sys.executable, str(HARNESS), str(done), cwd=ROOT, env=self.harness_env(tmp))
            blocked_proc = run(
                sys.executable, str(HARNESS), str(blocked), cwd=ROOT, env=self.harness_env(tmp)
            )
            historical_proc = run(
                sys.executable,
                str(HARNESS),
                str(historical),
                cwd=ROOT,
                env=self.harness_env(tmp),
            )
        self.assertEqual(done_proc.returncode, 0)
        self.assertEqual(blocked_proc.returncode, 3)
        self.assertEqual(historical_proc.returncode, 0)

    def test_pending_disposition_blocks_selected_api_row_without_adding_a_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            bank = repo / "tabilet/memory-bank"
            status = bank / "status-M01.md"
            with (bank / "milestone.md").open("a") as stream:
                stream.write(
                    "\n## Open review findings\n\nLast used ID: FND-01\n\n"
                    "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
                    "|---|---|---|---|---|---|\n"
                    "| FND-01 | Example | P2 | M01 round 1 | M01.1 | open (escalated) |\n"
                )
            original = status.read_text()
            before = harness.row_snapshot(repo)
            note = "FND-01 awaiting human disposition. Resume interactively."
            status.write_text(original.replace(marker("[ ]"), marker("[!]")).replace("Keep this note.", note))
            self.assertEqual([], harness.validate_row_transition(before, harness.row_snapshot(repo)))
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
            self.assertEqual(3, proc.returncode, proc.stderr)
            self.assertIn("Only blocked", proc.stderr)

            # The existing one-row API contract rejects adding a separate blocked row.
            status.write_text(original.replace(marker("[ ]"), marker("[+]"))
                              + f"| Decision | {marker('[!]')} | {note} |\n")
            problems = harness.validate_row_transition(before, harness.row_snapshot(repo))
            self.assertTrue(any("new status row is not pending" in p for p in problems), problems)

    def test_standalone_dispatch_excludes_closing_and_absent_lanes_before_provider(self):
        with tempfile.TemporaryDirectory() as tmp, fake_api([]) as (base, api):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            bank = repo / "tabilet/memory-bank"
            milestone = bank / "milestone.md"
            status = bank / "status-M01.md"
            spec = milestone.read_text()
            pending = status.read_text() + "".join(
                f"| Task {i} | {marker('[ ]')} | More work |\n" for i in range(2, 8))
            cases = (
                ("**Stage completion.** interactive", pending, 3, "interactive stage completion"),
                ("", pending.replace(marker("[ ]") + " | Keep this note.",
                                     marker("[!]") + " | API handoff: finish interactively"), 3, "API handoff"),
                ("**Conditional trigger.** absent", pending, 0, "absent trigger"),
                ("**Conditional trigger.** absent", pending.replace("[ ]", "[~]", 1), 3, "absent trigger"),
                ("**Conditional trigger.** unknown", pending, 3, "unresolved trigger"),
                ("**Conditional trigger.** met\n**Conditional trigger.** absent", pending, 3, "unresolved trigger"),
            )
            for declaration, rows, expected, reason in cases:
                with self.subTest(declaration=declaration, reason=reason, expected=expected):
                    milestone.write_text(spec + declaration + "\n")
                    status.write_text(rows)
                    self.assertEqual(0, harness.lane_summary(repo)[0]["actionable"])
                    result = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT,
                                 env=self.harness_env(tmp, LLM_API_BASE=base, MAX_RUNS="20"))
                    self.assertEqual(expected, result.returncode, result.stderr)
                    self.assertIn(reason, result.stderr)
                    self.assertEqual(rows, status.read_text())
            self.assertEqual([], api.requests)

    def test_dispatch_declarations_tolerate_markdown_but_hold_unknown_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            path = repo / "tabilet/memory-bank/milestone.md"
            heading = "# Milestones\n\n## M01 - Close\n\n"
            cases = (
                ("**Stage completion.** interactive.", 3, "interactive stage completion"),
                ("**Stage completion:** interactive", 3, "interactive stage completion"),
                ("**Stage completion**: interactive", 3, "interactive stage completion"),
                ("**Stage completion**. interactive", 3, "interactive stage completion"),
                ("**Stage completion.** Run every race variant fresh in the milestone check.",
                 14, "milestone.md:5: ignoring legacy Stage completion label"),
                ("- Dispatch:\n    - **Stage completion.** interactive", 3, "interactive stage completion"),
                ("1. Scope\n    **Conditional trigger.** absent", 0, "absent trigger"),
                ("- Scope\n    1. Details\n        **Conditional trigger**: absent", 0, "absent trigger"),
                ("- Example\n\n      **Stage completion.** interactive", 14, "Actionable work"),
                ("- Example\n    ```\n    **Stage completion.** interactive\n    ```", 14, "Actionable work"),
                ("    **Stage completion.** interactive", 14, "Actionable work"),
                ("**Conditional trigger:** absent", 0, "absent trigger"),
                ("**Conditional trigger**. absent", 0, "absent trigger"),
                ("**Conditional trigger**: never", 3, "milestone.md:5"),
                ("- **Stage completion.** interactive", 3, "interactive stage completion"),
                ("**Stage completion.** `interactive`", 3, "interactive stage completion"),
                ("**Stage completion.** Interactive", 3, "interactive stage completion"),
                ("* **STAGE COMPLETION.** `Interactive`.", 3, "interactive stage completion"),
                ("- **Conditional trigger.** absent", 0, "absent trigger"),
                ("**Conditional trigger.** absent.", 0, "absent trigger"),
                ("1. **Conditional trigger.** `Absent`.", 0, "absent trigger"),
                ("+ **Conditional trigger.** `Met`.", 14, "Actionable work"),
                ("**Stage completion.** interactive. Owns the corrective batch.", 3, "milestone.md:5"),
                ("**Stage completion:** interactive, owns the batch", 3, "milestone.md:5"),
                ("**Conditional trigger.** `met", 3, "milestone.md:5"),
                ("- **Conditional trigger.** met if approved", 3, "milestone.md:5"),
                ("**Conditional trigger.** met\n- **Conditional trigger.** absent", 3, "milestone.md:6"),
            )
            for declaration, expected, diagnostic in cases:
                with self.subTest(declaration=declaration):
                    path.write_text(heading + declaration + "\n")
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                    # Exit 14 proves eligibility without authorizing a shell or a provider call.
                    self.assertEqual(expected, proc.returncode, proc.stderr)
                    self.assertIn(diagnostic, proc.stderr)

    def test_legacy_stage_labels_warn_without_claiming_a_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            path = repo / "tabilet/memory-bank/milestone.md"
            for field in (
                "**Stage completion.**\n\n- Run all races",
                "**Stage completion:**\n- Run all races",
                "- **Stage completion.**",
                "**Stage completion.** Run all races, including the interactive shell suite.",
                "**Stage completion.** Full non-interactive race suite passes.",
                "**Stage completion.** races",
                "**Stage completion.** automatic",
            ):
                with self.subTest(field=field):
                    path.write_text("## M01 - Work\n" + field + "\n")
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                    self.assertEqual(14, proc.returncode, proc.stderr)
                    self.assertIn("milestone.md:2: ignoring legacy Stage completion label", proc.stderr)

    def test_dispatch_boundaries_match_root_specifications(self):
        with tempfile.TemporaryDirectory() as tmp, fake_api([]) as (base, api):
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            bank = repo / "tabilet/memory-bank"
            (bank / "status-M02.md").write_text("| Close | `[ ]` | Stage |\n")
            for title, body in (
                ("# M01 to M02 roadmap", ""),
                ("# Plan", "### M01 handoff\n\n#### Dispatch"),
                ("# Plan", "- Run:\n    # full suite\n    make test"),
                ("# Plan", "- Run:\n    ## M01 example\n    make test"),
            ):
                with self.subTest(title=title, body=body):
                    path = bank / "milestone.md"
                    path.write_text(f"{title}\n## M01 - Work\n## M02 - Closing\n{body}\n"
                                    "**Stage completion.** interactive\n")
                    self.assertIn("**Stage completion.** interactive",
                                  harness.root_specifications(path.read_text())["status-M02.md"])
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT,
                               env=self.harness_env(tmp, LLM_API_BASE=base))
                    self.assertEqual(3, proc.returncode, proc.stderr)
                    self.assertIn("Excluded status-M02.md", proc.stderr)
                    self.assertNotIn("needs an active", proc.stderr)
            self.assertEqual([], api.requests)

    def test_conflicting_heading_cannot_release_either_possible_closer(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            bank = repo / "tabilet/memory-bank"
            (bank / "status-M02.md").write_text("| Close | `[ ]` | Stage |\n")
            for heading in ("### M02 - Closing", "# M02 - Closing", "##\tM02 - Closing",
                            "### M02 handoff\n#### Dispatch",
                            "- Run:\n  ```sh\n  make test\n\n## M02 - Closing"):
                (bank / "milestone.md").write_text(
                    f"## M01 - Work\n{heading}\n**Stage completion.** interactive\n")
                for state in ("[+]", "[ ]"):
                    with self.subTest(heading=heading, state=state):
                        (bank / "status-M01.md").write_text(f"| Work | {marker(state)} | note |\n")
                        lanes = harness.lane_summary(repo)
                        self.assertEqual(0, sum(lane["actionable"] for lane in lanes))
                        proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                        self.assertEqual(3, proc.returncode, proc.stderr)
                        self.assertIn("Excluded status-M02.md", proc.stderr)
                        self.assertIn("milestone.md:", proc.stderr)
                        if state == "[ ]":
                            self.assertIn("Excluded status-M01.md", proc.stderr)

    def test_dispatch_heading_hints_stay_in_their_section_and_ignore_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            bank = repo / "tabilet/memory-bank"
            (bank / "status-M02.md").write_text("| Close | `[ ]` | Stage |\n")
            (bank / "milestone.md").write_text(
                "# M01 to M02 roadmap\n## M01 - Work\n### M02 handoff\n"
                "## M02 - Closing\n- Run:\n    # M01 example\n    make test\n"
                "\n```md\n### M01 example\n```\n<!--\n# M01 hidden\n-->\n"
                "**Stage completion.** interactive\n")
            lanes = {lane["file"]: lane for lane in harness.lane_summary(repo)}
            self.assertEqual(1, lanes["status-M01.md"]["actionable"])
            self.assertEqual("interactive stage completion", lanes["status-M02.md"]["excluded"])

    def test_heading_with_no_active_lane_does_not_override_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            path = repo / "tabilet/memory-bank/milestone.md"
            for heading in ("### P95 latency", "### M02 follow-up"):
                for trigger, expected in (("met", 14), ("absent", 0)):
                    with self.subTest(heading=heading, trigger=trigger):
                        path.write_text(f"## M01 - Work\n{heading}\n**Conditional trigger.** {trigger}\n")
                        proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                        self.assertEqual(expected, proc.returncode, proc.stderr)
                        self.assertNotIn("ambiguous declaration", proc.stderr)

    def test_handoff_label_can_start_a_new_line_in_a_table_cell(self):
        for separator in ("<br>", "<BR/>", "<br /> "):
            with self.subTest(separator=separator):
                self.assertTrue(harness.api_handoff_note(f"Prior note{separator}**API handoff:** closer"))
                self.assertFalse(harness.api_handoff_note(f"Prior note{separator}Not an API handoff: pending"))

    def test_unlabelled_notes_do_not_create_handoffs(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            path = repo / "tabilet/memory-bank/status-M01.md"
            pending = path.read_text()
            for note in ("No API handoff", "Pending API handoff approval", "OtherAPI handoff: pending",
                         "Blocked on the partner API handoff: contract unsigned",
                         "Not an API handoff: needs a credential"):
                with self.subTest(note=note):
                    self.assertFalse(harness.api_handoff_note(note))
                    path.write_text(pending + f"| Other | `[!]` | {note} |\n")
                    self.assertEqual(1, harness.lane_summary(repo)[0]["actionable"])

    def test_handoff_label_in_blocked_notes_stops_the_next_paid_run(self):
        for note in ("**API handoff:** closer", "`API handoff:` closer", "API Handoff: closer",
                     "Earlier note. API handoff: closer", "Earlier note. **API handoff**: closer",
                     "Earlier note.<br>API handoff: closer", "已检查。API handoff: closer"):
            with self.subTest(note=note), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo")
                path = repo / "tabilet/memory-bank/status-M01.md"
                with path.open("a") as stream:
                    stream.write("| Second | `[ ]` | Pending |\n")
                run("git", "commit", "-qam", "plan", cwd=repo)
                cmd = ("sed -i 's/\\[ \\]` | Keep this note\\./[!]` | " + note +
                       "/' tabilet/memory-bank/status-M01.md && git commit -qam handoff")
                replies = [(200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": cmd}))),
                           (200, {}, openai_response('{"final":"blocked"}'))]
                with fake_api(replies) as (base, api):
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(
                        tmp, MAX_RUNS="5", LLM_API_BASE=base, ALLOW_UNSANDBOXED_SHELL="1"))
                    self.assertEqual(3, proc.returncode, proc.stderr)
                    self.assertEqual(2, len(api.requests))
                    self.assertIn("Excluded status-M01.md from API execution: API handoff", proc.stderr)
                    self.assertIn("| Second | `[ ]`", path.read_text())

    def test_dispatch_ambiguity_requires_a_visible_field_and_does_not_relax_retirement(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            path = repo / "tabilet/memory-bank/milestone.md"
            for first, second, expected in (
                ("spec", "more notes", 14),
                ("```\n**Stage completion.** interactive\n```", "<!--\n**Conditional trigger.** absent\n-->", 14),
                ("**Stage completion.** interactive", "notes", 3),
                ("notes", "- **Conditional trigger.** met", 3),
                ("**Conditional trigger.** absent", "notes", 3),
            ):
                with self.subTest(first=first, second=second):
                    path.write_text(f"## M01 - Close\n{first}\n## M01 - Close notes\n{second}\n")
                    snapshot = harness.row_snapshot(repo)
                    self.assertIsNone(snapshot["specifications"]["status-M01.md"])
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                    self.assertEqual(expected, proc.returncode, proc.stderr)
                    if expected == 3:
                        self.assertIn("ambiguous specification", proc.stderr)
                        self.assertIn("milestone.md:", proc.stderr)

            path.write_text("### M01 - Close\n**Stage completion.** interactive\n")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
            self.assertEqual(3, proc.returncode, proc.stderr)
            self.assertIn("milestone.md:2", proc.stderr)
            self.assertIn("## M01", proc.stderr)
            self.assertEqual({}, harness.root_specifications(path.read_text()))

    def test_dispatch_requires_an_owner_for_visible_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            path = repo / "tabilet/memory-bank/milestone.md"
            for heading in ("## M01: Closing", "## M01 - Close\n## Verification", "# Overview"):
                with self.subTest(heading=heading):
                    path.write_text(heading + "\n**Stage completion.** interactive\n")
                    proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                    self.assertEqual(3, proc.returncode, proc.stderr)
                    self.assertIn(f"milestone.md:{len(heading.splitlines()) + 1}", proc.stderr)

    def test_installed_runner_can_advertise_dispatch_support_without_a_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = run(sys.executable, str(HARNESS), "--help", cwd=pathlib.Path(tmp), env=self.harness_env(tmp))
            self.assertEqual(0, proc.returncode, proc.stderr)
            self.assertIn("dispatch-declarations-v1", proc.stdout)

    def test_api_cannot_change_dispatch_for_the_next_run(self):
        cases = (
            ("**Stage completion.** interactive", "/Stage completion/d", 8),
            ("**Conditional trigger:** absent", "s/absent/met/", 8),
            ("**Conditional trigger.** unknown", "s/unknown/met/", 8),
            ("**Stage completion.** interactive", "1i New preface", 3),
        )
        for declaration, edit, expected in cases:
            command = ("sed -i 's/\\[ \\]/[+]/' tabilet/memory-bank/status-M01.md && "
                       f"sed -i '{edit}' tabilet/memory-bank/milestone.md && git commit -qam 'one task'")
            responses = [(200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
                         (200, {}, openai_response('{"final":"done"}'))]
            with self.subTest(edit=edit), tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, api):
                repo = make_repo(pathlib.Path(tmp) / "repo")
                bank = repo / "tabilet/memory-bank"
                with (bank / "milestone.md").open("a") as stream:
                    stream.write(f"## M02 - Waiting\n{declaration}\n")
                pending = bank / "status-M02.md"
                pending.write_text("| Work | `[ ]` | waiting |\n")
                run("git", "add", ".", cwd=repo)
                run("git", "commit", "-qm", "plan", cwd=repo)
                proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(
                    tmp, LLM_API_BASE=base, MAX_RUNS="5", ALLOW_UNSANDBOXED_SHELL="1"))
                self.assertEqual(expected, proc.returncode, proc.stderr)
                self.assertEqual(2, len(api.requests))
                self.assertIn(marker("[ ]"), pending.read_text())
                if expected == 8:
                    self.assertIn("changed a dispatch declaration: status-M02.md", proc.stderr)

    def test_dispatch_diagnostics_are_scoped_to_the_declaring_file_and_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            bank = repo / "tabilet/memory-bank"
            (bank / "milestone.md").write_text(
                "# Plan\n### M02 - Misplaced\n- **Conditional trigger.** met\n"
                "## M01 - Work\n**Conditional trigger.** met\n"
                "## M03 - Other\n- **Stage completion.** Interactive.\n")
            for name in ("M02", "M03"):
                (bank / f"status-{name}.md").write_text("| Work | `[ ]` | waiting |\n")
            (bank / "amend-M01-01.md").write_text(
                "## M01-01 - Repair\nParent: M01\n**Conditional trigger.** maybe\n| Fix | `[ ]` | needed |\n")
            lanes = {lane["file"]: lane for lane in harness.lane_summary(repo)}
            self.assertEqual(1, lanes["status-M01.md"]["actionable"])
            self.assertIn("milestone.md:3", lanes["status-M02.md"]["excluded"])
            self.assertEqual("interactive stage completion", lanes["status-M03.md"]["excluded"])
            self.assertIn("amend-M01-01.md:3", lanes["amend-M01-01.md"]["excluded"])

    def test_standalone_exclusions_are_scoped_and_respect_existing_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            bank = repo / "tabilet/memory-bank"
            with (bank / "milestone.md").open("a") as stream:
                stream.write("**Conditional trigger.** met\n"
                             "```\n**Conditional trigger.** absent\n```\n"
                             "<!--\n**Stage completion.** interactive\n-->\n"
                             "## M02 - Closing\n**Stage completion.** interactive\n")
            (bank / "status-M02.md").write_text("| Close | `[~]` | claimed |\n")
            (bank / "amend-M02-01.md").write_text(
                "## M02-01 - Repair\nParent: M02\n| Fix | `[ ]` | needed |\n")
            lanes = {lane["file"]: lane for lane in harness.lane_summary(repo)}
            self.assertEqual(1, lanes["status-M01.md"]["actionable"])
            self.assertEqual(0, lanes["status-M02.md"]["actionable"])
            self.assertEqual(0, lanes["amend-M02-01.md"]["actionable"])
            result = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
            self.assertEqual(3, result.returncode, result.stderr)

    def test_api_dispatches_only_eligible_work_and_stops_at_closing_lane(self):
        for selected, expected in (("M01", 3), ("M02", 8), ("M03", 8)):
            command = (f"sed -i 's/\\[ \\]/[+]/' tabilet/memory-bank/status-{selected}.md && "
                       "git commit -qam 'one task'")
            responses = [(200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
                         (200, {}, openai_response('{"final":"done"}'))]
            with self.subTest(selected=selected), tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, api):
                repo = make_repo(pathlib.Path(tmp) / "repo")
                bank = repo / "tabilet/memory-bank"
                with (bank / "milestone.md").open("a") as stream:
                    stream.write("## M02 - Conditional\n**Conditional trigger.** absent\n"
                                 "## M03 - Closing\n**Stage completion.** interactive\n")
                for name in ("M02", "M03"):
                    (bank / f"status-{name}.md").write_text("| Work | `[ ]` | waiting |\n")
                run("git", "add", ".", cwd=repo)
                run("git", "commit", "-qm", "plan", cwd=repo)
                result = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(
                    tmp, LLM_API_BASE=base, MAX_RUNS="20", ALLOW_UNSANDBOXED_SHELL="1"))
                self.assertEqual(expected, result.returncode, result.stderr)
                self.assertEqual(2, len(api.requests))
                if expected == 8:
                    self.assertIn("API transition in excluded lane", result.stderr)
                else:
                    self.assertIn("interactive stage completion", result.stderr)

    def test_multiple_in_progress_rows_stop_before_shell_or_api(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            status = repo / "tabilet/memory-bank" / "status-M01.md"
            status.write_text(
                status.read_text(encoding="utf-8")
                + f"| Second active row | {marker('[~]')} | Conflict. |\n",
                encoding="utf-8",
            )
            run("git", "add", str(status), cwd=repo)
            run(
                "git",
                "-c",
                "user.name=Harness Test",
                "-c",
                "user.email=harness@example.test",
                "commit",
                "-qm",
                "add conflicting row",
                cwd=repo,
            )
            proc = run(
                sys.executable,
                str(HARNESS),
                str(repo),
                cwd=ROOT,
                env=self.harness_env(tmp),
            )
        self.assertEqual(proc.returncode, 15)
        self.assertIn("More than one", proc.stderr)

    def test_actionable_run_requires_acknowledgment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(proc.returncode, 14)
        self.assertIn("ALLOW_UNSANDBOXED_SHELL", proc.stderr)

    def test_audited_no_commit_failure_keeps_runner_exit_and_records_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            database = enable_audit(repo)
            with mock.patch.object(sys, "argv", [str(HARNESS), str(repo)]), \
                    mock.patch.dict(os.environ, self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1"), clear=True), \
                    mock.patch.object(harness, "one_agent_run", return_value={"final": "No commit."}), \
                    self.assertRaises(SystemExit) as stopped:
                harness.main()
            self.assertEqual(stopped.exception.code, 6)
            connection = sqlite3.connect(database)
            self.assertEqual(connection.execute("SELECT result FROM runs").fetchone()[0], "failed")
            self.assertIn(
                "run_failed",
                [row[0] for row in connection.execute("SELECT event_type FROM events")],
            )
            connection.close()

    def test_audited_interrupt_records_interrupted_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            database = enable_audit(repo)
            with mock.patch.object(sys, "argv", [str(HARNESS), str(repo)]), \
                    mock.patch.dict(os.environ, self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1"), clear=True), \
                    mock.patch.object(harness, "one_agent_run", side_effect=KeyboardInterrupt), \
                    self.assertRaises(KeyboardInterrupt):
                harness.main()
            connection = sqlite3.connect(database)
            self.assertEqual(connection.execute("SELECT result FROM runs").fetchone()[0], "interrupted")
            self.assertIn(
                "run_interrupted",
                [row[0] for row in connection.execute("SELECT event_type FROM events")],
            )
            connection.close()

    def test_unavailable_audit_database_leaves_runner_gate_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            database_directory = repo / "tabilet/audit.sqlite3"
            database_directory.mkdir()
            with mock.patch.object(sys, "argv", [str(HARNESS), str(repo)]), \
                    mock.patch.dict(os.environ, self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1"), clear=True), \
                    mock.patch.object(harness, "one_agent_run", return_value={"final": "No commit."}), \
                    self.assertRaises(SystemExit) as stopped:
                harness.main()
            self.assertEqual(stopped.exception.code, 6)

    def test_all_retired_project_exits_without_api_or_shell_acknowledgment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retire_fixture(repo)
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("LLM turn", proc.stdout)

    def test_history_with_extended_review_limit_needs_no_api_execution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retire_fixture(repo, **{"Review iterations": "30", "Review limit": "30",
                                   "Review limit approval": "Owner approved interactive launch ceiling 30"})
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("LLM turn", proc.stdout)

    def test_review_wording_warning_does_not_stop_an_all_retired_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            status = repo / "tabilet/memory-bank" / "status-M01.md"
            status.write_text(status.read_text()
                              + "\n## Review\n\nReview: passed\nThe review took two hours.\x1b[2J\n")
            retire_fixture(repo)
            proc = subprocess.run([sys.executable, str(HARNESS), str(repo)], cwd=ROOT,
                                  env=self.harness_env(tmp), capture_output=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(b"need human review (not blocking)", proc.stderr)
        self.assertIn(b"The review took two hours.\\x1b[2J", proc.stderr)
        self.assertNotIn(b"\x1b", proc.stderr)

    def test_empty_or_broken_history_does_not_claim_completion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retired = retire_fixture(repo)
            retired.unlink()
            broken = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
            (repo / "tabilet" / "docs" / "history" / "index.md").write_text("# Empty history\n")
            empty = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(broken.returncode, 11, broken.stderr)
        self.assertEqual(empty.returncode, 11, empty.stderr)

    def test_history_does_not_hide_a_missing_active_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retire_fixture(repo)
            milestone = repo / "tabilet/memory-bank" / "milestone.md"
            milestone.write_text(milestone.read_text() + "\n## M02 - Still required\n\nMust be implemented.\n")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(proc.returncode, 11, proc.stderr)
        self.assertIn("active milestone has no status record", proc.stderr)

    def test_missing_active_dependency_stops_before_first_retirement(self) -> None:
        for entry in (
            "## M02 - Still required\n\nMust be implemented.\n",
            "| [M02](status-M02.md) | Still required |\n",
        ):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
                milestone = repo / "tabilet/memory-bank/milestone.md"
                milestone.write_text(milestone.read_text() + "\n" + entry)
                proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
                self.assertEqual(proc.returncode, 11, proc.stderr)
                self.assertIn("active milestone has no status record", proc.stderr)
                self.assertNotIn("No actionable", proc.stdout)

    def test_task_cannot_remove_required_project_instructions(self) -> None:
        for relative in ("AGENTS.md", "tabilet/memory-bank/milestone.md"):
            with self.subTest(path=relative), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(pathlib.Path(tmp) / "repo")

                def damage_instructions(args, target, number, summary, current, **kwargs):
                    source = target / "tabilet/memory-bank/status-M01.md"
                    source.write_text(source.read_text().replace(marker("[ ]"), marker("[+]")))
                    (target / relative).unlink()
                    run("git", "add", "-A", cwd=target)
                    committed = run(
                        "git", "-c", "user.name=Harness Test", "-c", "user.email=harness@example.test",
                        "commit", "-qm", "complete task but delete required instructions", cwd=target,
                    )
                    self.assertEqual(committed.returncode, 0, committed.stderr)

                with mock.patch.object(sys, "argv", [str(HARNESS), str(repo)]), mock.patch.dict(
                    os.environ, self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1"), clear=True
                ), mock.patch.object(harness, "one_agent_run", side_effect=damage_instructions), \
                        self.assertRaises(SystemExit) as stopped:
                    harness.main()
                self.assertEqual(stopped.exception.code, 8)

    def test_retired_files_are_readable_without_git_but_api_still_requires_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp) / "repo"
            (repo / "tabilet/memory-bank").mkdir(parents=True)
            (repo / "AGENTS.md").write_text("# Agent guide\n")
            (repo / "tabilet/memory-bank" / "status-M01.md").write_text(
                f"# Status\n\n| Task | {marker('[+]')} | Verified manually |\n"
            )
            retire_fixture(repo)
            snapshot = harness.history_snapshot(repo)
            self.assertEqual(snapshot["problems"], [])
            self.assertIn("Verified manually", snapshot["records"]["status-M01.md"]["status"])
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(proc.returncode, 12, proc.stderr)

    def test_closing_run_commits_and_retires_exactly_one_milestone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            evidence = run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()

            def close_and_retire(args, target, number, summary, current, **kwargs):
                self.assertEqual(current["key"], ("status-M01.md", "Implement feature", 1))
                source = target / "tabilet/memory-bank" / "status-M01.md"
                source.write_text(source.read_text().replace(marker("[~]"), marker("[+]")))
                retire_fixture(target, Evidence=evidence, Worktree="includes uncommitted changes")
                run("git", "add", "-A", cwd=target)
                committed = run(
                    "git", "-c", "user.name=Harness Test", "-c", "user.email=harness@example.test",
                    "commit", "-qm", "complete and retire M01", cwd=target,
                )
                self.assertEqual(committed.returncode, 0, committed.stderr)

            with mock.patch.object(sys, "argv", [str(HARNESS), str(repo)]), mock.patch.dict(
                os.environ, self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1"), clear=True
            ), mock.patch.object(harness, "one_agent_run", side_effect=close_and_retire) as agent:
                harness.main()
            agent.assert_called_once()
            self.assertTrue(harness.git_clean(repo))
            self.assertEqual(harness.status_files(repo), [])
            self.assertEqual(harness.history_snapshot(repo)["problems"], [])

    def test_opt_in_audit_records_successful_lifecycle_and_relevant_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[~]"))
            database = enable_audit(repo)

            def close_row(args, target, number, summary, current, **kwargs):
                source = target / "tabilet/memory-bank" / "status-M01.md"
                source.write_text(source.read_text().replace(marker("[~]"), marker("[+]")))
                run("git", "add", "-A", cwd=target)
                committed = run(
                    "git", "-c", "user.name=Harness Test", "-c", "user.email=harness@example.test",
                    "commit", "-qm", "complete row", cwd=target,
                )
                self.assertEqual(committed.returncode, 0, committed.stderr)
                return {"final": "Completed the row."}

            with mock.patch.object(sys, "argv", [
                str(HARNESS), str(repo), "--audit-capture", "relevant",
            ]), mock.patch.dict(
                os.environ, self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1"), clear=True
            ), mock.patch.object(harness, "one_agent_run", side_effect=close_row), self.assertRaises(
                SystemExit
            ) as stopped:
                harness.main()
            self.assertEqual(stopped.exception.code, 7)

            connection = sqlite3.connect(database)
            self.assertEqual(
                [row[0] for row in connection.execute(
                    "SELECT event_type FROM events ORDER BY sequence"
                )],
                ["run_started", "task_observed", "commit_observed", "task_transition",
                 "verification_observed", "run_finished"],
            )
            self.assertEqual(connection.execute("SELECT result FROM runs").fetchone()[0], "completed")
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM captured_messages").fetchone()[0], 2
            )
            connection.close()

    def test_opt_in_audit_records_blocked_gate_without_model_request(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[!]"))
            database = enable_audit(repo)
            with mock.patch.object(sys, "argv", [str(HARNESS), str(repo)]), \
                    mock.patch.dict(os.environ, self.harness_env(tmp), clear=True), \
                    self.assertRaises(SystemExit) as stopped:
                harness.main()
            self.assertEqual(stopped.exception.code, 3)
            connection = sqlite3.connect(database)
            self.assertEqual(connection.execute("SELECT result FROM runs").fetchone()[0], "blocked")
            self.assertEqual(
                connection.execute("SELECT event_type FROM events ORDER BY sequence").fetchall(),
                [("run_started",), ("run_blocked",), ("run_finished",)],
            )
            connection.close()

    def test_active_work_counts_ignore_retired_specification_examples(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo", marker("[+]"))
            retire_fixture(repo)
            (repo / "tabilet/memory-bank" / "status-M02.md").write_text(
                f"| Waiting | {marker('[!]')} | External input missing |\n"
            )
            summary = harness.lane_summary(repo)
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]["actionable"], 0)
        self.assertEqual(proc.returncode, 3, proc.stderr)

    def test_dirty_worktree_stops_before_api(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(pathlib.Path(tmp) / "repo")
            (repo / "AGENTS.md").write_text("# changed\n", encoding="utf-8")
            env = self.harness_env(tmp, ALLOW_UNSANDBOXED_SHELL="1")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 4)

    def test_nested_target_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "root"
            nested = root / "nested"
            make_repo(nested)
            (nested / ".git").rename(root / ".git")
            proc = run(sys.executable, str(HARNESS), str(nested), cwd=ROOT, env=self.harness_env(tmp))
        self.assertEqual(proc.returncode, 12)
        self.assertIn("worktree root", proc.stderr)

    def test_end_to_end_run_commits_one_completed_row(self) -> None:
        command = (
            "sed -i 's/\\[ \\]/[+]/' tabilet/memory-bank/status-M01.md && "
            "git add tabilet/memory-bank/status-M01.md && "
            "git -c user.name='Harness Test' -c user.email=harness@example.test "
            "commit -qm 'complete row'"
        )
        responses = [
            (200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
            (200, {}, openai_response('{"final":"row complete"}')),
        ]
        with tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, _):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            env = self.harness_env(tmp, LLM_API_BASE=base, ALLOW_UNSANDBOXED_SHELL="1")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env)
            status = (repo / "tabilet/memory-bank" / "status-M01.md").read_text(encoding="utf-8")
        self.assertEqual(proc.returncode, 7, proc.stderr)
        self.assertIn(marker("[+]"), status)
        self.assertIn("LLM usage:", proc.stdout)

    def test_separate_review_commit_is_allowed(self) -> None:
        identity = "-c user.name='Harness Test' -c user.email=harness@example.test"
        command = (
            "sed -i 's/\\[ \\]/[+]/' tabilet/memory-bank/status-M01.md && "
            "git add tabilet/memory-bank/status-M01.md && "
            f"git {identity} commit -qm 'complete row' && "
            "printf '\\nreviewed\\n' >> tabilet/memory-bank/milestone.md && "
            "git add tabilet/memory-bank/milestone.md && "
            f"git {identity} commit -qm 'record review'"
        )
        responses = [
            (200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
            (200, {}, openai_response('{"final":"row and review complete"}')),
        ]
        with tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, _):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            env = self.harness_env(tmp, LLM_API_BASE=base, ALLOW_UNSANDBOXED_SHELL="1")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env)
            count = run("git", "rev-list", "--count", "HEAD", cwd=repo)
        self.assertEqual(proc.returncode, 7, proc.stderr)
        self.assertEqual(count.stdout.strip(), "3")

    def test_history_rewrite_is_rejected(self) -> None:
        command = (
            "git -c user.name='Harness Test' -c user.email=harness@example.test "
            "commit --amend --allow-empty -m 'rewritten history'"
        )
        responses = [
            (200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
            (200, {}, openai_response('{"final":"done"}')),
        ]
        with tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, _):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            env = self.harness_env(tmp, LLM_API_BASE=base, ALLOW_UNSANDBOXED_SHELL="1")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 9, proc.stderr)

    def test_branch_change_is_rejected(self) -> None:
        command = (
            "git checkout -qb alternate && "
            "sed -i 's/\\[ \\]/[+]/' tabilet/memory-bank/status-M01.md && "
            "git add tabilet/memory-bank/status-M01.md && "
            "git -c user.name='Harness Test' -c user.email=harness@example.test "
            "commit -qm 'complete row on another branch'"
        )
        responses = [
            (200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
            (200, {}, openai_response('{"final":"done"}')),
        ]
        with tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, _):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            env = self.harness_env(tmp, LLM_API_BASE=base, ALLOW_UNSANDBOXED_SHELL="1")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 9, proc.stderr)

    def test_committed_change_without_row_transition_is_rejected(self) -> None:
        command = (
            "printf '\\nextra\\n' >> AGENTS.md && git add AGENTS.md && "
            "git -c user.name='Harness Test' -c user.email=harness@example.test "
            "commit -qm 'wrong change'"
        )
        responses = [
            (200, {}, openai_response(json.dumps({"tool": "run_shell", "cmd": command}))),
            (200, {}, openai_response('{"final":"done"}')),
        ]
        with tempfile.TemporaryDirectory() as tmp, fake_api(responses) as (base, _):
            repo = make_repo(pathlib.Path(tmp) / "repo")
            env = self.harness_env(tmp, LLM_API_BASE=base, ALLOW_UNSANDBOXED_SHELL="1")
            proc = run(sys.executable, str(HARNESS), str(repo), cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 8, proc.stderr)
        self.assertIn("exactly one", proc.stderr)

    def test_invalid_numeric_environment_is_usage_error(self) -> None:
        env = self.harness_env("/tmp", MAX_RUNS="not-an-int")
        proc = run(sys.executable, str(HARNESS), ".", cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)

        env = self.harness_env("/tmp", LLM_TEMPERATURE="nan")
        proc = run(sys.executable, str(HARNESS), ".", cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)

    def test_invalid_provider_environment_is_usage_error(self) -> None:
        env = self.harness_env("/tmp", LLM_PROVIDER="unknown")
        proc = run(sys.executable, str(HARNESS), ".", cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
