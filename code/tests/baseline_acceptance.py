# SPDX-License-Identifier: Apache-2.0
"""Shared real-backend S0/S1 acceptance.

Each adapter executes its own native queries; only case orchestration is shared.
"""
from dataclasses import asdict, replace
import json
from pathlib import Path
from common.adapter import StaleParent, UnknownState
from common.model import Snapshot, ValidationError, canonical_json

DATA = Path(__file__).resolve().parents[2] / 'data'

def load(path):
    return json.loads(path.read_text())

def exercise(adapter, backend, report, equal, reject, lifecycle, verify_only=False):
    ontology = load(DATA / 'ontologies/1.0.0.json')
    inputs = {state: load(DATA / f'states/{state}.json') for state in ('S0', 'S1')}
    s0 = Snapshot.build(ontology, inputs['S0'])
    s1 = Snapshot.build(ontology, inputs['S1'], s0.manifest.state_id)
    report['states'] = {'S0': asdict(s0.manifest), 'S1': asdict(s1.manifest)}
    if not verify_only:
        equal('empty initial active pointer', adapter.active_state, None)
        def fail(tx):
            if backend.staged_state_count(adapter, tx) == 0:
                raise AssertionError('Failure hook ran before writes')
            raise RuntimeError('Injected failure after all staged writes')
        p0 = adapter.plan_change(ontology, inputs['S0'])
        reject('initial ontology/state staged rollback', RuntimeError,
               lambda: adapter.commit(p0, None, _after_staged=fail))
        equal('commit S0', adapter.commit(p0, None), s0.manifest.state_id)
        # Keep a no-op captured at S0 and reject it after S1 is active.
        stale_noop = adapter.plan_change(ontology, inputs['S0'])
        p1 = adapter.plan_change(ontology, inputs['S1'])
        reject('S1 staged rollback', RuntimeError,
               lambda: adapter.commit(p1, s0.manifest.state_id, _after_staged=fail))
        invalid = json.loads(canonical_json(inputs['S1']))
        invalid['entities'][0]['properties']['name'] = 1
        forged = replace(p1, snapshot=replace(p1.snapshot, data_json=canonical_json(invalid)))
        reject('invalid multi-edit candidate revalidated at commit', ValidationError,
               lambda: adapter.commit(forged, s0.manifest.state_id))
        reject('forged manifest rejected', ValidationError,
               lambda: adapter.commit(replace(p1, snapshot=replace(p1.snapshot,
                   manifest=replace(p1.snapshot.manifest, state_id='forged'))), s0.manifest.state_id))
        equal('S1 batch commits exactly one state', adapter.commit(p1, s0.manifest.state_id),
              s1.manifest.state_id)
        reject('stale content plan', StaleParent, lambda: adapter.commit(p1, s0.manifest.state_id))
        reject('stale no-op plan', StaleParent,
               lambda: adapter.commit(stale_noop, s0.manifest.state_id))
    equal('active state is S1', adapter.active_state, s1.manifest.state_id)
    for state in ('S1', 'S0', 'S1'):
        snapshot = s0 if state == 'S0' else s1
        state_id = snapshot.manifest.state_id
        equal(state + ' four version dimensions / exact membership',
              asdict(adapter.snapshot(state_id).manifest), asdict(snapshot.manifest))
        actual = adapter.export_state(state_id)
        expected = load(DATA / f'expected/{state}.json')
        equal(state + ' explicit export oracle', actual, expected)
        report['outputs'][state] = {'export': actual, 'queries': {}}
        for query, expected_rows in load(DATA / f'expected/{state}-queries.json').items():
            actual_rows = adapter.query(query, state_id)
            equal(state + ' native query ' + query, actual_rows, expected_rows)
            report['outputs'][state]['queries'][query] = actual_rows
    before = adapter.inventory()
    replay = adapter.plan_change(ontology, inputs['S1'])
    equal('replay detected as no-op', replay.no_op, True)
    equal('replay returns S1', adapter.commit(replay, s1.manifest.state_id), s1.manifest.state_id)
    equal('replay creates no history', adapter.inventory(), before)
    reject('no-op checks supplied parent', StaleParent, lambda: adapter.commit(replay, None))
    altered = json.loads(canonical_json(ontology))
    altered['description'] += ' changed'
    reject('ontology version rebinding', ValidationError,
           lambda: adapter.commit(adapter.plan_change(altered, inputs['S1']), s1.manifest.state_id))
    for mutation in ('property', 'endpoint', 'dependency', 'owner', 'duplicate', 'type'):
        invalid = json.loads(canonical_json(inputs['S1']))
        if mutation == 'property':
            invalid['entities'][0]['properties']['unknown'] = 'bad'
        elif mutation == 'endpoint':
            invalid['relationships'][0]['target'] = 'missing'
        elif mutation == 'dependency':
            invalid['relationships'] = []
        elif mutation == 'owner':
            invalid['entities'][0]['owners'] = ['unknown']
        elif mutation == 'duplicate':
            invalid['entities'].append(invalid['entities'][0])
        else:
            invalid['relationships'][0]['properties']['confirmed'] = 1
        # These batches contain the legitimate S1 edits and an invalid edit.
        reject('invalid ' + mutation + ' batch', ValidationError,
               lambda: adapter.plan_change(ontology, invalid))
        forged = replace(replay, snapshot=replace(replay.snapshot, data_json=canonical_json(invalid)))
        reject('commit revalidates invalid ' + mutation, ValidationError,
               lambda: adapter.commit(forged, s1.manifest.state_id))
    # Real queries and exact JSON roundtrip in a deliberately aborted transaction:
    # duplicate paths, boolean false, explicit null and absent optional properties.
    if not verify_only:
        extra = json.loads(canonical_json(inputs['S1']))
        extra['entities'][0]['properties']['description'] = None
        fact = next(r for r in extra['relationships'] if r['type'] == 'OFFERS' and r['target'] == 'lunar-excursions')
        duplicate = json.loads(canonical_json(fact))
        duplicate['id'] = 'acceptance-extra-offer'
        duplicate['properties']['confirmed'] = False
        extra['relationships'].append(duplicate)
        plan = adapter.plan_change(ontology, extra)
        def inspect_and_fail(tx):
            snapshot = adapter._snapshot(tx, plan.snapshot.manifest.state_id)
            equal('staged typed/null/absent export', json.loads(snapshot.data_json),
                  json.loads(plan.snapshot.data_json))
            for query, extra_row in [('company_services', {'id': 'lunar-excursions', 'name': 'Lunar Excursions'}),
                                     ('company_destinations', {'id': 'moon', 'name': 'Moon'})]:
                from common.model import canonical_rows
                expected = load(DATA / 'expected/S1-queries.json')[query] + [extra_row]
                actual = adapter._query(tx, query, plan.snapshot.manifest.state_id)
                equal('staged duplicate-path ' + query, actual, canonical_rows(expected))
                report.setdefault('staged_outputs', {})[query] = actual
            raise RuntimeError('Injected rollback after typed duplicate-path queries')
        reject('typed duplicate-path transaction rollback', RuntimeError,
               lambda: adapter.commit(plan, s1.manifest.state_id, _after_staged=inspect_and_fail))
    reject('unknown historical export', UnknownState, lambda: adapter.export_state('unknown'))
    reject('unknown historical query state', UnknownState,
           lambda: adapter.query('company_services', 'unknown'))
    reject('unknown query ID', KeyError, lambda: adapter.query('unknown', s0.manifest.state_id))
    before_impact = adapter.inventory()
    equal('unchanged ontology impact', adapter.impact(ontology)['classification'], 'unchanged')
    equal('impact is read only', adapter.inventory(), before_impact)
    reject('missing migration request', ValidationError, lambda: adapter.migrate(None, s1.manifest.state_id))
    equal('exactly two committed states', backend.state_count(adapter), 2)
    before = adapter.inventory()
    adapter.close()
    lifecycle('restart')
    adapter = backend.connect()
    adapter.initialize()
    equal('restart retains exact active pointer and history', adapter.inventory(), before)
    for state in ('S1', 'S0', 'S1'):
        state_id = report['states'][state]['state_id']
        equal(state + ' export after restart', adapter.export_state(state_id),
              report['outputs'][state]['export'])
        for query, rows in report['outputs'][state]['queries'].items():
            equal(state + ' native query after restart ' + query, adapter.query(query, state_id), rows)
    equal('historical reads preserve active pointer', adapter.active_state, s1.manifest.state_id)
    return adapter
