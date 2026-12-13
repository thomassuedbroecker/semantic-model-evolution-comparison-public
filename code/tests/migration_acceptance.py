# SPDX-License-Identifier: Apache-2.0
"""Synthetic review enforcement in explicitly isolated test stores."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
from baseline_acceptance import DATA, load
from common.adapter import StaleParent, UnknownState
from common import migration
from common.migration import ReviewRequired
from common.queries import UnsupportedQuery
from common.model import canonical_json, ValidationError
from test_migration import request


def project_review_record(registry, plan_id):
    """Name of the one project review bound to this plan; 'rename-review' otherwise.

    Earlier reviews stay in the registry unchanged because recorded runs pinned their
    bytes. Without exactly one match, the default name keeps verification failing
    closed with a mismatch instead of guessing.
    """
    matches = []
    for path in sorted((registry / 'reviews').glob('*.json')):
        try:
            if json.loads(path.read_text()).get('plan_id') == plan_id:
                matches.append(path.stem)
        except (OSError, ValueError, AttributeError):
            continue
    return matches[0] if len(matches) == 1 else 'rename-review'


def exercise_migration(adapter, backend, report, equal, lifecycle, project_review=False):
    report['migration_execution'] = {'authorization': 'SYNTHETIC TEST ONLY',
        'project_human_review': 'separate project registry; this execution is synthetic only'}
    project_registry = migration.PLAN_DIR
    if project_review:
        report['migration_execution'] = {'authorization': 'ACTUAL PROJECT REVIEW',
            'negative_review_tests': 'temporary synthetic registry only; project files unchanged'}
    parent = report['states']['S3']['state_id']
    plan = adapter.plan_migration(load(DATA/'ontologies/2.0.0.json'))
    state = plan['expected_manifest']['state_id']
    old_outputs = deepcopy(report['outputs'])
    old_manifests = deepcopy(report['states'])

    def reject(name, error, function):
        before = adapter.inventory()
        try:
            function()
        except error as caught:
            equal(name, type(caught).__name__, error.__name__)
        else:
            raise AssertionError(name+' did not reject')
        equal(name+' unchanged history', adapter.inventory(), before)

    reject('unreviewed record cannot apply', ReviewRequired,
           lambda: adapter.migrate(request(plan, "unreviewed-test-record"), parent))
    with tempfile.TemporaryDirectory(prefix='synthetic-migration-review-') as directory:
        registry = Path(directory)
        (registry/'reviews').mkdir()
        saved = registry/(plan['plan_id']+'.json')
        saved.write_text(json.dumps(plan))
        req = request(plan, 'synthetic-only')
        record = {**req.__dict__, 'source_ontology_revision': plan['source_ontology']['revision'],
            'status':'approved', 'origin':'human', 'reviewer':'SYNTHETIC TEST FIXTURE',
            'evidence':'SYNTHETIC ONLY; not a human decision', 'reviewed_at':'synthetic-test'}
        review_path = registry/'reviews/synthetic-only.json'
        review_path.write_text(json.dumps(record))
        # Patch only the test process registry lookup; never write a synthetic
        # approval into docs/migrations or open a project store in this mode.
        with patch.object(migration, 'PLAN_DIR', registry):
            for field in ('plan_id','expected_parent','target_ontology_revision','transformation_revision'):
                error = StaleParent if field=='expected_parent' else ReviewRequired
                reject('synthetic request mismatch '+field,error,
                       lambda field=field:adapter.migrate(replace(req,**{field:'wrong'}),parent))
            for field in ('source_ontology_revision','target_ontology_revision','transformation_revision','status','origin','reviewer','evidence','reviewed_at'):
                review_path.write_text(json.dumps({**record, field:''}))
                reject('synthetic review mismatch '+field,ReviewRequired,lambda:adapter.migrate(req,parent))
            review_path.write_text(json.dumps(record))
            for case in ('target','transform','endpoint','property','owner','dependency'):
                bad = deepcopy(plan)
                if case=='target': bad['target_definition']['description']='tampered'
                elif case=='transform': bad['transformation_revision']='changed'
                elif case=='dependency': bad['expected_export']['data']['relationships']=[
                    r for r in bad['expected_export']['data']['relationships'] if r['type']!='REQUIRES']
                else:
                    fact=bad['expected_export']['data']['relationships'][0]
                    if case=='endpoint': fact['target']='missing'
                    elif case=='property': fact['properties']['confirmed']=1
                    else: fact['owners']=['unknown']
                saved.write_text(json.dumps(bad))
                reject('tampered concrete plan '+case,ValidationError if case=='target' else ReviewRequired,
                       lambda:adapter.migrate(req,parent))
            saved.write_text(json.dumps(plan))
            if project_review:
                # Negative tamper tests above used temporary synthetic records. Restore
                # the trusted project lookup before the actual approved application.
                migration.PLAN_DIR = project_registry
                req = request(plan, project_review_record(project_registry, plan['plan_id']))
                record = migration.verify_request(adapter.snapshot(parent), req, parent)
            before = adapter.inventory()
            count = backend.state_count(adapter)
            def fail(tx):
                equal('migration staged fifth state',backend.staged_state_count(adapter,tx),count+1)
                equal('migration staged complete S4',asdict(adapter._snapshot(tx,state).manifest),
                      plan['expected_manifest'])
                equal('migration staged new native path',adapter._query(tx,'company_travel_destinations',state),
                      load(DATA/'expected/S4-queries.json')['company_travel_destinations'])
                equal('migration staged pointer',adapter._active(tx),state)
                raise RuntimeError('Injected failure after all migration writes')
            reject('migration staged migration rollback',RuntimeError,
                   lambda:adapter.migrate(req,parent,_after_staged=fail))
            equal('rollback excludes target ontology/history',adapter.inventory(),before)
            equal('review-bound migration commits exact state',adapter.migrate(req,parent),state)
            equal('migration one state added',backend.state_count(adapter),count+1)
            after=adapter.inventory()
            for key,rows in before.items():
                if key=='active': continue
                remaining=[canonical_json(row) for row in after[key]]
                for row in rows:
                    if canonical_json(row) not in remaining:
                        raise AssertionError('Migration altered historical '+key)
                    remaining.remove(canonical_json(row))
                equal('migration immutable old '+key, len(after[key])-len(remaining), len(rows))

            saved_report=adapter.compatibility_report(state)
            equal('persisted exact selected review',saved_report['review'],record)
            equal('persisted plan link',saved_report['plan_id'],plan['plan_id'])
            equal('persisted resulting state link',saved_report['resulting_state_id'],state)
            report['migration_execution']['persisted_report']=saved_report
            before=adapter.inventory()
            equal('migration identical replay',adapter.migrate(req,parent),state)
            equal('migration replay preserves history',adapter.inventory(),before)
            reject('replay changed request rejected',ReviewRequired,
                   lambda:adapter.migrate(replace(req,transformation_revision='changed'),parent))
            reject('replay stale parent rejected',StaleParent,
                   lambda:adapter.migrate(req,report['states']['S2']['state_id']))
            # Revoked review is rechecked even for replay.
            revoked_path = registry / 'reviews' / (req.review_record + '.json')
            revoked_path.write_text(json.dumps({**record,'status':'pending'}))
            with patch.object(migration, 'PLAN_DIR', registry):
                reject('replay revoked review rejected (temporary registry)',ReviewRequired,
                       lambda:adapter.migrate(req,parent))
            revoked_path.write_text(json.dumps(record))

            report['states']['S4']=asdict(adapter.snapshot(state).manifest)
            def read_all(label):
                for name in ('S3','S0','S4','S2','S1','S4'):
                    sid=report['states'][name]['state_id']
                    actual=adapter.export_state(sid)
                    equal(label+name+' exact export',actual,load(DATA/f'expected/{name}.json'))
                    queries={}
                    for q,expected in load(DATA/f'expected/{name}-queries.json').items():
                        queries[q]=adapter.query(q,sid)
                        equal(label+name+' native '+q,queries[q],expected)
                    unsupported='company_destinations' if name=='S4' else 'company_travel_destinations'
                    reject(label+name+' ontology query mapping',UnsupportedQuery,lambda:adapter.query(unsupported,sid))
                    if name!='S4':
                        equal(label+name+' immutable manifest',asdict(adapter.snapshot(sid).manifest),old_manifests[name])
                        equal(label+name+' no future facts',actual,old_outputs[name]['export'])
                    else:
                        report['outputs']['S4']={'export':actual,'queries':queries,'migration':saved_report}
                reject(label+' unknown state',UnknownState,lambda:adapter.export_state('unknown-migration-state'))
                reject(label+' unknown query state',UnknownState,lambda:adapter.query('company_services','unknown-migration-state'))
                equal(label+' historical reads preserve S4 pointer',adapter.active_state,state)
            read_all('before restart ')
            before=adapter.inventory()
            adapter.close()
            lifecycle('restart')
            adapter=backend.connect(); adapter.initialize()
            equal('migration exact restart history',adapter.inventory(),before)
            equal('migration replay after restart',adapter.migrate(req,parent),state)
            equal('migration restart replay preserves history',adapter.inventory(),before)
            read_all('after restart ')
    return adapter
