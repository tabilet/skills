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
                res = wm.build_brief(proj, "M02", None, pathlib.Path("tmp/context-M02.md"), 6000)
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


if __name__ == "__main__":
    unittest.main()
