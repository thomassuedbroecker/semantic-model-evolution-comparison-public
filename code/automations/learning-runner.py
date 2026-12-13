#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Stepwise persisted learning states; never reset retained data."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'code'), str(ROOT/'code/applications')]
from common.model import Snapshot, canonical_json
from common.adapter import ReviewedMigration, StaleParent
from common import migration
from common.queries import UnsupportedQuery
from common.local_env import mongodb_user, passwords


class _HideNullParentWarning(logging.Filter):
    """Neo4j stores no null properties, so S0 has no `parent` key and the server
    warns when the adapter reads s.parent. The value is still null; other
    notifications stay visible."""
    def filter(self, record):
        message = record.getMessage()
        return not ('01N52' in message and 'The property `parent` does not exist' in message)


logging.getLogger('neo4j.notifications').addFilter(_HideNullParentWarning())

VERSIONS = dict(zip(('S0', 'S1', 'S2', 'S3', 'S4'), ('1.0.0', '1.0.0', '1.0.1', '1.1.0', '2.0.0')))


def load(path):
    return json.loads((ROOT/path).read_text())


def snapshots():
    result = {}
    parent = None
    for label, ontology in VERSIONS.items():
        snapshot = Snapshot.build(load(f'data/ontologies/{ontology}.json'),
                                  load(f'data/states/{label}.json'), parent)
        result[label] = snapshot
        parent = snapshot.manifest.state_id
    return result


def select_state(selection, states):
    if selection == 'S-empty':
        return None
    return states[selection].manifest.state_id if selection in states else selection


def apply_state(adapter, label, expected, states, review_dir=None):
    """Delegate all semantic and transaction decisions to the actual adapter.

    S4 is a major migration. With review_dir, the plan and the reader's own review
    record are read from that folder instead of the project's docs/migrations;
    the adapter still recomputes the plan and checks every binding."""
    target = states[label]
    if label == 'S4':
        directory = Path(review_dir) if review_dir is not None else migration.PLAN_DIR
        try:
            record = json.loads((directory/'reviews'/'rename-review.json').read_text())
        except (OSError, ValueError) as error:
            raise migration.ReviewRequired(f'No review record at {directory/"reviews"/"rename-review.json"}') from error
        request = ReviewedMigration(record['plan_id'], record['expected_parent'],
            record['target_ontology_revision'], record['transformation_revision'], 'rename-review')
        project_dir = migration.PLAN_DIR
        migration.PLAN_DIR = directory
        try:
            return adapter.migrate(request, expected)
        finally:
            migration.PLAN_DIR = project_dir
    active = adapter.active_state
    if active != expected:
        raise StaleParent(f'Expected {expected}, active {active}')
    if active not in (target.manifest.parent, target.manifest.state_id):
        raise StaleParent('Commit requires the preceding lab state (or identical replay)')
    plan = adapter.plan_change(json.loads(target.ontology_json), json.loads(target.data_json))
    return adapter.commit(plan, expected)


def manifest_record(snapshot):
    """JSON form of a manifest: tuples become lists so canonical_json accepts it."""
    return json.loads(json.dumps(asdict(snapshot.manifest)))


def inspect_state(adapter, selected, query=None):
    before = adapter.inventory()
    snapshot = adapter.snapshot(selected)
    exported = adapter.export_state(selected)
    outputs = {}
    unsupported = []
    for query_id in ([query] if query else load('data/queries.json')):
        try:
            outputs[query_id] = adapter.query(query_id, selected)
        except UnsupportedQuery:
            if query:
                raise
            unsupported.append(query_id)
    after = adapter.inventory()
    if canonical_json(before) != canonical_json(after):
        raise AssertionError('Inspection changed complete logical inventory')
    return {'manifest': manifest_record(snapshot), 'export': exported, 'queries': outputs,
            'unsupported_queries': unsupported, 'inventory_unchanged': True,
            'inventory_sha256': hashlib.sha256(canonical_json(after).encode()).hexdigest()}


