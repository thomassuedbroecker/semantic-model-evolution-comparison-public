# SPDX-License-Identifier: Apache-2.0
"""Explicit semantics and immutable state identities."""
from dataclasses import dataclass
import hashlib
import json
import math
import re
from typing import Any


class ValidationError(ValueError):
    """The proposed semantic definition or complete data batch is invalid."""


def _json_value(value: Any) -> None:
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for item in value:
            _json_value(item)
        return
    if type(value) is dict and all(type(k) is str for k in value):
        for item in value.values():
            _json_value(item)
        return
    raise ValidationError('Only finite JSON values with string object keys are supported')


def canonical_json(value: Any) -> str:
    """Preserve types, list order/multiplicity, absent keys and explicit nulls."""
    _json_value(value)
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False)


def _hash(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode('utf-8')).hexdigest()


def canonical_rows(rows: list[dict]) -> list[dict]:
    """Sort unordered query rows without deduplication or type coercion."""
    return [json.loads(row) for row in sorted(canonical_json(row) for row in rows)]


def _fields(obj: dict, required: set[str], optional: set[str] = frozenset()) -> None:
    if type(obj) is not dict or not required <= obj.keys() or obj.keys() - required - optional:
        raise ValidationError(f'Expected fields {sorted(required)}; optional {sorted(optional)}')


def _identifier(value: Any) -> None:
    if type(value) is not str or not value.strip():
        raise ValidationError('Expected nonempty string identifier')


def _version(value: Any) -> tuple[int, int, int]:
    if type(value) is not str or not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', value):
        raise ValidationError('Expected major.minor.patch version')
    return tuple(map(int, value.split('.')))


_TYPES = {'string': lambda v: type(v) is str,
          'integer': lambda v: type(v) is int,
          'number': lambda v: type(v) in (int, float),
          'boolean': lambda v: type(v) is bool,
          'string_list': lambda v: type(v) is list and all(type(x) is str for x in v)}


def validate_ontology(ontology: dict) -> None:
    canonical_json(ontology)
    _fields(ontology, {'version', 'description', 'entities', 'relationships', 'dependencies'})
    _version(ontology['version'])
    if type(ontology['description']) is not str:
        raise ValidationError('Ontology description must be a string')
    for group in ('entities', 'relationships'):
        if type(ontology[group]) is not dict or not ontology[group]:
            raise ValidationError('Expected nonempty structure definitions')
        for name, schema in ontology[group].items():
            _identifier(name)
            fields = {'schema_version', 'properties'}
            if group == 'relationships':
                fields |= {'source', 'target', 'description'}
            _fields(schema, fields)
            _version(schema['schema_version'])
            if group == 'relationships':
                for endpoint in ('source', 'target'):
                    _identifier(schema[endpoint])
                if any(schema[e] not in ontology['entities'] for e in ('source', 'target')):
                    raise ValidationError('Relationship endpoint types must be declared')
                if type(schema['description']) is not str:
                    raise ValidationError('Relationship description must be a string')
            if type(schema['properties']) is not dict:
                raise ValidationError('Expected property definitions')
            for key, spec in schema['properties'].items():
                _identifier(key)
                _fields(spec, {'type', 'required', 'nullable'})
                _identifier(spec['type'])
                if spec['type'] not in _TYPES or any(type(spec[x]) is not bool for x in ('required', 'nullable')):
                    raise ValidationError('Invalid property definition')
    if type(ontology['dependencies']) is not list:
        raise ValidationError('Dependencies must be a list')
    for dep in ontology['dependencies']:
        _fields(dep, {'entity_type', 'incoming', 'minimum'})
        _identifier(dep['entity_type']); _identifier(dep['incoming'])
        rel = ontology['relationships'].get(dep['incoming'])
        if (dep['entity_type'] not in ontology['entities'] or not rel
                or rel['target'] != dep['entity_type']
                or type(dep['minimum']) is not int or dep['minimum'] < 1):
            raise ValidationError('Invalid incoming dependency definition')


