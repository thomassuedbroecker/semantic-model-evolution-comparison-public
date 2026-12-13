# SPDX-License-Identifier: Apache-2.0
"""Transactional MongoDB history and native aggregation."""
from dataclasses import asdict
import json
from pymongo import MongoClient
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern
from common.adapter import StaleParent, UnknownState
from common.queries import resolve_query
from common.model import (ChangePlan, Snapshot, ValidationError, canonical_json,
                          canonical_rows, plan_change, validate, compatibility_report)


def plain(value):
    return json.loads(json.dumps(value))


class MongoDBAdapter:
    def __init__(self, uri, user, password, database='semantic_evolution'):
        self.client = MongoClient(uri, username=user, password=password, authSource='admin',
                                  serverSelectionTimeoutMS=15000)
        self.db = self.client[database]

    def close(self):
        self.client.close()

    def _transaction(self, function, *args):
        with self.client.start_session() as session:
            return session.with_transaction(lambda tx: function(tx, *args),
                                            read_concern=ReadConcern('snapshot'),
                                            write_concern=WriteConcern('majority'))

    _read = _transaction

    def initialize(self):
        # Validators enforce physical shapes. Semantic constraints span records
        # and ontology definitions and are revalidated by commit, below.
        shapes = {
            'active': ({'_id': 'string', 'state': ['string', 'null'], 'lock': ['int', 'long']}, []),
            'ontologies': ({'_id': 'string', 'revision': 'string', 'json': 'string'}, []),
            'states': ({'_id': 'string', 'parent': ['string', 'null'], 'ontology': 'string',
                        'sources': 'string', 'manifest': 'string', 'members': 'array',
                        'compatibility': 'string'}, ['compatibility']),
            'revisions': ({'_id': 'string', 'kind': 'string', 'logical': 'string', 'type': 'string',
                           'json': 'string', 'source': 'string', 'target': 'string', 'name': 'string'},
                          ['source', 'target', 'name'])}
        existing = self.db.list_collection_names()
        for name, (fields, optional) in shapes.items():
            properties = {key: {'bsonType': value} for key, value in fields.items()}
            if name == 'states':
                properties['members']['items'] = {'bsonType': 'string'}
            if name == 'revisions':
                properties['kind']['enum'] = ['entities', 'relationships']
            validator = {'$jsonSchema': {'bsonType': 'object', 'additionalProperties': False,
                                        'required': [key for key in fields if key not in optional],
                                        'properties': properties}}
            if name in existing:
                self.db.command('collMod', name, validator=validator,
                                validationLevel='strict', validationAction='error')
            else:
                self.db.create_collection(name, validator=validator)
        self.db.ontologies.create_index('revision', unique=True)
        self.db.states.create_index('parent', unique=True)
        self.db.revisions.create_index([('kind', 1), ('logical', 1)])
        self.db.active.update_one({'_id': 'active'}, {'$setOnInsert': {'state': None, 'lock': 0}}, upsert=True)

    def _active(self, tx):
        row = self.db.active.find_one({'_id': 'active'}, session=tx)
        if row is None:
            raise RuntimeError('Call initialize first')
        return row['state']

    @property
    def active_state(self):
        return self._read(self._active)

    def _snapshot(self, tx, state_id):
        state = self.db.states.find_one({'_id': state_id}, session=tx)
        if state is None:
            raise UnknownState(state_id)
        ontology = self.db.ontologies.find_one({'_id': state['ontology']}, session=tx)
        data = {'sources': json.loads(state['sources']), 'entities': [], 'relationships': []}
        for record in self.db.revisions.find({'_id': {'$in': state['members']}}, session=tx):
            data[record['kind']].append(json.loads(record['json']))
        snapshot = Snapshot.build(json.loads(ontology['json']), data, state['parent'])
        if (snapshot.manifest.state_id != state_id
                or plain(asdict(snapshot.manifest)) != json.loads(state['manifest'])
                or sorted(state['members']) != sorted(r[2] for r in snapshot.manifest.members)):
            raise RuntimeError('Persisted membership/identity mismatch')
        return snapshot

    def snapshot(self, state_id):
        return self._read(self._snapshot, state_id)

    validate = staticmethod(validate)

    def plan_change(self, ontology, data):
        def read(tx):
            active = self._active(tx)
            return plan_change(self._snapshot(tx, active) if active else None, ontology, data)
        return self._read(read)

    def commit(self, plan: ChangePlan, expected_parent: str | None, *, _after_staged=None):
        return self._commit(plan, expected_parent, _after_staged=_after_staged)

    def _commit(self, plan, expected_parent, *, reviewed_plan=None, _after_staged=None):
        def write(tx):
            # Write conflict on singleton serializes writers; with_transaction
            # retries the entire callback against a fresh snapshot on conflict.
            self.db.active.update_one({'_id': 'active'}, {'$inc': {'lock': 1}}, session=tx)
            active = self._active(tx)
            current = self._snapshot(tx, active) if active else None
            migration_report = None
            if reviewed_plan is not None:
                from common.migration_application import prepare_application
                candidate, migration_report, replay = prepare_application(
                    current, reviewed_plan, expected_parent,
                    lambda state: self._snapshot(tx, state))
                if replay:
                    return active
            else:
                if expected_parent != active or plan.expected_parent != active:
                    raise StaleParent(f'Expected {expected_parent}, active {active}')
                candidate = plan_change(current, json.loads(plan.snapshot.ontology_json),
                                        json.loads(plan.snapshot.data_json))
                if candidate != plan:
                    raise ValidationError('Candidate plan metadata does not match revalidated content')
            snapshot = candidate.snapshot
            manifest = snapshot.manifest
            bound = self.db.ontologies.find_one({'_id': manifest.ontology_version}, session=tx)
            if bound and bound['json'] != snapshot.ontology_json:
                raise ValidationError('Ontology version already bound to another definition')
            if candidate.no_op:
                return active
            report = None
            if current and current.ontology_json != snapshot.ontology_json:
                report = compatibility_report(json.loads(current.ontology_json),
                    json.loads(snapshot.ontology_json), [json.loads(current.data_json)])
                report['expected_parent'] = active
                if not report['compatible'] and migration_report is None:
                    raise ValidationError('Incompatible ontology; reviewed migration required')
            if migration_report is not None:
                report = migration_report
            self.db.ontologies.update_one({'_id': manifest.ontology_version}, {'$setOnInsert': {
                'revision': manifest.ontology_revision, 'json': snapshot.ontology_json}}, upsert=True, session=tx)
            data = json.loads(snapshot.data_json)
            revisions = {(kind, logical): revision for kind, logical, revision in manifest.members}
            for kind in ('entities', 'relationships'):
                for record in data[kind]:
                    doc = {'kind': kind, 'logical': record['id'], 'type': record['type'],
                           'json': canonical_json(record)}
                    if kind == 'relationships':
                        doc.update(source=record['source'], target=record['target'])
                    else:
                        doc['name'] = record['properties']['name']
                    self.db.revisions.update_one({'_id': revisions[kind, record['id']]},
                                                 {'$setOnInsert': doc}, upsert=True, session=tx)
            self.db.states.insert_one({'_id': manifest.state_id, 'parent': active,
                'ontology': manifest.ontology_version, 'sources': canonical_json(data['sources']),
                'compatibility': canonical_json(report),
                'manifest': canonical_json(plain(asdict(manifest))),
                'members': [r[2] for r in manifest.members]}, session=tx)
            self.db.active.update_one({'_id': 'active'}, {'$set': {'state': manifest.state_id}}, session=tx)
            if _after_staged:
                _after_staged(tx)
            return manifest.state_id
        return self._transaction(write)

    def export_state(self, state_id):
        snapshot = self.snapshot(state_id)
        return {'ontology': json.loads(snapshot.ontology_json), 'data': json.loads(snapshot.data_json)}

    def query(self, query_id, state_id):
        return self._read(self._query, query_id, state_id)

    def _query(self, tx, query_id, state_id):
        snapshot = self._snapshot(tx, state_id)
        spec = resolve_query(query_id, json.loads(snapshot.ontology_json))
        pipeline = [{'$match': {'_id': state_id}}, {'$set': {'endpoint': spec['start']}}]
        for relation in spec['path']:
            pipeline += [
                {'$lookup': {'from': 'revisions', 'let': {'members': '$members', 'source': '$endpoint'},
                    'pipeline': [{'$match': {'$expr': {'$and': [
                        {'$in': ['$_id', '$$members']}, {'$eq': ['$kind', 'relationships']},
                        {'$eq': ['$type', relation]}, {'$eq': ['$source', '$$source']}]}}}], 'as': 'fact'}},
                {'$unwind': '$fact'},
                {'$lookup': {'from': 'revisions', 'let': {'members': '$members', 'target': '$fact.target'},
                    'pipeline': [{'$match': {'$expr': {'$and': [
                        {'$in': ['$_id', '$$members']}, {'$eq': ['$kind', 'entities']},
                        {'$eq': ['$logical', '$$target']}]}}}], 'as': 'entity'}},
                {'$unwind': '$entity'}, {'$set': {'endpoint': '$entity.logical'}}]
        pipeline += [{'$project': {'_id': 0, 'id': '$entity.logical', 'name': '$entity.name'}}]
        return canonical_rows(list(self.db.states.aggregate(pipeline, session=tx)))

    def inventory(self):
        def read(tx):
            return {'active': self._active(tx), **{name: canonical_rows(list(self.db[name].find({}, session=tx)))
                    for name in ('ontologies', 'states', 'revisions')}}
        return self._read(read)

    def compatibility_report(self, state_id):
        def read(tx):
            self._snapshot(tx, state_id)
            state = self.db.states.find_one({'_id': state_id}, session=tx)
            return json.loads(state.get('compatibility', 'null'))
        return self._read(read)

    def impact(self, target_ontology):
        from common.migration import impact
        def read(tx):
            active = self._active(tx)
            if active is None:
                raise ValidationError('Impact requires an active state')
            return impact(self._snapshot(tx, active), target_ontology)
        return self._read(read)

    def plan_migration(self, target_ontology):
        from common.migration import plan_migration
        def read(tx):
            active = self._active(tx)
            if active is None:
                raise ValidationError('Planning requires an active state')
            return plan_migration(self._snapshot(tx, active), target_ontology)
        return self._read(read)

    def verify_migration(self, reviewed_plan, expected_parent):
        from common.migration import verify_request
        def read(tx):
            active = self._active(tx)
            return verify_request(self._snapshot(tx, active) if active else None,
                                  reviewed_plan, expected_parent)
        return self._read(read)

    def migrate(self, reviewed_plan, expected_parent, *, _after_staged=None):
        from common.adapter import ReviewedMigration
        from common.migration import ReviewRequired
        if not isinstance(reviewed_plan, ReviewedMigration):
            raise ReviewRequired("A concrete migration request is required")
        return self._commit(None, expected_parent, reviewed_plan=reviewed_plan,
                            _after_staged=_after_staged)
