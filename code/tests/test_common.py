# SPDX-License-Identifier: Apache-2.0
"""Offline checks of shared validation, versioning and canonical output; no backend claims."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import unittest
from common import (Snapshot, ValidationError, canonical_json, canonical_rows,
                    export_state, patch_report, plan_change, validate, validate_ontology)

DATA = Path(__file__).resolve().parents[2] / 'data'


def load(path):
    return json.loads((DATA / path).read_text())


class CommonContract(unittest.TestCase):
    def setUp(self):
        self.ontology = load('ontologies/1.0.0.json')
        self.data = load('states/S0.json')

    def test_explicit_exports(self):
        for state, version in [('S0', '1.0.0'), ('S1', '1.0.0'), ('S2', '1.0.1'), ('S3', '1.1.0')]:
            with self.subTest(state=state):
                snapshot = Snapshot.build(load(f'ontologies/{version}.json'), load(f'states/{state}.json'))
                self.assertEqual(export_state(snapshot), load(f'expected/{state}.json'))
                self.assertEqual(len(snapshot.manifest.members),
                                 len(load(f'states/{state}.json')['entities']) +
                                 len(load(f'states/{state}.json')['relationships']))

    def test_fixture_query_oracles(self):
        # Fixture consistency check only. Backend adapters must implement these
        # paths using Cypher/MongoDB and match the same explicit oracle files.
        catalog = load('queries.json')
        for state in ('S0', 'S1', 'S2', 'S3'):
            data = load(f'states/{state}.json')
            entities = {e['id']: e for e in data['entities']}
            oracles = load(f'expected/{state}-queries.json')
            for name, spec in catalog.items():
                if name not in oracles:
                    from common.queries import resolve_query, UnsupportedQuery
                    with self.assertRaises(UnsupportedQuery):
                        resolve_query(name, load('ontologies/1.0.1.json'))
                    continue
                ids = [spec['start']]
                for relation in spec['path']:
                    ids = [r['target'] for start in ids for r in data['relationships']
                           if r['type'] == relation and r['source'] == start]
                rows = [{'id': key, 'name': entities[key]['properties']['name']} for key in ids]
                self.assertEqual(canonical_rows(rows), canonical_rows(oracles[name]))

    def test_complete_manifest_regression(self):
        # Retained observed manifests are a regression ledger, separate from the
        # independent expected semantic exports. Never regenerate either oracle.
        ledger = json.loads((DATA.parent / 'data/expected/state-identities.json').read_text())['states']
        parent = None
        for state, version in [('S0', '1.0.0'), ('S1', '1.0.0'), ('S2', '1.0.1'),
                               ('S3', '1.1.0'), ('S4', '2.0.0')]:
            with self.subTest(state=state):
                snapshot = Snapshot.build(load(f'ontologies/{version}.json'),
                                          load(f'states/{state}.json'), parent)
                manifest = json.loads(json.dumps(asdict(snapshot.manifest)))
                self.assertEqual(canonical_json(manifest), canonical_json(ledger[state]))
                self.assertEqual(canonical_json(export_state(snapshot)),
                                 canonical_json(load(f'expected/{state}.json')))
                parent = snapshot.manifest.state_id

    def reject(self, mutate):
        data = deepcopy(self.data)
        mutate(data)
        before = canonical_json(data)
        with self.assertRaises(ValidationError):
            validate(self.ontology, data)
        self.assertEqual(canonical_json(data), before)

    def test_invalid_batch_cases(self):
        cases = {
            'unknown entity': lambda d: d['entities'][0].update(type='Alien'),
            'unknown relationship': lambda d: d['relationships'][0].update(type='ALIEN'),
            'extra entity property': lambda d: d['entities'][0]['properties'].update(extra='x'),
            'extra relationship property': lambda d: d['relationships'][0]['properties'].update(extra=1),
            'missing entity property': lambda d: d['entities'][0]['properties'].pop('name'),
            'missing relationship property': lambda d: d['relationships'][0]['properties'].pop('confirmed'),
            'wrong entity type': lambda d: d['entities'][0]['properties'].update(name=123),
            'bool coercion': lambda d: d['relationships'][0]['properties'].update(confirmed=1),
            'null required': lambda d: d['entities'][0]['properties'].update(name=None),
            'missing endpoint': lambda d: d['relationships'][0].update(target='missing'),
            'wrong endpoint type': lambda d: d['relationships'][0].update(target='moon'),
            'unknown owner': lambda d: d['relationships'][0].update(owners=['missing']),
            'endpoint not owned': lambda d: d['relationships'][0].update(owners=['lunar-itinerary']),
            'no owner': lambda d: d['entities'][0].update(owners=[]),
            'duplicate owner': lambda d: d['entities'][0]['owners'].append(d['entities'][0]['owners'][0]),
            'duplicate source': lambda d: d['sources'].append(d['sources'][0]),
            'conflicting shared ID': lambda d: d['entities'].append(dict(d['entities'][0], type='Service')),
            'duplicate fact ID': lambda d: d['relationships'].append(deepcopy(d['relationships'][0])),
            'dependency': lambda d: d.update(relationships=[r for r in d['relationships'] if r['target'] != 'orbital-flights']),
            'physical metadata': lambda d: d['entities'][0].update(timestamp='now'),
        }
        for name, mutate in cases.items():
            with self.subTest(case=name):
                self.reject(mutate)

    def test_invalid_ontology(self):
        for mutate in [lambda o: o.update(version='1'),
                       lambda o: o['relationships']['OFFERS'].update(target='Alien'),
                       lambda o: o['entities']['Company']['properties']['name'].update(type='alien'),
                       lambda o: o['dependencies'][0].update(incoming='VISITS'),
                       lambda o: o['dependencies'][0].update(minimum=True)]:
            ontology = deepcopy(self.ontology)
            mutate(ontology)
            with self.assertRaises(ValidationError):
                validate_ontology(ontology)

    def test_order_independent_noop(self):
        baseline = Snapshot.build(self.ontology, self.data)
        shuffled = deepcopy(self.data)
        for group in shuffled:
            shuffled[group].reverse()
        for entity in shuffled['entities']:
            entity['owners'].reverse()
        plan = plan_change(baseline, self.ontology, shuffled)
        self.assertTrue(plan.no_op)
        self.assertIs(plan.snapshot, baseline)
        self.assertEqual(plan.expected_parent, baseline.manifest.state_id)

    def test_content_change(self):
        baseline = Snapshot.build(self.ontology, self.data)
        plan = plan_change(baseline, self.ontology, load('states/S1.json'))
        self.assertFalse(plan.no_op)
        after = plan.snapshot.manifest
        self.assertEqual(after.ontology_revision, baseline.manifest.ontology_revision)
        self.assertEqual(after.local_schemas, baseline.manifest.local_schemas)
        self.assertNotEqual(after.content_revision, baseline.manifest.content_revision)
        self.assertNotEqual(after.state_id, baseline.manifest.state_id)
        self.assertEqual(after.parent, baseline.manifest.state_id)
        old = {(g, i): r for g, i, r in baseline.manifest.members}
        new = {(g, i): r for g, i, r in after.members}
        self.assertTrue(old.items() <= new.items())
        self.assertEqual(export_state(baseline), load('expected/S0.json'))

    def test_patch_dimensions(self):
        before = Snapshot.build(self.ontology, load('states/S1.json'))
        patch = load('ontologies/1.0.1.json')
        plan = plan_change(before, patch, load('states/S2.json'))
        after = plan.snapshot
        self.assertFalse(plan.no_op)
        self.assertEqual(before.manifest.content_revision, after.manifest.content_revision)
        self.assertEqual(before.manifest.members, after.manifest.members)
        self.assertEqual(before.manifest.local_schemas, after.manifest.local_schemas)
        self.assertNotEqual(before.manifest.state_id, after.manifest.state_id)
        self.assertNotEqual(before.manifest.ontology_revision, after.manifest.ontology_revision)
        report = patch_report(self.ontology, patch, [self.data, load('states/S1.json')])
        self.assertTrue(report['is_patch'])
        self.assertEqual(report['fixtures_checked'], 2)
        self.assertEqual(report['meaning_review'], 'pending')

    def test_counterexample_blocks_patch(self):
        patch = load('ontologies/1.0.1.json')
        patch['entities']['Service']['properties']['duration'] = {
            'type': 'integer', 'required': True, 'nullable': False}
        report = patch_report(self.ontology, patch, [self.data, load('states/S1.json')])
        self.assertFalse(report['is_patch'])
        self.assertEqual(len(report['fixture_failures']), 2)
        self.assertFalse(report['machine_contract_unchanged'])

    def test_unexercised_rule_change_blocks_patch(self):
        patch = load('ontologies/1.0.1.json')
        patch['entities']['Company']['properties']['optional'] = {
            'type': 'string', 'required': False, 'nullable': False}
        report = patch_report(self.ontology, patch, [self.data])
        self.assertFalse(report['is_patch'])
        self.assertEqual(report['fixture_failures'], [])

    def test_immutable_detached_snapshot(self):
        baseline = Snapshot.build(self.ontology, self.data)
        original = export_state(baseline)
        self.data['entities'][0]['properties']['name'] = 'changed'
        self.ontology['description'] = 'changed'
        exported = export_state(baseline)
        exported['data']['entities'].clear()
        self.assertEqual(export_state(baseline), original)
        with self.assertRaises(FrozenInstanceError):
            baseline.manifest.parent = 'other'

    def test_schema_binding_independent_of_content(self):
        baseline = Snapshot.build(self.ontology, self.data)
        changed = deepcopy(self.ontology)
        changed['version'] = '1.1.0'
        changed['entities']['Company']['schema_version'] = '1.1.0'
        snapshot = Snapshot.build(changed, self.data, baseline.manifest.state_id)
        self.assertEqual(baseline.manifest.content_revision, snapshot.manifest.content_revision)
        self.assertNotEqual(baseline.manifest.local_schemas, snapshot.manifest.local_schemas)

    def test_exact_canonical_values(self):
        rows = [{'v': 1}, {'v': True}, {'v': 1.0}, {'v': None}, {}, {'v': 1}]
        ordered = canonical_rows(rows)
        self.assertEqual(len(ordered), 6)
        self.assertEqual(canonical_rows(ordered), ordered)
        self.assertEqual(len(set(canonical_json(row) for row in ordered)), 5)
        self.assertNotEqual(canonical_json({'v': ['x', 'x']}), canonical_json({'v': ['x']}))
        for value in (float('nan'), float('inf'), {1: 'bad'}, ('not', 'json')):
            with self.assertRaises(ValidationError):
                canonical_json(value)

    def test_optional_null_differs_from_absence(self):
        baseline = Snapshot.build(self.ontology, self.data)
        self.data['entities'][0]['properties']['description'] = None
        changed = Snapshot.build(self.ontology, self.data)
        self.assertNotEqual(baseline.manifest.content_revision, changed.manifest.content_revision)

    def test_typed_property_rules(self):
        schema = self.ontology['entities']['Company']['properties']
        schema.update(count={'type':'integer','required':True,'nullable':False},
                      tags={'type':'string_list','required':True,'nullable':False})
        company = next(e for e in self.data['entities'] if e['type'] == 'Company')
        company['properties'].update(count=1, tags=['x', 'x'])
        validate(self.ontology, self.data)
        company['properties']['count'] = True
        with self.assertRaises(ValidationError):
            validate(self.ontology, self.data)


class CompatibleEvolution(unittest.TestCase):
    def test_conservative_minor(self):
        from common.model import compatibility_report
        old, new = load('ontologies/1.0.1.json'), load('ontologies/1.1.0.json')
        fixtures = [load(f'states/{s}.json') for s in ('S0', 'S1', 'S2')]
        self.assertEqual(compatibility_report(old, new, fixtures)['classification'], 'minor')
        for mutate in ('required', 'optional', 'local_schema', 'endpoint', 'dependency', 'removed', 'version'):
            bad = deepcopy(new)
            if mutate in ('required', 'optional'):
                bad['entities']['Company']['properties']['new'] = {'type':'string', 'required':mutate=='required', 'nullable':False}
            elif mutate == 'local_schema':
                bad['entities']['Service']['schema_version'] = '1.1.0'
            elif mutate == 'endpoint':
                bad['relationships']['VISITS']['target'] = 'Training'
            elif mutate == 'dependency':
                bad['dependencies'].append({'entity_type':'Destination','incoming':'VISITS','minimum':2})
            elif mutate == 'removed':
                del bad['relationships']['OFFERS']
                bad['dependencies'] = bad['dependencies'][1:]
            else:
                bad['version'] = '2.0.0'
            with self.subTest(case=mutate):
                self.assertFalse(compatibility_report(old, bad, fixtures)['compatible'])

    def test_training_rules(self):
        ontology, data = load('ontologies/1.1.0.json'), load('states/S3.json')
        validate(ontology, data)
        with self.assertRaises(ValidationError):
            validate(load('ontologies/1.0.1.json'), data)
        for case in ('orphan', 'endpoint', 'owner', 'property', 'type'):
            invalid = deepcopy(data)
            fact = next(r for r in invalid['relationships'] if r['type']=='REQUIRES')
            if case == 'orphan':
                invalid['relationships'].remove(fact)
            elif case == 'endpoint': fact['target']='moon'
            elif case == 'owner': fact['owners']=['company-overview']
            elif case == 'property': del fact['properties']['confirmed']
            else: fact['properties']['confirmed']=1
            with self.subTest(case=case), self.assertRaises(ValidationError):
                validate(ontology, invalid)