def _properties(values: dict, definitions: dict) -> None:
    if type(values) is not dict or values.keys() - definitions.keys():
        raise ValidationError('Undeclared properties')
    for name, spec in definitions.items():
        if name not in values:
            if spec['required']:
                raise ValidationError(f'Missing required property: {name}')
        elif values[name] is None:
            if not spec['nullable']:
                raise ValidationError(f'Null property: {name}')
        elif not _TYPES[spec['type']](values[name]):
            raise ValidationError(f'Wrong property type: {name}')


def validate(ontology: dict, data: dict) -> None:
    """Validate complete membership before any persistence; never mutate inputs.

    Shared entities appear once with all owners. Duplicate IDs, including identical
    duplicates, are rejected so a batch cannot hide a conflicting declaration.
    """
    validate_ontology(ontology)
    canonical_json(data)
    _fields(data, {'sources', 'entities', 'relationships'})
    if any(type(data[k]) is not list for k in data):
        raise ValidationError('Membership fields must be lists')
    for source in data['sources']:
        _identifier(source)
    if len(set(data['sources'])) != len(data['sources']):
        raise ValidationError('Duplicate source ID')
    sources = set(data['sources'])
    records = {}
    entities = {}
    for group, schemas in (('entities', ontology['entities']), ('relationships', ontology['relationships'])):
        for record in data[group]:
            fields = {'id', 'type', 'properties', 'owners'}
            if group == 'relationships':
                fields |= {'source', 'target'}
            _fields(record, fields)
            _identifier(record['id']); _identifier(record['type'])
            if record['id'] in records:
                raise ValidationError(f'Duplicate/conflicting shared ID: {record["id"]}')
            records[record['id']] = record
            schema = schemas.get(record['type'])
            if schema is None:
                raise ValidationError('Undeclared record type')
            owners = record['owners']
            if type(owners) is not list or not owners:
                raise ValidationError('Each record needs source ownership')
            for owner in owners:
                _identifier(owner)
            if len(set(owners)) != len(owners) or not set(owners) <= sources:
                raise ValidationError('Unknown or duplicate source owner')
            _properties(record['properties'], schema['properties'])
            if group == 'entities':
                entities[record['id']] = record
            else:
                for field in ('source', 'target'):
                    _identifier(record[field])
                    endpoint = entities.get(record[field])
                    if endpoint is None or endpoint['type'] != schema[field]:
                        raise ValidationError('Missing or invalid relationship endpoint')
                    if not set(owners) <= set(endpoint['owners']):
                        raise ValidationError('Relationship owner must own both endpoints')
    for dep in ontology['dependencies']:
        for entity in entities.values():
            if entity['type'] == dep['entity_type']:
                count = sum(r['type'] == dep['incoming'] and r['target'] == entity['id']
                            for r in data['relationships'])
                if count < dep['minimum']:
                    raise ValidationError(f'Violated dependency: {entity["id"]}')


def _ordered(data: dict) -> dict:
    result = json.loads(canonical_json(data))
    result['sources'].sort()
    for group in ('entities', 'relationships'):
        result[group].sort(key=lambda r: r['id'])
        for record in result[group]:
            record['owners'].sort()
    return result


def content_revision(data: dict) -> str:
    """Call after validate; physical metadata is outside the accepted input schema."""
    return _hash(_ordered(data))


@dataclass(frozen=True)
class Manifest:
    state_id: str
    parent: str | None
    ontology_version: str
    ontology_revision: str
    content_revision: str
    # (kind, logical ID/type, exact revision) tuples; complete membership.
    local_schemas: tuple[tuple[str, str, str], ...]
    members: tuple[tuple[str, str, str], ...]


