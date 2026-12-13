# SPDX-License-Identifier: Apache-2.0
"""Native S-empty → S0 acceptance, without later labs."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path

from common.adapter import StaleParent
from common.model import ValidationError, canonical_json, canonical_rows

ROOT = Path(__file__).resolve().parents[2]


def load(path):
    return json.loads((ROOT / path).read_text())


def invalid_batches(data):
    """Independent counterexamples, exercised at planning and commit boundaries."""
    for case in ('entity type', 'fact type', 'entity property', 'fact property',
                 'name type', 'confirmed type', 'missing name', 'null name',
                 'missing confirmed', 'null confirmed', 'missing endpoint',
                 'endpoint type', 'unknown owner', 'empty owner', 'endpoint owner',
                 'dependency', 'conflicting shared ID'):
        value = deepcopy(data)
        entity, fact = value['entities'][0], value['relationships'][0]
        if case == 'entity type': entity['type'] = 'Unknown'
        elif case == 'fact type': fact['type'] = 'Unknown'
        elif case == 'entity property': entity['properties']['unknown'] = 'bad'
        elif case == 'fact property': fact['properties']['unknown'] = 'bad'
        elif case == 'name type': entity['properties']['name'] = 1
        elif case == 'confirmed type': fact['properties']['confirmed'] = 1
        elif case == 'missing name': del entity['properties']['name']
        elif case == 'null name': entity['properties']['name'] = None
        elif case == 'missing confirmed': del fact['properties']['confirmed']
        elif case == 'null confirmed': fact['properties']['confirmed'] = None
        elif case == 'missing endpoint': fact['target'] = 'missing'
        elif case == 'endpoint type': fact['target'] = 'galaxium'
        elif case == 'unknown owner': entity['owners'] = ['unknown']
        elif case == 'empty owner': entity['owners'] = []
        elif case == 'endpoint owner': fact['owners'] = list(value['sources'])
        elif case == 'dependency': value['relationships'] = []
        else:
            duplicate = deepcopy(entity)
            duplicate['properties']['name'] = 'Conflicting definition'
            value['entities'].append(duplicate)
        yield case, value


def exercise_s0(adapter, backend, record):
    from native_acceptance import exercise_native
    record['checks'] = []

    def equal(name, actual, expected):
        # JSON encoding normalizes tuples only; preserves bool/int/null/absence.
        actual = json.loads(json.dumps(actual))
        expected = json.loads(json.dumps(expected))
        ok = canonical_json(actual) == canonical_json(expected)
        record['checks'].append(dict(name=name, result='PASS' if ok else 'FAIL',
                                     actual=actual, expected=expected))
        if not ok:
            raise AssertionError(name)

    def reject(name, error, function):
        before = adapter.inventory()
        try:
            function()
        except error as caught:
            equal(name, type(caught).__name__, error.__name__)
        else:
            raise AssertionError(name + ' did not reject')
        equal(name + ': complete inventory unchanged', adapter.inventory(), before)

    equal('requires S-empty', adapter.active_state, None)
    if backend == 'neo4j':
        record['physical_schema'] = adapter._read(lambda tx: tx.run(
            'SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties '
            'RETURN name, type, labelsOrTypes, properties').data())
        record['server'] = adapter._read(lambda tx: tx.run(
            'CALL dbms.components() YIELD name, versions, edition RETURN name, versions, edition').data())
    else:
        record['physical_schema'] = {
            item['name']: {'options': item['options'],
                           'indexes': list(adapter.db[item['name']].list_indexes())}
            for item in adapter.db.list_collections()}
        record['server'] = adapter.client.server_info()['version']
    ontology = load('data/ontologies/1.0.0.json')
    data = load('data/states/S0.json')
    plan = adapter.plan_change(ontology, data)

    def staged_abort(tx):
        equal('staged initial state visible inside transaction',
              asdict(adapter._snapshot(tx, plan.snapshot.manifest.state_id).manifest),
              load('data/expected/state-identities.json')['states']['S0'])
        raise RuntimeError('Deliberate rollback after all initial writes')

    reject('initial ontology/membership/pointer rollback', RuntimeError,
           lambda: adapter.commit(plan, None, _after_staged=staged_abort))
    state = adapter.commit(plan, None)
    equal('exact S0 identity', state, load('data/expected/state-identities.json')['states']['S0']['state_id'])
    equal('all four dimensions and nine member revisions', asdict(adapter.snapshot(state).manifest),
          load('data/expected/state-identities.json')['states']['S0'])
    record['export'] = adapter.export_state(state)
    equal('independent S0 export oracle', record['export'], load('data/expected/S0.json'))
    record['queries'] = {}
    for query, expected in load('data/expected/S0-queries.json').items():
        record['queries'][query] = adapter.query(query, state)
        equal('native S0 query ' + query, record['queries'][query], expected)
    replay = adapter.plan_change(ontology, data)
    before = adapter.inventory()
    equal('identical replay returns S0', adapter.commit(replay, state), state)
    equal('replay preserves inventory', adapter.inventory(), before)
    reject('stale expected parent', StaleParent, lambda: adapter.commit(replay, None))
    reject('forged manifest', ValidationError, lambda: adapter.commit(replace(replay,
        snapshot=replace(replay.snapshot, manifest=replace(replay.snapshot.manifest, state_id='forged'))), state))
    for case, invalid in invalid_batches(data):
        reject('planning rejects ' + case, ValidationError, lambda: adapter.plan_change(ontology, invalid))
        forged = replace(replay, snapshot=replace(replay.snapshot, data_json=canonical_json(invalid)))
        reject('commit rejects ' + case, ValidationError, lambda: adapter.commit(forged, state))

    extra = deepcopy(data)
    extra['entities'][0]['properties']['description'] = None
    fact = deepcopy(next(r for r in extra['relationships'] if r['type'] == 'OFFERS' and r['target'] == 'lunar-excursions'))
    fact['id'] = 'lab0-duplicate-offer'
    fact['properties']['confirmed'] = False
    extra['relationships'].append(fact)
    probe = adapter.plan_change(ontology, extra)

    def query_abort(tx):
        equal('typed false/null/absent export', json.loads(adapter._snapshot(tx, probe.snapshot.manifest.state_id).data_json),
              json.loads(probe.snapshot.data_json))
        for query, row in [('company_services', {'id': 'lunar-excursions', 'name': 'Lunar Excursions'}),
                           ('company_destinations', {'id': 'moon', 'name': 'Moon'})]:
            equal('native duplicate path ' + query, adapter._query(tx, query, probe.snapshot.manifest.state_id),
                  canonical_rows(record['queries'][query] + [row]))
        raise RuntimeError('Deliberate rollback after native duplicate-path queries')

    reject('typed duplicate-path rollback', RuntimeError,
           lambda: adapter.commit(probe, state, _after_staged=query_abort))
    exercise_native(adapter, backend, equal)
    record['inventory'] = adapter.inventory()
    equal('final active S0', adapter.active_state, state)
