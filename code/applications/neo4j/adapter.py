# SPDX-License-Identifier: Apache-2.0
"""Immutable Neo4j history as a typed property graph with state-scoped Cypher.

Physical model (see docs/architecture.md):

- An entity revision is one node labelled ``:Entity`` plus its ontology type
  (``:Entity:Company``), with ``id``, the domain properties as native Neo4j
  properties (``name`` …) and ``_revision`` (exact revision hash). Entity revision
  nodes are immutable and shared by every state that contains them.
- A source is a ``:Source {id}`` node; ownership is ``(:Source)-[:MENTIONS]->(:Entity)``.
- A fact is a native relationship typed by its ontology relationship type
  (``-[:OFFERS]->``) between two entity revisions, with ``id``, its domain
  properties as native properties, ``_owners``, ``_revision`` and ``_state``.
  Each state gets its own set of fact relationships; older ones are never changed.
- A state is a ``:State`` node: ``-[:USES]->(:Ontology)``, ``-[:MEMBER]->(:Entity)``,
  ``-[:HAS_SOURCE]->(:Source)`` and ``-[:PREVIOUS]->(:State)`` for its parent.
- Neo4j cannot store null properties, so declared properties that are explicitly
  null are listed in ``_nulls``; an absent property is neither stored nor listed.

Use applications.neo4j.adapter (PYTHONPATH=code:code/applications) so the
physical adapter directory does not shadow the official neo4j driver package.
"""
from dataclasses import asdict
import json
from neo4j import GraphDatabase
from common.adapter import StaleParent, UnknownState
from common.queries import resolve_query
from common.model import (Snapshot, ChangePlan, ValidationError, canonical_json,
                          canonical_rows, plan_change, validate, compatibility_report)

ENTITY = 'Entity'
SYSTEM_KEYS = ('id', '_revision', '_nulls', '_owners', '_state')


def _name(identifier):
    """Quote an ontology type name as a Cypher label or relationship type."""
    return '`' + identifier.replace('`', '``') + '`'


def _native(properties):
    """Split domain properties into storable values and explicit nulls."""
    for key in properties:
        if key in SYSTEM_KEYS or key.startswith('_'):
            raise ValidationError(f'Property name reserved by the Neo4j graph model: {key}')
    values = {k: v for k, v in properties.items() if v is not None}
    nulls = sorted(k for k, v in properties.items() if v is None)
    return values, nulls or None


def _domain(stored):
    """Rebuild domain properties from native values and the explicit-null list."""
    properties = {k: v for k, v in stored.items() if k not in SYSTEM_KEYS}
    for key in stored.get('_nulls') or ():
        properties[key] = None
    return properties


def _entity_type(labels):
    others = [label for label in labels if label != ENTITY]
    if len(others) > 1:
        raise RuntimeError(f'Entity revision has several type labels: {others}')
    return others[0] if others else ENTITY


