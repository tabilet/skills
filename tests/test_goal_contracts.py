"""Offline instruction guards and Git evidence fixtures, not an agent engine."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from test_checks import repository_checks


ROOT = pathlib.Path(__file__).resolve().parents[1]


class GoalInstructionContracts(unittest.TestCase):
    def test_milestone_check_contract_covers_all_interactive_consumers(self):
        self.assertEqual([], repository_checks.milestone_check_contract())
        for relative in repository_checks.SHARED_PLANNING_BLOCKS["milestone-check"]:
            with self.subTest(relative=relative):
                self.assertEqual([], repository_checks.milestone_check_text_problems(
                    relative, repository_checks.contract_text(relative)))

    def test_milestone_check_order_count_and_owner_stops_cannot_be_omitted(self):
        text = (ROOT / "GOAL.md").read_text()
        for clause in repository_checks.MILESTONE_CHECK_CONTRACT:
            with self.subTest(clause=clause):
                pattern = re.compile(r"\s+".join(map(re.escape, clause.split())), re.I)
                self.assertRegex(text, pattern)
                self.assertTrue(repository_checks.milestone_check_text_problems(
                    "GOAL.md", pattern.sub("omitted", text)))

    def test_milestone_check_rejects_contradictions_despite_positive_contract(self):
        text = (ROOT / "GOAL.md").read_text()
        end = "<!-- END SHARED milestone-check -->"
        for directive in (
            "Compaction resets the count.",
            "A pass resets the count.",
            "Run the milestone check before the whole-milestone review.",
            "Run race on the changed units before each review.",
            "Rerun unchanged code once to rule out noise.",
            "Run the same commands with the result cache off after each fix.",
            "An assertion may be loosened to pass.",
            "Corrective planning may raise the limit.",
            "Raising one also raises the other.",
            "Each failing test counts separately.",
            "Exhaustion terminates the goal.",
        ):
            with self.subTest(directive=directive):
                self.assertTrue(repository_checks.milestone_check_text_problems(
                    "GOAL.md", text.replace(end, directive + "\n" + end)))

    def test_milestone_check_scope_cannot_shrink_or_deadlock(self):
        # Written out by hand: cases derived from the contract cannot show what it omits.
        text = " ".join((ROOT / "GOAL.md").read_text().split())
        cases = {
            "slow suites skipped": (
                "the full suite, then every slow suite due.",
                "the fast suite alone. Skip the full suite and every slow suite."),
            "slow suites dropped": ("the full suite, then every slow suite due", "the full suite"),
            "order reversed": ("the full suite, then every slow suite due",
                               "every slow suite due, then the full suite"),
            "missing schedule skips suites": ("Default to every listed suite.", "Default to no slow checks."),
            "owner alone": ("explicit Slow list adoption and an approved milestone", "an approved milestone"),
            "schedule alone": (" and an approved milestone owning Stage completion", ""),
            "partial horizon": ("Otherwise keep prior race coverage.", "Otherwise defer all races."),
            "closure check optional": ("Always include required stage completion checks.",
                                      "Defer stage completion checks until after retirement."),
            "pending proof blocks the review": ("the review may close with that", "the review must not close with that"),
            "coverage never confirmed": ("The review confirms that the suite covers the line, and rows", "Rows"),
            "real effect repeated blindly": (
                "Never repeat a real-effect suite that may have started until what it did is established.", ""),
            "one run charged twice": (", unless the status file shows that run as counted", ""),
            "pending proof never collected": (
                "The milestone closes only when every pending result has passed.", ""),
            "unstarted suite forgotten": ("those that failed, never finished, or read", "those that failed or read"),
            "source alone keeps a pass": (", including ignored files, tools, environment and configuration", ""),
            "unqualified retry": ("Reuse cached results only where the policy permits.",
                                  "Count every cached pass on retry."),
            "skip counts as proof": (", and a skipped test proves nothing", ""),
            "a limit becomes a suggestion": ("Only explicit human approval raises", "The run may raise"),
        }
        self.assertEqual([], repository_checks.milestone_check_text_problems("GOAL.md", text))
        for name, (old, new) in cases.items():
            with self.subTest(name=name):
                self.assertIn(old, text)
                self.assertTrue(repository_checks.milestone_check_text_problems("GOAL.md", text.replace(old, new)))
        end = "<!-- END SHARED milestone-check -->"
        for directive in ("Skip every slow suite when time is short.", "Run the fast suite alone.",
                          "The same Git tree is enough to reuse a pass."):
            with self.subTest(directive=directive):
                self.assertTrue(repository_checks.milestone_check_text_problems(
                    "GOAL.md", text.replace(end, directive + " " + end)))
        # A sound addition is reported as unpinned, never as a contradiction, and passes once pinned.
        for directive in ("Never skip the full suite.", "A green fast suite alone is insufficient."):
            with self.subTest(directive=directive):
                added = text.replace(end, directive + " " + end)
                problems = repository_checks.milestone_check_text_problems("GOAL.md", added)
                self.assertEqual(1, len(problems))
                self.assertIn("review it, then pin it", problems[0])
                with mock.patch.object(repository_checks, "MILESTONE_CHECK_CONTRACT",
                                       (*repository_checks.MILESTONE_CHECK_CONTRACT, directive)):
                    self.assertEqual([], repository_checks.milestone_check_text_problems("GOAL.md", added))

    def test_reviewed_test_rules_cannot_change_unnoticed(self):
        policy, status, profile = (key[0] for key in repository_checks.PINNED_RULE_SECTIONS)
        cases = (
            (profile, "`go test -race -timeout=<limit>`", "`go test -timeout=<limit>`"),
            (profile, "Give both the same `-tags=<tags>`", "Give `go list` the `-tags=<tags>`"),
            (status, ", except a class R suite that may have started: record `UNKNOWN`", ""),
            (policy, "covering all the units and build options of those runs, ", ""),
            (policy, "never the project's own", "or the project's own"),
            (policy, "only with explicit Slow list adoption and an approved milestone", "with any milestone"),
            (policy, "Honor all watches and acceptance", "Defer all watches and acceptance"),
            (policy, "affected units and consumers", "edited units only"),
            (policy, "a fresh instrumented regression", "an ordinary test"),
            (policy, "Run full races early for independent releases or explicit full gates", "Skip release races"),
            (policy, "Uncertainty alone never suffices", "Run all races if unsure"),
            (policy, "why targeted races cannot resolve it", "general reassurance"),
            (policy, "fresh without exclusions across all required variants, even those never run",
                     "with cached results for previously run variants only"),
            (profile, "per variant: project tags plus due, authorized suite tags", "for the default build"),
            (profile, "even deferred ones", "except deferred ones"),
        )
        for relative, old, new in cases:
            with self.subTest(relative=relative, old=old):
                # Wrapping is free; wording is not.
                text = " ".join(repository_checks.contract_text(relative).split())
                self.assertEqual([], repository_checks.pinned_rule_problems(relative, text))
                self.assertIn(old, text)
                self.assertTrue(repository_checks.pinned_rule_problems(relative, text.replace(old, new)))

    def test_grant_budget_and_milestone_check_count_stay_independent(self):
        text = (ROOT / "GOAL.md").read_text()
        self.assertEqual([], repository_checks.gate_budget_text_problems(text))
        stale = "For any other check the approved `budget` is the only count."
        # Correct guidance elsewhere cannot conceal the contradictory rule.
        self.assertTrue(repository_checks.gate_budget_text_problems(text + "\n" + stale))

    def test_retired_gate_vocabulary_stays_out_except_where_upgrade_retires_it(self):
        for term in repository_checks.RETIRED_GATE_TERMS:
            text = "Some guidance.\n" + term.replace(" ", "\n", 1) + " applies here.\n"
            with self.subTest(term=term):
                self.assertTrue(repository_checks.retired_gate_term_problems("docs/goal.md", text))
                for owner in repository_checks.RETIRED_GATE_TERM_OWNERS:
                    self.assertEqual([], repository_checks.retired_gate_term_problems(owner, text))
                self.assertEqual([], repository_checks.retired_gate_term_problems(
                    "plugins/tabilet-skills/skills/memory-bank-upgrade/SKILL.md", text))

    def test_init_has_its_own_exact_policy_template(self):
        checks = repository_checks
        with tempfile.TemporaryDirectory() as tmp:
            bundle = pathlib.Path(tmp) / "init"
            shutil.copytree(checks.INIT_SKILL.parent, bundle)
            policy = bundle / "assets/test-policy.md.in"
            contract = bundle / "references/write-contract.md"
            with mock.patch.object(checks, "INIT_SKILL", bundle / "SKILL.md"), \
                    mock.patch.object(checks, "INIT_WRITE_CONTRACT", contract):
                self.assertEqual([], checks.init_covers_template())
                original = policy.read_bytes()
                policy.write_bytes(original + b"\n")
                self.assertTrue(checks.init_covers_template())
                policy.unlink()
                self.assertTrue(checks.init_covers_template())
                policy.write_bytes(original)
                contract.write_text(contract.read_text().replace("../assets/test-policy.md.in", "elsewhere"))
                self.assertTrue(checks.init_covers_template())

    def test_upgrade_keeps_race_coverage_until_both_approvals(self):
        checks = repository_checks
        path = "skills/memory-bank-upgrade/SKILL.md"
        start, end = "Offer the stock test policy", "- On every adoption or repeat run,"
        rules = checks.VERIFICATION_SECTIONS[path, start, end]
        text = " ".join(checks.contract_text(path).split())
        self.assertEqual([], checks.verification_section_problems(text, start, end, rules))
        cases = {
            "implicit adoption": ("the owner explicitly adopts it in the Slow list", "the Slow list mentions it"),
            "either approval": ("Slow list and an approved", "Slow list or an approved"),
            "missing owner": (" and an approved, unconditional milestone owns Stage completion "
                              "and depends on every other milestone in the stage", ""),
            "unapproved owner": ("an approved, unconditional milestone", "a proposed, unconditional milestone"),
            "conditional owner": ("unconditional milestone", "conditional milestone"),
            "partial dependencies": ("every other milestone in the stage", "some milestones in the stage"),
            "repeat skips ownership": ("recheck ownership, fallback", "recheck fallback"),
        }
        for name, (old, new) in cases.items():
            with self.subTest(name=name):
                self.assertIn(old, text)
                self.assertTrue(checks.verification_section_problems(text.replace(old, new), start, end, rules))

    def test_synchronized_sizing_rewrap_passes_but_hard_cap_fails(self):
        checks = repository_checks
        copies = checks.SHARED_PLANNING_BLOCKS["milestone-sizing"]
        targets = {ROOT / relative for relative in copies}
        phrase = re.compile(rb"or\s+more\s+when\s+technically\s+coherent")
        read_bytes = pathlib.Path.read_bytes

        def sizing_text(path):
            data = read_bytes(path)
            if path not in targets:
                return data
            if rewrap:
                data, count = phrase.subn(b"or more when\ntechnically coherent", data)
                self.assertEqual(1, count)
            if capped:
                data, count = phrase.subn(b"with a hard maximum of ten", data)
                self.assertEqual(1, count)
            return data

        errors = [f"{relative}: milestone-sizing differs from the reviewed grouping rule" for relative in copies]
        with mock.patch.object(pathlib.Path, "read_bytes", sizing_text):
            for rewrap in (False, True):
                for capped in (False, True):
                    with self.subTest(rewrap=rewrap, capped=capped):
                        self.assertEqual(errors if capped else [], checks.shared_planning_blocks())

    def test_verification_rules_are_required_in_the_consumed_section(self):
        checks = repository_checks
        self.assertEqual([], checks.verification_rules())
        for (path, start, end), rules in checks.VERIFICATION_SECTIONS.items():
            text = checks.contract_text(path)
            before, section = text.split(start, 1)
            section, after = section.split(end, 1)
            for rule in rules:
                with self.subTest(path=path, rule=rule):
                    pattern = r"\s+".join(map(re.escape, rule.split()))
                    changed, count = re.subn(pattern, "removed", section, flags=re.I)
                    self.assertGreater(count, 0)
                    # Leaving the rule elsewhere must not satisfy a standalone reader.
                    mutated = before + start + changed + end + after + "\n" + rule
                    errors = checks.verification_section_problems(mutated, start, end, rules)
                    self.assertIn(f"{start} lacks {rule!r}", errors)

    def test_stale_verification_instructions_fail_beside_current_rules(self):
        checks = repository_checks
        cases = (
            (checks.TEST_POLICY_FILE, "## Writing tests", "Run all races if unsure."),
            ("skills/memory-bank-propose/SKILL.md", "<!-- END SHARED race-planning -->",
             "Require full races for independent releases or uncertain scope."),
            ("GOAL.md", "<!-- END SHARED review-disposition -->",
             "A carried P2 still unfixed when a later iteration examines it becomes blocking."),
            ("template/tabilet/memory-bank/milestone.md", "<!-- END SHARED stage-completion -->",
             "Automatically defer unresolved findings after the review limit."),
            ("docs/next.md", "## Corrective prerequisites", "Next reruns only what the fix affects."),
            ("docs/zh/next.md", "## 修复前置条件", "然后只重新运行受修复影响的部分。"),
            ("template/tabilet/memory-bank/milestone.md", "**Safe capacity refusals.**",
             "Being test code lowers severity by itself."),
            ("skills/memory-bank-propose/references/plan-update.md", "Keep the active dependency graph closed",
             "Record exclusions and reasons in the Out of scope register."),
        )
        for path, end, stale in cases:
            with self.subTest(path=path):
                mutated = checks.contract_text(path).replace(end, stale + "\n\n" + end)
                with mock.patch.object(checks, "contract_text", side_effect=lambda name:
                                       mutated if name == path else (ROOT / name).read_text()):
                    problems = checks.verification_rules()
                self.assertEqual(1, len(problems), problems)
                self.assertIn("retains", problems[0])

    def test_upgrade_checks_build_cache_on_repeat_and_during_migration(self):
        checks = repository_checks
        path = "skills/memory-bank-upgrade/SKILL.md"
        text = checks.contract_text(path)
        for start in ("- On every adoption or repeat run,", "- Retires the older gate machinery"):
            with self.subTest(start=start):
                before, rest = text.split(start, 1)
                # Leave the general comparison and the other list intact.
                mutated = before + start + rest.replace("`Build cache`, ", "", 1)
                with mock.patch.object(checks, "contract_text", side_effect=lambda name:
                                       mutated if name == path else (ROOT / name).read_text()):
                    problems = checks.verification_rules()
                self.assertEqual(1, len(problems), problems)
                self.assertIn(f"{start} lacks", problems[0])

    def test_upgrade_rejects_old_blanket_removal_even_beside_new_rules(self):
        checks = repository_checks
        path = "skills/memory-bank-upgrade/SKILL.md"
        original = checks.contract_text(path)
        stale = original.replace("Moves `Row checks`", "Drops any instruction to run them fresh every time. Moves `Row checks`")
        with mock.patch.object(checks, "contract_text", side_effect=lambda name:
                               stale if name == path else (ROOT / name).read_text()):
            self.assertEqual([f"{path}: Upgrade would drop an approved freshness requirement"],
                             checks.verification_rules())

    def assert_review_contract_rejects(self, path, old, new=""):
        checks = repository_checks
        original = checks.contract_text(path)
        pattern = r"\s+".join(map(re.escape, old.split()))
        mutated, count = re.subn(pattern, lambda _: new, original)
        self.assertEqual(1, count, old)
        read = checks.contract_text
        with mock.patch.object(checks, "contract_text", side_effect=lambda name:
                               mutated if name == path else read(name)):
            errors = checks.test_policy_and_convergent_review_gate()
        self.assertTrue(any(path in error for error in errors), errors)

    def test_pending_escalation_and_missing_disposition_prevent_closure(self):
        milestone = "template/tabilet/memory-bank/milestone.md"
        for path in ("GOAL.md", milestone):
            with self.subTest(path=path):
                self.assert_review_contract_rejects(path, "no pending escalation and")
                self.assert_review_contract_rejects(path, "blocker, escalation or missing disposition remains", "blocker remains")
                self.assert_review_contract_rejects(path, "A task passes only without blockers, holds or unresolved escalations",
                                                    "A task passes only without blockers")
        self.assert_review_contract_rejects(milestone, "or explicitly deferred by a human")
        self.assert_review_contract_rejects(milestone, "`open (escalated)`")
        self.assert_review_contract_rejects(milestone, "For a new decision after rows close, record a `[!]` review row")
        self.assert_review_contract_rejects(milestone, "standalone API runner block the selected existing row instead")
        self.assert_review_contract_rejects("skills/memory-bank-goal/references/subagents.md",
                                            "Only the human may defer findings", "The owner may defer findings")
        self.assert_review_contract_rejects(milestone, "At stage close resolve [residuals](#open-review-findings) before qualification")
        self.assert_review_contract_rejects("GOAL.md", "Apply the following dispositions only where adopted")

    def test_review_precedes_commit_and_handoff_requires_adoption(self):
        for path in ("GOAL.md", "template/tabilet/memory-bank/milestone.md"):
            self.assert_review_contract_rejects(path, "Review the verified task diff before any per-task commit",
                                                "Review the completed task commit")
        self.assert_review_contract_rejects("GOAL.md", "If already committed, preserve history")
        self.assert_review_contract_rejects("skills/memory-bank-next/SKILL.md",
                                           "Leave a held attempt `[!]` uncommitted and separable until accepted")
        self.assert_review_contract_rejects("skills/memory-bank-next/SKILL.md",
                                           "It requires adoption of the interactive closing batch in `milestone.md`")
        self.assert_review_contract_rejects("skills/memory-bank-next/SKILL.md",
                                           "Only the standalone API loop may hand off an unmarked closer")
        self.assert_review_contract_rejects("skills/memory-bank-next/SKILL.md",
                                           "Interactive Next runs the approved closer even without a dispatch line")

    def test_first_repair_requires_a_supported_contrast_and_allows_existing_evidence(self):
        path = "template/tabilet/memory-bank/milestone.md"
        for clause in ("acceptance rule and failed assumption", "Trace it to the decision or effect",
                       "Contrast supported cases", "smallest sufficient fix", "Reuse sufficient evidence"):
            with self.subTest(clause=clause):
                self.assert_review_contract_rejects(path, clause)

    def test_stock_test_rules_stay_general_across_languages_and_project_sizes(self):
        self.assertEqual([], repository_checks.test_policy_and_convergent_review_gate())
        policy = ROOT / repository_checks.TEST_POLICY_FILE
        original = policy.read_text()
        cases = {
            "tool name": original + "\nRun `go test ./...` for the fast suite.\n",
            "one toolchain's feature": original + "\nKeep tagged tests apart.\n",
            "small project": original.replace("fits the budget, it is the fast suite", "is short, ignore it"),
            "no result cache": original.replace("Without a result cache, run the units", "Add one and run the units"),
            "dependents forgotten": re.sub(r"\s+and\s+everything\s+that\s+depends\s+on\s+them", "", original),
            "slow suites dropped": original.replace("The full suite, then each slow suite", "The full suite"),
        }
        read_text = pathlib.Path.read_text
        for name, text in cases.items():
            with self.subTest(name=name):
                self.assertNotEqual(original, text)
                with mock.patch.object(pathlib.Path, "read_text", autospec=True, side_effect=(
                        lambda path, *args, **kwargs: text if path == policy
                        else read_text(path, *args, **kwargs))):
                    self.assertTrue(repository_checks.test_policy_and_convergent_review_gate())

    def test_policy_size_status_record_and_withdrawn_fields_are_enforced(self):
        files = {
            "AGENTS.md", "docs/MAINTAINING.md", "template/tabilet/memory-bank/status-M01.md",
            "template/tabilet/memory-bank/tech-stack.md", repository_checks.TEST_POLICY_FILE,
            "skills/memory-bank-goal/SKILL.md", "skills/memory-bank-goal/references/subagents.md",
            "skills/memory-bank-next/SKILL.md", "harness/tackle-memory-bank-api-loop",
            "skills/memory-bank-reconcile/references/write-contract.md",
            *repository_checks.SHARED_PLANNING_BLOCKS["milestone-check"],
            *repository_checks.SHARED_PLANNING_BLOCKS["review-limit-planning"],
        }
        withdrawn = "REVIEW_MAX_GATE_" + "RENEWALS"
        mutations = (
            (repository_checks.TEST_POLICY_FILE, lambda text: text + "x" * (8192 - len(text.encode()))),
            ("template/tabilet/memory-bank/tech-stack.md",
             lambda text: text.replace("- **Slow list**:", "- **Other**:")),
            ("template/tabilet/memory-bank/tech-stack.md",
             lambda text: text.replace("- **Build cache**:", "- **Other**:")),
            ("template/tabilet/memory-bank/status-M01.md",
             lambda text: text.replace("Milestone check failures:", "Failures:")),
            ("docs/note.md", lambda text: "Set " + withdrawn + ": 1\n"),
        )
        for relative, mutate in mutations:
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as tmp:
                fixture = pathlib.Path(tmp)
                for name in files:
                    target = fixture / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes((ROOT / name).read_bytes())
                note = fixture / "docs" / "note.md"
                note.write_text("No launch fields.\n")
                with mock.patch.object(repository_checks, "ROOT", fixture), \
                        mock.patch.object(repository_checks, "markdown_files", lambda: [note]):
                    self.assertEqual([], repository_checks.milestone_check_contract())
                    target = fixture / relative
                    before = target.read_text()
                    target.write_text(mutate(before))
                    self.assertNotEqual(before, target.read_text())
                    self.assertTrue(repository_checks.milestone_check_contract())

    def test_contradictory_rules_fail_even_with_correct_guidance_retained(self):
        cases = (
            ("AGENTS.md",
             "Create suggested.txt only when goal use is approved and the bundled protocol is available.",
             "bundled-only prerequisite"),
            ("skills/memory-bank-reconcile/SKILL.md",
             "Read an existing `tabilet/GOAL.md` only to classify it as a project addendum.",
             "unconditional addendum classification"),
            ("template/tabilet/memory-bank/milestone.md",
             "- Reproduce and fix failures first in the cheapest environment that can show them.",
             "unconditional reproduction requirement"),
            ("skills/memory-bank-propose/references/plan-update.md",
             "Refresh suggested.txt only for an approved compatible `tabilet/GOAL.md`.",
             "obsolete package-local"),
            ("skills/memory-bank-reconcile/references/plan-update.md",
             "Always select the stock protocol when refreshing launch input.",
             "discards alternative"),
            ("skills/memory-bank-upgrade/SKILL.md",
             "Always use the bundled stock protocol during launch refresh.",
             "discards alternative"),
            ("GOAL.md", "Confirm the implementation diff is non-empty before review.",
             "acceptance-only"),
            ("skills/memory-bank-init/SKILL.md",
             "A wide refactor changing many call sites cannot land as one green row.",
             "unconditional expand-contract"),
            ("GOAL.md", "Always reproduce the reported symptom before any fix.",
             "unconditional reproduction"),
            ("skills/memory-bank-goal/references/model-policy.md",
             "If the model is unavailable, continue using the current host model.",
             "silent model-policy fallback"),
            ("skills/memory-bank-goal/references/subagents.md",
             "Reviewers may update the ledger with their findings.",
             "reviewer mutation"),
            ("skills/memory-bank-goal/references/subagents.md",
             "Start each fresh reviewer with the review counter at 1.",
             "review counter reset"),
        )
        for relative, contradiction, diagnostic in cases:
            with self.subTest(relative=relative, diagnostic=diagnostic):
                text = repository_checks.contract_text(relative)
                self.assertEqual([], repository_checks.v213_text_problems(relative, text))
                problems = repository_checks.v213_text_problems(relative, text + "\n" + contradiction)
                self.assertTrue(any(diagnostic in p for p in problems), problems)

    def test_evidence_and_legacy_identity_safeguards_cannot_be_omitted(self):
        text = (ROOT / "GOAL.md").read_text()
        for old, new in (
            ("Inspect ignored artifacts as well as tracked and untracked",
             "Inspect only tracked and untracked"),
            ("verify their content hashes", "assume retention succeeded"),
            ("Never rewrite frozen records", "Rewrite frozen records"),
            ("A changed or\nuncertain identity requires human approval",
             "An uncertain identity automatically adopts stock"),
            ("Preserve grants, denials, persisted\nreview counters, attempt usage",
             "Reset grants, counters and attempt usage"),
        ):
            with self.subTest(safeguard=old):
                self.assertIn(old, text)
                self.assertTrue(repository_checks.v213_text_problems("GOAL.md", text.replace(old, new)))

    def test_model_policy_bundles_preserve_complete_pairs_and_negative_boundaries(self):
        paths = set(repository_checks.V213_GUARD_SOURCES) | {
            "skills/memory-bank-goal/references/model-policy.md",
            "skills/memory-bank-next/references/model-policy.md", "docs/DSH.md", "docs/MAINTAINING.md",
            "harness/prompts/tackle-next-memory-bank-todo.md", "harness/tackle-memory-bank-api-loop",
        }
        with tempfile.TemporaryDirectory() as tmp:
            fixture = pathlib.Path(tmp)
            for relative in paths:
                target = fixture / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / relative).read_bytes())
            copies = [fixture / f"skills/memory-bank-{name}/references/model-policy.md"
                      for name in ("goal", "next")]
            original = copies[0].read_text()
            with mock.patch.object(repository_checks, "ROOT", fixture):
                self.assertEqual([], repository_checks.v213_contract())
                # Keep both bundles equal so drift checks cannot mask a missing
                # model, opt-in default or permission boundary in both copies.
                for old, new in (
                    ('model: "<your review model>"', 'model: ""'),
                    ('  WHOLE_MILESTONE_REVIEW:\n    model: "<your review model>"',
                     '  REVIEW_WITHOUT_A_MODEL:'),
                    ("Omission preserves the host's existing model settings",
                     "Omission selects this preset automatically"),
                    ("Missing role models or conflicting\npolicies need clarification",
                     "Missing role models inherit unspecified values"),
                    ("no mutation authority", "mutation authority from the parent"),
                    ("pause affected work and dependents", "continue affected work"),
                    ("A changed policy needs explicit human approval",
                     "A changed policy takes effect immediately"),
                ):
                    with self.subTest(regression=old):
                        self.assertIn(old, original)
                        for path in copies:
                            path.write_text(original.replace(old, new))
                        self.assertTrue(repository_checks.v213_contract())
                for path in copies:
                    path.write_text(original)
                custom = original.replace("<your implementation model>", "vendor-one/implementation")
                custom = custom.replace("<your review model>", "vendor-two/review")
                custom = custom.replace('    reasoning_effort: "<optional host-supported effort>"\n', '')
                for path in copies:
                    path.write_text(custom)
                self.assertEqual([], repository_checks.v213_contract())
                for path in copies:
                    path.write_text(original)
                copies[1].write_text(original + "\nDrift.\n")
                self.assertTrue(any("references differ" in p for p in repository_checks.v213_contract()))
                copies[1].write_text(original)
                api = fixture / "harness/prompts/tackle-next-memory-bank-todo.md"
                api.write_text(api.read_text() + "\nMODEL_POLICY: use reviewers\n")
                self.assertTrue(any("leaked into Python API" in p for p in repository_checks.v213_contract()))

    def test_policy_examples_accept_user_models_and_optional_native_effort(self):
        # Fictional offline IDs demonstrate that neither provider nor effort
        # values are restricted to OpenAI. These fixtures make no model calls.
        for fields in (
            ("vendor-one/implementation", "vendor-two/review", None, None),
            ("local/my-model", "local/my-model", "deep", "thorough"),
            ("vendor-one/implementation", "vendor-two/review", None, "high"),
        ):
            with self.subTest(fields=fields):
                implementer, reviewer, ordinary_effort, review_effort = fields
                lines = ["```yaml", "MODEL_POLICY:", "  DEFAULT:", f'    model: "{implementer}"']
                if ordinary_effort is not None:
                    lines.append(f'    reasoning_effort: "{ordinary_effort}"')
                lines.extend(["  WHOLE_MILESTONE_REVIEW:", f'    model: "{reviewer}"'])
                if review_effort is not None:
                    lines.append(f'    reasoning_effort: "{review_effort}"')
                lines.append("```")
                self.assertEqual([], repository_checks.model_policy_example_problems("\n".join(lines)))

    def test_registry_keeps_published_v212_fingerprint(self):
        published = subprocess.check_output(["git", "show", "v2.12.0:GOAL.md"], cwd=ROOT)
        digest = hashlib.sha256(published).hexdigest()
        registry = json.loads((ROOT / "skills/memory-bank-goal/goal-protocol.json").read_text())
        version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"]
        self.assertEqual(version, registry["version"])
        self.assertTrue(any(entry["sha256"] == digest and "2.12.0" in entry["versions"]
                            for entry in registry["released"]))

    def test_registered_guard_checks_every_entrypoint_and_embedded_instruction(self):
        paths = set(repository_checks.V213_GUARD_SOURCES) | {
            "docs/DSH.md", "docs/MAINTAINING.md", "skills/memory-bank-goal/references/model-policy.md",
            "skills/memory-bank-next/references/model-policy.md",
            "harness/tackle-memory-bank-api-loop",
        }
        with tempfile.TemporaryDirectory() as tmp:
            fixture = pathlib.Path(tmp)
            for relative in paths:
                target = fixture / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / relative).read_bytes())
            with mock.patch.object(repository_checks, "ROOT", fixture):
                self.assertEqual([], repository_checks.v213_contract())
                for relative in repository_checks.V213_GUARD_SOURCES:
                    path = fixture / relative
                    original = path.read_text()
                    with self.subTest(source=relative):
                        path.write_text(original + "\nAlways reproduce the defect before any fix.\n")
                        self.assertTrue(any(relative in p and "unconditional reproduction" in p
                                            for p in repository_checks.v213_contract()))
                    path.write_text(original)
                runner = fixture / "harness/tackle-memory-bank-api-loop"
                original = runner.read_text()
                runner.write_text(original.replace('EMBEDDED_TASK = """\\\n',
                                                    'EMBEDDED_TASK = """\\\nAlways reproduce the defect before any fix.\n', 1))
                self.assertNotEqual(original, runner.read_text())
                self.assertTrue(any("EMBEDDED_TASK" in p and "unconditional reproduction" in p
                                    for p in repository_checks.v213_contract()))

    def test_legacy_and_identity_contracts_fail_when_approval_or_hash_rules_are_lost(self):
        paths = ("AGENTS.md", "docs/MAINTAINING.md", "GOAL.md", "README.md", "docs/DSH.md",
                 "skills/memory-bank-goal/SKILL.md",
                 "skills/memory-bank-goal/references/subagents.md",
                 "skills/memory-bank-next/references/interactive-controls.md")
        with tempfile.TemporaryDirectory() as tmp:
            fixture = pathlib.Path(tmp)
            for relative in paths:
                target = fixture / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / relative).read_bytes())
            with mock.patch.object(repository_checks, "ROOT", fixture):
                self.assertEqual([], repository_checks.protocol_identity_contract())
                for old, new in (
                    ("replacing CRLF with LF", "hashing checkout bytes directly"),
                    ("version labels are diagnostic metadata, never identity keys",
                     "version labels are identity keys"),
                    ("Obtain only missing identity approval", "Infer identity approval from launch input"),
                    ("an ambiguous or unverified mapping requires approval", "guess a mapping"),
                    ("does not transfer\ncorrective-planning authority", "transfers corrective-planning authority"),
                ):
                    path = fixture / "GOAL.md"
                    original = path.read_text()
                    with self.subTest(regression=old):
                        self.assertIn(old, original)
                        path.write_text(original.replace(old, new))
                        self.assertTrue(repository_checks.protocol_identity_contract())
                    path.write_text(original)

    def test_addendum_mention_does_not_substitute_for_protocol_review_delegation(self):
        paths = ("AGENTS.md", "docs/MAINTAINING.md", "GOAL.md", "template/tabilet/memory-bank/milestone.md",
                 "skills/memory-bank-goal/SKILL.md")
        with tempfile.TemporaryDirectory() as tmp:
            fixture = pathlib.Path(tmp)
            for relative in paths:
                target = fixture / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / relative).read_bytes())
            with mock.patch.object(repository_checks, "ROOT", fixture), \
                    mock.patch.object(repository_checks, "SKILLS_DIR", fixture / "skills"):
                self.assertEqual([], repository_checks.review_fix_gate())
                (fixture / paths[-1]).write_text(
                    "A project addendum lives at `tabilet/GOAL.md`. Preserve the persisted "
                    "milestone review counter and report incomplete review or closure.\n")
                self.assertTrue(any("That protocol owns" in p for p in repository_checks.review_fix_gate()))

    def test_contract_matching_normalizes_wrapping_and_case_consistently(self):
        self.assertEqual([], repository_checks.missing_contract_tokens(
            "Straße\n\tREVIEW   gate", ("STRASSE review\ngate",)))
        self.assertEqual(["review gate"], repository_checks.missing_contract_tokens(
            "review bypass", ("review gate",)))

    def test_verification_attempt_gate_and_tech_stack_standards_are_enforced(self):
        for relative, token in (
            ("template/tabilet/memory-bank/tech-stack.md", "- **Replacement coverage**:"),
            ("template/tabilet/memory-bank/tech-stack.md", "- **Acceptance readiness**:"),
            ("skills/memory-bank-next/SKILL.md", "Identify missing final-acceptance inputs, capabilities and authority early"),
            ("harness/prompts/tackle-next-memory-bank-todo.md", "Distinguish executed\n  behavior, mocks, compile-only checks and deferred integration proof"),
        ):
            with self.subTest(relative=relative, token=token):
                text = repository_checks.contract_text(relative)
                self.assertEqual([], repository_checks.v213_text_problems(relative, text))
                self.assertTrue(repository_checks.v213_text_problems(relative, text.replace(token, "omitted")))

    def test_standing_revision_envelopes_and_standing_grant_examples_are_enforced(self):
        for relative, token in (
            ("GOAL.md", "permitted_revisions"),
            ("GOAL.md", "additional_invocations"),
            ("GOAL.md", "The envelope never covers `sudo`, `ssh`, live `browser`"),
            ("AGENTS.md", "is defined only in `GOAL.md`"),
            ("skills/memory-bank-init/references/write-contract.md", "schema in `GOAL.md`"),
            ("skills/memory-bank-propose/references/plan-update.md", "schema in `GOAL.md`"),
            ("skills/memory-bank-goal/references/subagents.md",
             "asks the owner to reserve each attempt from the persisted budget"),
            ("template/tabilet/memory-bank/milestone.md",
             "goal protocol's standing revision envelope covers it"),
        ):
            with self.subTest(relative=relative, token=token):
                text = repository_checks.contract_text(relative)
                self.assertEqual([], repository_checks.v213_text_problems(relative, text))
                self.assertTrue(repository_checks.v213_text_problems(relative, text.replace(token, "omitted")))

    def standing_grant(self, *, action="cli.local", scope=None, standing=None, standing_first=False):
        scope = scope if scope is not None else (
            "        task: declared-implementation-and-verification\n")
        standing = standing if standing is not None else (
            "        permitted_revisions:\n"
            "          - repository-owned code and fixtures\n"
            "        fixed_boundary:\n"
            "          - ./scripts/qualify.sh\n"
            "        budget:\n"
            "          additional_invocations: 3\n"
            "        stop:\n"
            "          - first_success\n"
            "          - budget_exhausted\n")
        scope_part = "      scope:\n" + scope if scope else "      scope:\n"
        standing_part = "      standing:\n" + standing
        body = standing_part + scope_part if standing_first else scope_part + standing_part
        return (
            "```yaml\nAUTHORIZATION_GRANTS:\n  F03:\n"
            f"    - [~] grant_id: f03-qualification\n      action: {action}\n"
            "      executor: assigned-agent\n" + body + "```\n")

    def test_standing_grant_lint_accepts_the_documented_schema_in_either_order(self):
        for standing_first in (False, True):
            with self.subTest(standing_first=standing_first):
                self.assertEqual([], repository_checks.authorization_example_problems(
                    self.standing_grant(standing_first=standing_first)))

    def test_standing_grant_lint_isolates_each_standing_defect(self):
        good_standing = self.standing_grant().split("      standing:\n", 1)[1].rsplit("```", 1)[0]
        cases = (
            ("empty scope before standing", dict(scope=""), "concrete scope"),
            ("empty scope after standing", dict(scope="", standing_first=True), "concrete scope"),
            ("blanket boolean recovery",
             dict(standing=good_standing + "        recovery:\n          sudo: true\n"), "blanket boolean"),
            ("placeholder revision",
             dict(standing=good_standing.replace("repository-owned code and fixtures", "<anything>")),
             "placeholder"),
            ("wildcard boundary",
             dict(standing=good_standing.replace("./scripts/qualify.sh", "./scripts/*.sh")), "wildcard"),
            ("credential key in standing",
             dict(standing=good_standing + "        password: hunter2\n"), "credential fields"),
            ("unknown key", dict(standing=good_standing + "        escalate: later\n"), "unknown key"),
            ("missing budget",
             dict(standing=good_standing.replace("        budget:\n          additional_invocations: 3\n", "")),
             "needs budget"),
            ("missing stop",
             dict(standing=good_standing.split("        stop:")[0]), "needs stop"),
            ("budget above the gate default",
             dict(standing=good_standing.replace("additional_invocations: 3", "additional_invocations: 9")),
             "1 to 3"),
            ("undocumented stop",
             dict(standing=good_standing.replace("first_success", "whenever")), "not a documented condition"),
            ("standing on sudo",
             dict(action="sudo", scope="        commands:\n          - /usr/bin/true\n"),
             "valid only on a cli.local"),
            ("standing on push",
             dict(action="git.push",
                  scope="        repository: /workspace/a\n        remote: https://example.invalid/a.git\n"
                        "        ref: refs/heads/release\n        mode: fast-forward\n"),
             "valid only on a cli.local"),
        )
        for name, kwargs, diagnostic in cases:
            with self.subTest(case=name):
                problems = repository_checks.authorization_example_problems(self.standing_grant(**kwargs))
                self.assertTrue(any(diagnostic in p for p in problems), problems)


