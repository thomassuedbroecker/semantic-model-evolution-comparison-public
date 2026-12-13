# SPDX-License-Identifier: Apache-2.0
"""Offline evidence cannot replace retained report bytes."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location(
    'offline_runner', Path(__file__).resolve().parents[1] / 'automations/check_offline.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class OfflineEvidence(unittest.TestCase):
    def test_existing_report_rejected_before_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'retained.json'
            original = b'{"retained": true}\n'
            report.write_bytes(original)
            with patch.object(runner.unittest.defaultTestLoader, 'discover') as discover:
                with self.assertRaises(SystemExit) as caught:
                    runner.main(['--report', str(report)])
                self.assertEqual(caught.exception.code, 2)
                discover.assert_not_called()
            self.assertEqual(report.read_bytes(), original)

    def test_fresh_nested_report_excludes_evaluation_from_fixture_hashes(self):
        result = Mock(testsRun=1, failures=[], errors=[], skipped=[])
        result.wasSuccessful.return_value = True
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'new' / 'offline.json'
            with patch.object(runner.unittest.defaultTestLoader, 'discover'), \
                    patch.object(runner.unittest.TextTestRunner, 'run', return_value=result):
                self.assertEqual(runner.main(['--report', str(report)]), 0)
            evidence = json.loads(report.read_text())
            self.assertTrue(evidence['success'])
            self.assertTrue(evidence['fixture_sha256'])
            self.assertFalse(any(path.startswith('data/evaluation/')
                                 for path in evidence['fixture_sha256']))
