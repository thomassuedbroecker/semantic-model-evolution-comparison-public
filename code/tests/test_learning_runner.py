# SPDX-License-Identifier: Apache-2.0
"""Tutorial selection, stale input, failure and review delegation."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('learning_runner', Path(__file__).resolve().parents[1]/'automations/learning-runner.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
from common.adapter import StaleParent
from common.migration import ReviewRequired


class LearningRunnerTests(unittest.TestCase):
    def test_explicit_state_selection(self):
        states = runner.snapshots()
        self.assertEqual(runner.select_state('S1', states), states['S1'].manifest.state_id)
        self.assertEqual(runner.select_state('missing', states), 'missing')
        self.assertIsNone(runner.select_state('S-empty', states))

    def test_stale_parent_and_skipped_lab_reject_before_planning(self):
        states = runner.snapshots()
        adapter = Mock(active_state=states['S0'].manifest.state_id)
        with self.assertRaises(StaleParent):
            runner.apply_state(adapter, 'S1', None, states)
        with self.assertRaises(StaleParent):
            runner.apply_state(adapter, 'S3', adapter.active_state, states)
        adapter.plan_change.assert_not_called()

    def test_review_rejection_propagates(self):
        states = runner.snapshots()
        adapter = Mock()
        adapter.migrate.side_effect = ReviewRequired('not approved')
        with self.assertRaises(ReviewRequired):
            runner.apply_state(adapter, 'S4', states['S3'].manifest.state_id, states)
        request = adapter.migrate.call_args.args[0]
        self.assertEqual(request.review_record, 'rename-review')
        self.assertEqual(request.expected_parent, states['S3'].manifest.state_id)
        adapter.commit.assert_not_called()

    def test_reader_review_dir_is_used_and_restored(self):
        states = runner.snapshots()
        project_dir = runner.migration.PLAN_DIR
        with tempfile.TemporaryDirectory() as directory:
            reviews = Path(directory)/'reviews'
            reviews.mkdir()
            (reviews/'rename-review.json').write_text(json.dumps({
                'plan_id': 'major-'+'0'*64, 'expected_parent': states['S3'].manifest.state_id,
                'target_ontology_revision': 't', 'transformation_revision': 'x'}))
            seen = {}
            adapter = Mock()
            adapter.migrate.side_effect = lambda request, expected: seen.update(
                plan_dir=runner.migration.PLAN_DIR, plan_id=request.plan_id) or 'S4-id'
            self.assertEqual(runner.apply_state(adapter, 'S4', states['S3'].manifest.state_id, states, directory), 'S4-id')
            self.assertEqual(seen, {'plan_dir': Path(directory), 'plan_id': 'major-'+'0'*64})
        self.assertEqual(runner.migration.PLAN_DIR, project_dir)

    def test_inspection_failure_propagates(self):
        adapter = Mock()
        adapter.snapshot.side_effect = KeyError('unknown state')
        with self.assertRaises(KeyError):
            runner.inspect_state(adapter, 'missing')
        adapter.query.assert_not_called()

    def test_lifecycle_failure_saved_and_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'code/automations').mkdir(parents=True)
            report = root/'result.json'
            # Offline tests never read the local .env passwords.
            credentials = {'neo4j': 'offline-test', 'mongodb': 'offline-test'}
            with patch.object(runner, 'ROOT', root), patch.object(runner, 'passwords', return_value=credentials), patch.object(runner, 'version', return_value='test'), patch.object(runner.subprocess, 'run', return_value=Mock(returncode=7, stdout='', stderr='blocked')):
                self.assertEqual(runner.main(['start', '--instance', 'learning-test', '--port-offset', '9000', '--report', str(report)]), 1)
            data = json.loads(report.read_text())
            self.assertEqual(data['lifecycle']['exit_status'], 7)
            self.assertEqual(data['exit_status'], 1)
            self.assertFalse(data['backends'])
