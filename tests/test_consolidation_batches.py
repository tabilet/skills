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

    def cli(self, *args, success=True):
        run = subprocess.run([sys.executable, '-B', str(SCRIPT), *map(str, args)], cwd=self.root,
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
