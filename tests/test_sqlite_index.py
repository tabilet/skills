import hashlib
import json
import shutil
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'harness'))
import tabilet_audit as a
import tabilet_index as ix
import tabilet_explorer as explorer
import test_harness as h


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=h.make_repo(self.base/'project')
        self.c=a.open_database(self.base/'state/audit.db');self.addCleanup(self.c.close)
        self.source=self.root/'tabilet/memory-bank/status-M01.md'

    def sync(self,**kwargs):return ix.sync(self.c,self.root,**kwargs)
    def hashes(self):return {str(p.relative_to(self.root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.root/'tabilet').rglob('*.md')}

    def test_chapters_publish_search_and_fail_atomically(self):
        owner = self.root / "tabilet/memory-bank/architecture.md"
        prefix = "# Architecture\n"
        name = "docs/architecture/provider.md"
        chapter = self.root / name
        chapter.parent.mkdir(parents=True)
        backlink = "[Architecture](../../tabilet/memory-bank/architecture.md#provider)\n"
        chapter.write_text(backlink + "## M99 Example\nDistinctiveRule\nDepends on: M98\n| row | `[ ]` |\n")
        neighbor = chapter.with_name("other.md")
        neighbor.write_text(backlink + "ordinary")
        marker = "<!-- tabilet:chapter -->"
        pointer = f"Current design: [{name}](../../{name})"
        registry = prefix + "<!-- tabilet:current-chapters v1 -->\n"
        stub = f"## Provider\nProvider design.\n{marker}\n{pointer}\n"
        owner.write_text(prefix + "```md\n" + registry + stub + "```\n" + pointer)
        self.assertNotIn(name, ix.inventory(self.root))
        for literal in (False, True):
            note = "<!--\nArchived context\n    -->\n" if literal else "The parser recognizes `<!--`.\n"
            owner.write_text(registry + note + stub)
            latest = self.sync(force_literal=literal)
            workspace = latest["workspace_id"]
            for kind in (None, "architecture"):
                search = ix.search(self.c, workspace, "DistinctiveRule", kind=kind)
                self.assertEqual({row["path"] for row in search["results"]}, {name})
                self.assertEqual(search["query_mode"], "literal" if literal else latest["search_mode"])
            doc = ix.show(self.c, workspace, name)
            self.assertIn("DistinctiveRule", doc["document"]["text"])
            for field in ("tasks", "milestones", "relationships", "task_dependencies"):
                self.assertEqual(doc[field], [])
            self.assertNotIn(neighbor.relative_to(self.root).as_posix(), ix.inventory(self.root))
        app = explorer.ExplorerApp(self.root, self.base / "state/audit.db")
        for invalid in (stub.replace(pointer, ""), stub + pointer, stub + stub,
                        stub.replace(name, "docs/architecture/../architecture/provider.md"),
                        stub.replace(f"(../../{name})", "(../../docs/architecture/other.md)"),
                        stub.replace("(../../docs/architecture/", "(../../docs/architecture%2F"),
                        stub.replace(name, "docs/architecture/missing.md")):
            owner.write_text(registry + invalid)
            validation = app._live_validation(self.c, workspace)
            self.assertFalse(validation["valid"])
            self.assertTrue(validation["diagnostics"])
            ready = ix.readiness(self.c, workspace, self.root)
            self.assertIn(validation["diagnostics"][0], " ".join(ready["freshness_diagnostics"]))
            with self.assertRaisesRegex(a.AuditError, "previous generation retained"):
                self.sync()
            self.assertEqual(ix.status(self.c, workspace)["generation"], latest["generation"])
            self.assertIn("DistinctiveRule", ix.show(self.c, workspace, name)["document"]["text"])
        owner.write_text(registry + stub)
        chapter.unlink()
        chapter.symlink_to(neighbor)
        with self.assertRaisesRegex(a.AuditError, "symlink"):
            self.sync()
        chapter.unlink()
        chapter.write_text(backlink + "ChangedCurrentRule\n")
        self.assertEqual(ix.readiness(self.c, workspace, self.root)["source_freshness"], "stale")
        self.assertIn(f"source changed since refresh: {name}", app._live_validation(self.c, workspace)["diagnostics"])
        self.sync()
        self.assertTrue(ix.search(self.c, workspace, "ChangedCurrentRule", kind="architecture")["results"])
        self.assertFalse(ix.search(self.c, workspace, "DistinctiveRule")["results"])
        latest = ix.status(self.c, workspace)["generation"]
        publish = ix.publish
        def change_registration(*args, **kwargs):
            owner.write_text(prefix)
            return publish(*args, **kwargs)
        with mock.patch.object(ix, "publish", side_effect=change_registration):
            with self.assertRaisesRegex(a.AuditError, "inventory or Git context changed"):
                self.sync()
        self.assertEqual(ix.status(self.c, workspace)["generation"], latest)
        owner.write_text(prefix)
        self.sync()
        with self.assertRaisesRegex(a.AuditError, "not in the published index"):
            ix.show(self.c, workspace, name)

    def test_reader_provenance_requires_a_matching_manifest_hash(self):
        reader = self.base / 'pilot/bin/tackle-memory-bank-api-loop'
        reader.parent.mkdir(parents=True)
        reader.write_bytes(b'fixture reader')
        manifest = reader.parent.parent / 'manifest.json'
        pinned = {'sha256': hashlib.sha256(reader.read_bytes()).hexdigest(),
                  'base_release_tag': 'v2.26.0', 'base_release_commit': 'a' * 40}
        with mock.patch.object(ix, 'parser', return_value=types.SimpleNamespace(__file__=str(reader))):
            manifest.write_text(json.dumps({'schema': 'tabilet.audit-toolkit-manifest/v1', 'reader': pinned}))
            identity = ix._reader_identity()
            for key, value in pinned.items():
                self.assertEqual(identity[key], value)
            manifest.write_text(json.dumps({'schema': 'tabilet.skill-bundle-manifest/v1', 'reader': pinned}))
            wrong_schema = ix._reader_identity()
            self.assertEqual(wrong_schema['sha256'], pinned['sha256'])
            self.assertNotIn('base_release_tag', wrong_schema)
            self.assertNotIn('base_release_commit', wrong_schema)
            manifest.write_text(json.dumps({'schema': 'tabilet.audit-toolkit-manifest/v1', 'reader': pinned}))
            reader.write_bytes(b'other fixture reader')
            actual = ix._reader_identity()
            self.assertNotEqual(actual['sha256'], pinned['sha256'])
            self.assertNotIn('base_release_tag', actual)
            self.assertNotIn('base_release_commit', actual)

    def metadata_api(self, platform, **changed):
        original = ix.os.fstat
        def fstat(fd):
            info = original(fd)
            fields = {name: getattr(info, name) for name in (
                'st_mode', 'st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')}
            if platform == 'nt':
                birthtime = getattr(info, 'st_birthtime_ns', info.st_ctime_ns)
                fields.update(st_birthtime_ns=birthtime, st_ctime_ns=birthtime + 1000000000)
            fields.update({key: fields[key] + delta for key, delta in changed.items()})
            return types.SimpleNamespace(**fields)
        # Replace only this module's view of os; pathlib and other modules keep
        # using the host platform while we simulate Windows descriptor metadata.
        return types.SimpleNamespace(**dict(vars(ix.os), name=platform, fstat=fstat))

    def test_unchanged_windows_file_with_distinct_stat_and_fstat_ctime_is_read(self):
        relative = str(self.source.relative_to(self.root))
        with mock.patch.object(ix, 'os', self.metadata_api('nt')):
            text, digest, _ = ix.read_document(self.root, relative)
        self.assertEqual(text, self.source.read_bytes().decode('utf-8'))
        self.assertEqual(digest, hashlib.sha256(self.source.read_bytes()).hexdigest())

    def test_windows_identity_size_and_mtime_mismatches_preserve_generation(self):
        baseline = self.sync()
        for field in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_birthtime_ns'):
            with self.subTest(field=field):
                with mock.patch.object(ix, 'os', self.metadata_api('nt', **{field: 1})):
                    with self.assertRaisesRegex(a.AuditError, 'source changed before read'):
                        self.sync()
                self.assertEqual(ix.status(self.c, baseline['workspace_id'])['generation'],
                                 baseline['generation'])

    def test_posix_ctime_difference_still_rejects_read(self):
        with mock.patch.object(ix, 'os', self.metadata_api('posix', st_ctime_ns=1)):
            with self.assertRaisesRegex(a.AuditError, 'source changed before read'):
                ix.read_document(self.root, str(self.source.relative_to(self.root)))

    def test_content_mutation_after_open_is_still_rejected(self):
        original = ix.os.fstat
        def mutate(fd):
            info = original(fd)
            self.source.write_bytes(self.source.read_bytes() + b'changed')
            return info
        with mock.patch.object(ix.os, 'fstat', side_effect=mutate):
            with self.assertRaisesRegex(a.AuditError, 'source changed during read'):
                ix.read_document(self.root, str(self.source.relative_to(self.root)))

    def test_extended_ids_are_reindexed_and_keep_full_dependency_targets(self):
        bank = self.root / 'tabilet/memory-bank'
        self.source.unlink()
        roots = ('M99', 'M100', 'M130', 'M153')
        (bank/'milestone.md').write_text('# Milestones\n' + ''.join(
            f'\n## {root} - Delivery\n\n**Acceptance.** Feature works.\n' for root in roots))
        for root in roots:
            (bank/f'status-{root}.md').write_text(
                '| ID | State | Notes |\n|---|---|---|\n'
                f'| T01 | `[ ]` | Depends on: {root}-01/T01 |\n')
            (bank/f'amend-{root}-01.md').write_text(
                f'## {root}-01 - Repair\n\nParent: {root}\n\n'
                '| ID | State | Notes |\n|---|---|---|\n| T01 | `[ ]` | Repair |\n')
            (bank/f'option-{root}-02.md').write_text(
                f'## {root}-02 - Option\n\nParent: {root}\n')
        first = self.sync(); workspace = first['workspace_id']
        ids = {row[0] for row in self.c.execute('SELECT milestone_id FROM index_milestones')}
        for root in roots:
            self.assertTrue({root, root + '-01', root + '-02'} <= ids)
            self.assertEqual((root + '-01', 'T01'), ix.dependency_target(root + '-01/T01'))
        with self.c:
            self.c.execute('UPDATE schema_meta SET value=? WHERE key=?', ('v7', f'index_projection:{workspace}'))
        with mock.patch.object(ix, 'parse_document', wraps=ix.parse_document) as parse:
            self.sync()
            self.assertGreater(parse.call_count, 0)
        self.assertEqual((ix.INDEX_PROJECTION,), self.c.execute(
            'SELECT value FROM schema_meta WHERE key=?', (f'index_projection:{workspace}',)).fetchone())

    def test_search_fallback_and_no_project_writes(self):
        before=self.hashes()
        first=self.sync();w=first['workspace_id']
        result=ix.search(self.c,w,'feature',kind='task',state='pending')
        self.assertEqual(len(result['results']),1)
        self.assertEqual(result['results'][0]['milestone_id'],'M01')
        self.assertEqual(result['results'][0]['line'],5)
        self.assertEqual(self.hashes(),before)
        with mock.patch.object(ix,'parse_document',side_effect=AssertionError('unchanged documents must reuse parse')):
            self.sync()
        fallback=self.sync(force_literal=True)
        self.assertEqual(fallback['search_mode'],'literal')
        self.assertEqual(len(ix.search(self.c,w,'FEATURE',kind='task')['results']),1)
        self.assertEqual(ix.search(self.c,w,'feature',kind='task',offset=1)['results'],[])
        self.assertIn('tasks',ix.show(self.c,w,'tabilet/memory-bank/status-M01.md'))

    def test_journal_rollover_is_searchable_and_keeps_legacy_anchors(self):
        directory = self.root / 'tabilet/docs/history/knowledge'
        directory.mkdir(parents=True)
        journal = directory.parent / 'knowledge.md'
        journal.write_text('# Journal\n\n## Old lesson\nLegacy evidence.\n')
        workspace = self.sync()['workspace_id']
        root_path = journal.relative_to(self.root).as_posix()
        legacy = ix.show(self.c, workspace, root_path)['sections']
        for number in (1, 2):
            part = directory / f'2026-part-{number}.md'
            part.write_text(f'## Lesson\nEvidence for segment {number}.\n')
            with journal.open('a') as stream:
                stream.write(f'\n- [{part.name}](knowledge/{part.name})\n')
            self.sync()
        current = ix.show(self.c, workspace, root_path)['sections']
        self.assertEqual([s['anchor'] for s in current], [s['anchor'] for s in legacy])
        hits = ix.search(self.c, workspace, 'Evidence for segment', kind='knowledge_history')['results']
        self.assertEqual({r['path'] for r in hits}, {
            'tabilet/docs/history/knowledge/2026-part-1.md',
            'tabilet/docs/history/knowledge/2026-part-2.md'})
        part.write_text('## Rewritten lesson\n')
        self.assertTrue(any('journal segment rewritten' in msg for msg in self.sync()['diagnostics']))
        part.unlink()
        with self.assertRaisesRegex(a.AuditError, 'journal segment and directory disagree'):
            self.sync()

    def test_literal_span_index_is_explicit_searchable_and_frozen(self):
        history = self.root / 'tabilet/docs/history'
        history.mkdir(parents=True, exist_ok=True)
        record = history / 'planning-20260115.md'
        index = history / 'index.md'
        record.write_bytes(b'## M99 old excerpt\r\n\n`````text\n| T01 | `[ ]` | fossil evidence |\n`````\n')
        def declaration():
            digest = hashlib.sha256(record.read_bytes()).hexdigest()
            return f'- [{record.name}]({record.name}) <!-- literal-span sha256:{digest} -->\n'
        pointer = f'- [{record.name}]({record.name})\n'
        index.write_text(pointer + '````markdown\n' + declaration() + '````\n')
        workspace = self.sync()['workspace_id']
        ready = ix.readiness(self.c, workspace, self.root)['ready']
        def hits():
            return ix.search(self.c, workspace, 'fossil evidence', kind='literal_history')['results']
        self.assertEqual(hits(), [])
        index.write_text(index.read_text() + declaration())
        generation = self.sync()['generation']
        path = record.relative_to(self.root).as_posix()
        self.assertEqual([r['path'] for r in hits()], [path])
        self.assertEqual(ix.show(self.c, workspace, path)['tasks'], [])
        self.assertEqual(ix.readiness(self.c, workspace, self.root)['ready'], ready)
        for table in ('index_relationships', 'index_milestones'):
            self.assertEqual(self.c.execute(f'SELECT COUNT(*) FROM {table} WHERE path=?', (path,)).fetchone()[0], 0)
        record.write_bytes(record.read_bytes() + b'edited\n')
        with self.assertRaisesRegex(a.AuditError, 'record digest mismatch'):
            self.sync()
        self.assertEqual(ix.status(self.c, workspace)['generation'], generation)
        index.write_text(declaration())
        self.assertTrue(any('frozen literal-span' in message for message in self.sync()['diagnostics']))
        index.write_text(pointer)
        self.assertTrue(any('declaration removed' in message for message in self.sync()['diagnostics']))
        self.assertEqual(hits(), [])

    def test_literal_span_declarations_reject_unsafe_or_unreadable_sources(self):
        directory = self.root / 'tabilet/docs/history'
        directory.mkdir(parents=True, exist_ok=True)
        index = directory / 'index.md'
        name = 'notes-20260115.md'
        def line(target, digest='a' * 64):
            return f'- [{target}]({target}) <!-- literal-span sha256:{digest} -->\n'
        workspace = self.sync()['workspace_id']
        for declaration in (line('../' + name), line(name, 'bad'), line(name) * 2, line('status-20260115.md')):
            with self.subTest(declaration=declaration):
                index.write_text(declaration)
                self.assertEqual(ix.readiness(self.c, workspace, self.root)['source_freshness'], 'unavailable')
                with self.assertRaisesRegex(a.AuditError, 'malformed or duplicate'):
                    self.sync()
        index.write_text(line(name))
        with self.assertRaisesRegex(a.AuditError, 'previous generation retained'):
            self.sync()
        file = directory / name
        file.symlink_to(self.source)
        with self.assertRaisesRegex(a.AuditError, 'symlink'):
            self.sync()
        file.unlink()
        with file.open('wb') as stream:
            stream.truncate(ix.MAX_BYTES + 1)
        with self.assertRaisesRegex(a.AuditError, 'bounded regular Markdown'):
            self.sync()

    def test_provisional_stages_are_searchable_without_execution_edges(self):
        baseline=self.sync(); workspace=baseline['workspace_id']
        ready_before=ix.readiness(self.c,workspace,self.root)['ready']
        stages=self.root/'tabilet/stages.md'
        stages.write_text(
            '# Stages\n\n**Current stage.** STG-01\n\n'
            '## STG-01\n\n**Name.** First delivery\n'
            '**Intent.** Verify the core workflow.\n\n'
            '## STG-02\n\n**Name.** Tentative expansion\n'
            '**Intent.** Consider exports later.\n'
            '**Dependencies.** M01 is a possible prerequisite, not an approved plan.\n'
        )
        original=stages.read_bytes()
        self.sync()
        self.assertEqual(stages.read_bytes(),original)
        row=self.c.execute(
            "SELECT kind, text FROM index_documents WHERE path='tabilet/stages.md'"
        ).fetchone()
        self.assertEqual(row[0],'stages')
        self.assertIn('Consider exports later',row[1])
        matches=ix.search(self.c,workspace,'Tentative expansion',kind='stages')['results']
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]['path'],'tabilet/stages.md')
        self.assertEqual(self.c.execute(
            "SELECT COUNT(*) FROM index_sections WHERE path='tabilet/stages.md'"
        ).fetchone()[0],3)
        self.assertEqual(self.c.execute(
            "SELECT COUNT(*) FROM index_relationships WHERE path='tabilet/stages.md'"
        ).fetchone()[0],0)
        self.assertEqual(self.c.execute(
            "SELECT COUNT(*) FROM index_tasks WHERE path='tabilet/stages.md'"
        ).fetchone()[0],0)
        self.assertEqual(ix.readiness(self.c,workspace,self.root)['ready'],ready_before)

    def test_malformed_fts_query_falls_back_to_literal(self):
        state=self.sync()
        for term in ('"', 'feature:', 'feature AND ('):
            result=ix.search(self.c,state['workspace_id'],term)
            self.assertEqual(result['results'],[])
            self.assertEqual(result['query_mode'],'literal')
        self.assertEqual(len(ix.search(self.c,state['workspace_id'],'feature')['results']) > 0,True)

    def test_task_notes_do_not_create_milestone_edges_and_prose_stays_visible(self):
        self.source.write_text(
            '| ID | State | Notes |\n|---|---|---|\n'
            '| T01 | `[ ]` | Depends on: M02/T99, discuss later |\n'
            '| T02 | `[ ]` | Depends on: T01, T01 |\n'
        )
        state=self.sync();w=state['workspace_id']
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_relationships WHERE relation="depends_on"').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_task_dependencies WHERE source_key="M01/T02"').fetchone()[0],1)
        readiness=ix.readiness(self.c,w,self.root)
        unresolved=next(row for row in readiness['waiting'] if row['task']['explicit_id']=='T01')
        self.assertIn('discuss later',unresolved['task']['notes'])
        self.assertTrue(any(not ref['resolved'] for ref in unresolved['task']['prerequisites']))

    def test_repeated_milestone_dependency_has_one_index_edge(self):
        milestone=self.root/'tabilet/memory-bank/milestone.md'
        milestone.write_text(milestone.read_text()+'\n**Dependencies.** M02\n**Depends on:** M02\n')
        self.source.write_text(self.source.read_text()+'\n**Dependencies.** M02\n')
        (self.root/'tabilet/memory-bank/status-M02.md').write_text(
            '| Item | State | Notes |\n|---|---|---|\n| Other | `[ ]` | pending |\n')
        milestone.write_text(milestone.read_text()+'\n## M02 - Other\n\n**Acceptance.** Other works.\n')
        self.sync()
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM index_relationships WHERE source='milestone:M01' AND relation='depends_on' AND target='milestone:M02'").fetchone()[0],1)

    def test_scope_prose_does_not_create_dependency_fields_in_active_or_retired_records(self):
        self.source.write_text(self.source.read_text()+
            '\n**Scope and compatibility.** Defer UI dependencies. This does not require future W28.\n'
            'Narrative mentions a Successor M79 without declaring one.\n'
            '\n- **Dependencies.** M02.\n')
        self.sync()
        self.assertEqual(set(self.c.execute("SELECT target FROM index_relationships WHERE relation='depends_on'")),{('milestone:M02',)})
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM index_relationships WHERE relation='successor'").fetchone()[0],0)
        self.source.write_text(self.source.read_text().replace('`[ ]`','`[+]`'))
        h.retire_fixture(self.root)
        state=self.sync()
        self.assertEqual(len(state['diagnostics']),1)
        self.assertIn('milestone:M02',state['diagnostics'][0])
        self.assertEqual(set(self.c.execute("SELECT target FROM index_relationships WHERE relation='depends_on'")),{('milestone:M02',)})

    def test_parser_revision_rebuilds_cached_prose_edges_automatically(self):
        self.source.write_text(self.source.read_text()+
            '\n**Scope.** Defer dependencies. W28 is not a prerequisite.\n')
        baseline=self.sync();w=baseline['workspace_id']
        with self.c:
            self.c.execute('UPDATE schema_meta SET value=? WHERE key=?',('v3',f'index_projection:{w}'))
            self.c.execute("INSERT INTO index_relationships VALUES (?,?,?,?,?,?)",(w,'tabilet/memory-bank/status-M01.md',8,'milestone:M01','depends_on','milestone:W28'))
        state=self.sync()
        self.assertEqual(state['diagnostics'],[])
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM index_relationships WHERE target='milestone:W28'").fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT value FROM schema_meta WHERE key=?',(f'index_projection:{w}',)).fetchone(),(ix.INDEX_PROJECTION,))

    def test_retired_sibling_dependencies_are_not_missing_local_milestones(self):
        self.source.write_text(self.source.read_text().replace('`[ ]`','`[+]`')+
            '\n**Dependencies.** Local M02, APItools M79, OpenUdon M89; the M89 implementation is published.\n'
            '[APItools M79](../../../apitools/tabilet/docs/history/status-M79.md)\n'
            '[OpenUdon M89](../../../openudon/tabilet/docs/history/status-M89.md)\n')
        h.retire_fixture(self.root)
        state=self.sync()
        unresolved=[d for d in state['diagnostics'] if 'unresolved depends_on' in d]
        self.assertEqual(len(unresolved),1)
        self.assertIn('milestone:M02',unresolved[0])
        targets={row[0] for row in self.c.execute(
            "SELECT target FROM index_relationships WHERE relation='depends_on'")}
        self.assertEqual(targets,{'milestone:M02','external:apitools:M79','external:openudon:M89'})

    def test_legacy_retirement_envelopes_preserve_literal_bytes_and_locations(self):
        status = self.source.read_text().replace('`[ ]`', '`[+]`')
        canonical = h.retirement_text(status)
        variants = (
            ('````', '## Status record', ''), ('~~~~', '## Status record', ''),
            ('````', '## Status', ''), ('~~~~', '## Status', ''),
            ('````', '## Status', 'markdown'), ('~~~~', '## Status', 'markdown'),
            ('````', '## Full status document', ''),
            ('~~~~', '## Full status document', 'markdown'),
        )
        for fence, heading, label in variants:
            with self.subTest(fence=fence, heading=heading, label=label):
                text = canonical.replace('\n`````\n\n## Status record\n',
                                         '\n`````\n\n' + heading + '\n')
                text = text.replace('\n`````markdown\n', '\n' + fence + label + '\n')
                text = text.replace('\n`````\n', '\n' + fence + '\n')
                with self.assertRaises(ValueError):
                    ix.parser().retired_record(text, 'status-M01.md')
                path = 'tabilet/docs/history/status-M01.md'
                parsed = ix.parse_document(path, 'history_status', text, 'digest')
                task = parsed['index_tasks'][0]
                self.assertIn('Implement feature', text.splitlines()[task['line'] - 1])
                record, _ = ix.retired_record_for_index(text, 'status-M01.md')
                self.assertEqual(record['status'], status)
                self.assertEqual(record['specification'],
                                 ix.parser().retired_record(canonical, 'status-M01.md')['specification'])
        retired = h.retire_fixture(self.root)
        retired.write_text(canonical.replace('\n`````markdown\n', '\n`````\n')
                          .replace('\n`````\n\n## Status record\n',
                                   '\n`````\n\n## Full status document\n'))
        before = self.hashes()
        state = self.sync()
        self.assertTrue(state['complete'])
        self.assertEqual(self.hashes(), before)
        stored = self.c.execute('SELECT text FROM index_documents WHERE path=?',
                                ('tabilet/docs/history/status-M01.md',)).fetchone()[0]
        self.assertEqual(stored, retired.read_text())

    def test_legacy_retirement_compatibility_still_rejects_invalid_records(self):
        self.source.write_text(self.source.read_text().replace('`[ ]`', '`[+]`'))
        retired = h.retire_fixture(self.root)
        valid = retired.read_text().replace('\n`````markdown\n', '\n`````\n')
        valid = valid.replace('\n`````\n\n## Status record\n', '\n`````\n\n## Status\n')
        retired.write_text(valid)
        initial = self.sync()
        bad_records = (
            valid.replace('**Review.** passed', '**Review.** failed'),
            valid.replace('`[+]`', '[+]'),
            valid.replace('## Status', '## Unknown'),
            valid.replace('`````\n# Status', '`````python\n# Status'),
            valid.rsplit('`````', 1)[0],
            valid.replace('| Implement feature', '`````\n| Implement feature'),
            valid.replace('## Status\n', '## Full status document\n')
                 .replace('**Review.** passed', '**Review.** failed'),
        )
        for text in bad_records:
            with self.subTest(text=text[:40]):
                retired.write_text(text)
                with self.assertRaises(a.AuditError):
                    self.sync()
                self.assertEqual(ix.status(self.c, initial['workspace_id'])['generation'], initial['generation'])

    def test_verified_historical_completion_preserves_source_and_physical_locations(self):
        self.source = self.source.rename(self.source.with_name('status-M47.md'))
        self.source.write_text(
            '# Status\n\n## Tasks\n\n| Item | State | Notes |\n|---|---|---|\n' +
            ''.join(f'| M47.{n} \\| Verified unit | `[x]` | Preserve literal `[x]` in notes. |\n'
                    for n in range(1, 9)) +
            '\n```markdown\n| Example only | `[x]` | no task |\n```\n'
            '\n| Iteration | State | Findings |\n|---|---|---|\n'
            '| 4 | `[x]` | review evidence, not a task |\n')
        retired = h.retire_fixture(self.root, 'M47')
        text = retired.read_text()
        first = next(n for n, line in enumerate(text.splitlines(), 1)
                     if line.startswith('| M47.1 '))
        # Reproduce the reported eight-row shape at physical lines 51–58
        # without shipping private project specifications or task descriptions.
        self.assertLessEqual(first, 51)
        text = text.replace('\n# Status\n', '\n' * (52 - first) + '# Status\n', 1)
        retired.write_text(text)
        original = retired.read_bytes(); before = self.hashes()
        mtime = retired.stat().st_mtime_ns
        with self.assertRaisesRegex(ValueError, 'unknown or non-backticked'):
            ix.parser().retired_record(text, retired.name)
        state = self.sync()
        self.assertTrue(state['complete'])
        rows = a.records(self.c, 'SELECT * FROM index_tasks ORDER BY line')
        self.assertEqual(len(rows), 8)
        self.assertEqual([row['line'] for row in rows], list(range(51, 59)))
        self.assertEqual({row['state'] for row in rows}, {'completed'})
        self.assertEqual({row['sha256'] for row in rows}, {hashlib.sha256(original).hexdigest()})
        self.assertEqual(self.c.execute('SELECT text FROM index_documents WHERE kind="history_status"').fetchone()[0], text)
        self.assertEqual(len(state['diagnostics']), 8)
        for row in rows:
            self.assertIn('`[x]`', text.splitlines()[row['line'] - 1])
            self.assertTrue(any(f"{row['path']}:{row['line']}: historical `[x]`" in d
                                for d in state['diagnostics']))
        results = ix.search(self.c, state['workspace_id'], '', kind='task', state='completed')['results']
        self.assertEqual(len(results), 8)
        self.assertTrue(all(' | `[x]` | ' in row['snippet'] for row in results))
        self.assertTrue(all('literal `[x]` in notes' in row['notes'] for row in rows))
        with mock.patch.object(ix, 'parse_document', side_effect=AssertionError('reuse expected')):
            reused = self.sync()
        self.assertEqual(reused['diagnostics'], state['diagnostics'])
        self.assertEqual(retired.read_bytes(), original)
        self.assertEqual(retired.stat().st_mtime_ns, mtime)
        self.assertEqual(self.hashes(), before)

    def test_historical_completion_mapping_is_narrow_and_keeps_other_states_distinct(self):
        status = ('| Item | State | Notes |\n|---|---|---|\n'
                  '| Old completed | `[x]` | verified |\n'
                  '| Completed | `[+]` | verified |\n'
                  '| Pending | `[ ]` | frozen discrepancy |\n'
                  '| Running | `[~]` | frozen discrepancy |\n'
                  '| Blocked | `[!]` | frozen discrepancy |\n'
                  '| Cancelled | `[X]` | authorized cancellation |\n'
                  '| Historical | `[-]` | successor: M02 |\n')
        record, _ = ix.retired_record_for_index(h.retirement_text(status), 'status-M01.md')
        self.assertEqual(record['status'], status)
        self.assertEqual([row['state'] for row in ix.parser().status_rows(record['task_status'])],
                         ['completed', 'completed', 'pending', 'in_progress', 'blocked',
                          'cancelled', 'historical'])
        self.assertEqual(record['legacy_completion_lines'], [3])
        for fields in (
                {'Outcome': 'cancelled', 'Disposition': 'Authorized cancellation.'},
                {'Outcome': 'superseded', 'Disposition': 'Replaced.', 'Successor': 'M02'},
                {'Review': 'legacy', 'Review iterations': 'not recorded',
                 'Legacy closure': 'No persisted review count.'}):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, 'completed outcome and passed review'):
                ix.retired_record_for_index(h.retirement_text(status, **fields), 'status-M01.md')
        for invalid in (
                h.retirement_text(status).replace('**Review.** passed', '**Review.** failed'),
                h.retirement_text(status).replace('`[x]`', '[x]'),
                h.retirement_text(status).replace('`[x]`', '`[?]`'),
                h.retirement_text(status).rsplit('`````', 1)[0],
                h.retirement_text(status).split('## Status record')[0] + '## Status record\n'):
            with self.subTest(invalid=invalid[-40:]), self.assertRaises(ValueError):
                ix.retired_record_for_index(invalid, 'status-M01.md')
        self.assertNotIn('`[x]`', ix.parser().STATE_MARKERS)

    def test_active_lowercase_completion_stays_invalid_and_retains_previous_generation(self):
        baseline = self.sync()
        self.source.write_text(self.source.read_text().replace('`[ ]`', '`[x]`'))
        original = self.source.read_bytes()
        with self.assertRaisesRegex(a.AuditError, 'unknown or non-backticked'):
            self.sync()
        state = ix.status(self.c, baseline['workspace_id'])
        self.assertFalse(state['complete'])
        self.assertEqual(state['generation'], baseline['generation'])
        self.assertEqual(self.c.execute('SELECT state FROM index_tasks').fetchone()[0], 'pending')
        self.assertEqual(self.source.read_bytes(), original)

    def test_unfinished_frozen_tasks_are_lookup_evidence_never_ready_or_accepted(self):
        self.source.write_text(self.source.read_text().replace('`[ ]`', '`[+]`'))
        retired = h.retire_fixture(self.root)
        valid = retired.read_text()
        active = self.root/'tabilet/memory-bank/status-M02.md'
        active.write_text('| Item | State | Notes |\n|---|---|---|\n| Next | `[ ]` | |\n')
        (self.root/'tabilet/memory-bank/milestone.md').write_text(
            '# Milestones\n\n## M02 - Next\n\n**Dependencies.** M01.\n')
        for marker, state in (('[ ]', 'pending'), ('[~]', 'in_progress'), ('[!]', 'blocked')):
            with self.subTest(state=state):
                retired.write_text(valid.replace('`[+]`', f'`{marker}`'))
                before = self.hashes()
                with self.assertRaisesRegex(ValueError, 'only closed task rows'):
                    ix.parser().retired_record(retired.read_text(), retired.name)
                synced = self.sync()
                self.assertTrue(synced['complete'])
                diagnostic = next(d for d in synced['diagnostics'] if 'retired task retains' in d)
                task = ix.search(self.c, synced['workspace_id'], 'Implement feature', kind='task')['results'][0]
                self.assertEqual(task['state'], state)
                self.assertIn(f"{task['path']}:{task['line']}:", diagnostic)
                self.assertIn('Implement feature', retired.read_text().splitlines()[task['line'] - 1])
                ready = ix.readiness(self.c, synced['workspace_id'], self.root)
                self.assertEqual(ready['resume'], [])
                self.assertEqual(ready['ready'], [])
                self.assertEqual(ready['blocked'], [])
                self.assertEqual(len(ready['waiting']), 1)
                self.assertIn('dependency requires review: M01', ready['waiting'][0]['reason'])
                self.assertEqual(self.hashes(), before)
                # Incremental reuse must retain the warning, not silently clear it.
                self.assertIn(diagnostic, self.sync()['diagnostics'])
        # The shared runner gate rejects unresolved history even when the
        # current task has no explicit dependency on that record.
        active.write_text(active.read_text() + '\n')
        (self.root/'tabilet/memory-bank/milestone.md').write_text('# Milestones\n\n## M02 - Next\n')
        synced = self.sync()
        self.assertEqual(ix.readiness(self.c, synced['workspace_id'], self.root)['ready'], [])
        # Consistent closure still satisfies the dependency without warnings.
        retired.write_text(valid)
        (self.root/'tabilet/memory-bank/milestone.md').write_text(
            '# Milestones\n\n## M02 - Next\n\n**Dependencies.** M01.\n')
        synced = self.sync()
        self.assertFalse(any('retired task retains' in d for d in synced['diagnostics']))
        self.assertEqual(len(ix.readiness(self.c, synced['workspace_id'], self.root)['ready']), 1)

    def test_owner_waived_completion_satisfies_a_dependency(self):
        self.source.write_text(self.source.read_text().replace('`[ ]`', '`[+]`'))
        h.retire_fixture(self.root, **{'Review': 'waived by owner', 'Review iterations': '0',
                                       'Review waiver': 'Owner reply on 2026-12-01'})
        (self.root/'tabilet/memory-bank/status-M02.md').write_text(
            '| Item | State | Notes |\n|---|---|---|\n| Next | `[ ]` | |\n')
        (self.root/'tabilet/memory-bank/milestone.md').write_text(
            '# Milestones\n\n## M02 - Next\n\n**Dependencies.** M01.\n')
        synced = self.sync()
        readiness = ix.readiness(self.c, synced['workspace_id'], self.root)
        self.assertEqual(len(readiness['ready']), 1, readiness)
        self.assertEqual(readiness['waiting'], [])

    def test_unaccepted_owner_dispositions_do_not_satisfy_a_dependency(self):
        cases = (
            # A cancellation with no review run is a disposition, never delivery.
            ('`[X]`', '', {'Outcome': 'cancelled', 'Review': 'not run', 'Review iterations': '0',
                           'Disposition': 'Owner withdrew it on 2026-12-01'}),
            # A waiver whose retained status still claims progress is a conflict.
            ('`[+]`', '**Status.** In progress\n\n', {'Review': 'waived by owner', 'Review iterations': '0',
                                                       'Review waiver': 'Owner reply on 2026-12-01'}),
        )
        original = self.source.read_text()
        for marker, preamble, fields in cases:
            with self.subTest(review=fields['Review']):
                history = self.root/'tabilet/docs/history'
                if history.exists():
                    shutil.rmtree(history)
                (self.root/'tabilet/memory-bank/status-M02.md').unlink(missing_ok=True)
                self.source.write_text(preamble + original.replace('`[ ]`', marker))
                h.retire_fixture(self.root, **fields)
                (self.root/'tabilet/memory-bank/status-M02.md').write_text(
                    '| Item | State | Notes |\n|---|---|---|\n| Next | `[ ]` | |\n')
                (self.root/'tabilet/memory-bank/milestone.md').write_text(
                    '# Milestones\n\n## M02 - Next\n\n**Dependencies.** M01.\n')
                synced = self.sync()
                readiness = ix.readiness(self.c, synced['workspace_id'], self.root)
                self.assertEqual(readiness['ready'], [], readiness)
                self.assertTrue(any('M01' in item['reason'] for item in readiness['waiting']), readiness)

    def test_review_tables_index_without_becoming_tasks(self):
        self.source.write_text(self.source.read_text().replace('`[ ]`', '`[+]`') +
            '\n## Milestone review\n\n| Iteration | State | Findings |\n|---|---|---|\n'
            '| 1 | findings fixed | evidence |\n| 2 | passed | clean |\n')
        retired = h.retire_fixture(self.root)
        before = self.hashes()
        synced = self.sync()
        self.assertTrue(synced['complete'])
        self.assertEqual(synced['diagnostics'], [])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_tasks').fetchone()[0], 1)
        self.assertEqual(self.hashes(), before)
        retired.write_text(retired.read_text().replace('`[+]`', '`[?]`'))
        with self.assertRaisesRegex(a.AuditError, 'status-M01.md: retired task'):
            self.sync()
        self.assertEqual(ix.status(self.c, synced['workspace_id'])['generation'], synced['generation'])

    def test_active_sibling_dependency_requires_manual_reconciliation(self):
        self.source.write_text(self.source.read_text()+
            '\n**Dependencies.** APItools M79.\n'
            '[APItools M79](../../../apitools/tabilet/docs/history/status-M79.md)\n')
        state=self.sync()
        readiness=ix.readiness(self.c,state['workspace_id'],self.root)
        self.assertEqual(readiness['ready'],[])
        self.assertEqual(len(readiness['waiting']),1)
        self.assertIn('external:apitools:M79',readiness['waiting'][0]['reason'])
        self.assertTrue(any('manual reconciliation' in d
            for item in readiness['needs_review'] for d in item.get('diagnostics',[])))

    def test_unqualified_dependency_remains_local_with_sibling_link_elsewhere(self):
        self.source.write_text(self.source.read_text()+
            '\n**Dependencies.** M79.\n'
            '[Sibling M79](../../../apitools/tabilet/docs/history/status-M79.md)\n')
        state=self.sync()
        self.assertTrue(any('unresolved depends_on: milestone:M79' in d
                            for d in state['diagnostics']))
        self.assertEqual(self.c.execute(
            "SELECT target FROM index_relationships WHERE relation='depends_on'").fetchone(),
            ('milestone:M79',))

    def historical_mapping(self, dependency='M79', package='apitools'):
        self.source.write_text(self.source.read_text().replace('`[ ]`','`[+]`')+
                               f'\n**Dependencies.** {dependency}.\n')
        h.retire_fixture(self.root)
        path='tabilet/docs/history/status-M01.md'
        return {'schema':ix.EXTERNAL_DEPENDENCIES_SCHEMA,'references':[{
            'source_path':path,'source_sha256':hashlib.sha256((self.root/path).read_bytes()).hexdigest(),
            'dependency_id':dependency,'package':package}]}

    def test_explicit_historical_mapping_persists_without_source_or_audit_changes(self):
        mapping=self.historical_mapping()
        before=self.hashes();baseline=self.sync()
        self.assertTrue(any('unresolved depends_on: milestone:M79' in d for d in baseline['diagnostics']))
        run=a.start_run(self.c,baseline['workspace_id'],'next',run_id='map-observation')
        audit_before=self.c.execute('SELECT * FROM runs').fetchall()
        state=self.sync(dependency_map=mapping)
        self.assertEqual(state['diagnostics'],[])
        self.assertEqual(self.c.execute("SELECT target FROM index_relationships WHERE relation='depends_on'").fetchone(),('external:apitools:M79',))
        self.assertEqual(self.hashes(),before)
        self.assertEqual(self.c.execute('SELECT * FROM runs').fetchall(),audit_before)
        self.assertEqual(ix.readiness(self.c,state['workspace_id'],self.root)['ready'],[])
        # Ordinary audit-finish refreshes and later rebuilds retain the correction.
        self.assertEqual(self.sync()['diagnostics'],[])
        self.assertEqual(self.sync(rebuild=True)['diagnostics'],[])
        self.assertEqual(self.c.execute('SELECT run_id FROM runs').fetchone(),(run,))

    def test_clear_or_replace_historical_mapping_reconstructs_original_edges(self):
        mapping=self.historical_mapping()
        self.sync(dependency_map=mapping)
        changed=json.loads(json.dumps(mapping));changed['references'][0]['package']='other-owner'
        self.sync(dependency_map=changed)
        self.assertEqual(self.c.execute("SELECT target FROM index_relationships WHERE relation='depends_on'").fetchone(),('external:other-owner:M79',))
        empty={'schema':ix.EXTERNAL_DEPENDENCIES_SCHEMA,'references':[]}
        state=self.sync(dependency_map=empty)
        self.assertTrue(any('unresolved depends_on: milestone:M79' in d for d in state['diagnostics']))
        self.assertEqual(self.c.execute("SELECT target FROM index_relationships WHERE relation='depends_on'").fetchone(),('milestone:M79',))
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM schema_meta WHERE key LIKE 'index_external_dependencies:%'").fetchone()[0],0)
        self.assertEqual(self.sync()['diagnostics'],state['diagnostics'])

    def test_historical_mapping_does_not_change_active_dependencies_or_local_id_scope(self):
        mapping=self.historical_mapping(dependency='M02')
        status=self.root/'tabilet/memory-bank/status-M02.md'
        status.write_text('| Item | State | Notes |\n|---|---|---|\n| Other | `[ ]` | pending |\n\n**Dependencies.** M79.\n')
        milestone=self.root/'tabilet/memory-bank/milestone.md'
        milestone.write_text(milestone.read_text()+'\n## M02 - Other\n\n**Acceptance.** Other works.\n')
        baseline=self.sync()
        readiness_before=ix.readiness(self.c,baseline['workspace_id'],self.root)
        state=self.sync(dependency_map=mapping)
        targets=set(self.c.execute("SELECT source,target FROM index_relationships WHERE relation='depends_on'"))
        self.assertEqual(targets,{('milestone:M01','external:apitools:M02'),('milestone:M02','milestone:M79')})
        self.assertTrue(any('unresolved depends_on: milestone:M79' in d for d in state['diagnostics']))
        self.assertEqual(ix.readiness(self.c,state['workspace_id'],self.root)['ready'],readiness_before['ready'])
        invalid=json.loads(json.dumps(mapping));invalid['references'][0]['source_path']='tabilet/memory-bank/status-M02.md'
        with self.assertRaisesRegex(a.AuditError,'path, hash'):
            self.sync(dependency_map=invalid)

    def test_stale_historical_mapping_never_changes_dependency(self):
        mapping=self.historical_mapping()
        self.sync(dependency_map=mapping)
        path=self.root/mapping['references'][0]['source_path']
        path.write_text(path.read_text().replace('Keep this note.','A changed historical observation.'))
        state=self.sync()
        self.assertTrue(any('frozen source changed' in d for d in state['diagnostics']))
        self.assertTrue(any('stale external dependency mapping' in d for d in state['diagnostics']))
        self.assertTrue(any('unresolved depends_on: milestone:M79' in d for d in state['diagnostics']))
        self.assertEqual(self.c.execute("SELECT target FROM index_relationships WHERE relation='depends_on'").fetchone(),('milestone:M79',))

    def test_invalid_historical_mapping_retains_prior_generation_and_configuration(self):
        mapping=self.historical_mapping()
        baseline=self.sync(dependency_map=mapping)
        config=self.c.execute("SELECT value FROM schema_meta WHERE key LIKE 'index_external_dependencies:%'").fetchone()
        bad=json.loads(json.dumps(mapping));bad['references'][0]['dependency_id']='M80'
        with self.assertRaisesRegex(a.AuditError,'not declared'):
            self.sync(dependency_map=bad)
        self.assertEqual(ix.status(self.c,baseline['workspace_id'])['generation'],baseline['generation'])
        self.assertEqual(self.c.execute("SELECT value FROM schema_meta WHERE key LIKE 'index_external_dependencies:%'").fetchone(),config)
        self.assertEqual(self.sync()['diagnostics'],[])
        duplicates=json.loads(json.dumps(mapping));duplicates['references']*=2
        with self.assertRaisesRegex(a.AuditError,'duplicate'):
            self.sync(dependency_map=duplicates)

    def test_historical_mapping_conflict_and_invalid_input_stay_visible(self):
        mapping=self.historical_mapping()
        path=self.root/mapping['references'][0]['source_path']
        path.write_text(path.read_text().replace('**Dependencies.** M79.',
            '**Dependencies.** Other M79.\n[Other M79](../../../other/tabilet/docs/history/status-M79.md)'))
        mapping['references'][0]['source_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(a.AuditError,'conflicts with named owner'):
            self.sync(dependency_map=mapping)
        for field,value in [('package','../apitools'),('source_sha256','0'*63),('dependency_id','M00'),('source_path','tabilet/docs/history/../history/status-M01.md')]:
            bad=json.loads(json.dumps(mapping));bad['references'][0][field]=value
            with self.subTest(field=field),self.assertRaises(a.AuditError):
                ix.external_dependencies(bad)
        with self.assertRaises(a.AuditError):
            ix.external_dependencies({'schema':'unsupported','references':[]})

    def test_refresh_cannot_publish_against_concurrently_replaced_mapping(self):
        mapping=self.historical_mapping()
        baseline=self.sync(dependency_map=mapping)
        key=f'index_external_dependencies:{baseline["workspace_id"]}'
        replacement=json.loads(json.dumps(mapping));replacement['references'][0]['package']='other-owner'
        original=ix.publish
        def replace_before_publish(*args,**kwargs):
            with self.c:
                self.c.execute('UPDATE schema_meta SET value=? WHERE key=?',(a.canonical_json(replacement),key))
            return original(*args,**kwargs)
        with mock.patch.object(ix,'publish',side_effect=replace_before_publish):
            with self.assertRaisesRegex(a.AuditError,'mappings changed during refresh'):
                self.sync()
        self.assertEqual(ix.status(self.c,baseline['workspace_id'])['generation'],baseline['generation'])
        self.assertEqual(self.c.execute('SELECT value FROM schema_meta WHERE key=?',(key,)).fetchone(),(a.canonical_json(replacement),))
        # An explicit replacement reparses original bytes before publication.
        self.assertEqual(self.sync(dependency_map=replacement)['diagnostics'],[])

    def test_nested_milestone_heading_is_not_an_active_specification(self):
        milestone=self.root/'tabilet/memory-bank/milestone.md'
        milestone.write_text(milestone.read_text()+'\n### M02 example\n\nNested note.\n')
        state=self.sync()
        self.assertTrue(state['complete'])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_milestone_projection').fetchone()[0],1)

    def test_historical_attempt_points_to_successor_without_veto(self):
        self.source.write_text(
            '| ID | State | Notes |\n|---|---|---|\n'
            '| T01 | `[-]` | Failed attempt; accepted successor T02 |\n'
            '| T02 | `[ ]` | Depends on: T01 |\n'
        )
        state=self.sync();view=ix.readiness(self.c,state['workspace_id'],self.root)
        successor=next(item['task'] for item in view['ready'] if item['task']['explicit_id']=='T02')
        self.assertEqual(successor['prerequisites'][0]['state'],'historical')
        self.assertIn('accepted successor T02',successor['prerequisites'][0]['notes'])

    def test_index_rejects_zero_status_id(self):
        (self.root/'tabilet/memory-bank/status-M00.md').write_text('| Item | State | Notes |\n|---|---|---|\n| X | `[ ]` | x |\n')
        with self.assertRaisesRegex(a.AuditError,'invalid declared filename'):
            self.sync()

    def test_earlier_failed_sync_cannot_mark_newer_generation_incomplete(self):
        first=self.sync(); workspace=first['workspace_id']
        waiting=threading.Event(); release=threading.Event(); original=ix.publish
        outcomes=[]
        def publish(*args,**kwargs):
            if threading.current_thread().name=='slow-sync':
                waiting.set()
                self.assertTrue(release.wait(5))
                raise OSError('injected earlier failure')
            return original(*args,**kwargs)
        def slow():
            with a.open_database(self.base/'state/audit.db') as connection:
                try: ix.sync(connection,self.root)
                except a.AuditError as exc: outcomes.append(str(exc))
        with mock.patch.object(ix,'publish',side_effect=publish):
            thread=threading.Thread(target=slow,name='slow-sync');thread.start()
            self.assertTrue(waiting.wait(5))
            newer=self.sync()
            release.set();thread.join(5)
        self.assertTrue(outcomes)
        self.assertEqual(ix.status(self.c,workspace)['generation'],newer['generation'])
        self.assertTrue(ix.status(self.c,workspace)['complete'])

    def test_milestone_search_and_table_local_task_ids(self):
        self.source.write_text(
            '| ID | State | Notes |\n|---|---|---|\n| T0 | `[+]` | prior |\n\n'
            '| Item | Status | Notes |\n|---|---|---|\n| Alpha | `[ ]` | current |\n'
        )
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text('# Milestone\n\n## M01 - Delivery\n\n**Acceptance.** Feature works.\n')
        state = self.sync(); workspace = state['workspace_id']
        tasks = a.records(self.c, 'SELECT label,explicit_id FROM index_tasks ORDER BY line')
        self.assertEqual(tasks, [{'label': 'T0', 'explicit_id': 'T0'}, {'label': 'Alpha', 'explicit_id': None}])
        results = ix.search(self.c, workspace, 'Feature works', milestone_id='M01')['results']
        self.assertTrue(any(row['kind'] == 'section' and row['milestone_id'] == 'M01' for row in results))

    def test_deeper_specification_heading_is_not_indexed_and_error_names_it(self):
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text('# Milestone\n\n### M01 - Delivery\n\n**Acceptance.** Feature works.\n')
        with self.assertRaises(a.AuditError) as caught:
            self.sync()
        message = str(caught.exception)
        self.assertIn('active status missing specification: M01', message)
        self.assertIn("expected a '## M01", message)
        self.assertIn("found '### M01 - Delivery' at tabilet/memory-bank/milestone.md:3", message)
        self.assertIn('only level-2 headings are indexed', message)
        # A level-2 heading restores the index; no semantics changed.
        milestone.write_text('# Milestone\n\n## M01 - Delivery\n\n**Acceptance.** Feature works.\n')
        self.assertTrue(self.sync()['complete'])

    def test_missing_specification_error_without_any_heading_names_expected_level(self):
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text('# Milestone\n\nNo specifications here.\n')
        with self.assertRaises(a.AuditError) as caught:
            self.sync()
        message = str(caught.exception)
        self.assertIn("expected a '## M01", message)
        self.assertNotIn('found', message)

    def test_mixed_layout_refresh_marks_previous_generation_incomplete(self):
        state = self.sync(); workspace = state['workspace_id']
        (self.root / 'memory-bank').mkdir()
        with self.assertRaises(a.AuditError):
            self.sync()
        failed = ix.status(self.c, workspace)
        self.assertFalse(failed['complete'])
        self.assertTrue(failed['diagnostics'])

    def test_real_task_renames_duplicates_reorder_and_retirement_preserve_audit(self):
        initial=self.sync();w=initial['workspace_id']
        run=a.start_run(self.c,w,'next')
        event={'schema':'tabilet.audit.event/v1','event_id':'original','run_id':run,'workspace_id':w,
            'operation':'next','event_type':'task_observed','recorded_at':a.utc_now(),
            'subject':{'milestone_id':'M01','task_label':'Implement feature','status_path':'tabilet/memory-bank/status-M01.md'},
            'details':{'schema':'tabilet.audit.details/v1'}}
        a.append_event(self.c,event)
        recorded=self.c.execute("SELECT payload_json FROM events WHERE event_id='original'").fetchone()[0]
        self.source.write_text('# Tasks\n\n| Item | State | Notes |\n|---|---|---|\n| Duplicate | `[+]` | first |\n| Renamed | `[+]` | second |\n| Duplicate | `[+]` | third |\n')
        self.sync()
        tasks=a.records(self.c,'SELECT * FROM index_tasks ORDER BY line')
        self.assertEqual([r['label'] for r in tasks],['Duplicate','Renamed','Duplicate'])
        self.assertEqual(len({(r['sha256'],r['line']) for r in tasks}),3)
        h.retire_fixture(self.root)
        result=self.sync(rebuild=True)
        self.assertTrue(result['complete'])
        self.assertEqual(self.c.execute('SELECT lifecycle,outcome FROM index_milestones').fetchone(),('retired','completed'))
        tasks=a.records(self.c,'SELECT * FROM index_tasks ORDER BY line')
        retired=self.root/tasks[0]['path']
        self.assertIn('Duplicate',retired.read_text().splitlines()[tasks[0]['line']-1])
        self.assertEqual(len(tasks),3) # specification example must not become a task
        self.assertEqual(self.c.execute("SELECT payload_json FROM events WHERE event_id='original'").fetchone()[0],recorded)

    def test_failed_refresh_preserves_generation_and_deleted_optional_file_disappears(self):
        extra=self.root/'tabilet/memory-bank/lessons.md';extra.write_text('# Lesson\nneedle')
        first=self.sync();w=first['workspace_id']
        extra.unlink();self.sync()
        self.assertEqual(ix.search(self.c,w,'needle')['results'],[])
        stable=ix.status(self.c,w)['generation']
        self.source.write_text('| Invalid | [done] | note |\n')
        with self.assertRaises(a.AuditError):self.sync()
        state=ix.status(self.c,w)
        self.assertEqual(state['generation'],stable)
        self.assertFalse(state['complete']);self.assertTrue(state['diagnostics'])
        self.assertEqual(len(ix.search(self.c,w,'feature',kind='task')['results']),1)

    def test_change_during_scan_and_publication_rollback(self):
        initial=self.sync();w=initial['workspace_id']
        original=ix.read_document
        def racing(root,path):
            value=original(root,path)
            if path.endswith('status-M01.md'):self.source.write_text(self.source.read_text()+'\nchanged')
            return value
        with mock.patch.object(ix,'read_document',side_effect=racing),self.assertRaises(a.AuditError):self.sync()
        self.assertEqual(ix.status(self.c,w)['generation'],initial['generation'])
        self.c.execute("CREATE TRIGGER stop_index BEFORE INSERT ON index_tasks BEGIN SELECT RAISE(ABORT,'interrupted'); END")
        self.c.commit()
        with self.assertRaises(a.AuditError):self.sync()
        self.assertEqual(ix.status(self.c,w)['generation'],initial['generation'])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_tasks').fetchone()[0],1)

    def test_symlinks_legacy_invalid_ids_and_duplicate_milestones(self):
        first=self.sync()
        self.source.unlink();self.source.symlink_to(self.root/'AGENTS.md')
        with self.assertRaises(a.AuditError):self.sync()
        self.source.unlink();self.source.write_text('| Task | `[+]` | verified |\n')
        (self.root/'memory-bank').mkdir()
        with self.assertRaisesRegex(a.AuditError,'mixed layout'):self.sync()
        (self.root/'memory-bank').rmdir()
        bad=self.root/'tabilet/memory-bank/status-M00.md';bad.write_text(self.source.read_text())
        with self.assertRaisesRegex(a.AuditError,'invalid declared'):self.sync()
        bad.unlink()
        history=self.root/'tabilet/docs/history';history.mkdir(parents=True)
        (history/'status-M01.md').write_text(h.retirement_text(self.source.read_text()))
        with self.assertRaisesRegex(a.AuditError,'duplicate'):self.sync()
        self.assertEqual(ix.status(self.c,first['workspace_id'])['generation'],first['generation'])

    def test_archive_only_and_evolution_with_unversioned_provenance(self):
        root=self.base/'archive-only'
        (root/'tabilet/docs').mkdir(parents=True)
        archive=root/'tabilet/docs/archive-M01.md'
        archive.write_text('# Context M01\n\n**Context.** package\n**Baseline.** unversioned\n**Coverage.** verified\n**Supersedes.** none\n')
        (root/'tabilet/evolution').mkdir()
        for kind in ('prompt','result'):(root/f'tabilet/evolution/{kind}-v1.md').write_text('# Direction\ntext')
        state=ix.sync(self.c,root)
        self.assertIsNone(state['git_head'])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_tasks').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT relation FROM index_relationships').fetchone()[0],'evolution_pair')
        archive.write_text(archive.read_text()+'\nchanged')
        state=ix.sync(self.c,root)
        self.assertTrue(any('frozen source changed' in d for d in state['diagnostics']))
        archive.unlink();ix.sync(self.c,root)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM index_documents WHERE kind='context_archive'").fetchone()[0],0)

    def test_branch_change_explicit_ids_and_relationships(self):
        milestone=self.root/'tabilet/memory-bank/milestone.md'
        milestone.write_text(milestone.read_text()+'\n**Dependencies.** M02\n')
        self.source.write_text('| ID | State | Notes |\n|---|---|---|\n| FEATURE-1 | `[ ]` | custom explicit ID |\n')
        first=self.sync()
        self.assertEqual(self.c.execute('SELECT explicit_id FROM index_tasks').fetchone()[0],'FEATURE-1')
        self.assertTrue(any('unresolved depends_on' in d for d in first['diagnostics']))
        h.run('git','checkout','-qb','another',cwd=self.root)
        second=self.sync()
        self.assertEqual(second['branch'],'another')
        self.assertNotEqual(first['generation'],second['generation'])

    def test_template_copy_and_linked_dependencies(self):
        import shutil
        copied=self.base/'template-project'
        shutil.copytree(Path(__file__).resolve().parents[1]/'template',copied)
        state=ix.sync(self.c,copied)
        self.assertTrue(state['complete'])
        milestone=copied/'tabilet/memory-bank/milestone.md'
        milestone.write_text(milestone.read_text()+'\n**Dependencies.** [M01](status-M01.md)\n')
        state=ix.sync(self.c,copied)
        self.assertTrue(state['complete'])

    def test_item_labels_with_milestone_task_ids_resolve_dependencies(self):
        self.source.write_text(
            '# Tasks\n\n| Item | State | Notes |\n|---|---|---|\n'
            '| M01.1 — First | `[+]` | done |\n'
            '| M01.2 — Second | `[ ]` | Depends on: M01.1; next |\n')
        state = self.sync(); workspace = state['workspace_id']
        tasks = a.records(self.c, 'SELECT label,explicit_id FROM index_tasks ORDER BY line')
        self.assertEqual([task['explicit_id'] for task in tasks], ['M01.1', 'M01.2'])
        ready = ix.readiness(self.c, workspace, self.root)
        self.assertEqual([row['task']['explicit_id'] for row in ready['ready']], ['M01.2'])
        with self.c:
            self.c.execute('UPDATE schema_meta SET value=? WHERE key=?',
                           ('v9', f'index_projection:{workspace}'))
        with mock.patch.object(ix, 'parse_document', wraps=ix.parse_document) as parse:
            self.sync()
            self.assertGreater(parse.call_count, 0)
        self.assertEqual((ix.INDEX_PROJECTION,), self.c.execute(
            'SELECT value FROM schema_meta WHERE key=?', (f'index_projection:{workspace}',)).fetchone())

        self.source.write_text(self.source.read_text().replace('`[+]`', '`[ ]`'))
        self.sync()
        ready = ix.readiness(self.c, workspace, self.root)
        self.assertEqual([row['task']['explicit_id'] for row in ready['ready']], ['M01.1'])
        self.assertTrue(any(row['task']['explicit_id'] == 'M01.2' for row in ready['waiting']))

        self.source.write_text(
            '# Tasks\n\n| Item | State | Notes |\n|---|---|---|\n'
            '| M01.1 — First | `[+]` | done |\n'
            '| M01.1 — Duplicate | `[+]` | duplicate |\n'
            '| M01.2 — Second | `[ ]` | Depends on: M01.1; next |\n')
        self.sync()
        ready = ix.readiness(self.c, workspace, self.root)
        self.assertFalse(ready['ready'])
        self.assertTrue(any('M01.1' in row['reason'] for row in ready['waiting']))

        self.source.write_text(
            '# Tasks\n\n| Item | State | Notes |\n|---|---|---|\n'
            '| M02.1 — Wrong milestone | `[+]` | done |\n'
            '| M01.2 — Second | `[ ]` | Depends on: M02.1; next |\n')
        self.sync()
        ready = ix.readiness(self.c, workspace, self.root)
        self.assertFalse(ready['ready'])
        self.assertTrue(any('M02.1' in row['reason'] for row in ready['waiting']))

    def test_explorer_projection_and_readiness_explain_explicit_dependencies(self):
        self.source.write_text(
            '# Tasks\n\n'
            '| ID | State | Notes |\n|---|---|---|\n'
            '| TASK-A | `[+]` | prerequisite |\n'
            '| TASK-B | `[ ]` | Depends on: TASK-A |\n'
        )
        milestone=self.root/'tabilet/memory-bank/milestone.md'
        milestone.write_text('# Milestone\n\n## M01 - Delivery\n\nSummary of the milestone.\n**Acceptance.** Review the evidence.\n')
        state=self.sync();w=state['workspace_id']
        projection=a.records(self.c,'SELECT milestone_id,display_order,summary,acceptance_text FROM index_milestone_projection')
        self.assertEqual(projection[0]['milestone_id'],'M01')
        self.assertIn('Summary of the milestone.',projection[0]['summary'])
        dependencies=a.records(self.c,'SELECT source_key,target_key,relationship FROM index_task_dependencies')
        self.assertEqual(dependencies,[{'source_key':'M01/TASK-B','target_key':'TASK-A','relationship':'depends_on'}])
        ready=ix.readiness(self.c,w,self.root)
        self.assertEqual([row['task']['task_key'] for row in ready['ready']],['TASK-B'])
        self.source.write_text(
            '# Tasks\n\n| ID | State | Notes |\n|---|---|---|\n'
            '| TASK-A | `[ ]` | prerequisite |\n'
            '| TASK-B | `[ ]` | Depends on: TASK-A |\n'
        )
        self.sync()
        ready=ix.readiness(self.c,w,self.root)
        self.assertEqual([row['task']['task_key'] for row in ready['ready']],['TASK-A'])
        self.assertEqual(ready['waiting'][0]['task']['task_key'],'TASK-B')
        self.assertIn('dependency is pending',ready['waiting'][0]['reason'])
        self.assertEqual(ready['waiting'][0]['task']['prerequisites'][0]['label'], 'TASK-A')
        self.assertEqual(ready['ready'][0]['task']['dependents'][0]['label'], 'TASK-B')
        self.assertTrue(ready['waiting'][0]['task']['prerequisites'][0]['resolved'])

    def test_readiness_reports_stale_sources_and_multiple_in_progress(self):
        state=self.sync();w=state['workspace_id']
        self.source.write_text(self.source.read_text().replace('`[ ]`','`[~]`'))
        stale=ix.readiness(self.c,w,self.root)
        self.assertEqual(stale['source_freshness'],'stale')
        self.assertNotIn('recommendations', stale)
        self.sync()
        self.source.write_text(
            '# Tasks\n\n| Item | State | Notes |\n|---|---|---|\n'
            '| First | `[~]` | one |\n| Second | `[~]` | two |\n'
        )
        self.sync()
        multiple=ix.readiness(self.c,w,self.root)
        self.assertNotIn('recommendations', multiple)
        self.assertTrue(any('multiple in-progress' in item['reason'] for item in multiple['needs_review']))

    def test_readiness_detects_duplicate_ids_cycles_and_cancelled_prerequisites(self):
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text(
            '# Milestone\n\n## M01 - First\n\n**Acceptance.** first\n\n'
            '## M02 - Second\n\n**Acceptance.** second\n**Dependencies.** M01\n'
        )
        self.source.write_text(
            '# Status\n\n| ID | State | Notes |\n|---|---|---|\n'
            '| SAME | `[X]` | cancelled prerequisite |\n'
            '| A | `[ ]` | Depends on: B |\n'
        )
        second = self.root / 'tabilet/memory-bank/status-M02.md'
        second.write_text(
            '# Status\n\n| ID | State | Notes |\n|---|---|---|\n'
            '| SAME | `[ ]` | duplicate in another milestone |\n'
            '| B | `[ ]` | Depends on: A |\n'
        )
        state = self.sync(); ready = ix.readiness(self.c, state['workspace_id'], self.root)
        self.assertNotIn('recommendations', ready)
        self.assertTrue(any(item['reason'] == 'dependency cycle requires review' for item in ready['needs_review']))
        self.assertTrue(any('requires review' in item['reason'] for item in ready['waiting']))

    def test_dependencies_are_scoped_by_milestone_and_wait_for_closure(self):
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text(
            '# Milestones\n\n## M01 - First\n\n**Acceptance.** first\n\n'
            '## M02 - Second\n\n**Dependencies.** M01\n\n**Acceptance.** second\n'
        )
        for identity in ('M01', 'M02'):
            state_marker = '[+]' if identity == 'M01' else '[ ]'
            (self.root / f'tabilet/memory-bank/status-{identity}.md').write_text(
                '# Status\n\n| ID | State | Notes |\n|---|---|---|\n'
                f'| A | `[+]` | prerequisite |\n| B | `[{state_marker[1]}]` | Depends on: A |\n'
            )
        state = self.sync(); workspace = state['workspace_id']
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM index_task_dependencies').fetchone()[0], 2)
        readiness = ix.readiness(self.c, workspace, self.root)
        waiting = {item['task']['milestone_id']: item['reason'] for item in readiness['waiting']}
        self.assertIn('milestone dependency requires review: M01', waiting['M02'])
        self.assertNotIn('B', [item['task']['task_key'] for item in readiness['ready'] if item['task']['milestone_id'] == 'M02'])

    def test_milestone_dependency_cycles_require_review(self):
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text(
            '# Milestones\n\n## M01 - First\n\n**Dependencies.** M02\n\n'
            '**Acceptance.** first\n\n## M02 - Second\n\n**Dependencies.** M01\n\n'
            '**Acceptance.** second\n'
        )
        for identity in ('M01', 'M02'):
            (self.root / f'tabilet/memory-bank/status-{identity}.md').write_text(
                '# Status\n\n| ID | State | Notes |\n|---|---|---|\n'
                f'| {identity}-T01 | `[ ]` | pending |\n'
            )
        state = self.sync()
        readiness = ix.readiness(self.c, state['workspace_id'], self.root)
        review = next(item for item in readiness['needs_review']
                      if item['reason'] == 'milestone dependency cycle requires review')
        self.assertEqual(review['milestone_ids'], ['M01', 'M02'])
        self.assertNotIn('recommendations', readiness)

    def test_scoped_cross_milestone_task_cycle_requires_review(self):
        milestone = self.root / 'tabilet/memory-bank/milestone.md'
        milestone.write_text(
            '# Milestones\n\n## M01 - First\n\n**Acceptance.** first\n\n'
            '## M02 - Second\n\n**Acceptance.** second\n'
        )
        (self.root / 'tabilet/memory-bank/status-M01.md').write_text(
            '| ID | State | Notes |\n|---|---|---|\n'
            '| T01 | `[ ]` | Depends on: M02/T01 |\n'
        )
        (self.root / 'tabilet/memory-bank/status-M02.md').write_text(
            '| ID | State | Notes |\n|---|---|---|\n'
            '| T01 | `[ ]` | Depends on: M01/T01 |\n'
        )
        state = self.sync()
        readiness = ix.readiness(self.c, state['workspace_id'], self.root)
        review = next(item for item in readiness['needs_review']
                      if item['reason'] == 'dependency cycle requires review')
        self.assertEqual(review['milestone_ids'], ['M01', 'M02'])
        self.assertNotIn('recommendations', readiness)

    def test_deep_dependency_chain_does_not_use_python_recursion(self):
        total = 1100
        rows = ['# Status\n\n| ID | State | Notes |\n|---|---|---|\n']
        for number in range(total):
            dependency = f' Depends on: T{number + 1:04} ' if number + 1 < total else ' root '
            rows.append(f'| T{number:04} | `[ ]` |{dependency}|\n')
        self.source.write_text(''.join(rows))
        state = self.sync()
        readiness = ix.readiness(self.c, state['workspace_id'], self.root)
        self.assertEqual(len(readiness['waiting']), total - 1)
        self.assertFalse(any('cycle' in item['reason'] for item in readiness['needs_review']))

    def test_retirement_fenced_heading_does_not_change_task_or_relation_locations(self):
        self.source.write_text('| Old attempt | `[-]` | successor: M02 |\n')
        retired=h.retire_fixture(self.root)
        text=retired.read_text()
        # An inner Markdown example includes a fake envelope heading and fence.
        text=text.replace('Example only:', '````text\n## Status record\n```markdown\nfake\n```\n````\nExample only:')
        retired.write_text(text)
        state=self.sync()
        task=self.c.execute('SELECT line FROM index_tasks').fetchone()[0]
        self.assertIn('Old attempt',text.splitlines()[task-1])
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM index_relationships WHERE relation='successor'").fetchone()[0], 0)
        self.assertIn('successor: M02', self.c.execute("SELECT notes FROM index_tasks").fetchone()[0])
        stable=state['generation']
        retired.write_text(text.replace('**Review.** passed','**Review.** failed'))
        with self.assertRaises(a.AuditError):self.sync()
        self.assertEqual(ix.status(self.c,state['workspace_id'])['generation'],stable)

    def test_four_column_status_table_indexes_label_and_notes_correctly(self):
        self.source.write_text(
            '| ID | Task | State | Notes |\n'
            '|---|---|---|---|\n'
            '| M01.1 | Implement core feature | `[+]` | Completed on schedule |\n'
        )
        self.sync()
        row = self.c.execute('SELECT explicit_id, label, state, notes FROM index_tasks').fetchone()
        self.assertEqual(row[0], 'M01.1')
        self.assertEqual(row[1], 'M01.1')
        self.assertEqual(row[2], 'completed')
        self.assertEqual(row[3], 'Completed on schedule')
        self.assertNotIn('`[+]`', row[3])

        self.source.write_text(
            '| ID | Task | State | Notes |\n'
            '|---|---|---|---|\n'
            '| M01.1 | Implement core feature | `[ ]` | Pending execution |\n'
        )
        h.run('git', 'add', '-A', cwd=self.root)
        h.run('git', 'commit', '-qm', 'update status to pending', cwd=self.root)
        import tabilet_horizon as horizon
        proj = horizon._live_projection(h.harness, self.root)
        self.assertEqual(len(proj['rows']), 1)
        self.assertEqual(proj['rows'][0]['task_id'], 'M01.1')
        horizon._mark_in_progress(h.harness, self.root, proj['rows'][0])
        self.assertIn('| M01.1 | Implement core feature | `[~]` | Pending execution |', self.source.read_text())
        self.assertTrue(horizon._release_in_progress_marker(h.harness, self.root, proj['rows'][0]))
        self.assertIn('| M01.1 | Implement core feature | `[ ]` | Pending execution |', self.source.read_text())

