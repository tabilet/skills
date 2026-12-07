"""Memory-bank consolidation previews use raw bytes and disposable Git remotes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/memory-bank-propose/scripts'))
import consolidation
import test_history_corrections as history
from test_checks import repository_checks


class ConsolidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_sections_partition_raw_bytes_outside_fences(self):
        path = self.root / 'facts.md'
        preamble = 'intro 知\r\n'.encode()
        body = b'# First\r\n````md\r\n## literal\r\n```\r\n## still literal\r\n````\r\n'
        nested = b'## Nested\n~~~\n## example\n~~~'
        path.write_bytes(preamble + body + nested)
        sections = consolidation.section_sizes(path)
        data = path.read_bytes()
        for row in sections:
            for end, key in (("end", "sha256"), ("subtree_end", "subtree_sha256")):
                self.assertEqual(row[key], hashlib.sha256(data[row["start"]:row[end]]).hexdigest())
        self.assertEqual([row["subtree_end_line"] for row in sections], [1, 11, 11])
        keys = ("line", "end_line", "heading", "level", "bytes", "subtree_bytes")
        self.assertEqual([{k: row[k] for k in keys} for row in sections], [
            dict(line=1, end_line=1, heading='(preamble)', level=0, bytes=len(preamble), subtree_bytes=len(preamble)),
            dict(line=2, end_line=7, heading='# First', level=1, bytes=len(body), subtree_bytes=len(body+nested)),
            dict(line=8, end_line=11, heading='## Nested', level=2, bytes=len(nested), subtree_bytes=len(nested))])

    def test_rollup_stops_at_siblings_even_with_skipped_levels(self):
        path = self.root / 'facts.md'
        parts = [b'## A\n', b'#### B\n', b'### C\n', b'#### D\n', b'## E\n']
        path.write_bytes(b''.join(parts))
        sections = consolidation.section_sizes(path)
        self.assertEqual([s['bytes'] for s in sections], list(map(len, parts)))
        self.assertEqual([s['subtree_bytes'] for s in sections],
                         list(map(len, [b''.join(parts[:4]), parts[1], parts[2]+parts[3], parts[3], parts[4]])))

    def test_sections_use_visible_headings_and_preserve_raw_boundaries(self):
        data = (b"intro\r\n# Arch\r\n## Provider\r\nIntro.\r\n\r\n- ```md\r\n  ## Fake\r\n  ```\r\n"
                b"<!--\r\n## Hidden\r\n```\r\n-->\r\nLiteral `<!--`\r\n"
                b"<!-- ` --> trailing backtick `\r\n### Real\r\nBody.")
        sections = consolidation.byte_sections(data)
        self.assertEqual([s["heading"] for s in sections], ["(preamble)", "# Arch", "## Provider", "### Real"])
        self.assertEqual(sections[2]["end"], data.index(b"### Real"))
        self.assertEqual(sections[2]["subtree_end"], len(data))
        for section in sections:
            raw = data[section["start"]:section["end"]]
            self.assertEqual(section["sha256"], hashlib.sha256(raw).hexdigest())

    def test_rollover_respects_boundary_even_within_one_year(self):
        for group in ('', '2026', 'STG-123'):
            with self.subTest(group=group):
                part = consolidation.segment_path(self.root, 11, 10, group)
                part.parent.mkdir(exist_ok=True)
                self.assertEqual(part.name, (group + '-' if group else '') + 'part-1.md')
                part.write_bytes(b'123456789')
                self.assertEqual(consolidation.segment_path(self.root, 1, 10, group), part)
                self.assertEqual(consolidation.segment_path(self.root, 2, 10, group),
                                 part.with_name(part.name.replace('part-1', 'part-2')))

    def test_approved_batches_and_advisory_growth_rules_are_checked(self):
        cleanup = 'skills/memory-bank-propose/references/cleanup.md'
        milestone = repository_checks.JOURNAL_RULE_FILES[0]
        for name in (cleanup, milestone, 'skills/memory-bank-propose/SKILL.md', 'skills/memory-bank-upgrade/SKILL.md'):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        with mock.patch.object(repository_checks, 'ROOT', self.root):
            self.assertEqual([], repository_checks.propose_cleanup_contract())
            for name, clause in ((cleanup, 'including the final'), (cleanup, 'For selected sections and whole files'),
                                 (cleanup, 'independent read-only reviewer'), (cleanup, '75%'),
                                 (cleanup, 'still-binding rule'), (cleanup, 'already-authorized audit'),
                                 (milestone, 'reads explicitly declared records'),
                                 ('skills/memory-bank-upgrade/SKILL.md', 'intentional version pins'),
                                 (milestone, 'strictly below 4 MiB'),
                                 (milestone, 'as shared growth'), (milestone, 'mark the change unknown'),
                                 (milestone, 'never blocks closure')):
                with self.subTest(clause=clause):
                    path = self.root / name
                    original = path.read_text()
                    path.write_text(original.replace(clause, 'omitted'))
                    self.assertTrue(repository_checks.propose_cleanup_contract())
                    path.write_text(original)

    def test_root_warning_and_reader_limits(self):
        maximum = history.index.MAX_BYTES
        self.assertEqual(maximum, consolidation.INDEX_FILE_LIMIT)
        journal = self.root / 'knowledge.md'
        self.assertFalse(consolidation.journal_size(self.root)['warn'])
        for size in (3 * maximum // 4 - 1, 3 * maximum // 4, maximum, maximum + 1):
            with journal.open('wb') as stream:
                stream.truncate(size)
            result = consolidation.journal_size(self.root)
            self.assertEqual((result['root_bytes'], result['warn']), (size, size >= 3 * maximum // 4))
            if size == maximum:
                self.assertEqual(history.index.read_document(self.root, 'knowledge.md')[2].st_size, size)
            elif size > maximum:
                with self.assertRaisesRegex(ValueError, 'bounded regular Markdown'):
                    history.index.read_document(self.root, 'knowledge.md')
        with self.assertRaisesRegex(ValueError, 'root journal'):
            consolidation.segment_path(self.root, 1, 200)
        link = b'- [part-1.md](knowledge/part-1.md)\n'
        with journal.open('wb') as stream:
            stream.truncate(maximum - len(link))
        with self.assertRaisesRegex(ValueError, 'segment link'):
            consolidation.segment_path(self.root, 1, 200)
        with journal.open('r+b') as stream:
            stream.seek(-1, os.SEEK_END)
            stream.write(b'\n')
        self.assertEqual(consolidation.segment_path(self.root, 1, 200).name, 'part-1.md')
        journal.unlink()
        self.assertEqual(consolidation.segment_path(self.root, maximum, maximum - 1).name, 'part-1.md')
        for entry, limit in ((maximum + 1, maximum - 1), (1, maximum), (1, maximum + 1)):
            with self.assertRaisesRegex(ValueError, '4 MiB'):
                consolidation.segment_path(self.root, entry, limit)

    def source_repo(self, content):
        repo = self.root / 'repo'
        remote = self.root / 'durable.git'
        def git(*args):
            return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.DEVNULL)
        repo.mkdir()
        git('init', '-q', '-b', 'main')
        git('init', '-q', '--bare', str(remote))
        git('config', 'user.name', 'Fixture')
        git('config', 'user.email', 'fixture@example.invalid')
        git('config', 'core.autocrlf', 'false')
        path = repo / 'facts.md'
        path.write_bytes(content)
        git('add', 'facts.md')
        git('commit', '-qm', 'source')
        commit = git('rev-parse', 'HEAD').decode().strip()
        git('remote', 'add', 'origin', str(remote))
        return git, path, commit, remote

    def test_reference_requires_current_remote_reachability_and_exact_excerpt(self):
        git, path, commit, remote = self.source_repo(b'heading\r\noriginal\r\nlast')
        def reference(first, last, ref='refs/heads/main'):
            return consolidation.git_reference(path, first, last, commit, 'origin', ref)
        with self.assertRaises(subprocess.CalledProcessError):
            reference(2, 2)
        git('tag', '-a', 'stable', '-m', 'durable')
        git('push', 'origin', 'main', 'refs/tags/stable')
        self.assertEqual(reference(2, 2)['sha256'], hashlib.sha256(b'original\r\n').hexdigest())
        self.assertEqual(reference(3, 3, 'refs/tags/stable')['sha256'], hashlib.sha256(b'last').hexdigest())
        git('commit', '--allow-empty', '-qm', 'descendant')
        git('push', 'origin', 'main')
        self.assertEqual(reference(1, 1)['tip'], git('rev-parse', 'HEAD').decode().strip())
        path.write_bytes(b'heading\r\ndirty\r\nlast')
        with self.assertRaises(ValueError):
            reference(2, 2)
        # A stale tracking branch is insufficient even though the commit and tag exist locally.
        subprocess.run(['git', '--git-dir', str(remote), 'update-ref', '-d', 'refs/heads/main'], check=True)
        with self.assertRaises(subprocess.CalledProcessError):
            reference(3, 3)

    def test_two_batches_use_shifted_working_span_and_keep_committed_locator(self):
        git, path, commit, _ = self.source_repo(b'first\r\nkeep\r\nthird\r\nfourth')
        git('push', 'origin', 'main')
        cli = [sys.executable, '-B', str(Path(consolidation.__file__)), 'reference', str(path)]
        ref = [commit, 'origin', 'refs/heads/main']
        first = json.loads(subprocess.check_output([*cli, '1', '1', *ref]))
        self.assertEqual(first['sha256'], hashlib.sha256(b'first\r\n').hexdigest())
        path.write_bytes(b'keep\r\nthird\r\nfourth')
        second = [*cli, '3', '4', *ref, '--working-lines', '2', '3']
        located = json.loads(subprocess.check_output(second))
        self.assertEqual((located['commit'], located['first_line'], located['last_line']), (commit, 3, 4))
        self.assertEqual(located['sha256'], hashlib.sha256(b'third\r\nfourth').hexdigest())
        path.write_bytes(b'keep\r\nthird\nfourth')
        rejected = subprocess.run(second, capture_output=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn(b'Keep the excerpt verbatim', rejected.stderr)

    def test_remote_preview_uses_default_batch_ssh_and_respects_configured_transport(self):
        git, path, commit, _ = self.source_repo(b'fact\n')
        with mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}):
            for key in ('GIT_SSH', 'GIT_SSH_COMMAND'):
                os.environ.pop(key, None)
            for custom in (None, 'project-ssh -F custom'):
                if custom:
                    git('config', 'core.sshCommand', custom)
                with mock.patch.object(consolidation, 'remote_refs', return_value=f'{commit}\trefs/heads/main\n'.encode()) as query:
                    consolidation.git_reference(path, 1, 1, commit, 'origin', 'refs/heads/main')
                env = query.call_args.args[1]
                if custom:
                    self.assertEqual(env['GIT_SSH_COMMAND'], custom)
                else:
                    self.assertIn('BatchMode=yes', env['GIT_SSH_COMMAND'])
                    self.assertIn('StrictHostKeyChecking=yes', env['GIT_SSH_COMMAND'])
                self.assertEqual(env['SSH_ASKPASS_REQUIRE'], 'never')

    @unittest.skipUnless(os.name == 'posix', 'POSIX controlling terminal and process groups')
    def test_remote_timeout_releases_transport_and_cannot_prompt(self):
        import fcntl
        probe = """import os, sys
