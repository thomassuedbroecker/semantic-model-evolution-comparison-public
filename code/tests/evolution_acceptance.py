# SPDX-License-Identifier: Apache-2.0
"""Shared cases, actual native queries on each store."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
from baseline_acceptance import DATA, load
from common.adapter import StaleParent
from common.model import Snapshot, ValidationError, canonical_json
from common.queries import UnsupportedQuery


def exercise_evolution(adapter, backend, report, equal, reject, lifecycle, verify_only=False):
    versions = {'S0':'1.0.0', 'S1':'1.0.0', 'S2':'1.0.1', 'S3':'1.1.0'}
    ontologies = {s: load(DATA / f'ontologies/{v}.json') for s,v in versions.items()}
    data = {s: load(DATA / f'states/{s}.json') for s in versions}
    snapshots = {}
    parent = None
    for s in versions:
        snapshots[s] = Snapshot.build(ontologies[s], data[s], parent)
        parent = snapshots[s].manifest.state_id
    report['states'] = {s: asdict(v.manifest) for s,v in snapshots.items()}
    s1, s2, s3 = [snapshots[s].manifest.state_id for s in ('S1','S2','S3')]

    if not verify_only:
        for s in ('S2', 'S3'):
            previous = 'S1' if s == 'S2' else 'S2'
            active = snapshots[previous].manifest.state_id
            equal(s+' initial parent', adapter.active_state, active)
            before = adapter.inventory()
            impact = adapter.impact(ontologies[s])
            equal(s+' classification', impact['classification'], 'patch' if s=='S2' else 'minor')
            equal(s+' meaning review pending', impact['meaning_review'], 'pending')
            equal(s+' read-only compatible impact', adapter.inventory(), before)
            if s == 'S2':
                bad = deepcopy(ontologies[s])
                bad['entities']['Service']['properties']['new_required'] = {'type':'string','required':True,'nullable':False}
                candidate_data = deepcopy(data[s])
                for entity in candidate_data['entities']:
                    if entity['type']=='Service': entity['properties']['new_required']='counterexample'
                bad_impact = adapter.impact(bad)
                equal('required-property counterexample blocks patch', bad_impact['patch_report']['is_patch'], False)
                equal('counterexample old fixture fails', len(bad_impact['patch_report']['fixture_failures']), 1)
                reject('required-property patch commit rejected', ValidationError,
                       lambda: adapter.commit(adapter.plan_change(bad, candidate_data), active))
                equal('S2 same content', snapshots[s].manifest.content_revision, snapshots[previous].manifest.content_revision)
                equal('S2 same record revisions', snapshots[s].manifest.members, snapshots[previous].manifest.members)
                equal('S2 same local schemas', snapshots[s].manifest.local_schemas, snapshots[previous].manifest.local_schemas)
            else:
                reject('S3 facts invalid under 1.0.1', ValidationError,
                       lambda: adapter.plan_change(ontologies['S2'], data['S3']))
                for old in ('S0','S1','S2'):
                    adapter.validate(ontologies[s], data[old])
                # Stage an old valid batch under the minor ontology, execute actual
                # queries against that representation, and abort without history.
                old_plan = adapter.plan_change(ontologies[s], data['S2'])
                def old_queries(tx):
                    for q, expected in load(DATA/'expected/S2-queries.json').items():
                        equal('minor preserves old input/query '+q, adapter._query(tx,q,old_plan.snapshot.manifest.state_id), expected)
                    equal('new ontology without training facts', adapter._query(tx,'company_training_requirements',old_plan.snapshot.manifest.state_id), [])
                    raise RuntimeError('Abort old-input minor probe')
                reject('minor old-input query probe rollback', RuntimeError,
                       lambda: adapter.commit(old_plan,active,_after_staged=old_queries))
                for case in ('orphan','endpoint','owner','type','property'):
                    invalid = deepcopy(data[s])
                    fact = next(r for r in invalid['relationships'] if r['type']=='REQUIRES')
                    if case=='orphan': invalid['relationships'].remove(fact)
                    elif case=='endpoint': fact['target']='moon'
                    elif case=='owner': fact['owners']=['company-overview']
                    elif case=='property': del fact['properties']['confirmed']
                    else: fact['properties']['confirmed']=1
                    reject('invalid Training '+case+' plan',ValidationError,
                           lambda: adapter.plan_change(ontologies[s],invalid))
                    valid = adapter.plan_change(ontologies[s],data[s])
                    forged = replace(valid,snapshot=replace(valid.snapshot,data_json=canonical_json(invalid)))
                    reject('invalid Training '+case+' commit',ValidationError,
                           lambda: adapter.commit(forged,active))
                old_schemas = set(snapshots['S2'].manifest.local_schemas)
                equal('S3 retains old local schemas', sorted(old_schemas & set(snapshots[s].manifest.local_schemas)), sorted(old_schemas))
            plan = adapter.plan_change(ontologies[s], data[s])
            stale_noop = adapter.plan_change(ontologies[previous],data[previous])
            count = backend.state_count(adapter)
            def fail(tx):
                equal(s+' staged state exists', backend.staged_state_count(adapter,tx), count+1)
                # Prove ontology binding, full membership and explicit report staged
                # with the data, before rolling back the whole transaction.
                equal(s+' staged selected ontology', json.loads(adapter._snapshot(tx,plan.snapshot.manifest.state_id).ontology_json), ontologies[s])
                raise RuntimeError('Injected evolution failure after staging')
            reject(s+' staged evolution rollback', RuntimeError,
                   lambda: adapter.commit(plan,active,_after_staged=fail))
            equal(s+' commits', adapter.commit(plan,active), snapshots[s].manifest.state_id)
            equal(s+' one new state',backend.state_count(adapter),count+1)
            equal(s+' persisted report',adapter.compatibility_report(snapshots[s].manifest.state_id),impact)
            reject(s+' stale evolution', StaleParent, lambda:adapter.commit(plan,active))
            reject(s+' stale no-op', StaleParent, lambda:adapter.commit(stale_noop,active))
            before=adapter.inventory()
            replay=adapter.plan_change(ontologies[s],data[s])
            equal(s+' no-op detected',replay.no_op,True)
            equal(s+' no-op returns current',adapter.commit(replay,snapshots[s].manifest.state_id),snapshots[s].manifest.state_id)
            equal(s+' no-op preserves history',adapter.inventory(),before)
        reject('breaking change blocked',ValidationError,lambda:adapter.commit(
            adapter.plan_change({**ontologies['S3'],'version':'2.0.0'},data['S3']),s3))
    equal('four committed states',backend.state_count(adapter),4)
    for s in ('S3','S0','S2','S1','S3'):
        state=snapshots[s].manifest.state_id
        equal(s+' complete persisted manifest',asdict(adapter.snapshot(state).manifest),asdict(snapshots[s].manifest))
        actual=adapter.export_state(state)
        equal(s+' explicit export',actual,load(DATA/f'expected/{s}.json'))
        report['outputs'][s]={'export':actual,'queries':{}}
        for q,expected in load(DATA/f'expected/{s}-queries.json').items():
            rows=adapter.query(q,state)
            equal(s+' native '+q,rows,expected)
            report['outputs'][s]['queries'][q]=rows
        if s!='S3':
            reject(s+' historical training query unsupported',UnsupportedQuery,lambda:adapter.query('company_training_requirements',state))
        if s in ('S2','S3'):
            saved=adapter.compatibility_report(state)
            equal(s+' retained classification',saved['classification'],'patch' if s=='S2' else 'minor')
            report['outputs'][s]['compatibility']=saved
    before=adapter.inventory()
    adapter.close()
    lifecycle('restart')
    adapter=backend.connect(); adapter.initialize()
    equal('S0–S3 exact history after restart',adapter.inventory(),before)
    for s in ('S2','S0','S3','S1'):
        state=snapshots[s].manifest.state_id
        equal(s+' export after evolution restart',adapter.export_state(state),report['outputs'][s]['export'])
        for q,rows in report['outputs'][s]['queries'].items():
            equal(s+' native after evolution restart '+q,adapter.query(q,state),rows)
        if s!='S3':
            try: adapter.query('company_training_requirements',state)
            except UnsupportedQuery: outcome='UnsupportedQuery'
            else: outcome='unexpected success'
            equal(s+' unsupported after restart',outcome,'UnsupportedQuery')
    equal('historical evolution reads preserve S3',adapter.active_state,s3)
    return adapter
