# SPDX-License-Identifier: Apache-2.0
"""Migration transaction preparation: synthetic reviews, no database evidence."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from common import migration
from common.adapter import StaleParent
from common.migration import ReviewRequired
from common.migration_application import prepare_application
from common.model import Snapshot
from test_migration import current, load, request


class MajorApplication(unittest.TestCase):
    def setUp(self):
        self.source=current()
        self.parent=self.source.manifest.state_id
        self.plan=migration.plan_migration(self.source,load('ontologies/2.0.0.json'))
        self.req=request(self.plan,'synthetic-only')
        self.directory=tempfile.TemporaryDirectory(prefix='synthetic-review-')
        self.addCleanup(self.directory.cleanup)
        self.registry=Path(self.directory.name)
        (self.registry/'reviews').mkdir()
        self.saved=self.registry/(self.plan['plan_id']+'.json')
        self.saved.write_text(json.dumps(self.plan))
        self.record={**self.req.__dict__,'source_ontology_revision':self.plan['source_ontology']['revision'],
            'origin':'human','status':'approved','reviewer':'SYNTHETIC ONLY',
            'reviewed_at':'synthetic-test','evidence':'SYNTHETIC TEST; no human approval'}
        (self.registry/'reviews/synthetic-only.json').write_text(json.dumps(self.record))
        self.patcher=patch.object(migration,'PLAN_DIR',self.registry)
        self.patcher.start();self.addCleanup(self.patcher.stop)

    def prepare(self,current_state=None,req=None,parent=None):
        return prepare_application(current_state or self.source,req or self.req,parent or self.parent,
                                   lambda sid:self.source if sid==self.parent else None)

    def test_valid_review_builds_exact_result_and_report(self):
        candidate,report,replay=self.prepare()
        self.assertFalse(replay)
        self.assertEqual(candidate.snapshot.manifest.state_id,self.plan['expected_manifest']['state_id'])
        self.assertEqual(json.loads(candidate.snapshot.data_json),self.plan['expected_export']['data'])
        self.assertEqual(report['review'],self.record)
        self.assertEqual(report['plan_id'],self.plan['plan_id'])
        self.assertEqual(report['resulting_state_id'],candidate.snapshot.manifest.state_id)
        # Unchanged entity revisions, exactly one changed fact, independent schemas.
        old={(g,i):r for g,i,r in self.source.manifest.members}
        new={(g,i):r for g,i,r in candidate.snapshot.manifest.members}
        changed=[key for key in old if old[key]!=new[key]]
        self.assertEqual(changed,[('relationships','lunar-itinerary:lunar-excursions:VISITS:moon')])

    def test_exact_replay_and_stale_or_changed_result(self):
        candidate,_,_=self.prepare()
        replay,_,noop=self.prepare(candidate.snapshot)
        self.assertTrue(noop)
        self.assertEqual(replay,candidate)
        data=json.loads(candidate.snapshot.data_json)
        data['entities'][0]['properties']['name']='changed result'
        changed=Snapshot.build(json.loads(candidate.snapshot.ontology_json),data,self.parent)
        with self.assertRaises(StaleParent):self.prepare(changed)
        with self.assertRaises(StaleParent):self.prepare(parent='stale')
        with self.assertRaises(ReviewRequired):self.prepare(candidate.snapshot,replace(self.req,plan_id='wrong'))

    def test_replay_revalidates_review_and_transformation(self):
        candidate,_,_=self.prepare()
        (self.registry/'reviews/synthetic-only.json').write_text(json.dumps({**self.record,'status':'pending'}))
        with self.assertRaises(ReviewRequired):self.prepare(candidate.snapshot)
        (self.registry/'reviews/synthetic-only.json').write_text(json.dumps(self.record))
        with patch.object(migration,'transformation_identity',return_value='changed'):
            with self.assertRaises(ReviewRequired):self.prepare(candidate.snapshot)

    def test_saved_output_tampering_is_not_trusted(self):
        for case in ('endpoint','property','owner','dependency'):
            bad=deepcopy(self.plan)
            if case=='dependency':bad['expected_export']['data']['relationships']=[]
            else:
                fact=bad['expected_export']['data']['relationships'][0]
                if case=='endpoint':fact['target']='missing'
                elif case=='owner':fact['owners']=['unknown']
                else:fact['properties']['confirmed']=1
            self.saved.write_text(json.dumps(bad))
            with self.subTest(case=case),self.assertRaises(ReviewRequired):self.prepare()
