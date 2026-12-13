#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Supplementary native, mismatch, inventory and count evidence."""
import argparse
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
from importlib.metadata import distribution, distributions
import json
from pathlib import Path
import platform
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'code'), str(ROOT/'code/applications'), str(ROOT/'code/tests')]
from applications.neo4j.adapter import Neo4jAdapter
from applications.mongodb.adapter import MongoDBAdapter
from common.local_env import mongodb_user, passwords
from common.model import canonical_json, ValidationError
from native_acceptance import exercise_native


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--mismatch-probe', choices=('neo4j', 'mongodb'))
    args = parser.parse_args()
    run = json.loads(args.run.read_text())
    if args.report and args.report.exists():
        parser.error('Report exists')
    report = {'date': datetime.now(timezone.utc).date().isoformat(), 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'command': ' '.join(sys.argv), 'run': str(args.run), 'run_sha256': digest(args.run),
        'python': platform.python_version(), 'checks': [], 'backends': {}, 'human_review': 'pending',
        'license_scan': 'not run', 'image_sbom': 'not generated', 'similarity_scan': 'not run'}
    target = report
    adapter = None

    def equal(name, actual, expected):
        actual = json.loads(json.dumps(actual)); expected = json.loads(json.dumps(expected))
        ok = canonical_json(actual) == canonical_json(expected)
        target['checks'].append({'name': name, 'actual': actual,
            'expected': expected, 'result': 'PASS' if ok else 'FAIL'})
        if not ok:
            raise AssertionError(name)

    def connect(name):
        password = passwords()[name]
        if name == 'neo4j':
            return Neo4jAdapter(f"bolt://127.0.0.1:{run['ports']['bolt']}", 'neo4j', password)
        return MongoDBAdapter(f"mongodb://localhost:{run['ports']['mongodb']}/?replicaSet=rs0", mongodb_user(), password)

    if args.mismatch_probe:
        adapter = connect(args.mismatch_probe)
        try:
            state = run['backends'][args.mismatch_probe]['states']['S4']['state_id']
            actual = adapter.query('company_travel_destinations', state)
            expected = [{'id': 'deliberately-wrong-oracle', 'name': 'Counterexample'}]
            print(json.dumps({'backend': args.mismatch_probe, 'test': 'native mismatch exit probe',
                'state': state, 'actual': actual, 'expected': expected, 'result': 'FAIL (deliberate)'}))
            return 1 if canonical_json(actual) != canonical_json(expected) else 0
        finally:
            adapter.close()
    if args.report is None:
        parser.error('--report required')
    try:
        equal('input full regression passed', run['exit_status'], 0)
        for name in ('neo4j', 'mongodb'):
            target = report['backends'][name] = {'checks': []}
            adapter = connect(name)
            exercise_native(adapter, name, equal)
            before = adapter.inventory()
            ontology = json.loads((ROOT/'data/ontologies/2.0.0.json').read_text())
            data = json.loads((ROOT/'data/states/S4.json').read_text())
            active = adapter.active_state
            replay = adapter.plan_change(ontology, data)
            for case in ('unknown entity type', 'unknown relationship type', 'missing entity property',
                         'null required name', 'missing relationship property', 'conflicting shared ID', 'wrong endpoint type'):
                invalid = deepcopy(data)
                if case == 'unknown entity type': invalid['entities'][0]['type'] = 'Alien'
                elif case == 'unknown relationship type': invalid['relationships'][0]['type'] = 'ALIEN'
                elif case == 'missing entity property': del invalid['entities'][0]['properties']['name']
                elif case == 'null required name': invalid['entities'][0]['properties']['name'] = None
                elif case == 'missing relationship property': del invalid['relationships'][0]['properties']['confirmed']
                elif case == 'wrong endpoint type': invalid['relationships'][0]['target'] = 'galaxium'
                else:
                    conflicting = deepcopy(invalid['entities'][0]); conflicting['properties']['name'] = 'Conflicting'
                    invalid['entities'].append(conflicting)
                forged = replace(replay, snapshot=replace(replay.snapshot, data_json=canonical_json(invalid)))
                for phase, function in [('plan', lambda: adapter.plan_change(ontology, invalid)),
                                        ('commit', lambda: adapter.commit(forged, active))]:
                    try: function()
                    except ValidationError:
                        equal(case+' '+phase+' rejected', True, True)
                    else: raise AssertionError(case+' '+phase+' accepted')
                    equal(case+' '+phase+' unchanged history', adapter.inventory(), before)
            reordered = deepcopy(data)
            for key in ('entities','relationships','sources'): reordered[key].reverse()
            plan = adapter.plan_change(ontology, reordered)
            equal('order-independent replay is no-op', plan.no_op, True)
            equal('order-independent replay result', adapter.commit(plan, active), active)
            for label in ('S4','S1','S0','S3','S2','S4'):
                state = run['backends'][name]['states'][label]['state_id']
                equal(label+' full manifest', asdict(adapter.snapshot(state).manifest),
                    run['backends'][name]['states'][label])
                equal(label+' exact export', adapter.export_state(state),
                    json.loads((ROOT/f'data/expected/{label}.json').read_text()))
                for query, rows in json.loads((ROOT/f'data/expected/{label}-queries.json').read_text()).items():
                    equal(label+' native '+query, adapter.query(query,state), rows)
            equal('all historical reads and replay preserve entire inventory', adapter.inventory(), before)
            adapter.close(); adapter = None
            command = [sys.executable, str(Path(__file__).resolve()), '--run', str(args.run), '--mismatch-probe', name]
            result = subprocess.run(command, capture_output=True, text=True)
            target['mismatch_probe'] = {'command': command, 'stdout': result.stdout,
                'stderr': result.stderr, 'exit_status': result.returncode}
            equal('actual native mismatch exits nonzero', result.returncode, 1)
            probe = json.loads(result.stdout)
            equal('mismatch probe used actual Moon query', probe['actual'],
                json.loads((ROOT/'data/expected/S4-queries.json').read_text())['company_travel_destinations'])
        target = report
        for path, sha in run['project_review_artifact_hashes'].items():
            equal('unchanged project plan/review '+path, digest(ROOT/path), sha)
        # Preserve evidence of exactly which input bytes executed.
        changed = {path: {'executed': sha, 'current': digest(ROOT/path)}
            for path,sha in run['hashes'].items() if digest(ROOT/path) != sha}
        equal('executed source and fixture hashes still match', changed, {})
        report['code_counts'] = {}
        for category, base in [('common','code/applications/common'), ('neo4j','code/applications/neo4j'),
                               ('mongodb','code/applications/mongodb'), ('tests','code/tests'), ('automation','code/automations')]:
            files = [p for p in (ROOT/base).rglob('*') if p.is_file() and p.suffix in ('.py','.sh','.js','.yaml')
                and '.runtime' not in p.parts and '__pycache__' not in p.parts]
            report['code_counts'][category] = {str(p.relative_to(ROOT)): {'physical_lines': len(p.read_text().splitlines()),
                'nonblank_lines': sum(bool(line.strip()) for line in p.read_text().splitlines()), 'sha256': digest(p)} for p in sorted(files)}
        report['count_rules'] = 'UTF-8 physical/nonblank lines including comments/docstrings; .py/.sh/.js/.yaml only; exclude caches/private runtime; no complexity score'
        report['installed_distributions'] = sorted([{'name': d.metadata['Name'], 'version': d.version} for d in distributions()], key=lambda x:x['name'].lower())
        report['packages'] = {}
        for name in ('neo4j','pytz','pymongo','dnspython'):
            d = distribution(name)
            notices = []
            for source in d.files or []:
                if source.name.startswith(('LICENSE','NOTICE')):
                    installed = Path(d.locate_file(source)); retained = ROOT/f'third_party/{name}-{d.version}/{source.name}'
                    equal('installed wheel notice retained '+str(retained.relative_to(ROOT)), digest(retained), digest(installed))
                    notices.append({'installed_source': str(source), 'retained_path':str(retained.relative_to(ROOT)), 'sha256':digest(retained)})
            equal(name+' matches executed version', d.version, run['drivers'][name])
            report['packages'][name] = {'version':d.version, 'requires_python':d.metadata.get('Requires-Python'),
                'license_expression':d.metadata.get('License-Expression'), 'requires_dist':d.requires, 'notices':notices}
        prior = json.loads((ROOT/'data/evaluation/result/runtime-inventory.json').read_text())
        notice_map = {r['path']:r['sha256'] for r in prior['server_notices']}
        notice_map.update({p:r['sha256'] for p,r in json.loads((ROOT/'data/evaluation/result/mongodb-notices.json').read_text()).items()})
        upstream = json.loads((ROOT/'data/source-hashes.json').read_text())
        notice_map.update({f'third_party/graphrag-ontology-evolution-example/{name}':upstream['sha256'][name] for name in ('LICENSE','NOTICE')})
        for path,sha in notice_map.items(): equal('retained notice integrity '+path, digest(ROOT/path), sha)
        report['retained_notices'] = notice_map
        report['exit_status'] = 0
    except Exception:
        report['exit_status'] = 1
        report['failure'] = traceback.format_exc()
        print(report['failure'], file=sys.stderr)
    finally:
        if adapter: adapter.close()
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x') as stream: stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'backend_checks':{n:len(r['checks']) for n,r in report['backends'].items()},
        'artifact_checks':len(report['checks']), 'exit_status':report['exit_status']}))
    return report['exit_status']


if __name__ == '__main__':
    raise SystemExit(main())
