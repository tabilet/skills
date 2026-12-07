"""Synthetic batch plans exercise the standalone, read-only skill entry point."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/memory-bank-propose/scripts/consolidation.py'


def sha(data):
    return hashlib.sha256(data).hexdigest()


class BatchChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'project'
        self.root.mkdir()
        self.scratch = Path(tmp.name) / 'scratch'
        self.scratch.mkdir()

    def cli(self, *args, success=True, cwd=None):
        run = subprocess.run([sys.executable, '-I', str(SCRIPT), *map(str, args)], cwd=cwd or self.root,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode == 0, success, run.stdout + run.stderr)
        return json.loads(run.stdout) if run.stdout else run.stderr

    def commit_baseline(self):
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args])
        git('init', '-q')
        git('config', 'core.autocrlf', 'false')
        git('add', '.')
        git('-c', 'user.email=test@example.invalid', '-c', 'user.name=fixture', 'commit', '-qm', 'source')
        return git('rev-parse', 'HEAD').decode().strip()

    def test_mechanical_relocation_round_trip_and_frozen_inbound(self):
        source = "tabilet/memory-bank/architecture.md"
        file = self.root / source
        file.parent.mkdir(parents=True)
        before = (b"# Architecture\r\nLiteral opener: `<!--`.\r\n## A\r\nProvider A.\r\n\r\n### Alpha\r\nSee [B](#beta).\r\n\r\n"
                  b"## B\r\nProvider B.\r\n\r\n### Beta\r\nFollow [A](#alpha).")
        file.write_bytes(before.replace(b"Provider A.", b"Old intro."))
        journal = "tabilet/docs/history/knowledge.md"
        history = self.root / journal
        history.parent.mkdir(parents=True)
        history.write_bytes(b"Journal prefix\r\n")
        frozen = history.with_name("status-M01.md")
        frozen.write_bytes(b"**Source status.** tabilet/memory-bank/status-M01.md\n"
                           b"## Status record\n````markdown\n[Rule](architecture.md#beta)\n````\n")
        revision = self.commit_baseline()
        file.write_bytes(before)
        original = self.scratch / "original"
        original.write_bytes(before)
        summary = self.cli("inbound", file, "--root", self.root)
        self.assertTrue(any(row["origin"] == "frozen" and row["fragment"] == "beta" and row["line"] == 4
                            and row["baseline"] == "resolved" for row in summary))
        frozen.write_bytes(frozen.read_bytes().replace(b"**Source status.**", b"Unknown provenance:"))
        self.assertTrue(any(row["baseline"] == "unknown base" for row in self.cli("inbound", file, "--root", self.root)))
        paths = ["docs/architecture/a.md", "docs/architecture/b.md"]
        ends = [before.index(b"\r\n## B"), len(before)]
        chapters = []
        for i, (line, heading, target, link) in enumerate([(3, b"Alpha", b"#beta", "b.md#beta"),
                                                          (9, b"Beta", b"#alpha", "a.md#alpha")]):
            start = before.index(b"### " + heading)
            first = before.index(target, start)
            chapters.append(dict(line=line, start=start, end=ends[i], path=paths[i], before=None,
                                 aliases=[heading.decode().lower()],
                                 rewrites=[dict(start=first, end=first+len(target), old=target.decode(), new=link)]))
        plan = dict(source=source, before=dict(saved=str(original), sha256=sha(before)),
                    journal=journal, journal_before=dict(base=revision, sha256=sha(history.read_bytes())),
                    entry_heading="2026-12-07 Move A and B", reason="Group reviewed design by subsystem.", chapters=chapters)
        recipe = self.scratch / "plan.json"
        def save():
            recipe.write_text(json.dumps(plan))
        save()
        prior = self.cli("chapters", file)
        for bad in ("a.md#alpha", "b.md#absent"):
            chapters[0]["rewrites"][0]["new"] = bad
            save()
            self.assertIn("rewrites differ", self.cli("relocate", recipe, "--preview", success=False))
        chapters[0]["rewrites"][0]["new"] = "b.md#beta"
        save()
        preview = self.cli("relocate", recipe, "--preview")
        patch = self.scratch / "move.patch"
        self.assertEqual(self.cli("relocate", recipe, "--emit-patch", patch), preview)
        self.assertEqual(sha(patch.read_bytes()), preview["patch_sha256"])
        for options in (["--check"], []):
            subprocess.run(["git", "apply", "--whitespace=nowarn", *options, str(patch)], cwd=self.root, check=True)
        self.assertEqual(self.cli("relocate", recipe, "--verify")["state"], "complete")
        self.assertEqual(self.cli("relocate", recipe, "--preview")["state"], "complete")
        self.assertIn("already complete", self.cli("relocate", recipe, "--emit-patch", patch, success=False))
        self.assertIn(b"See [B](b.md#beta).\r\n", (self.root / paths[0]).read_bytes())
        self.assertTrue((self.root / paths[1]).read_bytes().endswith(b"Follow [A](a.md#alpha)."))
        opening = self.scratch / "opening"
        opening.write_text(json.dumps(prior))
        measured = self.cli("chapters", file, "--opening", opening)
        self.assertEqual(measured["added"], paths)
        self.assertEqual(measured["changes"]["journal_bytes"], preview["journal_growth"])
        self.assertEqual(measured["chapter_bytes"], sum((self.root / p).stat().st_size for p in paths))
        for target in (self.root / paths[0], self.root / paths[1], history):
            clean = target.read_bytes()
            target.write_bytes(clean.replace(b"Journal", b"journAL", 1) if target == history else
                               clean[:-1] if clean.endswith(b"\n") else clean+b"\n")
            for action in ("--verify", "--preview"):
                self.assertIn("mixed", self.cli("relocate", recipe, action, success=False))
            target.write_bytes(clean)
        self.assertEqual(subprocess.check_output(["git", "diff", "--cached"], cwd=self.root), b"")

    def test_unclassified_body_links_hold_patch_and_fenced_examples_are_literal(self):
        src = "tabilet/memory-bank/tech-stack.md"
        file = self.root / src
        file.parent.mkdir(parents=True)
        saved = self.scratch / "source"
        plan = self.scratch / "plan"
        dest = "docs/tech-stack/dispatch.md"
        intro = b"## Dispatch\nCurrent design overview.\n\n"
        for body in (b"Read [the guide][ref].\n[ref]: other.md", b"Read [[other]].",
                     b'<object data="other.md">text</object>', b"Read \\[literal](other.md)",
                     b"before `code\n[example](other.md)\nend`", b"[![alt](img.png)](other.md)"):
            saved.write_bytes(intro + body)
            file.write_bytes(saved.read_bytes())
            recipe = dict(source=src, before=dict(saved=str(saved), sha256=sha(saved.read_bytes())),
                          journal="tabilet/docs/history/knowledge.md", journal_before=None,
                          reason="Keep the design current.", entry_heading="2026-12-07 Move",
                          chapters=[dict(line=1, start=len(intro), end=len(intro+body), path=dest,
                                         before=None, aliases=[], rewrites=[])])
            plan.write_text(json.dumps(recipe))
            self.assertIn("unclassified", self.cli("relocate", plan, "--preview", success=False))
        # Both destinations exist, so a check limited to final-path existence would pass.
        for index in (file.parent / "index.md", self.root / "docs/tech-stack/index.md"):
            index.parent.mkdir(parents=True, exist_ok=True)
            index.write_text(str(index.parent))
        plain_intro = intro
        intro = intro.replace(b"Dispatch", b"Dispatch ([index](index.md))")
        body = b"Preserve the current design.\n"
        file.write_bytes(intro + body)
        saved.write_bytes(file.read_bytes())
        recipe["before"]["sha256"] = sha(saved.read_bytes())
        recipe["chapters"][0].update(start=len(intro), end=len(intro + body))
        plan.write_text(json.dumps(recipe))
        patch = self.scratch / "unclassified.patch"
        self.assertIn("chapter heading", self.cli("relocate", plan, "--emit-patch", patch, success=False))
        self.assertFalse(patch.exists())
        intro = plain_intro
        recipe["chapters"][0]["start"] = len(intro)
        body = b"### First {#same}\n### Second {#same}\n"
        saved.write_bytes(intro + body)
        file.write_bytes(saved.read_bytes())
        recipe["before"]["sha256"] = sha(saved.read_bytes())
        recipe["chapters"][0]["end"] = len(intro + body)
        plan.write_text(json.dumps(recipe))
        self.assertIn("duplicate explicit heading ID", self.cli("relocate", plan, "--preview", success=False))
        body = b"```md\n[example](absent)\n```\n"
        file.write_bytes(intro + body)
        saved.write_bytes(file.read_bytes())
        recipe["before"]["sha256"] = sha(saved.read_bytes())
        recipe["chapters"][0]["end"] = len(intro + body)
        plan.write_text(json.dumps(recipe))
        self.assertEqual(self.cli("relocate", plan, "--preview")["state"], "ready")
        guide = self.root / "GUIDE.MD"
        guide.write_text("## Present\n")
        body = b"Read [guide](/GUIDE.MD#missing).\n"
        file.write_bytes(intro + body)
        saved.write_bytes(file.read_bytes())
        recipe["before"]["sha256"] = sha(saved.read_bytes())
        recipe["chapters"][0]["end"] = len(intro + body)
        plan.write_text(json.dumps(recipe))
        self.assertIn("unresolved or ambiguous moved fragment", self.cli("relocate", plan, "--preview", success=False))

    def test_dated_literal_inbound_uses_recorded_original_base(self):
        source = "tabilet/memory-bank/architecture.md"
        file = self.root / source
        file.parent.mkdir(parents=True)
        file.write_text("## Current\n")
        history = self.root / "tabilet/docs/history"
        history.mkdir(parents=True)
        record = history / "design-20261207.md"
        record.write_text("# Record\n## Earlier guide\nOriginal base: docs/guide.md\n"
                          "`````text\n[live](../tabilet/memory-bank/architecture.md#current)\n"
                          "[old](../tabilet/memory-bank/architecture.md#absent)\n`````\n")
        (history / "index.md").write_text(f"- [{record.name}]({record.name}) <!-- literal-span sha256:{sha(record.read_bytes())} -->\n")
        (history / "knowledge.md").write_text("## Retained wording\nSource: docs/guide.md\n"
                                             "```markdown\n[old](../tabilet/memory-bank/architecture.md#current)\n```\n")
        rows = self.cli("inbound", file, "--root", self.root)
        self.assertEqual(rows[-1]["source"], "tabilet/docs/history/knowledge.md")
        self.assertEqual(rows[-1]["baseline"], "resolved")
        self.assertEqual([(r["line"], r["origin"], r["baseline"]) for r in rows[:-1]],
                         [(5, "frozen", "resolved"), (6, "frozen", "already broken")])
        alias = self.root.with_name("checkout-alias")
        alias.symlink_to(self.root, target_is_directory=True)
        journal = history / "knowledge.md"
        for field, language in (("- **Source.** `docs/guide.md`", "Markdown"),
                                ("**Source:** docs/guide.md", "MD extra-info"),
                                ("Source: docs/guide.md — ## Setup", " markdown"),
                                ("Source: ../outside.md", "MD")):
            with self.subTest(field=field):
                journal.write_text(f"## Old design\n{field}\n```{language}\n"
                                   "[live](../tabilet/memory-bank/architecture.md#current)\n```\n")
                found = [r for r in self.cli("inbound", alias / source, "--root", alias)
                         if r["source"].endswith("knowledge.md")]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["line"], 4)
                self.assertEqual(found[0]["baseline"], "unknown base" if "../outside" in field else "resolved")

    def test_coverage_partition_and_stale_overrides(self):
        file = self.root / "facts.md"
        data = b"preamble\n## First\n### Child\nlate\n# Reset\n## Last"
        file.write_bytes(data)
        units = self.cli("sections", file)
        rules = dict(before_sha256=sha(data), assignments=[
            dict(line=n, chapter="routing", batch="first", subtree=True) for n in (1, 2, 5)],
            overrides=[dict(line=3, sha256=units[2]["sha256"], reason="Review child separately.",
                            batch="second", chapter="child")])
        recipe = self.scratch / "coverage"
        def check(ok):
            recipe.write_text(json.dumps(rules))
            return self.cli("coverage", file, "--rules", recipe, success=ok)
        result = check(True)
        self.assertEqual(b"".join(data[u["start"]:u["end"]] for u in result), data)
        self.assertEqual([(u["line"], u["batch"]) for u in result if u["override"]], [(3, "second")])
        rules["overrides"][0]["sha256"] = "0"*64
        self.assertIn("stale", check(False))
        rules["overrides"] = []
        rules["assignments"].append(rules["assignments"][1])
        self.assertIn("overlapping", check(False))
        del rules["assignments"][-2:]
        self.assertIn("gap", check(False))

    def test_rule_candidates_stay_pinned_through_meaning_review(self):
        source = "tabilet/memory-bank/architecture.md"
        file = self.root / source
        file.parent.mkdir(parents=True)
        original = b"# Design\n## Provider\nLast year it failed. All callers must\nretry once.\n"
        before = self.scratch / "before"
        before.write_bytes(original)
        file.write_bytes(b"# Design\n## Optional callers\nAll callers must\nretry once.\n## Provider\nCallers may retry.\n")
        evidence = self.root / "history.txt"
        evidence.write_text("Incident closed.")
        plan = dict(source=source, before_sha256=sha(original), edits=[
            dict(start=original.index(b"Last year"), end=len(original))], dispositions=[])
        recipe = self.scratch / "rules"
        def check(ok):
            recipe.write_text(json.dumps(plan))
            return self.cli("removed-rules", recipe, "--before", before, success=ok)
        initial = check(False)["dispositions"]
        old, rule = initial
        self.assertEqual(rule["scope"], "## Provider")
        self.assertEqual(rule["current_matches"], [dict(path=source, anchor="optional-callers")])
        self.assertEqual(rule["quotation"], "All callers must\nretry once.")
        plan["dispositions"] = [
            dict(id=old["id"], outcome="historical with evidence",
                 evidence=dict(path="history.txt", quote="Incident closed.", reason="Historical incident.")),
            dict(id=rule["id"], outcome="restored",
                 evidence=dict(path=source, anchor="provider", quote=rule["quotation"], reason="Original provider-wide rule."))]
        self.assertIn("current-home quotation", check(False)["problems"][0])
        file.write_bytes(file.read_bytes().replace(b"Callers may retry.", rule["quotation"].encode()))
        self.assertEqual([row["id"] for row in check(True)["dispositions"]], [old["id"], rule["id"]])
        plan["dispositions"].append(plan["dispositions"][0])
        self.assertIn("duplicate", check(False))
        plan["dispositions"][-1] = dict(id="stale")
        self.assertIn("stale disposition", check(False)["problems"][0])

    def register_provider(self, body):
        source = "tabilet/memory-bank/architecture.md"
        name = "docs/architecture/provider.md"
        file = self.root / source
        file.parent.mkdir(parents=True)
        file.write_text(f"# Architecture\n<!-- tabilet:current-chapters v1 -->\n## Provider\n"
                        f"Provider rules.\n<!-- tabilet:chapter -->\nCurrent design: [{name}](../../{name})\n")
        chapter = self.root / name
        chapter.parent.mkdir(parents=True)
        chapter.write_text(f"[Architecture](../../{source}#provider)\n" + body)
        return file, name

    def test_evidenced_table_and_diagram_dispositions_in_registered_chapter(self):
        table = "| Provider | All calls must retry once. |"
        diagram = "Client --> OldQueue"
        file, name = self.register_provider("## Retry policy\n" + table + "\n")
        before = self.scratch / "before"
        original = f"## Provider\n{table}\n```mermaid\n{diagram}\n```\n".encode()
        before.write_bytes(original)
        edits = []
        for quote in (table, diagram):
            start = original.index(quote.encode())
            edits.append(dict(start=start, end=start + len(quote)))
        plan = dict(source=file.relative_to(self.root).as_posix(), before_sha256=sha(original), edits=edits)
        recipe = self.scratch / "rules.json"
        def check(ok):
            recipe.write_text(json.dumps(plan))
            return self.cli("removed-rules", recipe, "--before", before, success=ok)
        rows = check(False)["dispositions"]
        self.assertEqual([row["quotation"] for row in rows], [table, diagram])
        self.assertEqual(rows[0]["current_matches"], [dict(path=name, anchor="retry-policy")])
        evidence = self.root / "provider.txt"
        citation = "Clients must use NewQueue."
        # The supporting quote straddles a read boundary in a source larger than an indexed document.
        evidence.write_bytes(b"x" * (5 * 1024 * 1024 - 3) + citation.encode())
        kept = dict(path=name, anchor="retry-policy", quote=table, reason="Same requirement for every provider.")
        superseded = dict(path=evidence.name, quote=citation, reason="NewQueue replaces OldQueue.")
        plan["dispositions"] = [dict(id=rows[0]["id"], outcome="kept at a quoted equal-strength home", evidence=kept),
                                dict(id=rows[1]["id"], outcome="proven superseded", evidence=superseded)]
        self.assertEqual(check(True)["problems"], [])
        (self.root / "binary").write_bytes(citation.encode() + b"\x00")
        (self.root / "bad-utf8").write_bytes(citation.encode() + b"\xff")
        (self.root / "alias").symlink_to(self.scratch, target_is_directory=True)
        for bad in (None, {}, dict(superseded, path=None), dict(superseded, path="../escape"),
                    *(dict(superseded, path=p) for p in ("missing", "docs", "alias/out", "binary", "bad-utf8"))):
            with self.subTest(evidence=bad):
                plan["dispositions"][1]["evidence"] = bad
                report = check(False)
                self.assertEqual([r["id"] for r in report["dispositions"]], [row["id"] for row in rows])
                self.assertEqual(len(report["problems"]), 1)
                self.assertIn(rows[1]["id"], report["problems"][0])

    def test_relative_bank_and_aliased_checkout_enumerate_the_same_chapter(self):
        owner, name = self.register_provider("## Shared\nRule.\n")
        owner.with_name("lessons.md").write_text("## Shared\nRule.\n")
        alias = self.root.with_name("alias")
        alias.symlink_to(self.root, target_is_directory=True)
        bank = owner.parent.relative_to(self.root)
        for cwd, arg in ((self.root, str(bank)), (owner.parent, "."), (owner.parent.parent, "memory-bank"),
                         (self.root, alias / bank)):
            found = self.cli("duplicates", arg, cwd=cwd)
            self.assertIn(name, found["scanned"])
            self.assertEqual(len(found["duplicates"]), 1)
        self.assertEqual(self.cli("chapters", alias / bank / owner.name), self.cli("chapters", owner))
        (self.root / "docs").rename(self.root / "actual_docs")
        (self.root / "docs").symlink_to(self.root / "actual_docs", target_is_directory=True)
        self.assertIn("symlink", self.cli("chapters", alias / bank / owner.name, success=False))
        self.assertIn("symlink", self.cli("duplicates", ".", cwd=owner.parent, success=False))
        owner.unlink()
        owner.symlink_to(self.scratch / "missing")
        self.assertIn("symlink", self.cli("duplicates", ".", cwd=owner.parent, success=False))

    def test_verify_exact_fences_reconstruction_git_and_saved_before(self):
        archive = self.root / 'history.md'
        file = self.root / 'facts.md'
        before = self.scratch / 'before'
        prefix = 'Current 記録\r\n'.encode()
        moved = b'\r\n````text\r\n# Literal\r\n````\r\nlast byte'
        original = prefix + moved
        file.write_bytes(original)
        revision = self.commit_baseline()
        before.write_bytes(original)
        archive.write_bytes(b'# Historical\n\n`````text\n' + moved + b'\n`````\n')
        edit = dict(start=len(prefix), end=len(original), archive='history.md', fence_line=3,
                    sha256=sha(moved), replacement='Moved.\r\n')
        plan = self.scratch / 'plan.json'
        def save():
            plan.write_text(json.dumps(dict(source='facts.md', before_sha256=sha(before.read_bytes()), edits=[edit])))
        save()
        file.write_bytes(prefix + b'Moved.\r\n')
        for args in [('--before', before), ('--base', revision)]:
            self.assertEqual(self.cli('verify', file, plan, *args)['verified_edits'], 1)
        file.write_bytes(b'unapproved\n' + file.read_bytes())
        self.assertIn('after-image differs', self.cli('verify', file, plan, '--before', before, success=False))
        archive.write_bytes(archive.read_bytes().replace(b'Literal', b'literal'))
        self.assertIn('archived fence differs', self.cli('verify', file, plan, '--base', revision, success=False))
        before.write_bytes(b'wrong image')
        self.assertIn('before-image SHA-256', self.cli('verify', file, plan, '--before', before, success=False))

    def test_anchor_collisions_quoted_aliases_and_nested_fences(self):
        file = self.root / 'facts.md'
        file.write_text('# _Emphasis_ and `_name_`\n# Name\n# Name-1\n# Name\n<a id="legacy"></a>\n<a name=legacy></a>\n'
                        '\n````text\n# Fake\n```\n<a id="fake"></a>\n````\n')
        revision = self.commit_baseline()
        self.assertEqual(self.cli('anchors', file)['anchors'], {'emphasis-and-_name_': 1, 'name': 1, 'name-1': 1, 'name-2': 1, 'legacy': 2})
        before = self.scratch / 'before'
        before.write_bytes(file.read_bytes())
        file.write_text(file.read_text().replace('<a name=legacy></a>', ''))
        for args in [('--base', revision), ('--before', before)]:
            self.assertEqual(self.cli('anchors', file, *args, success=False)['removed'], {'legacy':1})

    def test_link_occurrences_resolve_from_each_source_across_worktree(self):
        target = self.root / 'target file.md'
        target.write_text('# Good\n')
        pages = self.root / 'pages'
        pages.mkdir()
        guide = pages / 'guide.md'
        guide.write_text('[old](../missing.md)\n[ok](../target%20file.md#good)\n'
                         '`````md\n```\n[example](bad)\n# Example\n`````\n')
        import shutil
        saved = self.scratch / 'saved'
        shutil.copytree(self.root, saved)
        revision = self.commit_baseline()
        target.write_text('# Changed\n')
        guide.write_text(guide.read_text() + '[old](../missing.md)\n[good][ref]\n[ref]: <../target file.md#changed>\n')
        (pages / 'untracked.md').write_text('[new](absent)\n')
        for args in [('--base', revision), ('--before-dir', saved)]:
            report = self.cli('links', self.root, *args, success=False)
            self.assertCountEqual([r['target'] for r in report['newly_unresolved']],
                                  ['../missing.md','../target%20file.md#good','absent'])
            self.assertCountEqual([r['target'] for r in report['new_links']],
                                  ['../missing.md','../target file.md#changed','absent'])

    def test_duplicate_candidates_compare_entire_bodies_and_keep_each_source_anchor(self):
        (self.root / 'architecture.md').write_bytes(b'# One\n## Rule\nold\n## Rule\nnew\n## Other\n### Child\nz\n')
        (self.root / 'product.md').write_bytes(b'RULE {#local-rule}\n---\nnew\n## Other\n### Child\nz\n')
        (self.root / 'lessons.md').write_bytes(b'`````markdown\n## Rule\n`````\n')
        report = self.cli('duplicates', self.root)
        self.assertEqual(len(report['scanned']), 3)
        groups = {row['heading']: row for row in report['duplicates']}
        self.assertFalse(groups['rule']['identical_bodies'])
        rules = groups['rule']['occurrences']
        self.assertEqual([(r['file'], r['anchor']) for r in rules],
                         [('architecture.md', 'rule'), ('architecture.md', 'rule-1'), ('product.md', 'local-rule')])
        self.assertEqual(rules[1]['body_sha256'], rules[2]['body_sha256'])
        self.assertTrue(groups['other']['identical_bodies'])
        self.assertEqual(groups['other']['occurrences'][0]['body_sha256'], sha(b'### Child\nz\n'))

    def test_verify_approved_repairs_and_inserts_reject_other_removals(self):
        file = self.root / 'facts.md'
        before = self.scratch / 'saved'
        original = b'[old](x)\n'
        before.write_bytes(original)
        file.write_bytes(b'# Current\n[new](y)\n')
        insert = dict(start=0, end=0, replacement='# Current\n')
        repair = dict(start=0, end=8, old_link='[old](x)', replacement='[new](y)')
        plan = self.scratch / 'plan'
        def save(edits):
            plan.write_text(json.dumps(dict(source='facts.md', before_sha256=sha(original), edits=edits)))
        save([insert, repair])
        self.assertEqual(self.cli('verify', file, plan, '--before', before)['verified_edits'], 2)
        for edits, message in (([repair, insert], 'unordered byte range'),
                               ([dict(repair, end=-1)], 'byte range'),
                               ([dict(start=0, end=8, replacement='')], 'each removal'),
                               ([dict(start=0, end=8, replacement='', archive='../private',
                                      fence_line=1, sha256=sha(original[:8]))], 'project-relative path')):
            save(edits)
            self.assertIn(message, self.cli('verify', file, plan, '--before', before, success=False))

    def test_verify_git_excerpt_in_batch_with_shifted_working_lines(self):
        file = self.root / 'facts.md'
        file.write_bytes(b'# Former\r\ncurrent\r\nsuperseded\r\n')
        revision = self.commit_baseline()
        before = self.scratch / 'saved'
        before.write_bytes(b'current\r\nsuperseded\r\n')
        file.write_bytes(b'current\r\n')
        locator = dict(commit=revision, path='facts.md', first_line=3, last_line=3, sha256=sha(b'superseded\r\n'))
        edit = dict(start=9, end=21, replacement='', git_reference=locator)
        plan = self.scratch / 'plan.json'
        def save():
            plan.write_text(json.dumps(dict(source='facts.md', before_sha256=sha(before.read_bytes()), edits=[edit])))
        save()
        self.assertEqual(self.cli('verify', file, plan, '--before', before)['verified_edits'], 1)
        locator.update(first_line=2, last_line=2)
        save()
        self.assertIn('Git excerpt differs', self.cli('verify', file, plan, '--before', before, success=False))

    def test_links_report_deleted_reference_definition_for_existing_occurrences(self):
        guide = self.root / 'guide.md'
        guide.write_text('[full][info] and [info]\n\n[info]: guide.md\n')
        base = self.commit_baseline()
        guide.write_text('[full][info] and [info]\n')
        result = self.cli('links', self.root, '--base', base, success=False)
        self.assertEqual([r['target'] for r in result['newly_unresolved']], ['[info]', '[info]'])

    def test_verify_reports_preservation_for_each_kind_of_approved_edit(self):
        file = self.root / 'facts.md'
        old = 'café above'
        archived = b'Prior decision.\r\n'
        referenced = b'Prior rule.\n'
        link = b'[guide](old.md)'
        original = archived + referenced + link + b' ' + old.encode() + b'\n'
        file.write_bytes(original)
        base = self.commit_baseline()
        (self.root / 'archive.md').write_bytes(b'`````text\n' + archived + b'`````\n')
        edits = [
            dict(start=0, end=0, replacement='Facts\n'),
            dict(start=0, end=len(archived), replacement='', archive='archive.md', fence_line=1, sha256=sha(archived)),
            dict(start=len(archived), end=len(archived + referenced), replacement='',
                 git_reference=dict(commit=base, path='facts.md', first_line=2, last_line=2, sha256=sha(referenced))),
            dict(start=len(archived + referenced), end=len(archived + referenced + link),
                 replacement='[guide](new.md)', old_link=link.decode()),
            dict(start=original.index(old.encode()), end=len(original)-1,
                 replacement='[café](new.md#cafe)', old_text=old),
        ]
        plan = self.scratch / 'plan.json'
        def save():
            plan.write_text(json.dumps(dict(source='facts.md', before_sha256=sha(original), edits=edits)))
        save()
        file.write_bytes('Facts\n[guide](new.md) [café](new.md#cafe)\n'.encode('utf-8'))
        report = self.cli('verify', file, plan, '--base', base)
        self.assertEqual(report['verified_edits'], 5)
        self.assertEqual(report['edit_counts'], dict(archived=1, git_reference=1, link_repair=1, routine_text=1, insertion=1))
        self.assertEqual(report['review_details'], [
            dict(kind='git_reference', start=edits[2]['start'], end=edits[2]['end'], note='Remote reachability not checked here.'),
            dict(kind='routine_text', start=edits[4]['start'], end=edits[4]['end'], note='Not preserved (routine edit).'),
        ])
        for changed in (dict(old_text='different words'), dict(old_text=old, replacement='')):
            edits[-1].update(changed)
            save()
            self.assertIn('routine wording edit', self.cli('verify', file, plan, '--base', base, success=False))

    def test_nested_list_links_and_anchors_exclude_actual_code(self):
        guide = self.root / 'guide.md'
        guide.write_text('# Guide\n')
        base = self.commit_baseline()
        guide.write_text(
            '# Guide\n\n- Outer\n'
            '    - [nested](guide.md#missing) <a id="alias"></a>\n'
            '      [continuation](#alias)\n'
            '      ### Nested heading\n'
            '      1. [deeper](#nested-heading)\n'
            '         [reference][dest]\n\n'
            '         [dest]: #alias\n\n'
            '             [list code](ignored.md) <a id="code"></a>\n\n'
            '      `````md\n      ## Fenced\n      [example](ignored.md)\n      `````\n'
            '    - [sibling](#guide)\n'
            '\nOutside list.\n\n    - [standalone code](ignored.md) <a id="outside"></a>\n')
        result = self.cli('links', self.root, '--base', base, success=False)
        self.assertEqual([(r['target'], r['line']) for r in result['newly_unresolved']], [('guide.md#missing', 4)])
        self.assertCountEqual([r['target'] for r in result['new_links']],
                              ['guide.md#missing', '#alias', '#nested-heading', '#alias', '#guide'])
        self.assertEqual(self.cli('anchors', guide)['anchors'], {'guide': 1, 'alias': 1, 'nested-heading': 1})