@dataclass(frozen=True)
class Snapshot:
    manifest: Manifest
    ontology_json: str
    data_json: str

    @classmethod
    def build(cls, ontology: dict, data: dict, parent: str | None = None) -> 'Snapshot':
        validate(ontology, data)
        if parent is not None:
            _identifier(parent)
        ordered = _ordered(data)
        schemas = tuple((group, name, spec['schema_version'])
                        for group in ('entities', 'relationships')
                        for name, spec in sorted(ontology[group].items()))
        members = tuple((group, r['id'], _hash(r))
                        for group in ('entities', 'relationships') for r in ordered[group])
        content = content_revision(ordered)
        ontology_revision = _hash(ontology)
        state = _hash({'parent': parent, 'ontology': ontology_revision, 'content': content})
        manifest = Manifest(state, parent, ontology['version'], ontology_revision, content, schemas, members)
        return cls(manifest, canonical_json(ontology), canonical_json(ordered))


def export_state(snapshot: Snapshot) -> dict:
    """Return a detached semantic export; exclude physical/state identity metadata."""
    return {'ontology': json.loads(snapshot.ontology_json), 'data': json.loads(snapshot.data_json)}


@dataclass(frozen=True)
class ChangePlan:
    expected_parent: str | None
    snapshot: Snapshot
    no_op: bool


def plan_change(current: Snapshot | None, ontology: dict, data: dict) -> ChangePlan:
    parent = current.manifest.state_id if current else None
    candidate = Snapshot.build(ontology, data, parent)
    no_op = bool(current and current.ontology_json == candidate.ontology_json
                 and current.data_json == candidate.data_json)
    return ChangePlan(parent, current if no_op else candidate, no_op)


def patch_report(previous: dict, target: dict, fixtures: list[dict]) -> dict:
    """Conservative documentation-only classification plus explicit fixture checks.

    This is not a proof of semantic equivalence of natural-language descriptions.
    Any machine contract change blocks patch classification even if fixtures pass.
    """
    validate_ontology(previous); validate_ontology(target)
    old_version = _version(previous['version']); new_version = _version(target['version'])
    def contract(ontology):
        value = json.loads(canonical_json(ontology))
        del value['version']; del value['description']
        for relation in value['relationships'].values():
            del relation['description']
        return canonical_json(value)
    failures = []
    for index, fixture in enumerate(fixtures):
        validate(previous, fixture)
        try:
            validate(target, fixture)
        except ValidationError as error:
            failures.append({'fixture': index, 'error': str(error)})
    unchanged = contract(previous) == contract(target)
    return {'is_patch': new_version == (old_version[0], old_version[1], old_version[2]+1)
            and unchanged and not failures,
            'machine_contract_unchanged': unchanged, 'fixture_failures': failures,
            'fixtures_checked': len(fixtures), 'meaning_review': 'pending'}


def compatibility_report(previous: dict, target: dict, fixtures: list[dict]) -> dict:
    """Conservative patch/additive boundary, never major approval.

    Minor supports new structures only. New dependencies may constrain only new
    entity types; thus they cannot invalidate any old-contract input. Broader
    compatible changes need a separately implemented classifier.
    """
    patch = patch_report(previous, target, fixtures)
    old, new = _version(previous['version']), _version(target['version'])
    additions = {g: sorted(target[g].keys() - previous[g].keys())
                 for g in ('entities', 'relationships')}
    preserved = all(target[g].get(k) == v for g in additions for k, v in previous[g].items())
    old_deps = previous['dependencies']
    new_deps = [d for d in target['dependencies'] if d not in old_deps]
    safe_deps = (all(d in target['dependencies'] for d in old_deps)
                 and all(d['entity_type'] in additions['entities'] for d in new_deps))
    minor = (new == (old[0], old[1]+1, 0) and preserved and safe_deps
             and any(additions.values()) and not patch['fixture_failures'])
    same = canonical_json(previous) == canonical_json(target)
    classification = 'unchanged' if same else 'patch' if patch['is_patch'] else 'minor' if minor else 'incompatible'
    return {'classification': classification, 'compatible': same or patch['is_patch'] or minor,
            'previous_version': previous['version'], 'target_version': target['version'],
            'previous_revision': _hash(previous), 'target_revision': _hash(target),
            'patch_report': patch, 'added_structures': additions,
            'existing_structures_unchanged': preserved, 'safe_dependencies': safe_deps,
            'meaning_review': 'pending'}