assert sys.stdin.buffer.read() == b''
try: os.open('/dev/tty', os.O_RDONLY)
except OSError: print('detached')
"""
        self.assertEqual(consolidation.remote_refs([sys.executable, '-c', probe], os.environ), b'detached\n')
        lock = self.root / 'transport.lock'
        child = "import fcntl,sys,time; f=open(sys.argv[1], 'w'); fcntl.flock(f, fcntl.LOCK_EX); time.sleep(20)"
        parent = "import subprocess,sys; subprocess.run([sys.executable, '-c', *sys.argv[1:]])"
        with mock.patch.object(consolidation, 'REMOTE_TIMEOUT', 1), self.assertRaises(subprocess.TimeoutExpired):
            consolidation.remote_refs([sys.executable, '-c', parent, child, str(lock)], os.environ)
        with lock.open() as handle:
            deadline = time.monotonic() + 2
            while True:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        self.fail('transport survived timeout')
                    time.sleep(0.02)

    def test_declared_frozen_records_bind_execution_closure_and_recovery(self):
        core = history.core
        repo = history.h.make_repo(self.root / 'repo')
        directory = repo / 'tabilet/docs/history'
        directory.mkdir(parents=True, exist_ok=True)
        record = directory / 'notes-20260115.md'
        index = directory / 'index.md'
        record.write_bytes(b'# History\r\nFrozen text.\r\n')
        def declare():
            digest = hashlib.sha256(record.read_bytes()).hexdigest()
            index.write_text(f'- [{record.name}]({record.name}) <!-- literal-span sha256:{digest} -->\n')
        self.assertNotIn(record.name, core.history_snapshot(repo)['digests'])
        declare()
        original = core.row_snapshot(repo)
        self.assertEqual(original['history']['problems'], [])
        self.assertIn(record.name, original['history']['digests'])
        history.h.run('git', 'config', 'core.autocrlf', 'false', cwd=repo)
        history.h.run('git', 'add', '-A', cwd=repo)
        history.h.run('git', 'commit', '-qm', 'frozen record', cwd=repo)
        recovered = history.recovery._snapshot_at(core, repo, core.git_head(repo))
        self.assertEqual(history.horizon.snapshot_digest(original), history.horizon.snapshot_digest(recovered))
        record.write_bytes(b'changed\n')
        self.assertTrue(any('digest mismatch' in msg for msg in core.history_snapshot(repo)['problems']))
        declare()
        for remove in (False, True):
            if remove:
                index.write_text('')
            after = core.row_snapshot(repo)
            for issues in (core.validate_row_transition(original, after),
                           history.horizon._closure_integrity_problems(original, after)):
                self.assertTrue(any(record.name in msg for msg in issues))

    def test_append_only_parts_bind_row_closure_and_recovery(self):
        h = history.h
        core = history.core
        repo = h.make_repo(self.root / 'repo', h.marker('[ ]'))
        directory = repo / 'tabilet/docs/history/knowledge'
        directory.mkdir(parents=True)
        part = directory / 'part-1.md'
        root = directory.parent / 'knowledge.md'
        old = b'# Journal\n\n## Existing anchor\n\nlegacy bytes\n'
        root.write_bytes(old)
        original = core.row_snapshot(repo)
        digest = history.horizon.snapshot_digest(original)
        del original['history']['journal_segments']
        self.assertEqual(history.horizon.snapshot_digest(original), digest)
        part.write_bytes(b'first\r\n')
        root.write_bytes(old + b'\n- [part-1.md](knowledge/part-1.md)\n')
        before = core.row_snapshot(repo)
        self.assertEqual(before['history']['problems'], [])
        h.run('git', 'config', 'core.autocrlf', 'false', cwd=repo)
        h.run('git', 'add', '-A', cwd=repo)
        h.run('git', 'commit', '-qm', 'journal baseline', cwd=repo)
        recovered = history.recovery._snapshot_at(core, repo, core.git_head(repo))
        self.assertEqual(history.horizon.snapshot_digest(before), history.horizon.snapshot_digest(recovered))
        part.write_bytes(b'first\r\nsecond\n')
        after = core.row_snapshot(repo)
        self.assertEqual(history.horizon._closure_integrity_problems(before, after), [])
        self.assertNotEqual(history.horizon.snapshot_digest(before), history.horizon.snapshot_digest(after))
        for replacement in (b'changed', None):
            if replacement is None:
                part.unlink()
            else:
                part.write_bytes(replacement)
            after = core.row_snapshot(repo)
            for issues in (core.validate_row_transition(before, after),
                           history.horizon._closure_integrity_problems(before, after)):
                self.assertTrue(any('knowledge history was rewritten or removed: part-1' in msg for msg in issues))
        self.assertTrue(any('directory disagree' in msg for msg in after['history']['problems']))
