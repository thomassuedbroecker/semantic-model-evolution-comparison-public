# SPDX-License-Identifier: Apache-2.0
"""Major-change planning and rejection checks; no applied migration evidence."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from common.adapter import ReviewedMigration
from common.migration import plan_migration, impact, verify_review, ReviewRequired, verify_request
from common.model import Snapshot, ValidationError, canonical_json
from common.queries import resolve_query, UnsupportedQuery

DATA = Path(__file__).resolve().parents[2] / 'data'
def load(name): return json.loads((DATA / name).read_text())
def current():
    parent = None
    for s,v in [('S0','1.0.0'),('S1','1.0.0'),('S2','1.0.1'),('S3','1.1.0')]:
        snap = Snapshot.build(load(f'ontologies/{v}.json'),load(f'states/{s}.json'),parent)
        parent = snap.manifest.state_id
    return snap

def request(plan, record='rename-review'):
    return ReviewedMigration(plan['plan_id'],plan['expected_parent'],plan['target_ontology']['revision'],
                             plan['transformation_revision'],record)


class MajorPlanning(unittest.TestCase):
    def test_exact_impact_oracles(self):
        for name,path in [('rename','ontologies/2.0.0.json'),('endpoint','proposals/upstream-endpoint-rejection.json')]:
            self.assertEqual(canonical_json(impact(current(),load(path))['details']),
                             canonical_json(load(f'expected/impact-{name}.json')))

    def test_deterministic_transform_and_oracles(self):
        snap = current(); before=(snap.ontology_json,snap.data_json)
        plan = plan_migration(snap,load('ontologies/2.0.0.json'))
        self.assertEqual(plan,plan_migration(snap,load('ontologies/2.0.0.json')))
        self.assertEqual(plan['expected_export'],load('expected/S4.json'))
        self.assertEqual(before,(snap.ontology_json,snap.data_json))
        for old,new in zip(json.loads(snap.data_json)['relationships'],plan['expected_export']['data']['relationships']):
            transformed=deepcopy(old)
            if transformed['type']=='VISITS': transformed['type']='TRAVELS_TO'
            self.assertEqual(canonical_json(new),canonical_json(transformed))
        self.assertEqual(plan['expected_manifest']['local_schemas'],
            [[g, 'TRAVELS_TO' if n=='VISITS' else n,v] for g,n,v in sorted(snap.manifest.local_schemas,
                key=lambda x:(x[0], 'TRAVELS_TO' if x[1]=='VISITS' else x[1]))])

    def test_endpoint_no_automatic_transformation(self):
        with self.assertRaises(ValidationError):
            plan_migration(current(),load('proposals/upstream-endpoint-rejection.json'))

    def test_query_capabilities(self):
        old,new=load('ontologies/1.1.0.json'),load('ontologies/2.0.0.json')
        resolve_query('company_destinations',old)
        resolve_query('company_travel_destinations',new)
        with self.assertRaises(UnsupportedQuery): resolve_query('company_destinations',new)
        with self.assertRaises(UnsupportedQuery): resolve_query('company_travel_destinations',old)

    def test_concrete_review_resolution(self):
        plan=plan_migration(current(),load('ontologies/2.0.0.json')); req=request(plan)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ReviewRequired): verify_review(plan,req,directory)
            # Synthetic records in an isolated test directory; never project approvals.
            record={**req.__dict__,'source_ontology_revision':plan['source_ontology']['revision'],
                    'status':'approved','origin':'human','reviewer':'synthetic-test',
                    'evidence':'synthetic test only','reviewed_at':'synthetic test'}
            path=Path(directory)/'rename-review.json'
            path.write_text(json.dumps(record))
            self.assertEqual(verify_review(plan,req,directory),record)
            for k in ('plan_id','expected_parent','target_ontology_revision','transformation_revision',
                      'source_ontology_revision','status','origin','reviewer','evidence','reviewed_at'):
                bad={**record,k:'wrong' if k not in ('reviewer','evidence','reviewed_at') else ''}
                path.write_text(json.dumps(bad))
                with self.subTest(field=k),self.assertRaises(ReviewRequired): verify_review(plan,req,directory)
            path.write_text(json.dumps(record))
            for k in ('plan_id','expected_parent','target_ontology_revision','transformation_revision'):
                with self.subTest(request=k),self.assertRaises(ReviewRequired):
                    verify_review(plan,replace(req,**{k:'wrong'}),directory)
            for value in ('approved','../rename-review',''):
                with self.assertRaises(ReviewRequired): verify_review(plan,replace(req,review_record=value),directory)

    def test_replanning_invalidates_binding(self):
        snap=current(); target=load('ontologies/2.0.0.json'); plan=plan_migration(snap,target)
        changed=Snapshot.build(json.loads(snap.ontology_json),json.loads(snap.data_json),'different-parent')
        self.assertNotEqual(plan['plan_id'],plan_migration(changed,target)['plan_id'])
        changed_target=deepcopy(target); changed_target['description']='changed'
        with self.assertRaises(ValidationError): plan_migration(snap,changed_target)
        with self.assertRaises(ReviewRequired): verify_request(snap,request(plan, "unreviewed-test-record"),snap.manifest.state_id)

    def test_transformation_change_invalidates_saved_review(self):
        from unittest.mock import patch
        snap=current(); plan=plan_migration(snap,load('ontologies/2.0.0.json'))
        with patch('common.migration.transformation_identity',return_value='changed-implementation'):
            self.assertNotEqual(plan['plan_id'],plan_migration(snap,load('ontologies/2.0.0.json'))['plan_id'])
            with self.assertRaises(ReviewRequired): verify_request(snap,request(plan),snap.manifest.state_id)
