import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from unittest import mock

import test_harness as h

CLI = Path(__file__).resolve().parents[1] / 'harness/tabilet_audit_host.py'
sys.path.insert(0, str(CLI.parent))
import tabilet_audit as audit  # noqa: E402
import tabilet_reflect as reflect  # noqa: E402


class ReflectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = h.make_repo(self.base / 'project')

    def command(self, *arguments, data=None, ok=True):
        env = {k: v for k, v in os.environ.items()
               if k not in ('TABILET_AUDIT_CAPTURE', 'ANTHROPIC_API_KEY', 'GEMINI_API_KEY', 'OPENAI_API_KEY')}
        result = subprocess.run([sys.executable, '-B', str(CLI), *map(str, arguments)],
                                input=json.dumps(data) if data is not None else None,
                                text=True, capture_output=True, env=env, cwd=self.repo)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        return json.loads(result.stdout) if ok else result.stderr

    def record_completed_task(self, run_id='fast', result='completed', enable=True):
        if enable:
            self.command('audit', 'enable', self.repo)
        started = self.command('audit', 'begin', self.repo, 'next', '--run-id', run_id)
        self.command('audit', 'event', data={
            'schema': 'tabilet.audit.event/v1', 'event_id': 'e-' + run_id, 'run_id': run_id,
            'workspace_id': started['workspace_id'], 'operation': 'next', 'event_type': 'task_transition',
            'subject': {'milestone_id': 'M01', 'task_label': 'Implement feature',
                        'old_state': 'pending', 'new_state': 'completed'},
            'details': {'schema': 'tabilet.audit.details/v1', 'capture_source': 'agent', 'fidelity': 'summarized'}})
        self.command('audit', 'finish', run_id, result)

    def write_downstream_project(self):
        memory = self.repo / 'tabilet/memory-bank'
        (memory / 'milestone.md').write_text(
            '# Milestone\n\n## M01 - Delivery\n\nFirst.\n\n## M02 - Search\n\nSEARCH-SPEC run the whole suite.\n\n'
            '## M03 - Billing\n\nBILLING-SPEC unlisted.\n\n## M04 - Docs\n\nDOCS-SPEC done already.\n')
        for ident, state in (('M02', '[ ]'), ('M03', '[ ]'), ('M04', '[+]')):
            (memory / f'status-{ident}.md').write_text(
                '# Status\n\n| Item | State | Notes |\n|---|---|---|\n'
                f'| Build {ident} | {h.marker(state)} | note |\n')
        (memory / 'suggested.txt').write_text(
            'STATUS_ORDER: M01 -> M02 -> M03 -> M04\n\nDOWNSTREAM_IMPACTS:\nM01 -> M02, M04, M09\n\nCOMMIT_POLICY: task\n')

    def test_project_selected_by_flag_or_cwd_without_positional(self):
        self.command('audit', 'enable', self.repo)
        for arguments in (('--project', self.repo, 'reflect', '--dry-run'), ('reflect', '--dry-run')):
            self.assertTrue(self.command(*arguments)['dry_run'])

    def test_check_needs_no_project_data(self):
        result = self.command('reflect', '--check')
        self.assertEqual(result['available'], True)
        self.assertIsInstance(result['backends'], list)
        self.assertEqual(result['min_model_milestone_sec'], 150)

    def test_check_lists_the_backends_reflection_could_use(self):
        with mock.patch.dict(os.environ, {'PATH': '', 'GEMINI_API_KEY': 'k'}, clear=True):
            self.assertEqual(reflect.available_backends(), ['rest:gemini'])
        only = {'PATH': str(self.base / 'bin')}
        self.fake_cli('true\n')
        with mock.patch.dict(os.environ, only, clear=True):
            self.assertEqual(reflect.available_backends(), ['cli:claude'])

    def test_default_proposal_must_be_git_ignored(self):
        self.record_completed_task()
        ignore = self.repo / 'tabilet/.gitignore'
        ignore.write_text('/audit.sqlite3*\n')
        with self.assertRaisesRegex(audit.AuditError, 'not Git-ignored'):
            reflect.reflect_command(str(self.repo), milestone_id='M01')
        self.command('audit', 'enable', self.repo)
        result = reflect.reflect_command(str(self.repo), milestone_id='M01')
        self.assertTrue(Path(result['output_file']).is_file())
        self.assertEqual(h.run('git', 'status', '--porcelain', '--', 'tabilet/memory-bank', cwd=self.repo).stdout, '')

    def test_fast_baseline_matches_completed_tasks(self):
        self.record_completed_task()
        telemetry = self.command('reflect', self.repo, '--dry-run')['telemetry']
        self.assertEqual([r['task_label'] for r in telemetry['contrastive_fast_baselines']], ['Implement feature'])

    def segment(self, name, result, end, *events, start='00:00:00', message=None):
        """Use the interactive recorder, including its subjectless finish event."""
        db = audit.open_database(self.repo / 'tabilet/audit.sqlite3', project_roots=[self.repo])
        try:
            workspace = audit.ensure_workspace(db, self.repo)
            stamp = '2026-01-01T' + start + 'Z'
            audit.start_run(db, workspace, 'goal', run_id=name, started_at=stamp,
                            capture_mode='relevant' if message else 'metadata')
            for i, (kind, subject, details) in enumerate(events):
                audit.append_event(db, {
                    'schema': 'tabilet.audit.event/v1', 'event_id': f'{name}-{i}',
                    'run_id': name, 'workspace_id': workspace, 'operation': 'goal',
                    'event_type': kind, 'recorded_at': stamp, 'subject': subject,
                    'details': {'schema': 'tabilet.audit.details/v1', **details}})
            if message:
                audit.capture_message(db, name, 'user', message, capture_source='agent', fidelity='summarized')
            if result:
                audit.finish_run(db, name, result, completed_at='2026-01-01T' + end + 'Z')
        finally:
            db.close()

    def test_sparse_interactive_runs_survive_generic_finish(self):
        self.command('audit', 'enable', self.repo)
        self.write_downstream_project()
        self.segment('failed', 'failed', '00:00:02',
                     ('task_observed', {'milestone_id': 'M01', 'task_label': 'Build'}, {'summary': 'context only'}))
        check = ('verification_observed', {'milestone_id': 'M01'}, {'command': 'PRIVATE-COMMAND'})
        self.segment('slow', 'completed', '00:02:00.000001', check, check)
        t = self.command('reflect', '--milestone', 'M01', '--dry-run')['telemetry']
        self.assertEqual([x['run_id'] for x in t['friction_runs']], ['slow', 'failed'])
        self.assertEqual(t['friction_runs'][0]['duration_sec'], 120.000001)
        self.assertIsNone(t['friction_runs'][1]['failure_reason'])
        self.assertEqual(t['friction_runs'][1]['task_label'], 'Build')
        self.assertEqual(t['downstream']['gate'], 'open')
        self.assertEqual([m['id'] for m in t['downstream']['milestones']], ['M02'])
        for output in (reflect.build_reflection_prompt(t, self.repo), reflect.generate_heuristic_proposal(t)):
            self.assertNotIn('PRIVATE-COMMAND', output)
            self.assertNotIn('context only', output)
            self.assertIn('120.000001', output)

    def test_short_completion_threshold_and_segments_are_not_retries(self):
        self.command('audit', 'enable', self.repo)
        for name, end in [('boundary', '00:02:00'), ('long', '00:03:20'), ('pause', '00:00:05'),
                          ('resume', '00:00:06')]:
            label = 'same' if name in ('pause', 'resume') else name
            self.segment(name, 'completed', end, ('task_transition', {
                'milestone_id': 'M01', 'task_label': label, 'new_state': 'completed'}, {}))
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual([r['run_id'] for r in t['contrastive_fast_baselines']], ['boundary'])
        self.assertEqual([r['run_id'] for r in t['friction_runs']], ['long'])
        repeated, = t['multi_attempts']
        self.assertEqual((repeated['segment_count'], repeated['attempt_count']), (2, 2))
        for output in (reflect.build_reflection_prompt(t, self.repo), reflect.generate_heuristic_proposal(t)):
            self.assertIn('segments', output)
            self.assertNotRegex(output.lower(), 'attempt_count|1st-attempt|verification passed|retry loops')

    def test_open_run_is_observed_as_of_one_cutoff(self):
        self.command('audit', 'enable', self.repo)
        self.segment('ongoing', None, None, ('task_transition', {'milestone_id': 'M01'}, {}))
        for seconds, gate in [(30, 'closed'), (150, 'open')]:
            cutoff = f'2026-01-01T00:0{seconds // 60}:30Z'
            with mock.patch.object(audit, 'utc_now', return_value=cutoff) as clock:
                t = reflect.extract_telemetry(self.repo, 'M01')
                clock.assert_called_once_with()
            row, = t['friction_runs']
            self.assertEqual(row['duration_sec'], seconds)
            self.assertTrue(row['open'])
            self.assertEqual(row['last_observed_at'], '2026-01-01T00:00:00Z')
            self.assertEqual(t['milestone_wall_sec'], seconds)
            self.assertEqual(t['downstream']['gate'], gate)
            for output in (reflect.build_reflection_prompt(t, self.repo), reflect.generate_heuristic_proposal(t)):
                self.assertIn(cutoff, output)
                self.assertNotRegex(output.lower(), 'ended none|stalled')

    @staticmethod
    def transition(label='Build', state='completed', path=None, milestone='M01'):
        return ('task_transition', {'milestone_id': milestone, 'task_label': label,
                                    'status_path': path, 'new_state': state}, {})

    def test_missing_and_historical_paths_preserve_one_logical_task(self):
        self.command('audit', 'enable', self.repo)
        active = 'tabilet/memory-bank/status-M01.md'
        retired = 'tabilet/docs/history/status-M01.md'
        self.segment('early', 'failed', '00:00:02',
                     ('task_observed', {'milestone_id': 'M01', 'task_label': 'Build'}, {}),
                     self.transition('Test', 'blocked', active))
        self.segment('late', 'completed', '00:00:20', self.transition('Build', path=active),
                     self.transition('Test', path=retired), self.transition('Test', path=active))
        for mid in ('M01', None):
            t = reflect.extract_telemetry(self.repo, mid)
            self.assertEqual(t['contrastive_fast_baselines'], [])
            self.assertEqual([(r['task_label'], r['segment_count']) for r in t['multi_attempts']],
                             [('Build', 2), ('Test', 2)])

    def test_pathless_observation_cannot_justify_merging_related_scopes(self):
        self.command('audit', 'enable', self.repo)
        for i, name in enumerate(('status-M01.md', 'amend-M01-01.md', 'option-M01-01.md')):
            self.segment(f'scope{i}', 'completed', '00:00:09',
                         self.transition(path='tabilet/memory-bank/' + name))
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(len(t['contrastive_fast_baselines']), 3)
        self.assertFalse(t['multi_attempts'])
        self.segment('unresolved', 'completed', '00:00:01', self.transition())
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertFalse(t['contrastive_fast_baselines'])
        self.assertFalse(t['multi_attempts'])
        self.assertEqual(t['downstream']['gate'], 'closed')

    def test_only_last_transition_in_sequence_can_establish_short_completion(self):
        self.command('audit', 'enable', self.repo)
        active = 'tabilet/memory-bank/status-M01.md'
        for state in ('blocked', 'pending', 'in_progress', 'cancelled'):
            self.segment(state, 'completed', '00:00:25', self.transition(state, path=active),
                         self.transition(state, state))
        self.segment('recovered', 'completed', '00:00:25', self.transition('OK', 'blocked'),
                     self.transition('OK', path=active), ('task_observed', {'milestone_id': 'M01'}, {}))
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual([b['task_label'] for b in t['contrastive_fast_baselines']], ['OK'])

    def test_short_baselines_keep_all_tasks_once_per_run_and_mark_shared_time(self):
        self.command('audit', 'enable', self.repo)
        self.segment('both', 'completed', '00:00:30', self.transition('Z'), self.transition('A'))
        self.segment('shared', 'completed', '00:00:10', self.transition('Other'),
                     self.transition('Sibling', milestone='M02'))
        t = reflect.extract_telemetry(self.repo, 'M01')
        row, = t['contrastive_fast_baselines']
        self.assertEqual(row['task_label'], 'A')
        self.assertEqual([item['task_label'] for item in row['tasks']], ['A', 'Z'])
        self.assertFalse(row['shared_run'])
        self.assertEqual(t['population_counts']['contrastive_fast_baselines'], 1)
        self.assertIn('`M01` `A`, `M01` `Z`', reflect.generate_heuristic_proposal(t))
        self.assertIn('"task_label": "Z"', reflect.build_reflection_prompt(t, self.repo))
        combined = reflect.extract_telemetry(self.repo)
        first, second = combined['contrastive_fast_baselines']
        self.assertTrue(first['shared_run'])
        self.assertEqual([item['milestone_id'] for item in first['tasks']], ['M01', 'M02'])
        self.assertEqual(second, row)

    def test_shared_outcome_only_supplies_details_to_the_matching_milestone(self):
        self.command('audit', 'enable', self.repo)
        first = {'milestone_id': 'M01', 'task_label': 'Setup'}
        second = {'milestone_id': 'M02', 'task_label': 'Sibling'}
        self.segment('shared', 'blocked', '00:00:02', ('task_observed', first, {}),
                     ('run_blocked', second, {'reason': 'Missing sibling input', 'exit_code': 3}),
                     ('task_observed', second, {'summary': 'later context'}),
                     message='SIBLING-MESSAGE edit_file')
        t = reflect.extract_telemetry(self.repo, 'M01')
        row, = t['friction_runs']
        self.assertTrue(row['shared_run'])
        self.assertEqual(row['attribution'], 'shared')
        self.assertEqual(row['task_label'], 'Setup')
        self.assertIsNone(row['exit_code'])
        self.assertIsNone(row['failure_reason'])
        self.assertEqual(t['turn_efficiency'], [])
        self.assertEqual(t['capture_mode'], 'metadata-only')
        self.assertEqual(t['downstream']['gate'], 'closed')
        for output in (json.dumps(t), reflect.build_reflection_prompt(t, self.repo),
                       reflect.generate_heuristic_proposal(t)):
            self.assertNotIn('sibling', output.lower())
        t = reflect.extract_telemetry(self.repo, 'M02')
        row, = t['friction_runs']
        self.assertEqual(row['attribution'], 'scoped')
        self.assertEqual(row['failure_reason'], 'Missing sibling input')
        self.assertEqual(row['exit_code'], 3)
        self.assertEqual(t['downstream']['gate'], 'open')
        combined = reflect.extract_telemetry(self.repo)
        self.assertEqual(combined['total_runs_analyzed'], 1)
        row, = combined['friction_runs']
        self.assertEqual(row['terminal_milestone_id'], 'M02')
        self.assertEqual(row['attribution'], 'scoped')
        self.assertEqual(row['failure_reason'], 'Missing sibling input')
        self.assertEqual(combined['downstream']['gate'], 'closed')
        self.assertEqual(combined['downstream']['reasons'], ['run shared ended blocked'])
        self.assertEqual(combined['turn_efficiency'][0]['first_edit_turn'], 1)
        self.assertEqual(combined['bounded_error_traces'], {})

    def test_generic_finish_cannot_supply_shared_exit_code(self):
        self.command('audit', 'enable', self.repo)
        self.segment('shared', 'failed', '00:00:08',
                     ('task_observed', {'milestone_id': 'M02'}, {}),
                     ('run_finished', {'milestone_id': 'M01'}, {'result': 'failed', 'exit_code': 9}))
        for mid in ('M01', 'M02', None):
            row, = reflect.extract_telemetry(self.repo, mid)['friction_runs']
            self.assertEqual(row['attribution'], 'shared')
            self.assertIsNone(row['exit_code'])
            self.assertIsNone(row['failure_reason'])

    def test_shared_runs_do_not_consume_the_message_sample(self):
        self.command('audit', 'enable', self.repo)
        first = ('task_observed', {'milestone_id': 'M01'}, {})
        for i in range(5):
            self.segment(f'shared{i}', 'completed', '00:03:00', first,
                         ('task_observed', {'milestone_id': 'M02'}, {}), message='other edit_file')
        self.segment('single', 'failed', '00:00:01', first, message='own message')
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual([r['run_id'] for r in t['turn_efficiency']], ['single'])
        self.assertEqual(list(t['bounded_error_traces']), ['single'])
        self.assertEqual(t['bounded_error_traces']['single'][0]['snippet'], 'own message')

    def test_report_keeps_multiline_values_in_one_table_cell(self):
        self.command('audit', 'enable', self.repo)
        self.segment('broken', 'failed', '00:00:01',
                     ('run_failed', {'milestone_id': 'M01', 'task_label': 'A|B'},
                      {'reason': 'first\r\nsecond | last'}))
        t = reflect.extract_telemetry(self.repo, 'M01')
        report = reflect.generate_heuristic_proposal(t)
        line, = [line for line in report.splitlines() if line.startswith('| `broken`')]
        self.assertIn(r'A\|B', line)
        self.assertIn(r'first second \| last', line)
        self.assertEqual(t['friction_runs'][0]['failure_reason'], 'first\r\nsecond | last')

    def test_unassigned_failure_and_conflicting_terminal_are_not_scoped_failures(self):
        self.command('audit', 'enable', self.repo)
        one = ('task_observed', {'milestone_id': 'M01'}, {})
        two = ('task_observed', {'milestone_id': 'M02'}, {})
        self.segment('shared', 'failed', '00:00:02', one, two, ('run_failed', {}, {'reason': 'unassigned'}))
        self.segment('conflict', 'completed', '00:00:01', one, ('run_failed', {}, {'reason': 'conflict'}))
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual([row['attribution'] for row in t['friction_runs']], ['shared', 'uncertain'])
        self.assertTrue(all(row['failure_reason'] is None for row in t['friction_runs']))
        self.assertEqual(t['downstream']['gate'], 'closed')

    def test_display_limit_does_not_hide_the_only_significant_run(self):
        self.command('audit', 'enable', self.repo)
        self.write_downstream_project()
        observation = ('task_observed', {'milestone_id': 'M01'}, {})
        for i in reversed(range(11)):
            self.segment(f'run{i:02}', ('cancelled', 'interrupted', 'unknown')[i % 3], '00:00:10', observation)
        self.assertEqual(reflect.extract_telemetry(self.repo, 'M01')['downstream']['gate'], 'closed')
        self.segment('signal', 'blocked', '00:00:00', observation)
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual([row['run_id'] for row in t['friction_runs']], ['signal'] + [f'run{i:02}' for i in range(9)])
        self.assertEqual(t['population_counts']['friction_runs'], 12)
        self.assertEqual(t['downstream']['reasons'], ['run signal ended blocked'])
        self.assertIn('10 of 12', reflect.build_reflection_prompt(t, self.repo))
        self.assertIn('"run_id": "signal"', reflect.build_reflection_prompt(t, self.repo).split('C. Task labels')[0])
        self.assertIn('| `signal` |', reflect.generate_heuristic_proposal(t))
        self.assertIn('5 of 12', reflect.generate_heuristic_proposal(t))
        self.assertEqual([m['id'] for m in t['downstream']['milestones']], ['M02'])

    def test_only_distinct_runs_in_the_same_task_scope_count_as_segments(self):
        self.command('audit', 'enable', self.repo)

        def check(mid, path):
            return ('verification_observed', {'task_label': 'Check', 'milestone_id': mid, 'status_path': path},
                    {'duration_seconds': 1})

        event = check('M01', 'status-M01.md')
        self.segment('first', 'failed', '00:00:00', event, event)
        self.segment('child', 'completed', '00:00:01', check('M01', 'amend-M01-01.md'))
        self.segment('other', 'completed', '00:00:01', check('M02', 'status-M02.md'))
        self.assertEqual(reflect.extract_telemetry(self.repo)['multi_attempts'], [])
        self.segment('second', 'failed', '00:00:02', event)
        t = reflect.extract_telemetry(self.repo)
        row, = t['multi_attempts']
        self.assertEqual((row['status_path'], row['segment_count']), ('status-M01.md', 2))
        self.assertEqual(row['observed_outcomes'], 'failed')
        self.assertNotIn('verification passed', reflect.generate_heuristic_proposal(t))
        self.assertEqual(t['verification_timing']['events'], 5)

    def test_resuming_a_task_opens_lookup_without_claiming_retry_or_success(self):
        self.command('audit', 'enable', self.repo)
        self.write_downstream_project()
        task = ('task_observed', {'milestone_id': 'M01', 'task_label': 'Review'}, {})
        self.segment('first', 'completed', '00:00:20', task, task)
        self.assertEqual(reflect.extract_telemetry(self.repo, 'M01')['downstream']['gate'], 'closed')
        self.segment('next', 'completed', '00:00:50', task, start='00:00:40')
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(t['downstream']['gate'], 'open')
        self.assertEqual(t['downstream']['reasons'], ['task label `Review` observed in 2 segments'])
        self.assertEqual(t['verification_timing']['events'], 0)
        self.assertFalse(t['friction_runs'])
        self.assertFalse(t['contrastive_fast_baselines'])

    def test_interruption_needs_independent_slow_evidence_for_lookup(self):
        self.command('audit', 'enable', self.repo)
        event = ('verification_observed', {'milestone_id': 'M01'}, {})
        self.segment('short', 'interrupted', '00:02:00', event)
        self.assertEqual(reflect.extract_telemetry(self.repo, 'M01')['downstream']['gate'], 'closed')
        self.segment('long', 'interrupted', '00:02:00.000001', event)
        t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(t['downstream']['gate'], 'open')
        self.assertEqual(t['downstream']['reasons'], ['run long covered 120.000001s (over 120s)'])

    def test_snapshot_survives_concurrent_finish_and_next_report_sees_close(self):
        self.command('audit', 'enable', self.repo)
        self.segment('active', None, None, ('task_observed', {'milestone_id': 'M01'}, {}))
        writer = audit.open_database(self.repo / 'tabilet/audit.sqlite3', project_roots=[self.repo])
        self.addCleanup(writer.close)

        def close_after_snapshot():
            audit.finish_run(writer, 'active', 'completed', completed_at='2026-01-01T00:00:40Z')
            return '2026-01-01T00:00:20Z'

        with mock.patch.object(audit, 'utc_now', side_effect=close_after_snapshot):
            t = reflect.extract_telemetry(self.repo, 'M01')
        self.assertTrue(t['friction_runs'][0]['open'])
        self.assertEqual(t['milestone_wall_sec'], 20)
        after = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(after['friction_runs'], [])
        self.assertEqual(after['milestone_wall_sec'], 40)

    def test_missing_result_and_bad_timing_are_not_accepted_as_short_completions(self):
        self.command('audit', 'enable', self.repo)
        event = ('task_transition', {'milestone_id': 'M01', 'task_label': 'Done', 'new_state': 'completed'}, {})
        self.segment('backwards', 'failed', '00:00:01', event, start='00:00:03')
        self.segment('missing', None, None, ('task_observed', {'milestone_id': 'M01'}, {}))
        writer = audit.open_database(self.repo / 'tabilet/audit.sqlite3', project_roots=[self.repo])
        self.addCleanup(writer.close)
        with writer:
            # Simulate an external writer supplying only the closing timestamp.
            writer.execute("UPDATE runs SET completed_at='2026-01-01T00:00:05Z' WHERE run_id='missing'")
        t = reflect.extract_telemetry(self.repo, 'M01')
        backwards, missing = t['friction_runs']
        self.assertEqual(backwards['run_id'], 'backwards')  # A known failure precedes an unknown outcome.
        self.assertEqual(missing['result'], 'unknown')
        self.assertFalse(missing['open'])
        self.assertIsNone(backwards['duration_sec'])
        self.assertEqual(t['downstream']['reasons'], ['run backwards ended failed'])
        self.assertEqual(t['timed_runs'], 1)
        self.assertFalse(t['contrastive_fast_baselines'])

    def test_linked_worktree_reads_its_own_memory_bank_and_shares_the_database(self):
        subprocess.run(['git', 'worktree', 'add', '-q', str(self.base / 'lease'), '-b', 'lease'],
                       cwd=self.repo, check=True)
        root, database = reflect.resolve_project_db(self.base / 'lease')
        self.assertEqual(root, (self.base / 'lease').resolve())
        self.assertEqual(database, audit.default_database_path(project_root=self.repo))

    def test_output_paths_are_contained(self):
        self.record_completed_task()
        self.assertIn('inside the project', self.command('reflect', self.repo, '--output', '../escape.md', ok=False))
        self.assertIn('--output is required', self.command('reflect', self.repo, '--format', 'trajectories', ok=False))
        tracked = 'tabilet/memory-bank/trajectories.json'
        self.assertIn('Git-ignored', self.command('reflect', self.repo, '--format', 'trajectories',
                                                   '--output', tracked, ok=False))
        outside = self.base / 'out' / 'trajectories.json'
        self.command('reflect', self.repo, '--format', 'trajectories', '--output', outside)
        self.assertTrue(outside.is_file())

    def test_no_backend_report_is_labelled_and_proposes_no_edits(self):
        self.record_completed_task()
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch('shutil.which', return_value=None):
            proposal, source = reflect.invoke_improver_llm(
                reflect.extract_telemetry(self.repo), self.repo)
        self.assertEqual(source, 'heuristic')
        self.assertIn('No model analysed', proposal)
        self.assertNotIn('--timeout', proposal)

    def test_configured_backend_failure_is_an_error_not_a_template(self):
        self.record_completed_task()
        telemetry = reflect.extract_telemetry(self.repo)
        error = urllib.error.HTTPError('https://api.anthropic.com', 404, 'not found', {}, None)
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'secret-key'}, clear=True), \
                mock.patch('shutil.which', return_value=None), \
                mock.patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaises(audit.AuditError) as raised:
                reflect.invoke_improver_llm(telemetry, self.repo)
        self.assertIn('HTTP 404', str(raised.exception))
        self.assertNotIn('secret-key', str(raised.exception))

    def test_non_object_backend_reply_is_a_controlled_failure(self):
        # A proxy may answer with `[]`, `null` or a string. That must stay an
        # AuditError so closure bypasses reflection instead of crashing.
        for backend, key in (('claude', 'ANTHROPIC_API_KEY'), ('gemini', 'GEMINI_API_KEY'),
                             ('openai', 'OPENAI_API_KEY')):
            for reply in ([], None, 'text', 3):
                with self.subTest(backend=backend, reply=reply):
                    resp = mock.MagicMock()
                    resp.__enter__.return_value = resp
                    resp.read.return_value = json.dumps(reply).encode()
                    with mock.patch.dict(os.environ, {key: 'fake'}, clear=True), \
                            mock.patch.object(reflect, 'build_reflection_prompt', return_value='prompt'), \
                            mock.patch('shutil.which', return_value=None), \
                            mock.patch('urllib.request.urlopen', return_value=resp):
                        with self.assertRaises(audit.AuditError) as raised:
                            reflect.invoke_improver_llm({}, self.repo, backend=backend)
                    self.assertIn('ValueError', str(raised.exception))

    def test_gemini_key_travels_in_a_header_not_the_url(self):
        captured = []

        def fake(request, timeout=None):
            captured.append(request)
            raise urllib.error.URLError('stop')
        with mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'secret-key'}, clear=True), \
                mock.patch('urllib.request.urlopen', side_effect=fake):
            with self.assertRaises(urllib.error.URLError):
                reflect._call_rest_fallback('prompt', 'gemini')
        self.assertNotIn('secret-key', captured[0].full_url)
        self.assertEqual(captured[0].get_header('X-goog-api-key'), 'secret-key')

    def test_downstream_ids_come_from_impacts_then_strict_order(self):
        self.write_downstream_project()
        self.assertEqual(reflect.suggested_downstream(self.repo, 'M01'), ['M02', 'M04', 'M09'])
        (self.repo / 'tabilet/memory-bank/suggested.txt').write_text(
            'STATUS_ORDER: M01 -> M02? -> M03 -> M04 -> M05\n')
        self.assertEqual(reflect.suggested_downstream(self.repo, 'M01'), ['M02', 'M03', 'M04'])
        self.assertEqual(reflect.suggested_downstream(self.repo, None), [])

    def test_inline_downstream_impacts_are_honoured(self):
        suggested = self.repo / 'tabilet/memory-bank/suggested.txt'
        suggested.write_text('STATUS_ORDER: M01 -> M02 -> M03\n\nDOWNSTREAM_IMPACTS: none\n\nCOMMIT_POLICY: task\n')
        self.assertEqual(reflect.suggested_downstream(self.repo, 'M01'), [])
        suggested.write_text('STATUS_ORDER: M01 -> M02 -> M03\n\nDOWNSTREAM_IMPACTS: M01 -> M03\n\nCOMMIT_POLICY: task\n')
        self.assertEqual(reflect.suggested_downstream(self.repo, 'M01'), ['M03'])

    def test_quiet_milestone_feeds_nothing_downstream(self):
        self.write_downstream_project()
        self.record_completed_task()
        telemetry = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(telemetry['downstream']['gate'], 'closed')
        self.assertEqual(telemetry['downstream']['milestones'], [])
        prompt = reflect.build_reflection_prompt(telemetry, self.repo)
        self.assertIn('closed (no significant finding', prompt)
        self.assertNotIn('SEARCH-SPEC', prompt)

    def test_significant_finding_feeds_only_listed_live_milestones(self):
        self.write_downstream_project()
        self.record_completed_task('first', 'failed')
        self.record_completed_task('second', 'completed', enable=False)
        telemetry = reflect.extract_telemetry(self.repo, 'M01')
        down = telemetry['downstream']
        self.assertEqual(down['gate'], 'open')
        self.assertEqual([m['id'] for m in down['milestones']], ['M02'])
        self.assertEqual({m['id']: m['reason'] for m in down['skipped']},
                         {'M04': 'no pending or in-progress rows', 'M09': 'no active status file (missing or retired)'})
        prompt = reflect.build_reflection_prompt(telemetry, self.repo)
        self.assertIn('SEARCH-SPEC', prompt)
        self.assertNotIn('BILLING-SPEC', prompt)
        self.assertNotIn('DOCS-SPEC', prompt)
        self.assertIn('No downstream changes.', prompt)

    def test_failed_run_with_an_unattributed_terminal_event_still_counts_for_its_milestone(self):
        self.command('audit', 'enable', self.repo)
        started = self.command('audit', 'begin', self.repo, 'next', '--run-id', 'broken')
        for index, (event_type, subject) in enumerate((
                ('task_observed', {'milestone_id': 'M01', 'task_label': 'Implement feature', 'old_state': 'in_progress'}),
                ('run_failed', {}))):
            self.command('audit', 'event', data={
                'schema': 'tabilet.audit.event/v1', 'event_id': f'broken-{index}', 'run_id': 'broken',
                'workspace_id': started['workspace_id'], 'operation': 'next', 'event_type': event_type,
                'subject': subject, 'details': {'schema': 'tabilet.audit.details/v1', 'capture_source': 'agent',
                            'fidelity': 'summarized', 'reason': 'model made no commit'}})
        self.command('audit', 'finish', 'broken', 'failed')
        telemetry = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual([(r['run_id'], r['task_label']) for r in telemetry['friction_runs']], [('broken', 'Implement feature')])
        self.assertEqual(telemetry['downstream']['reasons'], ['run broken ended failed'])
        self.assertEqual(reflect.extract_telemetry(self.repo, 'M02')['friction_runs'], [])

    def test_no_milestone_means_no_downstream_feeding(self):
        self.write_downstream_project()
        self.record_completed_task('first', 'failed')
        telemetry = reflect.extract_telemetry(self.repo)
        self.assertEqual(telemetry['downstream']['gate'], 'closed')
        self.assertEqual(telemetry['downstream']['milestones'], [])

    def test_model_budget_is_a_capped_share_of_milestone_time(self):
        self.assertEqual(reflect.model_budget_sec(1000, 10), 100)
        self.assertEqual(reflect.model_budget_sec(5000, 10), reflect.MODEL_TIMEOUT_CAP_SEC)
        self.assertEqual(reflect.model_budget_sec(0, 10), 0)

    def timing_run(self, start, end, *observations, milestone='M01'):
        db = audit.open_database(self.repo / 'tabilet/audit.sqlite3', project_roots=[self.repo])
        try:
            workspace = audit.ensure_workspace(db, self.repo)
            run = audit.start_run(db, workspace, 'next', started_at='2026-01-01T' + start + 'Z')
            for i, details in enumerate(observations):
                audit.append_event(db, {
                    'schema': 'tabilet.audit.event/v1', 'event_id': f'{run}-{i}', 'workspace_id': workspace,
                    'run_id': run, 'operation': 'next', 'event_type': 'verification_observed',
                    'recorded_at': '2026-01-01T' + start + 'Z', 'subject': {'milestone_id': milestone},
                    'details': {'schema': 'tabilet.audit.details/v1', 'capture_source': 'agent',
                                'fidelity': 'summarized', **details}})
            if end:
                audit.finish_run(db, run, 'completed', completed_at='2026-01-01T' + end + 'Z')
        finally:
            db.close()

    def test_overlapping_runs_cannot_fund_a_model_call(self):
        self.command('audit', 'enable', self.repo)
        # A nested run must not shrink the running endpoint. Count neither gaps
        # nor the second event for the first run as additional wall time.
        self.timing_run('00:00:00', '00:01:30', {}, {})
        self.timing_run('00:00:00.500000', '00:00:15', {})
        self.timing_run('00:01:00', '00:02:00', {})
        self.timing_run('00:03:00', '00:03:20.250000', {})
        self.timing_run('00:02:00', '00:03:00', {}, milestone='M02')
        telemetry = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(telemetry['total_runs_analyzed'], 4)
        self.assertEqual(telemetry['timed_runs'], 4)
        self.assertEqual(telemetry['milestone_wall_sec'], 140.25)
        self.assertEqual(reflect.extract_telemetry(self.repo)['milestone_wall_sec'], 200.25)
        with mock.patch.object(reflect, 'invoke_improver_llm', side_effect=AssertionError('model called')):
            result = reflect.reflect_command(str(self.repo), milestone_id='M01')
        self.assertEqual(result['proposal_source'], 'heuristic')

    def test_open_runs_share_one_cutoff_and_reversed_intervals_do_not_subtract(self):
        self.command('audit', 'enable', self.repo)
        self.timing_run('00:00:00.500000', None, {})
        self.timing_run('00:00:08', None, {})
        self.timing_run('00:00:06', '00:00:04', {})
        with mock.patch.object(audit, 'utc_now', return_value='2026-01-01T00:00:10Z'):
            telemetry = reflect.extract_telemetry(self.repo)
        self.assertEqual(telemetry['milestone_wall_sec'], 9.5)
        self.assertEqual(telemetry['timed_runs'], 2)
        self.assertIn('2 of 3 runs timed', reflect.timing_summary(telemetry))

    def test_unusable_run_times_are_unknown_but_a_valid_instant_is_zero(self):
        self.command('audit', 'enable', self.repo)
        self.timing_run('00:00:00', None, {})
        # Simulate an external writer bypassing the recorder's UTC Z validation.
        db = audit.open_database(self.repo / 'tabilet/audit.sqlite3', project_roots=[self.repo])
        try:
            with db:
                db.execute("UPDATE runs SET result='completed', completed_at='2026-01-01T01:00:00+00:00'")
        finally:
            db.close()
        self.timing_run('00:00:10', '00:00:09', {})
        unknown = reflect.extract_telemetry(self.repo)
        self.assertEqual(unknown['total_runs_analyzed'], 2)
        self.assertEqual(unknown['milestone_wall_sec'], 0)
        self.assertEqual(unknown['timed_runs'], 0)
        for report in (reflect.build_reflection_prompt(unknown, self.repo),
                       reflect.generate_heuristic_proposal(unknown)):
            self.assertIn('wall time is unknown', report)
        self.timing_run('00:00:05', '00:00:05', {})
        zero = reflect.extract_telemetry(self.repo)
        self.assertEqual(zero['timed_runs'], 1)
        self.assertIn('wall time is 0.0s', reflect.timing_summary(zero))

    def test_verification_rounding_and_overflow_preserve_observation_counts(self):
        self.command('audit', 'enable', self.repo)
        self.timing_run('00:00:00', '00:00:01', {'duration_sec': 0.1}, {'duration_seconds': 0.2})
        self.timing_run('00:00:02', '00:00:03', {'duration_sec': 1e308}, {'duration_sec': 1e308},
                        {'duration_sec': 1}, milestone='M02')
        small = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(small['verification_timing']['reported_duration_sum_sec'], 0.3)
        self.assertIn('0.3s across 2 of 2', reflect.timing_summary(small))
        large = reflect.extract_telemetry(self.repo, 'M02')
        self.assertEqual(large['verification_timing'],
                         {'events': 3, 'timed_events': 3, 'reported_duration_sum_sec': None})
        self.assertIn('unknown (overflow)', reflect.timing_summary(large))
        self.assertEqual(large['milestone_wall_sec'], 1)

    def test_observed_verification_time_is_scoped_and_separate_from_wall_time(self):
        self.command('audit', 'enable', self.repo)
        self.timing_run('00:00:00', '00:00:10',
                        {'duration_sec': 8, 'command': 'private-command'},
                        {'duration_seconds': 4.5}, {'duration_sec': 0, 'duration_seconds': 0},
                        {'duration_sec': 7, 'duration_seconds': 3}, {'duration_sec': True},
                        {'duration_sec': -1}, {'duration_sec': '5'}, {'summary': 'took 99 seconds'})
        self.timing_run('00:00:02', '00:00:07', {'duration_seconds': 110}, milestone='M02')
        telemetry = self.command('reflect', self.repo, '--milestone', 'M01', '--dry-run')['telemetry']
        self.assertEqual(telemetry['milestone_wall_sec'], 10)
        self.assertEqual(telemetry['verification_timing'],
                         {'events': 8, 'timed_events': 3, 'reported_duration_sum_sec': 12.5})
        for report in (reflect.build_reflection_prompt(telemetry, self.repo),
                       reflect.generate_heuristic_proposal(telemetry)):
            self.assertIn('12.5s across 3 of 8', report)
            self.assertNotIn('private-command', report)
        self.assertEqual(reflect.extract_telemetry(self.repo)['verification_timing']
                         ['reported_duration_sum_sec'], 122.5)

    def test_missing_timing_does_not_imply_zero_cost(self):
        self.command('audit', 'enable', self.repo)
        self.timing_run('00:00:00', '00:00:02', {'result': 'PASS'})
        for milestone, count in [('M01', 1), ('M02', 0)]:
            telemetry = reflect.extract_telemetry(self.repo, milestone)
            self.assertEqual(telemetry['verification_timing'],
                             {'events': count, 'timed_events': 0, 'reported_duration_sum_sec': None})
            self.assertIn('durations total unknown', reflect.timing_summary(telemetry))
        self.assertIn('wall time is unknown', reflect.timing_summary(telemetry))

    def test_short_milestone_skips_the_model_entirely(self):
        self.record_completed_task()
        with mock.patch.object(reflect, 'invoke_improver_llm', side_effect=AssertionError('model called')):
            result = reflect.reflect_command(str(self.repo), milestone_id='M01')
        self.assertEqual(result['proposal_source'], 'heuristic')
        self.assertIn('model skipped', result['budget_note'])
        self.assertTrue(Path(result['output_file']).is_file())

    def test_budget_overrun_degrades_to_the_model_free_report(self):
        self.record_completed_task()
        with mock.patch.object(reflect, 'model_budget_sec', return_value=60), \
                mock.patch.object(reflect, 'invoke_improver_llm', side_effect=reflect.BudgetExceeded('slow')):
            result = reflect.reflect_command(str(self.repo), milestone_id='M01')
        self.assertEqual(result['proposal_source'], 'heuristic')
        self.assertIn('slow', result['budget_note'])

    def fake_cli(self, body):
        bin_dir = self.base / 'bin'
        bin_dir.mkdir(exist_ok=True)
        script = bin_dir / 'claude'
        script.write_text('#!/bin/sh\n' + body)
        script.chmod(0o755)
        return {'PATH': f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}

    def test_backend_timeouts_count_as_budget_not_failure(self):
        self.record_completed_task()
        telemetry = reflect.extract_telemetry(self.repo)
        # The CLI leaves a helper holding the output pipe open; the whole group must die on time.
        env = self.fake_cli('sleep 30 &\nsleep 30\n')
        started = time.monotonic()
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(reflect.BudgetExceeded):
                reflect.invoke_improver_llm(telemetry, self.repo, backend='claude', timeout_sec=1)
        self.assertLess(time.monotonic() - started, 10)

    def test_cli_backend_runs_outside_the_project(self):
        self.record_completed_task()
        telemetry = reflect.extract_telemetry(self.repo)
        with mock.patch.dict(os.environ, self.fake_cli('cat >/dev/null\npwd\n'), clear=True):
            text, source = reflect.invoke_improver_llm(telemetry, self.repo, backend='claude', timeout_sec=10)
        self.assertEqual(source, 'cli:claude')
        self.assertNotEqual(Path(text).resolve(), self.repo.resolve())
        self.assertFalse(Path(text).exists(), 'the scratch directory is removed afterwards')

    def test_probes_are_opt_in_and_never_use_a_shell(self):
        marker = self.repo / 'pwned'
        proposal = (f"```probe-commands\npython3 -m unittest --help\ntouch {marker}; echo hi\nrm -rf x\n"
                    f"sh -c 'touch {marker}'\nenv touch {marker}\nfind . -name x -delete\n```\n")
        off = reflect.probe_proposed_commands(proposal, self.repo)
        self.assertEqual({r['status'] for r in off}, {'SKIPPED'})
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual({r['status'] for r in reflect.probe_proposed_commands(proposal, self.repo, enabled=True)},
                             {'SKIPPED'})
        with mock.patch.dict(os.environ, {'ALLOW_UNSANDBOXED_SHELL': '1'}):
            on = reflect.probe_proposed_commands(proposal, self.repo, enabled=True)
        self.assertEqual([r['status'] for r in on], ['PASSED', 'SKIPPED', 'SKIPPED', 'SKIPPED', 'SKIPPED', 'SKIPPED'])
        self.assertFalse(marker.exists())

    def test_probe_timeout_kills_the_process_group(self):
        (self.repo / 'test_slow.py').write_text('import time\nimport unittest\n\n\nclass Slow(unittest.TestCase):\n'
                                                '    def test_sleep(self):\n        time.sleep(30)\n')
        proposal = "```probe-commands\npython3 -m unittest test_slow\n```\n"
        with mock.patch.dict(os.environ, {'ALLOW_UNSANDBOXED_SHELL': '1'}):
            result = reflect.probe_proposed_commands(proposal, self.repo, timeout_sec=1, enabled=True)
        self.assertEqual(result[0]['status'], 'TIMEOUT')

    def test_captured_message_content_extracted_in_telemetry_and_trajectories(self):
        self.command('audit', 'enable', self.repo)
        started = self.command('audit', 'begin', self.repo, 'next', '--run-id', 'friction-run', '--capture', 'relevant')
        self.command('audit', 'event', data={
            'schema': 'tabilet.audit.event/v1', 'event_id': 'e-friction', 'run_id': 'friction-run',
            'workspace_id': started['workspace_id'], 'operation': 'next', 'event_type': 'task_transition',
            'subject': {'milestone_id': 'M01', 'task_label': 'Implement feature',
                        'old_state': 'pending', 'new_state': 'in_progress'},
            'details': {'schema': 'tabilet.audit.details/v1', 'capture_source': 'agent', 'fidelity': 'summarized'}})
        self.command('audit', 'message', data={
            'run_id': 'friction-run', 'role': 'user', 'text': 'Please fix the bug in parser.py',
            'capture_source': 'agent', 'fidelity': 'summarized'})
        self.command('audit', 'message', data={
            'run_id': 'friction-run', 'role': 'assistant', 'text': 'I will edit_file src/parser.py now.',
            'capture_source': 'agent', 'fidelity': 'summarized'})
        self.command('audit', 'message', data={
            'run_id': 'friction-run', 'role': 'assistant', 'text': 'Error: ModuleNotFoundError: No module named foo',
            'capture_source': 'agent', 'fidelity': 'summarized'})
        self.command('audit', 'finish', 'friction-run', 'failed')

        telemetry = reflect.extract_telemetry(self.repo, 'M01')
        self.assertEqual(len(telemetry['turn_efficiency']), 1)
        self.assertEqual(telemetry['turn_efficiency'][0]['first_edit_turn'], 2)
        self.assertEqual(telemetry['turn_efficiency'][0]['total_turns'], 3)
        self.assertIn('friction-run', telemetry['bounded_error_traces'])
        traces = telemetry['bounded_error_traces']['friction-run']
        self.assertEqual(len(traces), 3)
        self.assertIn('ModuleNotFoundError', traces[-1]['snippet'])

        trajectories = reflect.export_trajectories(self.repo, 'M01')
        self.assertEqual(len(trajectories['tasks']), 1)
        turns = trajectories['tasks'][0]['turns']
        self.assertEqual(len(turns), 3)
        self.assertEqual(turns[0]['text'], 'Please fix the bug in parser.py')
        self.assertIn('edit_file', turns[1]['text'])
        self.assertIn('ModuleNotFoundError', turns[2]['text'])

    def test_rest_fallback_with_custom_api_base_and_usage(self):
        self.record_completed_task()
        fake_response = {
            "choices": [{"message": {"content": "## Proposed\nSome proposal"}}],
            "usage": {"prompt_tokens": 150, "completion_tokens": 42}
        }
        mock_resp = mock.MagicMock()
        mock_resp.read.return_value = json.dumps(fake_response).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp

        recorded_req = []

        def fake_urlopen(req, timeout=120):
            recorded_req.append(req)
            return mock_resp

        with mock.patch.dict(os.environ, {
            "OPENAI_API_KEY": "test-key",
            "TABILET_REFLECT_API_BASE": "http://custom-proxy.local/v1"
        }, clear=True), mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = reflect.invoke_improver_llm(
                reflect.extract_telemetry(self.repo), self.repo, backend="openai"
            )
            self.assertEqual(res.source, "rest:openai")
            self.assertEqual(res[1], "rest:openai")
            self.assertEqual(res.text, "## Proposed\nSome proposal")
            self.assertEqual(res[0], "## Proposed\nSome proposal")
            self.assertEqual(res.usage, {"input_total": 150, "output": 42})
            self.assertEqual(len(recorded_req), 1)
            self.assertEqual(recorded_req[0].full_url, "http://custom-proxy.local/v1/chat/completions")

    def test_optional_usage_never_discards_a_valid_rest_proposal(self):
        cases = (
            ('openai', 'OPENAI_API_KEY', 'usage',
             {'choices': [{'message': {'content': 'valid proposal'}}]},
             {'prompt_tokens': 12, 'completion_tokens': 3}),
            ('claude', 'ANTHROPIC_API_KEY', 'usage',
             {'content': [{'text': 'valid proposal'}]},
             {'input_tokens': 12, 'output_tokens': 3}),
            ('gemini', 'GEMINI_API_KEY', 'usageMetadata',
             {'candidates': [{'content': {'parts': [{'text': 'valid proposal'}]}}]},
             {'promptTokenCount': 12, 'candidatesTokenCount': 3}),
        )
        for backend, key, field, body, valid in cases:
            for kind, usage in [('absent', None), ('null', None), ('list', []),
                                ('text', 'unknown'), ('valid', valid),
                                ('invalid counts', {k: -1 for k in valid})]:
                with self.subTest(backend=backend, usage=kind):
                    response = dict(body)
                    if kind != 'absent':
                        response[field] = usage
                    resp = mock.MagicMock()
                    resp.__enter__.return_value = resp
                    resp.read.return_value = json.dumps(response).encode()
                    with mock.patch.dict(os.environ, {key: 'fake'}, clear=True), \
                         mock.patch.object(reflect, 'build_reflection_prompt', return_value='prompt'), \
                         mock.patch('shutil.which', return_value=None), \
                         mock.patch('urllib.request.urlopen', return_value=resp):
                        result = reflect.invoke_improver_llm({}, self.repo, backend=backend)
                    self.assertEqual(result.text, 'valid proposal')
                    self.assertEqual(result.usage, {'input_total': 12, 'output': 3} if kind == 'valid'
                                     else {'input_total': None, 'output': None})

    def test_rest_fallback_ignores_custom_api_base_when_auto(self):
        self.record_completed_task()
        fake_response = {
            "content": [{"type": "text", "text": "## Proposed\nClaude proposal"}],
            "usage": {"input_tokens": 100, "output_tokens": 50}
        }
        mock_resp = mock.MagicMock()
        mock_resp.read.return_value = json.dumps(fake_response).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp

        recorded_req = []

        def fake_urlopen(req, timeout=120):
            recorded_req.append(req)
            return mock_resp

        with mock.patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "test-key",
            "TABILET_REFLECT_API_BASE": "http://custom-proxy.local/v1"
        }, clear=True), mock.patch("shutil.which", return_value=None), mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = reflect.invoke_improver_llm(
                reflect.extract_telemetry(self.repo), self.repo, backend="auto"
            )
            self.assertEqual(res.source, "rest:claude")
            self.assertEqual(res.usage, {"input_total": 100, "output": 50})
            self.assertEqual(len(recorded_req), 1)
            self.assertEqual(recorded_req[0].full_url, "https://api.anthropic.com/v1/messages")


if __name__ == '__main__':
    unittest.main()
