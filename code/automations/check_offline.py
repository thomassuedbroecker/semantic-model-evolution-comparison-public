# SPDX-License-Identifier: Apache-2.0
"""Run common tests and optionally retain reproducible machine-readable evidence."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import unittest
from dataclasses import asdict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'code/applications'))
from common import Snapshot  # noqa: E402
from datetime import datetime, timezone


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    with ExitStack() as stack:
        stream = None
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            try:
                stream = stack.enter_context(args.report.open('x'))
            except FileExistsError:
                parser.error('Report already exists; choose a fresh path')
        return run_checks(args, stream)


def run_checks(args, stream):
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'code/tests'), pattern='test_*.py')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if args.report:
        files = sorted(p for p in (ROOT / 'data').rglob('*.json')
                       if not p.is_relative_to(ROOT / 'data/evaluation'))
        hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        aggregate = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        states = {}
        parent = None
        for state, version in [('S0', '1.0.0'), ('S1', '1.0.0'), ('S2', '1.0.1'), ('S3', '1.1.0')]:
            ontology = json.loads((ROOT / f'data/ontologies/{version}.json').read_text())
            data = json.loads((ROOT / f'data/states/{state}.json').read_text())
            snapshot = Snapshot.build(ontology, data, parent)
            states[state] = asdict(snapshot.manifest)
            parent = snapshot.manifest.state_id
        report = {'date': datetime.now(timezone.utc).date().isoformat(), 'command': os.environ.get('OFFLINE_COMMAND', ' '.join(sys.argv)),
                  'python': platform.python_version(), 'platform': platform.platform(),
                  'tests_run': result.testsRun, 'success': result.wasSuccessful(),
                  'exit_status': 0 if result.wasSuccessful() else 1,
                  'failures': [(str(t), err) for t, err in result.failures],
                  'errors': [(str(t), err) for t, err in result.errors],
                  'skipped_offline_tests': [(str(t), reason) for t, reason in result.skipped],
                  'not_executed': ['Neo4j acceptance', 'MongoDB acceptance', 'restart/history persistence',
                                   'transaction rollback/stale parent', 'S4 migration'],
                  'runtime_dependencies': 'Offline tests use Python standard library only; pinned backend runtime tested separately',
                  'upstream_revision': '42243f927d5ef05964766bfb9914bcb3bd03f0cd',
                  'project_git_revision': None, 'fixture_sha256': hashes,
                  'fixture_catalog_sha256': aggregate, 'offline_manifests': states,
                  'human_review': 'pending'}
        stream.write(json.dumps(report, indent=2)+'\n')
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
