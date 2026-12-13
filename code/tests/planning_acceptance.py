# SPDX-License-Identifier: Apache-2.0
"""Major-change planning rejection and native historical-query regression."""
from dataclasses import replace
from baseline_acceptance import DATA, load
from common.adapter import StaleParent
from common.migration import ReviewRequired
from common.model import ValidationError
from common.queries import UnsupportedQuery
from test_migration import request


def exercise_planning(adapter, report, equal, reject):
    target=load(DATA/'ontologies/2.0.0.json')
    endpoint=load(DATA/'proposals/upstream-endpoint-rejection.json')
    parent=report['states']['S3']['state_id']
    equal('planning active parent S3',adapter.active_state,parent)
    before=adapter.inventory()
    exports={s:adapter.export_state(m['state_id']) for s,m in report['states'].items()}
    report['planning_before']={'inventory':before,'exports':exports}
    for repetition in range(2):
        impact=adapter.impact(target)
        equal('rename detailed impact oracle '+str(repetition),impact['details'],
              load(DATA/'expected/impact-rename.json'))
        bad=adapter.impact(endpoint)
        equal('endpoint detailed impact oracle '+str(repetition),bad['details'],
              load(DATA/'expected/impact-endpoint.json'))
        plan=adapter.plan_migration(target)
        # Independent complete candidate oracle; no S4 writes.
        equal('proposed S4 exact export '+str(repetition),plan['expected_export'],
              load(DATA/'expected/S4.json'))
        if repetition:
            equal('replanning exact stable artifact',plan,report['migration_plan'])
        report['migration_plan']=plan
        equal('planning complete history unchanged '+str(repetition),adapter.inventory(),before)
        reject('endpoint plan rejected '+str(repetition),ValidationError,lambda:adapter.plan_migration(endpoint))
    req=request(plan, "unreviewed-test-record")
    reject('unreviewed request rejected',ReviewRequired,lambda:adapter.migrate(req,parent))
    reject('arbitrary approval string',ReviewRequired,lambda:adapter.migrate(replace(req,review_record='approved'),parent))
    reject('review path traversal',ReviewRequired,lambda:adapter.migrate(replace(req,review_record='../rename-review'),parent))
    for field in ('plan_id','target_ontology_revision','transformation_revision'):
        reject('mismatched '+field,ReviewRequired,
               lambda field=field:adapter.migrate(replace(req,**{field:'wrong'}),parent))
    reject('stale migration expected parent',StaleParent,lambda:adapter.migrate(req,report['states']['S2']['state_id']))
    reject('stale request binding',StaleParent,
           lambda:adapter.migrate(replace(req,expected_parent=report['states']['S2']['state_id']),parent))
    reject('direct major commit cannot bypass review',ValidationError,
           lambda:adapter.commit(adapter.plan_change(target,load(DATA/'states/S4.json')),parent))
    for s,manifest in report['states'].items():
        sid=manifest['state_id']
        equal(s+' unchanged export after planning',adapter.export_state(sid),exports[s])
        for query,oracle in load(DATA/f'expected/{s}-queries.json').items():
            equal(s+' native query after planning '+query,adapter.query(query,sid),oracle)
        reject(s+' future travel query unsupported',UnsupportedQuery,lambda:adapter.query('company_travel_destinations',sid))
    report['planning_after']={'inventory':adapter.inventory(),
        'exports':{s:adapter.export_state(m['state_id']) for s,m in report['states'].items()}}
    equal('all planning/rejections byte-for-byte semantic history',report['planning_after'],
          report['planning_before'])
    return adapter
