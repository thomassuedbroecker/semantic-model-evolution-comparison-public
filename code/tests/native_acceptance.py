# SPDX-License-Identifier: Apache-2.0
"""Isolate exercised native enforcement from semantic checks."""
from neo4j.exceptions import ConstraintError
from pymongo.errors import DuplicateKeyError, OperationFailure


def exercise_native(adapter, name, equal):
    before = adapter.inventory()

    def write(function):
        if name == 'mongodb':
            return adapter._transaction(function)
        with adapter.driver.session(database=adapter.database) as session:
            return session.execute_write(function)

    def duplicate(tx):
        if name == 'neo4j':
            for _ in range(2):
                tx.run("CREATE (:Ontology {version:'native-probe'})").consume()
        else:
            for _ in range(2):
                adapter.db.ontologies.insert_one({'_id': 'native-probe', 'revision': 'probe', 'json': '{}'}, session=tx)

    error = ConstraintError if name == 'neo4j' else DuplicateKeyError
    try:
        write(duplicate)
    except error:
        equal('native duplicate ontology identity rejected', error.__name__, error.__name__)
    else:
        raise AssertionError('Native uniqueness did not reject duplicate')
    equal('native duplicate rollback', adapter.inventory(), before)

    if name == 'mongodb':
        def invalid_shape(tx):
            adapter.db.revisions.insert_one({'_id': 'native-probe', 'kind': 1}, session=tx)
        try:
            write(invalid_shape)
        except OperationFailure as caught:
            equal('native physical BSON shape rejected', caught.code, 121)
        else:
            raise AssertionError('Physical validator did not reject')
        equal('physical shape rollback', adapter.inventory(), before)

    class AbortProbe(Exception):
        pass

    def invalid_semantics(tx):
        # Both stores physically accept a semantically invalid record: in Neo4j an
        # entity of an undeclared type without its required name and with an
        # undeclared property; in MongoDB an undeclared type with opaque JSON.
        # No claim that database constraints enforce the ontology is justified.
        if name == 'neo4j':
            tx.run("CREATE (:Entity:Unknown {_revision:'native-probe', id:'probe', colour:42})").consume()
            count = tx.run("MATCH (e:Entity {_revision:'native-probe'}) RETURN count(e) AS n").single()['n']
        else:
            adapter.db.revisions.insert_one({'_id': 'native-probe', 'kind': 'entities', 'logical': 'probe',
                'type': 'Unknown', 'json': '{}'}, session=tx)
            count = adapter.db.revisions.count_documents({'_id': 'native-probe'}, session=tx)
        equal('native physical storage accepts semantically invalid record', count, 1)
        raise AbortProbe()
    try:
        write(invalid_semantics)
    except AbortProbe:
        pass
    equal('invalid semantic probe rolled back', adapter.inventory(), before)