def connect(backend, ports, credentials):
    if backend == 'neo4j':
        from applications.neo4j.adapter import Neo4jAdapter
        return Neo4jAdapter(f"bolt://127.0.0.1:{ports['bolt']}", 'neo4j', credentials['neo4j'])
    from applications.mongodb.adapter import MongoDBAdapter
    return MongoDBAdapter(f"mongodb://localhost:{ports['mongodb']}/?replicaSet=rs0", mongodb_user(), credentials['mongodb'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('start', 'restart', 'stop', 'commit', 'inspect', 'plan', 'accept-s0'))
    parser.add_argument('--instance', required=True, help='learning-prefixed instance, never a regression/retained project store')
    parser.add_argument('--port-offset', type=int, required=True)
    parser.add_argument('--backend', choices=('both', 'neo4j', 'mongodb'), default='both')
    parser.add_argument('--state', help='S0–S4 label or exact state ID for inspection; target label for commit')
    parser.add_argument('--expected-parent', help='Explicit S-empty/S0–S4 label or full ID for commit')
    parser.add_argument('--query', help='Single catalog query for inspection; unsupported queries fail')
    parser.add_argument('--report', type=Path, required=True, help='New JSON file; existing files refused before any action')
    parser.add_argument('--review-dir', type=Path, help='Your own migration folder: plan saves the computed plan there; '
                        'commit --state S4 reads the plan and reviews/rename-review.json from it')
    args = parser.parse_args(argv)
    if not args.instance.startswith('learning') or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.instance):
        parser.error('Use a learning-prefixed instance containing lowercase letters, digits or hyphens')
    if not 0 <= args.port_offset <= 10000:
        parser.error('port-offset must be 0..10000')
    if args.action == 'commit' and (args.state not in VERSIONS or args.expected_parent is None):
        parser.error('commit requires --state S0..S4 and --expected-parent (S-empty for S0)')
    if args.action == 'inspect' and (not args.state or args.state == 'S-empty'):
        parser.error('inspect requires a nonempty --state')
    if args.query and args.action != 'inspect':
        parser.error('--query is only supported for inspect')
    if args.review_dir and not (args.action == 'plan' or (args.action == 'commit' and args.state == 'S4')):
        parser.error('--review-dir is only supported for plan and commit --state S4')
    if args.report.exists():
        parser.error('Report already exists; choose a fresh path')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    # Reserve the evidence file before any store mutation.
    stream = args.report.open('x')
    ports = {'bolt': 37687+args.port_offset, 'http': 37474+args.port_offset, 'mongodb': 47017+args.port_offset}
    report = {'date': datetime.now(timezone.utc).date().isoformat(), 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'command': [sys.executable, *sys.argv], 'action': args.action, 'instance': args.instance,
        'ports': ports, 'python': platform.python_version(), 'backends': {}, 'human_review': 'pending',
        'scope': 'tutorial commands; full criterion acceptance is separate',
        'hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for base in ('code/applications', 'code/automations', 'data', 'docs/migrations')
            for p in (ROOT/base).rglob('*') if p.is_file() and not p.is_relative_to(ROOT/'data/evaluation') and '.runtime' not in p.parts and '__pycache__' not in p.parts
            and not p.name.startswith('.env')}}
    adapter = None
    try:
        if args.action == 'accept-s0':
            report['scope'] = 'S-empty → S0 native acceptance; no later lab commits'
        credentials = passwords()
        report['drivers'] = {name: version(name) for name in ('neo4j', 'pymongo', 'pytz', 'dnspython')}
        if args.action in ('start', 'restart', 'stop'):
            env = dict(os.environ, NEO4J_PASSWORD=credentials['neo4j'], MONGODB_PASSWORD=credentials['mongodb'], MONGODB_USER=mongodb_user(),
                PARITY_INSTANCE=args.instance, PARITY_BOLT_PORT=str(ports['bolt']), PARITY_HTTP_PORT=str(ports['http']),
                PARITY_MONGODB_PORT=str(ports['mongodb']))
            ui_command = [str(ROOT/'code/automations/mongo-ui.sh'), 'down' if args.action == 'stop' else 'up',
                args.instance, str(args.port_offset)]
            if args.action == 'stop':
                ui = subprocess.run(ui_command, cwd=ROOT, capture_output=True, text=True)
                report['mongo_ui'] = {'command': ui_command, 'exit_status': ui.returncode, 'stdout': ui.stdout, 'stderr': ui.stderr}
            command = [str(ROOT/'code/automations/containers.sh'), 'up' if args.action == 'start' else args.action, 'parity']
            result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
            report['lifecycle'] = {'command': command, 'exit_status': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
            if result.returncode:
                raise RuntimeError('Container lifecycle failed; see lifecycle stderr')
            if args.action != 'stop':
                # The read-only browser UI is always started with the instance so it is
                # available; using it is optional and it is not part of any check, so a
                # UI failure is recorded and printed but does not fail the lab command.
                ui = subprocess.run(ui_command, cwd=ROOT, capture_output=True, text=True)
                report['mongo_ui'] = {'command': ui_command, 'exit_status': ui.returncode, 'stdout': ui.stdout, 'stderr': ui.stderr}
                print(ui.stdout.strip().splitlines()[-1] if ui.returncode == 0 and ui.stdout.strip()
                    else f'warning: mongo-express UI did not start: {ui.stderr.strip()}', file=sys.stderr)
            if args.action == 'stop':
                report['exit_status'] = 0
                return 0
        states = snapshots()
        for name in (('neo4j', 'mongodb') if args.backend == 'both' else (args.backend,)):
            adapter = connect(name, ports, credentials)
            record = report['backends'][name] = {}
            if args.action == 'start':
                adapter.initialize()
            record['active_before'] = adapter.active_state
            if args.action == 'accept-s0':
                sys.path.insert(0, str(ROOT/'code/tests'))
                from lab0_acceptance import exercise_s0
                exercise_s0(adapter, name, record)
                record['manifest'] = manifest_record(adapter.snapshot(adapter.active_state))
            elif args.action == 'commit':
                expected = select_state(args.expected_parent, states)
                record['result_state'] = apply_state(adapter, args.state, expected, states, args.review_dir)
                if record['result_state'] != states[args.state].manifest.state_id:
                    raise AssertionError('Unexpected state identity')
                record.update(inspect_state(adapter, record['result_state']))
            elif args.action == 'inspect':
                record.update(inspect_state(adapter, select_state(args.state, states), args.query))
            elif args.action == 'plan':
                before = adapter.inventory()
                record['plan'] = adapter.plan_migration(load('data/ontologies/2.0.0.json'))
                record['inventory_unchanged'] = canonical_json(before) == canonical_json(adapter.inventory())
                if not record['inventory_unchanged']:
                    raise AssertionError('Planning mutated history')
            record['active_after'] = adapter.active_state
            if args.action in ('inspect', 'plan', 'restart') and record['active_before'] != record['active_after']:
                raise AssertionError('Read/restart changed pointer')
            adapter.close()
            adapter = None
        if len(report['backends']) == 2 and args.action in ('commit', 'inspect', 'accept-s0'):
            for field in ('manifest', 'export', 'queries'):
                if canonical_json(report['backends']['neo4j'][field]) != canonical_json(report['backends']['mongodb'][field]):
                    raise AssertionError('Backend mismatch: '+field)
            report['exact_backend_parity'] = True
        if args.action == 'plan' and args.review_dir:
            plans = [result['plan'] for result in report['backends'].values()]
            if any(canonical_json(plan) != canonical_json(plans[0]) for plan in plans):
                raise AssertionError('Backend mismatch: plan')
            path = args.review_dir/(plans[0]['plan_id']+'.json')
            text = json.dumps(plans[0], indent=2)+'\n'
            if path.exists() and canonical_json(json.loads(path.read_text())) != canonical_json(plans[0]):
                raise FileExistsError(f'{path} holds a different plan; choose another --review-dir')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            report['saved_plan'] = str(path)
            print('plan saved:', path)
        if args.action in ('commit', 'inspect') and args.state in states and not args.query:
            for name, result in report['backends'].items():
                for field, fixture in [('export', f'data/expected/{args.state}.json'),
                                       ('queries', f'data/expected/{args.state}-queries.json')]:
                    if canonical_json(result[field]) != canonical_json(load(fixture)):
                        raise AssertionError(name+' fixture oracle mismatch: '+field)
            report['fixture_oracles_match'] = True
        report['exit_status'] = 0
        return 0
    except Exception as error:
        message = str(error)
        for secret in locals().get('credentials', {}).values():
            message = message.replace(secret, '[REDACTED]')
        report['exit_status'] = 1
        report['failure'] = type(error).__name__+': '+message
        print(report['failure'], file=sys.stderr)
        return 1
    finally:
        if adapter:
            adapter.close()
        stream.write(json.dumps(report, indent=2)+'\n')
        stream.close()
        for name, result in report['backends'].items():
            print(name, 'active:', result.get('active_after', result.get('active_before')))
            for query, rows in result.get('queries', {}).items():
                print(' ', query+':', json.dumps(rows))
        print('exit:', report.get('exit_status'), 'report:', args.report)


if __name__ == '__main__':
    raise SystemExit(main())