class Neo4jAdapter:
    def __init__(self, uri, user, password, database='neo4j'):
        # Typed paths name relationship types that may not exist yet in an older
        # state (REQUIRES before S3); the server's "type does not exist" warning
        # is expected there, so warnings are not requested.
        self.driver = GraphDatabase.driver(uri, auth=(user, password),
                                           notifications_min_severity='OFF')
        self.database = database

    def close(self):
        self.driver.close()

    def _read(self, function, *args):
        with self.driver.session(database=self.database) as session:
            return session.execute_read(function, *args)

    def initialize(self):
        with self.driver.session(database=self.database) as session:
            for label, key in [('Active', 'id'), ('State', 'id'), ('Ontology', 'version'),
                               ('Source', 'id'), (ENTITY, '_revision')]:
                session.run(f'CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) '
                            f'REQUIRE n.{key} IS UNIQUE').consume()
            session.execute_write(lambda tx: tx.run(
                "MERGE (:Active {id:'active'})").consume())
        # S-empty is the persisted Active singleton without a selected state.

    @staticmethod
    def _active(tx):
        row = tx.run("MATCH (a:Active {id:'active'}) RETURN a.state AS state").single()
        if row is None:
            raise RuntimeError('Call initialize first')
        return row['state']

    @property
    def active_state(self):
        return self._read(self._active)

    @staticmethod
    def _snapshot(tx, state_id):
        row = tx.run('MATCH (s:State {id:$id})-[:USES]->(o:Ontology) '
                     'RETURN s.parent AS parent, s.manifest AS manifest, o.json AS ontology',
                     id=state_id).single()
        if row is None:
            raise UnknownState(state_id)
        sources = [r['id'] for r in tx.run(
            'MATCH (:State {id:$id})-[:HAS_SOURCE]->(x:Source) RETURN x.id AS id', id=state_id)]
        entities = [{'id': r['properties']['id'], 'type': _entity_type(r['labels']),
                     'properties': _domain(r['properties']), 'owners': r['owners']}
                    for r in tx.run(
            'MATCH (:State {id:$id})-[:MEMBER]->(e:Entity) '
            'OPTIONAL MATCH (x:Source)-[:MENTIONS]->(e) '
            'RETURN labels(e) AS labels, properties(e) AS properties, collect(x.id) AS owners',
            id=state_id)]
        relationships = [{'id': r['properties']['id'], 'type': r['type'],
                          'source': r['source'], 'target': r['target'],
                          'properties': _domain(r['properties']),
                          'owners': r['properties']['_owners']}
                         for r in tx.run(
            'MATCH (s:State {id:$id})-[:MEMBER]->(a:Entity)-[f]->(b:Entity) '
            'WHERE f._state = $id AND EXISTS { MATCH (s)-[:MEMBER]->(b) } '
            'RETURN type(f) AS type, properties(f) AS properties, a.id AS source, b.id AS target',
            id=state_id)]
        data = {'sources': sources, 'entities': entities, 'relationships': relationships}
        # Rebuilding the snapshot recomputes every revision hash from the native
        # graph, so a lossy round trip fails here instead of producing an export.
        snapshot = Snapshot.build(json.loads(row['ontology']), data, row['parent'])
        if (snapshot.manifest.state_id != state_id
                or json.loads(row['manifest']) != json.loads(json.dumps(asdict(snapshot.manifest)))):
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
            # A dependent property write takes the singleton's exclusive lock before
            # reading its pointer. Every adapter writer, including no-ops, uses it.
            tx.run("MATCH (a:Active {id:'active'}) SET a.lock=coalesce(a.lock,0)+1").consume()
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
            ontology = json.loads(snapshot.ontology_json)
            bound = tx.run('MATCH (o:Ontology {version:$v}) RETURN o.json AS json',
                           v=ontology['version']).single()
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
            manifest = snapshot.manifest
            data = json.loads(snapshot.data_json)
            revisions = {(kind, logical): revision for kind, logical, revision in manifest.members}
            # Map every record to native values before the first write, so a property
            # the graph model cannot hold rejects the batch with nothing staged.
            entities = [(record, *_native(record['properties'])) for record in data['entities']]
            facts = [(record, *_native(record['properties'])) for record in data['relationships']]
            state = manifest.state_id
            tx.run('MERGE (o:Ontology {version:$v}) ON CREATE SET o.json=$json, '
                   'o.revision=$revision', v=manifest.ontology_version,
                   json=snapshot.ontology_json, revision=manifest.ontology_revision).consume()
            tx.run('CREATE (s:State {id:$id, parent:$parent, manifest:$manifest, compatibility:$compatibility}) '
                   'WITH s MATCH (o:Ontology {version:$v}) CREATE (s)-[:USES]->(o) '
                   'WITH s OPTIONAL MATCH (p:State {id:$parent}) '
                   'FOREACH (_ IN CASE WHEN p IS NULL THEN [] ELSE [1] END | CREATE (s)-[:PREVIOUS]->(p)) '
                   'WITH s UNWIND $sources AS source '
                   'MERGE (x:Source {id:source}) CREATE (s)-[:HAS_SOURCE]->(x)',
                   id=state, parent=active, compatibility=canonical_json(report),
                   manifest=canonical_json(json.loads(json.dumps(asdict(manifest)))),
                   v=manifest.ontology_version, sources=data['sources']).consume()
            for record, values, nulls in entities:
                revision = revisions['entities', record['id']]
                exists = tx.run('MATCH (e:Entity {_revision:$r}) RETURN count(e) AS n',
                                r=revision).single()['n']
                if not exists:
                    # Immutable revision: created once, with its type label, native
                    # properties and ownership; later states only add MEMBER edges.
                    tx.run(f'CREATE (e:{ENTITY}:{_name(record["type"])} {{_revision:$r, id:$id}}) '
                           'SET e += $values, e._nulls = $nulls '
                           'WITH e UNWIND $owners AS owner MATCH (x:Source {id:owner}) '
                           'CREATE (x)-[:MENTIONS]->(e)',
                           r=revision, id=record['id'], values=values, nulls=nulls,
                           owners=record['owners']).consume()
                tx.run('MATCH (s:State {id:$state}), (e:Entity {_revision:$r}) '
                       'CREATE (s)-[:MEMBER]->(e)', state=state, r=revision).consume()
            for record, values, nulls in facts:
                # State-specific native relationships connect exact endpoint revisions.
                # The relationship type is the ontology type; no DISTINCT loses facts.
                tx.run('MATCH (a:Entity {_revision:$source}), (b:Entity {_revision:$target}) '
                       f'CREATE (a)-[f:{_name(record["type"])} '
                       '{id:$id, _revision:$r, _state:$state, _owners:$owners}]->(b) '
                       'SET f += $values, f._nulls = $nulls',
                       source=revisions['entities', record['source']],
                       target=revisions['entities', record['target']],
                       id=record['id'], r=revisions['relationships', record['id']],
                       state=state, owners=record['owners'], values=values, nulls=nulls).consume()
            tx.run("MATCH (a:Active {id:'active'}) SET a.state=$id", id=state).consume()
            if _after_staged:
                _after_staged(tx)
            return state
        with self.driver.session(database=self.database) as session:
            return session.execute_write(write)

    def export_state(self, state_id):
        snapshot = self.snapshot(state_id)
        return {'ontology': json.loads(snapshot.ontology_json), 'data': json.loads(snapshot.data_json)}

    def query(self, query_id, state_id):
        return self._read(self._query, query_id, state_id)

    def _query(self, tx, query_id, state_id):
        snapshot = self._snapshot(tx, state_id)
        spec = resolve_query(query_id, json.loads(snapshot.ontology_json))
        # The path is a chain of typed relationships, e.g. -[:OFFERS]->()-[:VISITS]->().
        # Relationship types cannot be Cypher parameters; they come from the
        # validated query catalog and selected ontology and are quoted.
        hops = ''.join(f'-[:{_name(relation)}]->(:Entity)' for relation in spec['path'][:-1])
        hops += f'-[:{_name(spec["path"][-1])}]->(b:Entity)'
        rows = tx.run(
            'MATCH (s:State {id:$state})-[:MEMBER]->(a:Entity {id:$start}) '
            f'MATCH p=(a){hops} '
            'WHERE all(f IN relationships(p) WHERE f._state=$state) '
            'AND all(n IN nodes(p) WHERE EXISTS { MATCH (s)-[:MEMBER]->(n) }) '
            'RETURN b.id AS id, b.name AS name', state=state_id, start=spec['start'])
        return canonical_rows([{'id': r['id'], 'name': r['name']} for r in rows])

    def inventory(self):
        """Exact logical history for rollback evidence; omit the Active lock counter."""
        def read(tx):
            nodes = [{'labels': sorted(r['labels']), 'properties': r['properties']} for r in tx.run(
                'MATCH (n) WHERE NOT n:Active RETURN labels(n) AS labels, properties(n) AS properties')]
            edges = [{'source': [sorted(r['source_labels']), r['source']], 'type': r['type'],
                      'properties': r['properties'], 'target': [sorted(r['target_labels']), r['target']]}
                     for r in tx.run(
                'MATCH (a)-[r]->(b) RETURN labels(a) AS source_labels, '
                'coalesce(a._revision,a.version,a.id) AS source, type(r) AS type, '
                'properties(r) AS properties, labels(b) AS target_labels, '
                'coalesce(b._revision,b.version,b.id) AS target')]
            return {'active': self._active(tx), 'nodes': canonical_rows(nodes),
                    'edges': canonical_rows(edges)}
        return self._read(read)

    def compatibility_report(self, state_id):
        def read(tx):
            self._snapshot(tx, state_id)
            row = tx.run('MATCH (s:State {id:$id}) RETURN s.compatibility AS report', id=state_id).single()
            return json.loads(row['report']) if row['report'] else None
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
