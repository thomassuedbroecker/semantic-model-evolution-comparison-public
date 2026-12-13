# SPDX-License-Identifier: Apache-2.0
"""Equivalent container acceptance, independent oracles, exact parity."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

from applications.neo4j.adapter import Neo4jAdapter
from applications.mongodb.adapter import MongoDBAdapter
from baseline_acceptance import exercise
from common.model import canonical_json
from common.local_env import mongodb_user, passwords, pinned_image

ROOT = Path(__file__).resolve().parents[2]
AUTOMATIONS = ROOT / 'code/automations'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', required=True)
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--evolution', action='store_true')
    parser.add_argument('--planning', action='store_true')
    parser.add_argument('--migration-synthetic', action='store_true')
    parser.add_argument('--regression', action='store_true', help='Fresh isolated S0–S4 with actual project review')
    parser.add_argument('--instance', default='')
    parser.add_argument('--port-offset', type=int, default=0)
    args = parser.parse_args()
    if args.regression:
        if args.verify_only or args.migration_synthetic or not args.instance.startswith('regression'):
            parser.error('Regression requires a fresh regression-prefixed instance; no verify-only/synthetic mode')
        args.planning = True
    if args.migration_synthetic:
        if args.verify_only or not args.instance.startswith("migration"):
            parser.error("Synthetic application requires a fresh migration-prefixed instance; no verify-only")
        args.planning = True
    if args.planning:
        args.evolution = True
    if not 0 <= args.port_offset <= 10000:
        parser.error('port-offset must be 0..10000')
    if args.instance and any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.instance):
        parser.error('instance must contain only lowercase letters, digits and hyphens')
    bolt_port, http_port, mongo_port = (37687 + args.port_offset, 37474 + args.port_offset, 47017 + args.port_offset)
    report = {'date': datetime.now(timezone.utc).date().isoformat(), 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'command': './code/automations/test-parity.sh ' + ' '.join(sys.argv[1:]),
        'python': platform.python_version(),
        'drivers': {name: version(name) for name in ('neo4j', 'pytz', 'pymongo', 'dnspython')},
        'human_review': 'pending', 'backends': {}, 'checks': [],
        'scope': 'S0/S1 baseline and content checks',
        'skips': ['S2–S4 evolution and migration', 'full lab acceptance', 'benchmarks'],
        'project_review_artifact_hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / 'docs/migrations').rglob('*.json'))},
        'hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for base in (ROOT / 'data', ROOT / 'code/applications', ROOT / 'code/tests', AUTOMATIONS)
            for p in sorted(base.rglob('*')) if p.is_file() and not p.is_relative_to(ROOT/'data/evaluation')
            and '.runtime' not in p.parts and '__pycache__' not in p.parts and not p.name.startswith('.env')}}
    if args.evolution:
        report['scope'] = 'S0–S3 baseline, content, patch and minor-change checks'
        report['skips'] = ['S4 migration', 'full lab acceptance', 'benchmarks']
    if args.planning:
        report['scope'] += '; read-only major-change planning and rejection checks'
    if args.migration_synthetic:
        report["scope"] += "; isolated synthetic-review S4 enforcement, no project human review"
        report["skips"] = ["actual human-reviewed project S4 application (review pending)", "full lab acceptance", "benchmarks"]
    if args.regression:
        report['scope'] = 'S0–S4 shared technical regression; process evidence audited separately'
        report['skips'] = ['human patch-meaning/DEC/evidence acceptance', 'publication approval', 'benchmarks']
        report['authorization'] = 'actual unchanged project review; synthetic negative tests explicitly isolated'
    report['platform'] = platform.platform()
    report['project_git_revision'] = None
    report['upstream_revision'] = '42243f927d5ef05964766bfb9914bcb3bd03f0cd'
    report_path = ROOT / args.report
    if report_path.exists():
        parser.error('Report already exists; choose a new filename')
    target = report
    adapter = None

    def equal(name, actual, expected):
        ok = canonical_json(json.loads(json.dumps(actual))) == canonical_json(json.loads(json.dumps(expected)))
        target['checks'].append({'name': name, 'result': 'PASS' if ok else 'FAIL',
                                 'expected': expected, 'actual': actual})
        if not ok:
            raise AssertionError(name)

    def reject(name, error, function):
        before = adapter.inventory()
        try:
            function()
        except error as caught:
            target['checks'].append({'name': name, 'result': 'PASS',
                                      'expected': error.__name__, 'actual': type(caught).__name__})
        else:
            raise AssertionError(f'{name} did not reject')
        equal(name + ': unchanged complete inventory', adapter.inventory(), before)

    def lifecycle(action):
        result = subprocess.run([str(AUTOMATIONS / 'containers.sh'), action, 'parity'],
                                env=env, text=True, capture_output=True)
        report.setdefault('lifecycle', []).append({'action': action, 'exit_status': result.returncode,
                                                  'stdout': result.stdout, 'stderr': result.stderr})
        if result.returncode:
            raise RuntimeError(f'Container {action} failed: {result.stderr}')

    try:
        if args.regression:
            project = 'semantic-evolution-parity-' + args.instance
            probe = subprocess.run(['docker', 'volume', 'ls', '--filter',
                'label=com.docker.compose.project=' + project, '--format', '{{.Name}}'],
                text=True, capture_output=True)
            report['isolation_preflight'] = {'project': project, 'exit_status': probe.returncode,
                'stdout': probe.stdout, 'stderr': probe.stderr}
            if probe.returncode:
                raise RuntimeError('Cannot establish fresh isolated stores: ' + probe.stderr)
            if probe.stdout.strip():
                raise RuntimeError('Regression instance has existing volumes; choose an unused instance')
        credentials = passwords()
        env = dict(os.environ, NEO4J_PASSWORD=credentials['neo4j'], MONGODB_PASSWORD=credentials['mongodb'], MONGODB_USER=mongodb_user(),
                   PARITY_INSTANCE=args.instance, PARITY_BOLT_PORT=str(bolt_port),
                   PARITY_HTTP_PORT=str(http_port), PARITY_MONGODB_PORT=str(mongo_port))
        report['instance'] = args.instance
        report['ports'] = {'bolt': bolt_port, 'http': http_port, 'mongodb': mongo_port}
        lifecycle('up')
        report['docker'] = subprocess.check_output(['docker', 'version', '--format', '{{.Server.Version}}'], text=True).strip()
        report['compose'] = subprocess.check_output(['docker', 'compose', 'version'], text=True).strip()

        class Neo4jBackend:
            @staticmethod
            def connect():
                return Neo4jAdapter(f'bolt://127.0.0.1:{bolt_port}', 'neo4j', credentials['neo4j'])
            @staticmethod
            def staged_state_count(adapter, tx):
                return tx.run('MATCH (s:State) RETURN count(s) AS n').single()['n']
            @staticmethod
            def state_count(adapter):
                return adapter._read(lambda tx: Neo4jBackend.staged_state_count(adapter, tx))

        class MongoDBBackend:
            @staticmethod
            def connect():
                # Advertised localhost:47017 is reachable from this host. Normal
                # replica-set discovery is deliberately enabled (no directConnection).
                return MongoDBAdapter(f'mongodb://localhost:{mongo_port}/?replicaSet=rs0', mongodb_user(), credentials['mongodb'])
            @staticmethod
            def staged_state_count(adapter, tx):
                return adapter.db.states.count_documents({}, session=tx)
            @staticmethod
            def state_count(adapter):
                return adapter._read(lambda tx: MongoDBBackend.staged_state_count(adapter, tx))

        for name, backend, image in [('neo4j', Neo4jBackend, 'neo4j:5.26.0-community'),
                                      ('mongodb', MongoDBBackend, 'mongo:8.0.17')]:
            target = report['backends'][name] = {'checks': [], 'states': {}, 'outputs': {}, 'image': image}
            target['image_digests'] = json.loads(subprocess.check_output(
                ['docker', 'image', 'inspect', pinned_image(image), '--format', '{{json .RepoDigests}}'], text=True))
            adapter = backend.connect()
            adapter.initialize()
            before = adapter.inventory()
            adapter.initialize()
            equal('idempotent initialization', adapter.inventory(), before)
            if name == 'neo4j':
                target['server'] = adapter._read(lambda tx: tx.run(
                    'CALL dbms.components() YIELD name, versions, edition RETURN name, versions, edition').data())
            else:
                info = adapter.client.server_info()
                hello = adapter.client.admin.command('hello')
                target['server'] = {key: info[key] for key in ('version', 'gitVersion', 'modules')}
                target['replica_set'] = {key: hello[key] for key in ('setName', 'hosts', 'primary', 'isWritablePrimary')}
            if not (args.evolution and args.verify_only):
                adapter = exercise(adapter, backend, target, equal, reject, lifecycle, args.verify_only)
            if args.evolution:
                from evolution_acceptance import exercise_evolution
                adapter = exercise_evolution(adapter, backend, target, equal, reject, lifecycle, args.verify_only)
            if args.planning:
                from planning_acceptance import exercise_planning
                adapter = exercise_planning(adapter, target, equal, reject)
            if args.migration_synthetic or args.regression:
                from migration_acceptance import exercise_migration
                adapter = exercise_migration(adapter, backend, target, equal, lifecycle, project_review=args.regression)
            adapter.close()
            adapter = None
            target['exit_status'] = 0
        target = report
        for key in (('states', 'outputs', 'migration_plan') if args.planning else ('states', 'outputs')):
            equal('exact normalized backend ' + key, report['backends']['mongodb'][key],
                  report['backends']['neo4j'][key])
        report['exit_status'] = 0
    except Exception:
        report['exit_status'] = 1
        report['failure'] = traceback.format_exc()
        # Avoid accidentally disclosing passwords if a future driver includes a URI.
        for value in locals().get('credentials', {}).values():
            report['failure'] = report['failure'].replace(value, '[REDACTED]')
        print(report['failure'], file=sys.stderr)
    finally:
        if adapter:
            adapter.close()
        path = ROOT / args.report
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    counts = {name: len(result['checks']) for name, result in report['backends'].items()}
    print(f"Backend checks: {counts}; parity: {len(report['checks'])}; exit {report['exit_status']}; {args.report}")
    return report['exit_status']


if __name__ == '__main__':
    sys.exit(main())
