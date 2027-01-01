"""Unit tests for skills/memory-bank-goal/scripts/working_memory.py."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GOAL_SCRIPT = ROOT / "skills/memory-bank-goal/scripts/working_memory.py"
NEXT_SCRIPT = ROOT / "skills/memory-bank-next/scripts/working_memory.py"

spec = importlib.util.spec_from_file_location("working_memory_test", GOAL_SCRIPT)
assert spec and spec.loader
wm = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = wm
spec.loader.exec_module(wm)


def _git(cwd: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _make_project(
    root: pathlib.Path,
    *,
    with_git: bool = True,
    ignore_tmp: bool = True,
    with_test_policy: bool = True,
    extra_arch: str = "",
    extra_tech: str = "",
    extra_lessons: str = "",
    milestone_body: str | None = None,
) -> pathlib.Path:
    mb = root / "tabilet/memory-bank"
    mb.mkdir(parents=True, exist_ok=True)
    if with_git:
        _git(root, "init", "-q")
        _git(root, "config", "user.email", "test@example.com")
        _git(root, "config", "user.name", "Test")
        if ignore_tmp:
            (root / ".gitignore").write_text("/tmp/\n", encoding="utf-8")

    (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
    (mb / "product.md").write_text("# Product\n\n## Domain\nCore product.\n", encoding="utf-8")
    (mb / "architecture.md").write_text(
        "# Architecture\n\n## Current State\nActive state.\n\n"
        "## Large Shared Contracts\n\nIntro.\n\n### Sub A\nDetails A.\n\n### Sub B\nDetails B.\n"
        + extra_arch,
        encoding="utf-8",
    )
    (mb / "tech-stack.md").write_text(
        "# Tech Stack\n\n## Commands\n\n```bash\n# Full suite, or a row whose affected set is uncertain.\npytest -q\n```\n\n"
        "## Verification and testing standards\n\nRun fast checks.\n"
        + extra_tech,
        encoding="utf-8",
    )
    if with_test_policy:
        (mb / "test-policy.md").write_text("# Test Policy\nClass O and Class R.\n", encoding="utf-8")
    if extra_lessons is not None:
        (mb / "lessons.md").write_text("# Lessons\n\n## Lesson 1\nUse deterministic tests.\n" + extra_lessons, encoding="utf-8")

    default_ms = (
        "# Milestones\n\n"
        "## Project Rules\nProject-local invariant kept in Tier 2.\n\n"
        "## Candidate Directions\nFuture ideas.\n\n"
        "## Open review findings\n\n"
        "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
        "|---|---|---|---|---|---|\n"
        "| FND-10 | Unrelated finding | P2 | M01 (1) | M01 | open |\n"
        "| FND-20 | Owned finding | P2 | M01 (1) | M02.1 | open |\n"
        "| FND-21 | Cross-pkg | P2 | M01 (1) | SiblingPkg/M02 | open |\n"
        "| FND-22 | Manifest finding | P2 | M01 (2) | unassigned | open |\n\n"
        "## M02 - Target milestone\n"
        "Scope for M02. See [standards](tech-stack.md#verification-and-testing-standards).\n"
        "Notes cite FND-09 and FND-10 from SiblingPkg.\n\n"
        "## M01 - Earlier milestone\nOld milestone body.\n"
    )
    (mb / "milestone.md").write_text(milestone_body or default_ms, encoding="utf-8")
    (mb / "status-M02.md").write_text("# Status M02\n\n| Item | State | Notes |\n|---|---|---|\n| Row 1 | `[ ]` | Do work |\n", encoding="utf-8")
    if with_git:
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "init")
    return root


def _make_minimal_project(root: pathlib.Path, extra: dict | None = None, milestone_body: str | None = None) -> pathlib.Path:
    """Small no-git project for second-round working-memory regressions."""
    mb = root / "tabilet/memory-bank"
    mb.mkdir(parents=True, exist_ok=True)
    (root / "tmp").mkdir(parents=True, exist_ok=True)
    files: dict[str, object] = {
        "tabilet/memory-bank/product.md": "# Product\n\nbody\n",
        "tabilet/memory-bank/architecture.md": "# Architecture\n\n## State\n\nActive.\n",
        "tabilet/memory-bank/tech-stack.md": "# Tech Stack\n",
        "tabilet/memory-bank/milestone.md": milestone_body or (
            "# Milestones\n\n"
            "## Open review findings\n\n"
            "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
            "|---|---|---|---|---|---|\n\n"
            "## M01 - One\n\nspec one\n\n"
            "## M02 - Target\n\nSPEC-TWO\n"
        ),
        "AGENTS.md": "# AGENTS\n",
    }
    files.update(extra or {})
    for rel, content in files.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, dict):
            dest.write_text(json.dumps(content), encoding="utf-8")
        elif isinstance(content, bytes):
            dest.write_bytes(content)
        else:
            dest.write_text(str(content), encoding="utf-8")
    return root


def _brief_text(proj: pathlib.Path, milestone_id: str = "M02") -> str:
    return (proj / f"tmp/context-{milestone_id}.md").read_text(encoding="utf-8")


def _write_manifest(proj: pathlib.Path, milestone_id: str, data: dict) -> pathlib.Path:
    path = proj / f"tmp/context-{milestone_id}.manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class WorkingMemoryTests(unittest.TestCase):
    def test_copies_identical_between_goal_and_next(self) -> None:
        self.assertEqual(GOAL_SCRIPT.read_bytes(), NEXT_SCRIPT.read_bytes())

    def test_tier1_passthrough_and_check_fresh_and_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(pathlib.Path(tmp))
            res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertEqual(res["tier"], "tier1-passthrough")
            brief = proj / "tmp/context-M02.md"
            text = brief.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(wm.BANNER_FIRST_LINE))
            self.assertNotIn("| Row 1 | `[ ]`", text)

            code, msg = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code, 0, msg)

            # Adding a new section after build must trigger STALE via whole-file hash and report added heading.
            arch = proj / "tabilet/memory-bank/architecture.md"
            arch.write_text(arch.read_text(encoding="utf-8") + "\n## New Invariant\nDo not break.\n", encoding="utf-8")
            code2, msg2 = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code2, 1)
            self.assertIn("architecture.md", msg2)
            self.assertIn("added ## New Invariant", msg2)

    def test_fenced_hash_lines_not_parsed_as_headings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(pathlib.Path(tmp))
            headings, _ = wm.parse_headings((proj / "tabilet/memory-bank/tech-stack.md").read_text(encoding="utf-8"))
            titles = [h.title for h in headings]
            self.assertNotIn("Full suite, or a row whose affected set is uncertain.", titles)
            self.assertIn("Commands", titles)

    def test_duplicate_headings_and_missing_selector_hard_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(
                pathlib.Path(tmp),
                extra_arch="\n## Current State\nDuplicate heading.\n",
            )
            manifest = proj / "tmp/context-M02.manifest.json"
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text(json.dumps({
                "schema": wm.MANIFEST_SCHEMA,
                "milestone": "M02",
                "files": {"tabilet/memory-bank/architecture.md": {"exclude": ["## Current State"]}},
            }), encoding="utf-8")
            with self.assertRaises(wm.BuildError) as ctx:
                wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("matched 2 headings", str(ctx.exception))

            manifest.write_text(json.dumps({
                "schema": wm.MANIFEST_SCHEMA,
                "milestone": "M02",
                "files": {"tabilet/memory-bank/architecture.md": {"exclude": ["## Nonexistent"]}},
            }), encoding="utf-8")
            with self.assertRaises(wm.BuildError) as ctx2:
                wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("matched no heading", str(ctx2.exception))

    def test_fnd_selection_ignores_foreign_and_warns_on_prose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(pathlib.Path(tmp))
            manifest = proj / "tmp/context-M02.manifest.json"
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text(json.dumps({
                "schema": wm.MANIFEST_SCHEMA,
                "milestone": "M02",
                "findings": ["FND-22"],
            }), encoding="utf-8")
            res = wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            # FND-20 (Fix owner M02.1) and FND-22 (manifest) kept; FND-10 and FND-21 (SiblingPkg/M02) omitted.
            self.assertIn("| FND-20 |", text)
            self.assertIn("| FND-22 |", text)
            self.assertNotIn("| FND-10 |", text)
            self.assertNotIn("| FND-21 |", text)
            self.assertIn("Omitted 2 unselected finding row(s)", text)
            # FND-09 and FND-10 from prose trigger warning without hard-fail.
            self.assertTrue(any("FND-09" in w and "FND-10" in w for w in res["warnings"]))

            # Missing manifest-listed FND must hard-fail.
            manifest.write_text(json.dumps({
                "schema": wm.MANIFEST_SCHEMA,
                "milestone": "M02",
                "findings": ["FND-999"],
            }), encoding="utf-8")
            with self.assertRaises(wm.BuildError):
                wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)

    def test_tier2_keeps_project_local_and_stubs_boilerplate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            big_boilerplate = "X" * 5000
            proj = _make_project(
                pathlib.Path(tmp),
                milestone_body=(
                    "# Milestones\n\n"
                    "## Project Rules\nProject-local invariant kept in Tier 2.\n\n"
                    f"## Candidate Directions\n{big_boilerplate}\n\n"
                    "## Open review findings\n\n"
                    "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
                    "|---|---|---|---|---|---|\n"
                    "| FND-10 | Unrelated finding | P2 | M01 (1) | M01 | open |\n\n"
                    "## M02 - Target milestone\n"
                    "Scope for M02.\n\n"
                    f"## M01 - Earlier milestone\n{big_boilerplate}\n"
                ),
            )
            with contextlib.redirect_stderr(io.StringIO()):
                res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 8000)
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            self.assertEqual(res["tier"], "tier2-subtraction")
            self.assertIn("Project-local invariant kept in Tier 2", text)
            self.assertIn("Details A.", text)
            self.assertNotIn(big_boilerplate, text)
            self.assertIn("Candidate Directions", text)
            self.assertIn("M01 - Earlier milestone", text)

            # Adding a manifest after build must mark --check stale.
            manifest = proj / "tmp/context-M02.manifest.json"
            manifest.write_text(json.dumps({"schema": wm.MANIFEST_SCHEMA, "milestone": "M02"}), encoding="utf-8")
            code, msg = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code, 1)
            self.assertIn("manifest appeared", msg)

    def test_tier3_h3_stubbing_protects_anchor_links_and_warns_exit_0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            huge_a = "A" * 4000
            huge_b = "B" * 4000
            huge_tech = "T" * 4000
            proj = _make_project(
                pathlib.Path(tmp),
                extra_arch=f"\n### Huge Sub C\n{huge_a}\n\n### Huge Sub D\n{huge_b}\n",
                extra_tech=f"\n{huge_tech}\n",
            )
            # Force Tier 3 with a very tight threshold; Verification and testing standards is anchor-linked!
            with contextlib.redirect_stderr(io.StringIO()):
                code = wm.main(["build", "--milestone", "M02", "--project", str(proj), "--threshold", "2500"])
            self.assertEqual(code, 0)
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            # Anchor-linked Verification and testing standards stays verbatim, while Huge Sub C/D are stubbed.
            self.assertIn(huge_tech, text)
            self.assertNotIn(huge_a, text)
            self.assertNotIn(huge_b, text)
            self.assertIn("stubbed by Tier 3", text)
            self.assertIn("Heaviest remaining sections", text)

    def test_unignored_tmp_refuses_in_git_and_allows_non_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(pathlib.Path(tmp), with_git=True, ignore_tmp=False)
            with self.assertRaises(wm.BuildError) as ctx:
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("git", str(ctx.exception).lower())
            self.assertIn("/tmp/", str(ctx.exception))
            self.assertFalse((proj / "tmp/context-M02.md").exists())

        with tempfile.TemporaryDirectory() as tmp2:
            proj2 = _make_project(pathlib.Path(tmp2), with_git=False)
            res = wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertEqual(res["status"], "ok")
            self.assertTrue((proj2 / "tmp/context-M02.md").is_file())

    def test_exact_id_boundary_and_family_children(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ms = (
                "# Milestones\n\n"
                "## M530 - Unrelated larger ID\nDo not match.\n\n"
                "## M53 - Parent milestone\nParent scope.\n\n"
                "## M53-01 - Should not match root M53\nWrong.\n"
            )
            proj = _make_project(pathlib.Path(tmp), milestone_body=ms, with_test_policy=False)
            amend = proj / "tabilet/memory-bank/amend-M53-01.md"
            amend.write_text(
                "## M53-01 - Required amendment\n"
                "Parent: M53\n\n"
                "Amendment scope.\n\n"
                "## Tasks\n\n"
                "| Item | State | Notes |\n|---|---|---|\n| Fix A | `[ ]` | Do fix |\n",
                encoding="utf-8",
            )
            _git(proj, "add", "-A")
            _git(proj, "commit", "-q", "-m", "child")

            # Root M53 matches only M53, never M53-01 or M530.
            h = wm.find_milestone_heading("tabilet/memory-bank/milestone.md", wm.parse_headings(ms)[0], "M53")
            self.assertEqual(h.title, "M53 - Parent milestone")

            # Missing optional test-policy.md does not fail; child M53-01 strips mutable task rows & includes parent.
            with contextlib.redirect_stderr(io.StringIO()):
                res = wm.build_brief(proj, "M53-01", None, pathlib.Path("tmp/context-M53-01.md"), 0)
            self.assertEqual(res["status"], "ok")
            text = (proj / "tmp/context-M53-01.md").read_text(encoding="utf-8")
            self.assertIn("Amendment scope.", text)
            self.assertIn("Parent scope.", text)
            self.assertNotIn("Fix A", text)
            self.assertNotIn("Do not match.", text)

            # Check detects if optional test-policy.md appears later.
            (proj / "tabilet/memory-bank/test-policy.md").write_text("# Policy\n", encoding="utf-8")
            code, msg = wm.check_brief(proj, pathlib.Path("tmp/context-M53-01.md"))
            self.assertEqual(code, 1)
            self.assertIn("test-policy.md", msg)

    def test_outline_emit_manifest_produces_valid_build_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            large_block = "L" * 9000
            proj = _make_project(
                pathlib.Path(tmp),
                extra_arch=f"\n## Current State\nDuplicate.\n\n### Huge Optional\n{large_block}\n",
                extra_tech=f"\n{large_block}\n",
            )
            starter = wm.emit_starter_manifest(proj, "M02")
            self.assertEqual(starter["milestone"], "M02")
            # Starter lists no findings (finding 10); FND-20 is still owner-selected at build below.
            self.assertEqual(starter["findings"], [])
            arch_cfg = starter["files"]["tabilet/memory-bank/architecture.md"]
            # Duplicate "## Current State" must NOT be emitted; unique "### Huge Optional" IS emitted.
            self.assertIn("### Huge Optional", arch_cfg.get("exclude", []))
            self.assertNotIn("## Current State", arch_cfg.get("exclude", []))
            # Anchor-linked tech-stack section is marked primary and not excluded.
            tech_cfg = starter["files"].get("tabilet/memory-bank/tech-stack.md", {})
            self.assertIn("## Verification and testing standards", tech_cfg.get("primary", []))
            self.assertNotIn("## Verification and testing standards", tech_cfg.get("exclude", []))

            manifest_path = proj / "tmp/context-M02.manifest.json"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(starter, indent=2), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                res = wm.build_brief(proj, "M02", manifest_path, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertEqual(res["status"], "ok")
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            self.assertNotIn(large_block[:100], text.split("## Source: `tabilet/memory-bank/tech-stack.md`")[0])
            self.assertIn(large_block, text.split("## Source: `tabilet/memory-bank/tech-stack.md`")[1])

    def test_inline_code_and_uri_schemes_not_rebased(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(
                pathlib.Path(tmp),
                extra_arch=(
                    "\nUse `handlers[name](event)` and ``double [a](b)`` here.\n"
                    "[ssh](ssh://git@host/r.git) [file](file:///etc/hosts) [tel](tel:+1234) [up](HTTPS://example.com/a)\n"
                ),
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            self.assertIn("`handlers[name](event)`", text)
            self.assertIn("``double [a](b)``", text)
            self.assertIn("[ssh](ssh://git@host/r.git)", text)
            self.assertIn("[file](file:///etc/hosts)", text)
            self.assertIn("[tel](tel:+1234)", text)
            self.assertIn("[up](HTTPS://example.com/a)", text)

    def test_manifest_include_on_milestone_keeps_spec_findings_and_primary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(pathlib.Path(tmp))
            manifest = proj / "tmp/context-M02.manifest.json"
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text(json.dumps({
                "schema": wm.MANIFEST_SCHEMA,
                "milestone": "M02",
                "files": {
                    "tabilet/memory-bank/milestone.md": {"include": ["## Project Rules"]},
                    "tabilet/memory-bank/architecture.md": {
                        "include": ["## Current State"],
                        "primary": ["### Sub A"],
                    },
                },
            }), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            self.assertIn("Project-local invariant kept in Tier 2.", text)
            self.assertIn("Scope for M02.", text)
            self.assertIn("| FND-20 |", text)
            self.assertIn("Details A.", text)

    def test_escaped_pipes_and_second_table_under_open_review_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ms = (
                "# Milestones\n\n"
                "## Open review findings\n\n"
                "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
                "|---|---|---|---|---|---|\n"
                "| FND-19 | Escaped `a \\| b` pipe | P2 | M01 (1) | M02.1 | open |\n"
                "| FND-20 | Unowned | P2 | M01 (1) | M01 | open |\n\n"
                "Local levels:\n\n"
                "| Level | Rule |\n|---|---|\n| L1 | KEEP-LOCAL-RULE |\n\n"
                "## M02 - Target\n\nTarget body.\n"
            )
            proj = _make_project(pathlib.Path(tmp), milestone_body=ms)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 0)
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            self.assertIn("| FND-19 |", text)
            self.assertNotIn("| FND-20 |", text)
            self.assertIn("KEEP-LOCAL-RULE", text)
            starter = wm.emit_starter_manifest(proj, "M02")
            self.assertEqual(starter["findings"], [])

    def test_retired_parent_child_mutable_stripping_and_trailing_space(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ms = "# Milestones\n\n## M02 - Active\n\nActive.\n"
            proj = _make_project(pathlib.Path(tmp), milestone_body=ms)
            history = proj / "tabilet/docs/history"
            history.mkdir(parents=True)
            (history / "status-M01.md").write_text("# Retired M01\n", encoding="utf-8")
            opt = proj / "tabilet/memory-bank/option-M01-01.md"
            opt.write_text(
                "## M01-01 - Child Option\n\nParent: M01\n\n"
                "## Contracts\n\n| ID | State | Meaning |\n|---|---|---|\n| C1 | OPEN-CONTRACT | Keep me |\n\n"
                "| Item | State | Notes |\n|---|---|---|\n| M01-01.1 | `[ ]` | TRAILING-SPACE | \n\n"
                "## Review\n\nREVIEW-INTRO\n\n### Iteration 1\n\nREVIEW-LEAK\n",
                encoding="utf-8",
            )
            # Tier 1 and Tier 2/3 must both retain contract table, strip task row w/ trailing space,
            # strip ## Review + ### Iteration 1, and point to frozen parent record.
            for thresh in (400_000, 0):
                with contextlib.redirect_stderr(io.StringIO()):
                    res = wm.build_brief(proj, "M01-01", None, pathlib.Path("tmp/context-M01-01.md"), thresh)
                self.assertEqual(res["status"], "ok")
                text = (proj / "tmp/context-M01-01.md").read_text(encoding="utf-8")
                self.assertIn("OPEN-CONTRACT", text)
                self.assertIn("status-M01.md", text)
                self.assertIn("Omitted mutable", text)
                self.assertNotIn("TRAILING-SPACE", text)
                self.assertNotIn("REVIEW-LEAK", text)
            starter = wm.emit_starter_manifest(proj, "M01-01")
            self.assertEqual(starter["milestone"], "M01-01")

    def test_html_comment_heading_and_check_tamper_and_milestone_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(
                pathlib.Path(tmp),
                extra_arch="\n## Section <!-- omit in toc -->\nBody.\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            code, msg = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code, 0, msg)

            # Milestone mismatch must return stale (1).
            code_mm, msg_mm = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"), expected_milestone="M99")
            self.assertEqual(code_mm, 1)
            self.assertIn("milestone mismatch", msg_mm)

            # Hand-editing brief body must return stale (1).
            brief_p = proj / "tmp/context-M02.md"
            brief_p.write_text(brief_p.read_text(encoding="utf-8").replace("Active state.", "EDITED!"), encoding="utf-8")
            code_ed, msg_ed = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code_ed, 1)
            self.assertIn("brief content was modified", msg_ed)

    def test_test_policy_variants_null_none_agents_and_explicit_missing_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_project(pathlib.Path(tmp))
            (proj / "docs").mkdir()
            (proj / "docs/tp.md").write_text("# Custom TP\n", encoding="utf-8")
            manifest = proj / "tmp/context-M02.manifest.json"
            manifest.parent.mkdir(parents=True, exist_ok=True)

            # Manifest test_policy: null and "none" both build and pass --check.
            for val in (None, "none"):
                manifest.write_text(json.dumps({"schema": wm.MANIFEST_SCHEMA, "milestone": "M02", "test_policy": val}), encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()):
                    wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 400_000)
                code, msg = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
                self.assertEqual(code, 0, msg)

            manifest.unlink()
            # AGENTS.md declarations: bold, markdown link, trailing period, bare test-policy.md.
            for decl in (
                "**TEST_POLICY:** `docs/tp.md`",
                "TEST_POLICY: [docs/tp.md](docs/tp.md)",
                "TEST_POLICY: docs/tp.md.",
                "Test policy: see `test-policy.md` in the memory bank",
            ):
                (proj / "AGENTS.md").write_text(f"# AGENTS\n\n{decl}\n", encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()):
                    res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
                self.assertEqual(res["status"], "ok")

            # Changing AGENTS.md to TEST_POLICY: none must mark --check stale.
            (proj / "AGENTS.md").write_text("TEST_POLICY: none\n", encoding="utf-8")
            code_tp, msg_tp = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code_tp, 1)
            self.assertIn("resolved test policy changed", msg_tp)

            # Explicit --manifest missing must exit non-zero (BuildError).
            with contextlib.redirect_stderr(io.StringIO()):
                rc = wm.main(["build", "--milestone", "M02", "--project", str(proj), "--manifest", "tmp/missing.json"])
            self.assertNotEqual(rc, 0)

    def test_list_fence_and_double_hyphen_github_slug(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ms = (
                "# Milestones\n\n"
                "## Rules\n\n1. ```bash\n   make\n   ```\n\n"
                "## M02 - Target\n\nSee [a](architecture.md#auth--sessions).\n"
            )
            big = "x" * 3000
            proj = _make_project(
                pathlib.Path(tmp),
                milestone_body=ms,
                extra_arch=f"\n## Auth & Sessions\n\nAUTHBODY {big}\n\n## Other Large\n\nOTHERBODY {big}\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertEqual(res["status"], "ok")
            text = (proj / "tmp/context-M02.md").read_text(encoding="utf-8")
            self.assertIn("AUTHBODY", text)
            self.assertNotIn("OTHERBODY", text)
            starter = wm.emit_starter_manifest(proj, "M02", exclude_min_bytes=2000)
            arch_cfg = starter["files"]["tabilet/memory-bank/architecture.md"]
            self.assertIn("## Auth & Sessions", arch_cfg.get("primary", []))
            self.assertIn("## Other Large", arch_cfg.get("exclude", []))

    def test_code_labelled_links_rebased_and_mark_primary(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ar: "# A\n\n## S\n\nSee [`auth.py`](../../src/auth.py) and [plain](../../src/auth.py) and ``[a](b)``.\n"},
            )
            wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text = _brief_text(proj)
            self.assertIn("[`auth.py`](../src/auth.py)", text)
            self.assertIn("[plain](../src/auth.py)", text)
            self.assertIn("``[a](b)``", text)
            self.assertNotIn("[a](../b)", text)

            big = "\n".join(["word " * 16] * 115) + "\n"
            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ar: f"# A\n\n## Auth\n\nAUTHBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [`Auth`](architecture.md#auth).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("AUTHBODY", _brief_text(proj2))

            # An anchor link lying entirely inside a code span must not mark primary.
            proj3 = _make_minimal_project(
                pathlib.Path(tmp) / "p3",
                extra={ar: f"# A\n\n## Auth\n\nAUTHBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee `[a](architecture.md#auth)` in code.\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj3, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertNotIn("AUTHBODY", _brief_text(proj3))

    def test_crlf_source_check_fresh_and_tamper_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={"tabilet/memory-bank/product.md": b"# Product\r\n\r\nbody\r\n"},
            )
            wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            code, msg = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code, 0, msg)
            brief_p = proj / "tmp/context-M02.md"
            brief_p.write_bytes(brief_p.read_bytes().replace(b"body", b"BODY"))
            code2, msg2 = wm.check_brief(proj, pathlib.Path("tmp/context-M02.md"))
            self.assertEqual(code2, 1)
            self.assertIn("modified", msg2)

    def test_starter_manifest_skips_parents_of_primaries_and_h1(self) -> None:
        ts = "tabilet/memory-bank/tech-stack.md"
        big = "\n".join(["word " * 16] * 115) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ts: f"# Tech Stack\n\n## Contracts\n\n{big}\n### Auth\n\nAUTHBODY\n"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](tech-stack.md#auth).\n",
            )
            starter = wm.emit_starter_manifest(proj, "M02")
            cfg = starter["files"][ts]
            self.assertIn("### Auth", cfg.get("primary", []))
            self.assertNotIn("## Contracts", cfg.get("exclude", []))
            manifest = _write_manifest(proj, "M02", starter)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("AUTHBODY", _brief_text(proj))

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ts: f"# Tech Stack\n\n{big}\n## Commands\n\nCMDBODY\n"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](tech-stack.md#commands).\n",
            )
            starter2 = wm.emit_starter_manifest(proj2, "M02")
            cfg2 = starter2["files"][ts]
            self.assertIn("## Commands", cfg2.get("primary", []))
            self.assertNotIn("# Tech Stack", cfg2.get("exclude", []))
            self.assertNotIn("# Tech Stack", cfg2.get("primary", []))
            manifest2 = _write_manifest(proj2, "M02", starter2)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", manifest2, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("CMDBODY", _brief_text(proj2))

    def test_empty_test_policy_value_uses_default(self) -> None:
        tp = "tabilet/memory-bank/test-policy.md"
        with tempfile.TemporaryDirectory() as tmp:
            for i, decl in enumerate(("TEST_POLICY: ", "**TEST_POLICY:** ", "**TEST_POLICY:**", "TEST_POLICY: **")):
                proj = _make_minimal_project(
                    pathlib.Path(tmp) / f"p{i}",
                    extra={"AGENTS.md": f"# A\n\n{decl}\n", tp: "# TP\n\nPOLICYBODY\n"},
                )
                res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
                self.assertEqual(res["status"], "ok")
                self.assertIn("POLICYBODY", _brief_text(proj))

    def test_parent_resolution_duplicate_and_missing_history(self) -> None:
        ch = "tabilet/memory-bank/amend-M01-01.md"
        child = "## M01-01 - Child\n\nParent: M01\n\n## Scope\n\nx\n"
        with tempfile.TemporaryDirectory() as tmp:
            dup = _make_minimal_project(
                pathlib.Path(tmp) / "dup",
                extra={ch: child},
                milestone_body="# Milestones\n\n## M01 - One\n\na\n\n## M01 - Again\n\nb\n",
            )
            with self.assertRaises(wm.BuildError):
                wm.build_brief(dup, "M01-01", None, pathlib.Path("tmp/context-M01-01.md"), 400_000)
            with self.assertRaises(wm.BuildError):
                wm.emit_starter_manifest(dup, "M01-01")

            missing = _make_minimal_project(
                pathlib.Path(tmp) / "missing",
                extra={ch: child},
                milestone_body="# Milestones\n\n## M02 - T\n\na\n",
            )
            with self.assertRaises(wm.BuildError) as ctx:
                wm.build_brief(missing, "M01-01", None, pathlib.Path("tmp/context-M01-01.md"), 400_000)
            self.assertIn("no retired record", str(ctx.exception))

    def test_findings_register_resumes_after_blank_and_prose(self) -> None:
        hdr = (
            "## Open review findings\n\nLast used ID: FND-20\n\n"
            "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
            "|---|---|---|---|---|---|\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            ms_blank = (
                "# Milestones\n\n" + hdr
                + "| FND-01 | a | P2 | M01 | M02.1 | open |\n\n"
                + "| FND-02 | OWNEDTWO | P2 | M01 | M02.2 | open |\n"
                + "| FND-03 | OTHERNINE | P2 | M01 | M09.1 | open |\n\n"
                + "## M02 - Target\n\nx\n"
            )
            proj = _make_minimal_project(pathlib.Path(tmp) / "blank", milestone_body=ms_blank)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 0)
            text = _brief_text(proj)
            self.assertIn("OWNEDTWO", text)
            self.assertNotIn("OTHERNINE", text)
            manifest = _write_manifest(proj, "M02", {"findings": ["FND-02"]})
            with contextlib.redirect_stderr(io.StringIO()):
                res = wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertEqual(res["status"], "ok")

            ms_prose = (
                "# Milestones\n\n" + hdr
                + "| FND-01 | a | P2 | M01 | M02.1 | open |\ncontinued below:\n"
                + "| FND-02 | OWNED | P2 | M01 | M02.1 | open |\n"
                + "| FND-03 | OTHER | P2 | M01 | M09.1 | open |\n\n"
                + "## M02 - Target\n\nx\n"
            )
            proj2 = _make_minimal_project(pathlib.Path(tmp) / "prose", milestone_body=ms_prose)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 0)
            text2 = _brief_text(proj2)
            self.assertIn("OWNED", text2)
            self.assertNotIn("OTHER", text2)

    def test_manifest_include_on_test_policy_and_child(self) -> None:
        tp = "tabilet/memory-bank/test-policy.md"
        ch = "tabilet/memory-bank/amend-M01-01.md"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={tp: "# TP\n\n## A\n\nAAA\n\n## B\n\nBBBODY\n"},
            )
            manifest = _write_manifest(proj, "M02", {"files": {tp: {"include": ["## A"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 0)
            text = _brief_text(proj)
            self.assertIn("AAA", text)
            self.assertNotIn("BBBODY", text)

            cf = "## M01-01 - Child\n\nParent: M01\n\n## Scope\n\nSCOPEBODY\n\n## Contracts\n\nCONTRACTBODY\n"
            proj2 = _make_minimal_project(pathlib.Path(tmp) / "p2", extra={ch: cf})
            manifest2 = _write_manifest(proj2, "M01-01", {"files": {ch: {"include": ["## Scope"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M01-01", manifest2, pathlib.Path("tmp/context-M01-01.md"), 0)
            text2 = _brief_text(proj2, "M01-01")
            self.assertIn("SCOPEBODY", text2)
            self.assertNotIn("CONTRACTBODY", text2)

            proj3 = _make_minimal_project(pathlib.Path(tmp) / "p3", extra={ch: cf})
            manifest3 = _write_manifest(
                proj3, "M01-01", {"files": {ch: {"include": ["## Scope"], "primary": ["## Contracts"]}}}
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj3, "M01-01", manifest3, pathlib.Path("tmp/context-M01-01.md"), 0)
            self.assertIn("CONTRACTBODY", _brief_text(proj3, "M01-01"))

    def test_child_stub_lines_use_original_file_lines(self) -> None:
        ch = "tabilet/memory-bank/amend-M01-01.md"
        rows = "".join(f"| M01-01.{i} | `[ ]` | t |\n" for i in range(1, 31))
        with tempfile.TemporaryDirectory() as tmp:
            cf = (
                "## M01-01 - Child\n\nParent: M01\n\n## Tasks\n\n"
                "| Item | State | Notes |\n|---|---|---|\n" + rows + "\n## Notes\n\nNOTEBODY\n"
            )
            proj = _make_minimal_project(pathlib.Path(tmp) / "p1", extra={ch: cf})
            manifest = _write_manifest(proj, "M01-01", {"files": {ch: {"exclude": ["## Notes"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M01-01", manifest, pathlib.Path("tmp/context-M01-01.md"), 0)
            text = _brief_text(proj, "M01-01")
            stub_line = next(x for x in text.splitlines() if "Notes" in x and "#L" in x)
            real = cf.splitlines().index("## Notes") + 1
            self.assertIn(f"amend-M01-01.md#L{real}-", stub_line)

            cf2 = (
                "## M01-01 - Child\n\nParent: M01\n\n## Tasks\n\n"
                "| Item | State | Notes |\n|---|---|---|\n" + rows + "\n## Big\n\nBIGBODY\n\n### Sub\n\nSUBBODY\n"
            )
            proj2 = _make_minimal_project(pathlib.Path(tmp) / "p2", extra={ch: cf2})
            manifest2 = _write_manifest(proj2, "M01-01", {"files": {ch: {"exclude": ["## Big"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M01-01", manifest2, pathlib.Path("tmp/context-M01-01.md"), 0)
            text2 = _brief_text(proj2, "M01-01")
            big_real = cf2.splitlines().index("## Big") + 1
            self.assertIn(f"amend-M01-01.md#L{big_real}-L{len(cf2.splitlines())}", text2)

    def test_declared_custom_test_policy_is_protected(self) -> None:
        big = "\n".join(["word " * 16] * 115) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={"AGENTS.md": "TEST_POLICY: docs/tp.md\n", "docs/tp.md": f"# TP\n\n## Rules\n\nRULEBODY\n{big}"},
            )
            starter = wm.emit_starter_manifest(proj, "M02")
            self.assertNotIn("docs/tp.md", starter.get("files", {}))
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("RULEBODY", _brief_text(proj))

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={"docs/tp.md": f"# TP\n\n## Rules\n\nRULEBODY\n{big}"},
            )
            manifest2 = _write_manifest(proj2, "M02", {"test_policy": "docs/tp.md"})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", manifest2, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("RULEBODY", _brief_text(proj2))

    def test_starter_manifest_has_empty_findings_and_owner_rows_still_selected(self) -> None:
        ms = "tabilet/memory-bank/milestone.md"
        hdr = (
            "## Open review findings\n\nLast used ID: FND-21\n\n"
            "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
            "|---|---|---|---|---|---|\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                milestone_body=(
                    "# Milestones\n\n" + hdr
                    + "| FND-20 | a | P2 | M01 | M02.1 | open |\n"
                    + "| FND-21 | REMAIN | P2 | M01 | M02.1 | open |\n\n"
                    + "## M02 - Target\n\nx\n"
                ),
            )
            starter = wm.emit_starter_manifest(proj, "M02")
            self.assertEqual(starter["findings"], [])
            manifest = _write_manifest(proj, "M02", starter)
            ms_path = proj / ms
            ms_path.write_text(
                ms_path.read_text(encoding="utf-8").replace("| FND-20 | a | P2 | M01 | M02.1 | open |\n", ""),
                encoding="utf-8",
            )
            res = wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertEqual(res["status"], "ok")
            self.assertIn("| FND-21 |", _brief_text(proj))

    def test_child_exclude_of_stripped_section_is_satisfied(self) -> None:
        ch = "tabilet/memory-bank/amend-M01-01.md"
        cf = "## M01-01 - Child\n\nParent: M01\n\n## Scope\n\nx\n\n### Check record\n\nlog\n"
        with tempfile.TemporaryDirectory() as tmp:
            for thresh in (400_000, 0):
                proj = _make_minimal_project(pathlib.Path(tmp) / f"p{thresh}", extra={ch: cf})
                manifest = _write_manifest(proj, "M01-01", {"files": {ch: {"exclude": ["### Check record"]}}})
                with contextlib.redirect_stderr(io.StringIO()):
                    res = wm.build_brief(proj, "M01-01", manifest, pathlib.Path("tmp/context-M01-01.md"), thresh)
                self.assertEqual(res["status"], "ok")

            proj_inc = _make_minimal_project(pathlib.Path(tmp) / "inc", extra={ch: cf})
            manifest_inc = _write_manifest(proj_inc, "M01-01", {"files": {ch: {"include": ["### Check record"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(wm.BuildError):
                    wm.build_brief(proj_inc, "M01-01", manifest_inc, pathlib.Path("tmp/context-M01-01.md"), 0)

            cfd = "## M01-01 - Child\n\nParent: M01\n\n## Scope\n\na\n\n## Scope\n\nb\n"
            proj_dup = _make_minimal_project(pathlib.Path(tmp) / "dup", extra={ch: cfd})
            manifest_dup = _write_manifest(proj_dup, "M01-01", {"files": {ch: {"exclude": ["## Scope"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(wm.BuildError):
                    wm.build_brief(proj_dup, "M01-01", manifest_dup, pathlib.Path("tmp/context-M01-01.md"), 0)

    def test_source_paths_outside_project_are_rejected(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            secret = base / "secret.txt"
            secret.write_text("SECRETBODY\n", encoding="utf-8")
            cases: list[dict] = [
                {"AGENTS.md": "TEST_POLICY: ../secret.txt\n"},
                {"AGENTS.md": f"TEST_POLICY: {secret}\n"},
            ]
            for i, extra in enumerate(cases):
                proj = _make_minimal_project(base / f"p{i}", extra=extra)
                with self.assertRaises(wm.BuildError):
                    wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
                self.assertFalse((proj / "tmp/context-M02.md").exists())

            for i, manifest_data in enumerate((
                {"test_policy": "../secret.txt"},
                {"files": {"../secret.txt": {}}},
                {"status_file": "../secret.txt"},
            )):
                proj = _make_minimal_project(base / f"m{i}")
                manifest = _write_manifest(proj, "M02", manifest_data)
                with self.assertRaises(wm.BuildError):
                    wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 400_000)

            # A `..` path that stays inside the project remains allowed.
            proj = _make_minimal_project(
                base / "inside",
                extra={"docs/tp.md": "# TP\n\nPOLICYBODY\n"},
            )
            manifest = _write_manifest(proj, "M02", {"test_policy": "docs/../docs/tp.md"})
            wm.build_brief(proj, "M02", manifest, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("POLICYBODY", _brief_text(proj))

            # Symlink escaping the project is rejected; symlink staying inside works.
            proj_out = _make_minimal_project(
                base / "symout",
                extra={"AGENTS.md": "TEST_POLICY: docs/link.md\n", "docs/x.md": "# X\n"},
            )
            try:
                (proj_out / "docs/link.md").symlink_to(secret)
            except OSError as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            with self.assertRaises(wm.BuildError):
                wm.build_brief(proj_out, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)

            proj_in = _make_minimal_project(
                base / "symin",
                extra={"AGENTS.md": "TEST_POLICY: docs/link.md\n", "docs/real.md": "# TP\n\nPOLICYBODY\n"},
            )
            (proj_in / "docs/link.md").symlink_to(proj_in / "docs/real.md")
            wm.build_brief(proj_in, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("POLICYBODY", _brief_text(proj_in))

            # A fixed-layout source symlinked outside the project is also refused.
            proj_fixed = _make_minimal_project(base / "fixed")
            (proj_fixed / ar).unlink()
            (proj_fixed / ar).symlink_to(secret)
            with self.assertRaises(wm.BuildError):
                wm.build_brief(proj_fixed, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)

    def test_wrapped_links_match_within_paragraph_not_across_blank_lines(self) -> None:
        ts = "tabilet/memory-bank/tech-stack.md"
        ar = "tabilet/memory-bank/architecture.md"
        big = "\n".join(["word " * 16] * 115) + "\n"
        wrapped = "# Milestones\n\n## M02 - Target\n\nApply [commands and\ncaps](tech-stack.md#verification) unchanged.\n"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ts: f"# T\n\n## Verification\n\nVERBODY\n{big}"},
                milestone_body=wrapped,
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("VERBODY", _brief_text(proj))
            starter = wm.emit_starter_manifest(proj, "M02")
            self.assertIn("## Verification", starter["files"][ts].get("primary", []))
            self.assertNotIn("## Verification", starter["files"][ts].get("exclude", []))

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ar: "# A\n\n## S\n\nSee [the login\nmodule](../../src/auth.py).\n"},
            )
            wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("module](../src/auth.py)", _brief_text(proj2))

            # A wrap across a blank line is a different paragraph: no match.
            proj3 = _make_minimal_project(
                pathlib.Path(tmp) / "p3",
                extra={ts: f"# T\n\n## Verification\n\nVERBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nApply [commands and\n\ncaps](tech-stack.md#verification).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj3, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertNotIn("VERBODY", _brief_text(proj3))

    def test_fenced_and_indented_code_links_left_untouched(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        fence = "`" * 3
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ar: f"# A\n\n## S\n\n1.  Step:\n\n    {fence}python\n    handlers[name](event)\n    {fence}\n\nSee [x](../../src/x.py).\n"},
            )
            wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text = _brief_text(proj)
            self.assertIn("handlers[name](event)", text)
            self.assertIn("[x](../src/x.py)", text)

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ar: "# A\n\n## S\n\nExample:\n\n    handlers[name](event)\n\nSee [x](../../src/x.py).\n"},
            )
            wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text2 = _brief_text(proj2)
            self.assertIn("handlers[name](event)", text2)
            self.assertIn("[x](../src/x.py)", text2)

            proj3 = _make_minimal_project(
                pathlib.Path(tmp) / "p3",
                extra={ar: "# A\n\n## S\n\n- outer\n  - inner [a](../../src/a.py)\n    continuation [b](../../src/b.py)\n"},
            )
            wm.build_brief(proj3, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text3 = _brief_text(proj3)
            self.assertIn("[a](../src/a.py)", text3)
            self.assertIn("[b](../src/b.py)", text3)

    def test_milestone_boilerplate_primary_and_anchor_kept_except_other_milestone(self) -> None:
        ms = "tabilet/memory-bank/milestone.md"
        hdr = (
            "## Open review findings\n\n"
            "| ID | Finding | Severity | Origin | Fix owner | Disposition |\n"
            "|---|---|---|---|---|---|\n"
        )
        msb = "# Milestones\n\n" + hdr + "\n## Candidate Directions\n\nCANDBODY\n\n## M02 - Target\n\nSee [c](#candidate-directions).\n"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(pathlib.Path(tmp) / "p1", milestone_body=msb)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("CANDBODY", _brief_text(proj))

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                milestone_body=msb.replace("See [c](#candidate-directions).", "x"),
            )
            manifest2 = _write_manifest(proj2, "M02", {"files": {ms: {"primary": ["## Candidate Directions"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", manifest2, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("CANDBODY", _brief_text(proj2))

            ms_other = "# Milestones\n\n" + hdr + "\n## M01 - One\n\nOTHERBODY\n\n## M02 - Target\n\nSee [o](#m01---one).\n"
            proj3 = _make_minimal_project(pathlib.Path(tmp) / "p3", milestone_body=ms_other)
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj3, "M02", None, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertNotIn("OTHERBODY", _brief_text(proj3))

            proj4 = _make_minimal_project(pathlib.Path(tmp) / "p4", milestone_body=ms_other)
            manifest4 = _write_manifest(proj4, "M02", {"files": {ms: {"primary": ["## M01 - One"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj4, "M02", manifest4, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertIn("OTHERBODY", _brief_text(proj4))

            proj5 = _make_minimal_project(pathlib.Path(tmp) / "p5", milestone_body=msb)
            manifest5 = _write_manifest(proj5, "M02", {"files": {ms: {"exclude": ["## Candidate Directions"]}}})
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj5, "M02", manifest5, pathlib.Path("tmp/context-M02.md"), 0)
            self.assertNotIn("CANDBODY", _brief_text(proj5))

    def test_anchor_suffix_heading_links_and_unresolved_warning(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        big = "\n".join(["word " * 16] * 115) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ar: f"# A\n\n## Dup\n\nfirst\n\n## Dup\n\nANCHBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](architecture.md#dup-1).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("ANCHBODY", _brief_text(proj))
            self.assertFalse(any("dup-1" in w for w in res["warnings"]))

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ar: f"# A\n\n## [Auth](x.md) rules\n\nANCHBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](architecture.md#auth-rules).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("ANCHBODY", _brief_text(proj2))

            proj3 = _make_minimal_project(
                pathlib.Path(tmp) / "p3",
                extra={ar: f"# A\n\n## Snake_case `x_y` & more\n\nANCHBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](architecture.md#snake_case-x_y--more).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                res3 = wm.build_brief(proj3, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("ANCHBODY", _brief_text(proj3))
            self.assertFalse(any("snake_case" in w for w in res3["warnings"]))

            proj4 = _make_minimal_project(
                pathlib.Path(tmp) / "p4",
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](architecture.md#no-such-heading).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                res4 = wm.build_brief(proj4, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertTrue(any("no-such-heading" in w and "architecture.md" in w for w in res4["warnings"]))

    def test_test_policy_declaration_only_at_line_start(self) -> None:
        tp = "tabilet/memory-bank/test-policy.md"
        with tempfile.TemporaryDirectory() as tmp:
            for i, prose in enumerate((
                "A goal request may carry `TEST_POLICY: <path or none>`.",
                "Use `TEST_POLICY: none` in a request to turn the policy off.",
            )):
                proj = _make_minimal_project(
                    pathlib.Path(tmp) / f"prose{i}",
                    extra={"AGENTS.md": f"# A\n\n{prose}\n", tp: "# TP\n\nPOLICYBODY\n"},
                )
                res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
                self.assertEqual(res["status"], "ok")
                self.assertIn("POLICYBODY", _brief_text(proj))

            proj_list = _make_minimal_project(
                pathlib.Path(tmp) / "listed",
                extra={"AGENTS.md": "# A\n\n- TEST_POLICY: docs/tp.md\n", "docs/tp.md": "# TP\n\nLISTPOLICY\n", tp: "# TP\n\nDEFPOLICY\n"},
            )
            wm.build_brief(proj_list, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("LISTPOLICY", _brief_text(proj_list))

            proj_fence = _make_minimal_project(
                pathlib.Path(tmp) / "fenced",
                extra={"AGENTS.md": "# A\n\n```\nTEST_POLICY: none\n```\n", tp: "# TP\n\nDEFPOLICY\n"},
            )
            wm.build_brief(proj_fence, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("DEFPOLICY", _brief_text(proj_fence))

            proj_bt = _make_minimal_project(
                pathlib.Path(tmp) / "backticked",
                extra={"AGENTS.md": "# A\n\n`TEST_POLICY: docs/tp.md`\n", "docs/tp.md": "# TP\n\nBTPOLICY\n", tp: "# TP\n\nDEFPOLICY\n"},
            )
            wm.build_brief(proj_bt, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("BTPOLICY", _brief_text(proj_bt))

    def test_policy_declared_as_existing_source_counted_once(self) -> None:
        ts = "tabilet/memory-bank/tech-stack.md"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={"AGENTS.md": f"TEST_POLICY: {ts}\n", ts: "# T\n\ndeclared policy body\n"},
            )
            res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            total = sum(
                (proj / rel).stat().st_size
                for rel in (
                    "tabilet/memory-bank/product.md",
                    "tabilet/memory-bank/architecture.md",
                    ts,
                    "tabilet/memory-bank/milestone.md",
                )
            )
            self.assertEqual(res["source_bytes"], total)

    def test_bad_input_raises_build_error_naming_file(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(pathlib.Path(tmp) / "p1")
            (proj / ar).write_bytes(b"# A\n\n\xff bad\n")
            with self.assertRaises(wm.BuildError) as ctx:
                wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn(ar, str(ctx.exception))
            with self.assertRaises(wm.BuildError):
                wm.emit_starter_manifest(proj, "M02")

            proj2 = _make_minimal_project(pathlib.Path(tmp) / "p2")
            manifest2 = _write_manifest(proj2, "M02", {"files": {ar: ["## State"]}})
            with self.assertRaises(wm.BuildError) as ctx2:
                wm.build_brief(proj2, "M02", manifest2, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("files[", str(ctx2.exception))

            proj3 = _make_minimal_project(pathlib.Path(tmp) / "p3")
            manifest3 = _write_manifest(proj3, "M02", {"files": {ar: {"exclude": "## State"}}})
            with self.assertRaises(wm.BuildError) as ctx3:
                wm.build_brief(proj3, "M02", manifest3, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("exclude must be a list", str(ctx3.exception))

            proj4 = _make_minimal_project(pathlib.Path(tmp) / "p4")
            manifest4 = _write_manifest(proj4, "M02", {"findings": "FND-01"})
            with self.assertRaises(wm.BuildError) as ctx4:
                wm.build_brief(proj4, "M02", manifest4, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("findings", str(ctx4.exception))

    def test_angle_bracket_link_destinations_rebased(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        big = "\n".join(["word " * 16] * 115) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ar: "# A\n\n## S\n\nSee [x](<../../docs/a b.md>).\n"},
            )
            wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("[x](<../docs/a b.md>)", _brief_text(proj))

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ar: f"# A\n\n## Auth\n\nAUTHBODY\n{big}"},
                milestone_body="# Milestones\n\n## M02 - T\n\nSee [a](<architecture.md#auth>).\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 1)
            self.assertIn("AUTHBODY", _brief_text(proj2))

    def test_outline_lists_declared_custom_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={"AGENTS.md": "TEST_POLICY: docs/tp.md\n", "docs/tp.md": "# TP\n\n## Rules\n\nx\n"},
            )
            self.assertIn("docs/tp.md", wm.outline_sources(proj, "M02"))

    def test_child_include_or_primary_of_stripped_section_fails_every_tier(self) -> None:
        ch = "tabilet/memory-bank/amend-M01-01.md"
        cf = "## M01-01 - Child\n\nParent: M01\n\n## Scope\n\nx\n\n### Check record\n\nlog\n"
        with tempfile.TemporaryDirectory() as tmp:
            for key in ("include", "primary"):
                for thresh in (400_000, 0):
                    proj = _make_minimal_project(pathlib.Path(tmp) / f"{key}{thresh}", extra={ch: cf})
                    manifest = _write_manifest(proj, "M01-01", {"files": {ch: {key: ["### Check record"]}}})
                    with contextlib.redirect_stderr(io.StringIO()):
                        with self.assertRaises(wm.BuildError) as ctx:
                            wm.build_brief(proj, "M01-01", manifest, pathlib.Path("tmp/context-M01-01.md"), thresh)
                    self.assertIn("never copied", str(ctx.exception))
                    self.assertIn("live task state", str(ctx.exception))

    def test_working_memory_wording_matches_sliced_read_rule(self) -> None:
        reference = (ROOT / "skills/memory-bank-goal/references/working-memory.md").read_text(encoding="utf-8")
        self.assertIn("no `## Tasks` heading", reference)
        self.assertIn("consumed or withdrawn grants", reference)
        self.assertIn("Milestone check failures", reference)
        self.assertIn("UNKNOWN", reference)
        self.assertIn("another milestone", reference)
        release = (ROOT / "docs/RELEASE_NOTES.md").read_text(encoding="utf-8")
        self.assertIn("| Item | State | Notes |", release)
        self.assertNotIn("reads to header, `## Tasks`", release)
        controls = (ROOT / "skills/memory-bank-next/references/interactive-controls.md").read_text(encoding="utf-8")
        self.assertIn("read canonical files before edits and rebuild", controls)

    def test_test_policy_follows_sentence_and_unresolved_warning(self) -> None:
        tp = "tabilet/memory-bank/test-policy.md"
        with tempfile.TemporaryDirectory() as tmp:
            # Stock template sentence at the default path (wrapped bullet).
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "default",
                extra={
                    "AGENTS.md": "# AGENTS\n\n- Every test follows the test policy in `tabilet/memory-bank/test-policy.md`; it\n  grants no authority.\n",
                    tp: "# TP\n\nDEFAULTBODY\n",
                },
            )
            wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("DEFAULTBODY", _brief_text(proj))

            # The same sentence at another path, with no default file present.
            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "other",
                extra={
                    "AGENTS.md": "# AGENTS\n\nEvery test follows the test policy in `docs/testing/test-policy.md`; it grants no authority.\n",
                    "docs/testing/test-policy.md": "# TP\n\nALTDAYBODY\n",
                },
            )
            wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("ALTDAYBODY", _brief_text(proj2))

            # Any .md filename, a Markdown link, and a path wrapped to the next line.
            for i, (agents, rel, body) in enumerate((
                ("# AGENTS\n\nEvery test follows the test policy in `docs/check-rules.md`.\n", "docs/check-rules.md", "ANYNAMEBODY"),
                ("# AGENTS\n\nEvery test follows the test policy in [the rules](docs/linked-rules.md).\n", "docs/linked-rules.md", "LINKDAYBODY"),
                ("# AGENTS\n\nEvery test follows the test policy in\n`docs/wrapped-rules.md`; it grants no authority.\n", "docs/wrapped-rules.md", "WRAPPEDBODY"),
            )):
                proj_n = _make_minimal_project(pathlib.Path(tmp) / f"form{i}", extra={"AGENTS.md": agents, rel: f"# R\n\n{body}\n"})
                wm.build_brief(proj_n, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
                self.assertIn(body, _brief_text(proj_n))

            # An unresolved prose mention warns; a fenced-only mention does not.
            proj_warn = _make_minimal_project(
                pathlib.Path(tmp) / "warn",
                extra={"AGENTS.md": "# AGENTS\n\nAsk about the test policy before running checks.\n"},
            )
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                resolved = wm.resolve_test_policy_path(proj_warn)
            self.assertEqual(resolved, (None, False))
            self.assertIn("WARNING", err.getvalue())

            proj_fenced = _make_minimal_project(
                pathlib.Path(tmp) / "fencedmention",
                extra={"AGENTS.md": "# AGENTS\n\n```\ntest policy example\n```\n"},
            )
            err2 = io.StringIO()
            with contextlib.redirect_stderr(err2):
                resolved2 = wm.resolve_test_policy_path(proj_fenced)
            self.assertEqual(resolved2, (None, False))
            self.assertNotIn("WARNING", err2.getvalue())

    def test_tab_indented_code_and_nested_list_links(self) -> None:
        ar = "tabilet/memory-bank/architecture.md"
        with tempfile.TemporaryDirectory() as tmp:
            proj = _make_minimal_project(
                pathlib.Path(tmp) / "p1",
                extra={ar: "# A\n\n## S\n\nExample:\n\n\thandlers[name](event)\n\nSee [x](../../src/x.py).\n"},
            )
            wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text = _brief_text(proj)
            self.assertIn("handlers[name](event)", text)
            self.assertIn("[x](../src/x.py)", text)

            proj2 = _make_minimal_project(
                pathlib.Path(tmp) / "p2",
                extra={ar: "# A\n\n## S\n\n- outer\n\t- inner [a](../../src/a.py)\n\tcontinuation [b](../../src/b.py)\n"},
            )
            wm.build_brief(proj2, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            text2 = _brief_text(proj2)
            self.assertIn("[a](../src/a.py)", text2)
            self.assertIn("[b](../src/b.py)", text2)

            proj3 = _make_minimal_project(
                pathlib.Path(tmp) / "p3",
                extra={ar: "# A\n\n## S\n\n- outer item\n\n\tparagraph [c](../../src/c.py) here\n"},
            )
            wm.build_brief(proj3, "M02", None, pathlib.Path("tmp/context-M02.md"), 400_000)
            self.assertIn("[c](../src/c.py)", _brief_text(proj3))


if __name__ == "__main__":
    unittest.main()