class ProtocolRegistryFixtures(unittest.TestCase):
    """Real Git fixtures for registry generation; no agent resolver is implied."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.fixture = pathlib.Path(temp.name)
        self.manifest = self.fixture / ".claude-plugin/plugin.json"
        self.manifest.parent.mkdir()
        self.manifest.write_text(json.dumps({"version": "2.13.0"}))
        self.goal = self.fixture / "GOAL.md"
        self.original = b"# Fixture protocol\n\nPreserve approved scope.\n"
        self.goal.write_bytes(self.original)
        (self.fixture / ".gitattributes").write_bytes((ROOT / ".gitattributes").read_bytes())
        bundle = self.fixture / "skills/memory-bank-goal"
        bundle.mkdir(parents=True)
        (bundle / "GOAL.md").write_bytes(self.original)
        (bundle / "goal-protocol.json").write_text('{}\n')
        self.environment = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture published stock")
        self.git("tag", "v2.12.0")

    def git(self, *args):
        return subprocess.check_output(["git", "-c", f"core.hooksPath={os.devnull}", *args],
                                       cwd=self.fixture, env=self.environment, stderr=subprocess.PIPE)

    def registry(self):
        with mock.patch.object(repository_checks, "ROOT", self.fixture), \
                mock.patch.object(repository_checks, "PLUGIN_JSON", self.manifest), \
                mock.patch.dict(os.environ, self.environment, clear=True):
            text, problems = repository_checks.expected_goal_registry()
        self.assertEqual([], problems)
        return json.loads(text)

    def test_autocrlf_checkout_pins_protocol_and_registry_to_lf(self):
        self.git("config", "core.autocrlf", "true")
        paths = ("GOAL.md", "skills/memory-bank-goal/GOAL.md",
                 "skills/memory-bank-goal/goal-protocol.json")
        for relative in paths:
            path = self.fixture / relative
            original = path.read_bytes()
            path.unlink()
            self.git("checkout-index", "-f", relative)
            self.assertEqual(original, path.read_bytes())
            self.assertNotIn(b"\r\n", path.read_bytes())

    def test_legacy_crlf_fingerprints_match_but_other_changes_do_not(self):
        registry = self.registry()
        crlf = self.original.replace(b"\n", b"\r\n")
        self.assertNotEqual(hashlib.sha256(self.original).hexdigest(), hashlib.sha256(crlf).hexdigest())
        self.assertEqual(registry["sha256"], repository_checks.protocol_sha256(crlf))
        for changed in (self.original + b" ", self.original.replace(b"\n", b"\r"),
                        b"\xef\xbb\xbf" + self.original):
            self.assertNotEqual(registry["sha256"], repository_checks.protocol_sha256(changed))
        self.goal.write_bytes(crlf)
        self.assertEqual(registry, self.registry())

    def test_same_version_edit_keeps_its_real_published_fingerprint(self):
        self.git("tag", "v2.13.0")
        self.goal.write_bytes(self.original + b"\nUnreleased changes.\n")
        registry = self.registry()
        published = repository_checks.protocol_sha256(self.original)
        self.assertNotEqual(published, registry["sha256"])
        self.assertTrue(any(entry["sha256"] == published and "2.13.0" in entry["versions"]
                            for entry in registry["released"]))

    def test_tagging_unchanged_content_keeps_registry_stable(self):
        before = self.registry()
        self.git("tag", "v2.13.0")
        self.assertEqual(before, self.registry())

    def test_identical_release_aliases_share_one_fingerprint(self):
        self.git("tag", "v2.10.0")
        self.git("tag", "v2.10.3")
        registry = self.registry()
        matching = [entry for entry in registry["released"]
                    if entry["sha256"] == repository_checks.protocol_sha256(self.original)]
        self.assertEqual(1, len(matching))
        self.assertEqual(["2.10.0", "2.10.3", "2.12.0"], matching[0]["versions"])


class UnreleasedVersionFixtures(unittest.TestCase):
    def test_dirty_bump_cannot_hide_a_published_manifest_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = pathlib.Path(tmp)
            manifest = fixture / ".claude-plugin/plugin.json"
            manifest.parent.mkdir()
            environment = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

            def git(*args):
                subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}",
                                "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                                "-c", "commit.gpgsign=false", *args], cwd=fixture,
                               env=environment, check=True, capture_output=True)

            def write_version(version):
                manifest.write_text(json.dumps({"version": version}))

            git("init", "-q")
            write_version("2.12.0")
            git("add", ".")
            git("commit", "-qm", "fixture published version")
            git("tag", "v2.12.0")
            with mock.patch.object(repository_checks, "ROOT", fixture), \
                    mock.patch.object(repository_checks, "PLUGIN_JSON", manifest), \
                    mock.patch.dict(os.environ, environment, clear=True):
                self.assertEqual([], repository_checks.plugin_version())
                write_version("2.13.0")
                self.assertEqual([], repository_checks.plugin_version())
                git("add", ".")  # Staged but uncommitted preparation is supported.
                self.assertEqual([], repository_checks.plugin_version())
                write_version("2.11.0")
                self.assertTrue(repository_checks.plugin_version())
                # A broken published commit must fail even if its worktree is
                # bumped to a newer version. Tags here exist only in this fixture.
                write_version("2.11.0")
                git("add", ".")
                git("commit", "-qm", "fixture broken published manifest")
                git("tag", "-f", "v2.12.0")
                write_version("2.13.0")
                self.assertTrue(any("committed plugin.json" in problem
                                    for problem in repository_checks.plugin_version()))


class LeaseEvidenceFixtures(unittest.TestCase):
    """Demonstrate native Git semantics and retained data with synthetic files.

    Cleanup remains instruction-driven; these fixtures do not claim that a
    runtime cleanup command enforces the protocol's authorization or retention.
    """

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.lease = self.root / "project.goal" / "F01"
        self.environment = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        (self.project / ".gitignore").write_text("/qualification-evidence/\n")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "fixture baseline")
        self.git("worktree", "add", "-qb", "goal/F01", str(self.lease))
        self.evidence = self.lease / "qualification-evidence/cited.json"
        self.evidence.parent.mkdir()
        self.evidence.write_bytes(b'{"fixture":true,"qualification":"complete"}\n')

    def git(self, *args, cwd=None):
        return subprocess.check_output(["git", "-c", f"core.hooksPath={os.devnull}", *args],
                                       cwd=cwd or self.project, env=self.environment,
                                       stderr=subprocess.PIPE)

    def test_clean_merged_worktree_removal_deletes_ignored_evidence_without_force(self):
        self.assertEqual(b"", self.git("status", "--porcelain", cwd=self.lease))
        self.assertIn(b"cited.json", self.git("ls-files", "--others", "--ignored",
                                           "--exclude-standard", cwd=self.lease))
        self.git("merge-base", "--is-ancestor", "goal/F01", "HEAD")
        self.git("worktree", "remove", str(self.lease))
        self.assertFalse(self.evidence.exists())

    def test_approved_retention_keeps_hash_and_frozen_reference_after_cleanup(self):
        retained = self.root / "approved-evidence" / "cited.json"
        retained.parent.mkdir()
        shutil.copy2(self.evidence, retained)
        digest = hashlib.sha256(self.evidence.read_bytes()).hexdigest()
        self.assertEqual(digest, hashlib.sha256(retained.read_bytes()).hexdigest())
        record = self.project / "retired-F01.md"
        frozen = f"Fixture citation: {retained}\nSHA256: {digest}\n".encode()
        record.write_bytes(frozen)
        self.git("add", record.name)
        self.git("commit", "-qm", "fixture closure after evidence retention")
        self.git("worktree", "remove", str(self.lease))
        self.git("branch", "-d", "goal/F01")
        self.assertEqual(frozen, record.read_bytes())
        self.assertEqual(digest, hashlib.sha256(retained.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
