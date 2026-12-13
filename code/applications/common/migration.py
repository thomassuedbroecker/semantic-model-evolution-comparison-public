# SPDX-License-Identifier: Apache-2.0
"""Read-only impact, deterministic plans and project review binding."""
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
from .adapter import StaleParent, ReviewedMigration
from .model import (Snapshot, ValidationError, canonical_json, compatibility_report,
                    export_state, _hash, validate_ontology)

ROOT = Path(__file__).resolve().parents[3]
PLAN_DIR = ROOT / 'docs/migrations'
TRANSFORMATION = {'revision': 'visits-to-travels-to-v1', 'from': 'VISITS', 'to': 'TRAVELS_TO',
                  'preserve': ['id', 'source', 'target', 'properties', 'owners'],
                  'new_relationship_schema_version': '1.0.0'}


class ReviewRequired(ValidationError):
    """No exact explicit human review exists in the project review registry."""


def catalog():
    return json.loads((ROOT / 'data/queries.json').read_text())


def impact(current, target):
    previous, data = json.loads(current.ontology_json), json.loads(current.data_json)
    report = compatibility_report(previous, target, [data])
    report['expected_parent'] = current.manifest.state_id
    if report['compatible']:
        return report
    changes = {g: {n: {'before': previous[g].get(n), 'after': target[g].get(n)}
                   for n in sorted(previous[g].keys() | target[g].keys())
                   if previous[g].get(n) != target[g].get(n)}
               for g in ('entities', 'relationships')}
    entities = {e['id']: e for e in data['entities']}
    direct = {e['id'] for e in entities.values() if e['type'] in changes['entities']}
    deps = [d for d in previous['dependencies'] + target['dependencies']
            if d not in previous['dependencies'] or d not in target['dependencies']
            or d['entity_type'] in changes['entities'] or d['incoming'] in changes['relationships']]
    # Full records retain absent/null properties, exact owners and endpoint identities.
    facts = [r for r in data['relationships'] if r['type'] in changes['relationships']
             or r['source'] in direct or r['target'] in direct
             or any(d['incoming'] == r['type'] for d in deps)]
    affected = direct | {r[k] for r in facts for k in ('source', 'target')}
    affected |= {e['id'] for e in entities.values() if any(d['entity_type']==e['type'] for d in deps)}
    queries = {k:v for k,v in catalog().items()
               if any(r in changes['relationships'] for r in v['path'])
               and all(r in previous['relationships'] for r in v['path'])}
    # Query endpoints can be impacted even when the path's relationship name survives.
    for k,v in catalog().items():
        if any(previous['relationships'].get(r,{}).get(e) in changes['entities']
               for r in v['path'] for e in ('source','target')):
            queries[k]=v
    report['details'] = {'structures': changes, 'facts': facts,
        'entities': [entities[k] for k in sorted(affected)],
        'local_schemas': {g: {n: {'before':previous[g].get(n), 'after':target[g].get(n)}
            for n in sorted({r['type'] for r in records})}
            for g,records in [('entities',[entities[k] for k in affected]),('relationships',facts)]},
        'direct_entity_ids': sorted(direct), 'dependencies': [json.loads(d) for d in sorted({canonical_json(d) for d in deps})],
        'queries': queries,
        'owners': sorted({o for r in facts + [entities[k] for k in affected] for o in r['owners']})}
    return report


def transformation_identity():
    # Binding changes if either declarative rules or executable implementation changes.
    return _hash({'rules': TRANSFORMATION,
                  'implementation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})


def plan_migration(current, target):
    previous = json.loads(current.ontology_json)
    validate_ontology(target)
    expected = deepcopy(previous); expected['version'] = '2.0.0'
    expected['relationships']['TRAVELS_TO'] = expected['relationships'].pop('VISITS', None)
    if previous['version'] != '1.1.0' or expected != target:
        raise ValidationError('Only exact VISITS rename supported; endpoint/semantic changes require new source and review')
    data = json.loads(current.data_json)
    for record in data['relationships']:
        if record['type'] == 'VISITS': record['type'] = 'TRAVELS_TO'
    candidate = Snapshot.build(target, data, current.manifest.state_id)
    queries = catalog()
    plan = {'expected_parent': current.manifest.state_id,
        'source_ontology': {'version':previous['version'], 'revision':current.manifest.ontology_revision},
        'target_ontology': {'version':target['version'], 'revision':candidate.manifest.ontology_revision},
        'target_definition': target, 'transformation': TRANSFORMATION,
        'transformation_revision': transformation_identity(), 'impact': impact(current,target),
        'query_catalog_revision': _hash(queries),
        'query_changes': {'company_destinations': {'at_S3':['OFFERS','VISITS'], 'at_S4':'UnsupportedQuery'},
                          'company_travel_destinations': {'at_S3':'UnsupportedQuery', 'at_S4':['OFFERS','TRAVELS_TO']}},
        'expected_manifest': json.loads(json.dumps(asdict(candidate.manifest))),
        'expected_export': export_state(candidate),
        'failure_behavior': 'Reject invalid, unreviewed, mismatched or stale requests without any persisted changes; application deferred'}
    return {'plan_id': 'major-' + _hash(plan), **plan}


def verify_review(plan, request, review_dir=None):
    identities = {'plan_id':plan['plan_id'], 'expected_parent':plan['expected_parent'],
        'target_ontology_revision':plan['target_ontology']['revision'],
        'transformation_revision':plan['transformation_revision']}
    if any(getattr(request,k,None) != v for k,v in identities.items()):
        raise ReviewRequired('Request does not match the concrete plan')
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', request.review_record):
        raise ReviewRequired('Review record must be a project registry ID')
    directory = Path(review_dir) if review_dir is not None else PLAN_DIR / 'reviews'
    try:
        record = json.loads((directory / (request.review_record + '.json')).read_text())
    except (OSError, ValueError) as error:
        raise ReviewRequired('Project review record missing or invalid') from error
    binding = {**identities, 'source_ontology_revision':plan['source_ontology']['revision']}
    if (any(record.get(k) != v for k,v in binding.items())
        or record.get('status') != 'approved' or record.get('origin') != 'human'
        or any(not isinstance(record.get(k),str) or not record[k].strip()
               for k in ('reviewer','evidence','reviewed_at'))):
        raise ReviewRequired('Exact explicit human review pending or mismatched')
    return record


def verify_request(current, request, expected_parent):
    if not isinstance(request, ReviewedMigration) or any(
            not isinstance(getattr(request, k), str) for k in request.__dataclass_fields__):
        raise ReviewRequired('A concrete migration request is required')
    if current is None or expected_parent != current.manifest.state_id or request.expected_parent != expected_parent:
        raise StaleParent('Migration parent is stale')
    if not re.fullmatch(r'major-[0-9a-f]{64}', request.plan_id):
        raise ReviewRequired('Invalid project plan ID')
    try:
        saved = json.loads((PLAN_DIR / (request.plan_id + '.json')).read_text())
    except (OSError, ValueError) as error:
        raise ReviewRequired('Concrete project plan missing') from error
    actual = plan_migration(current, saved['target_definition'])
    if canonical_json(saved) != canonical_json(actual):
        raise ReviewRequired('Plan changed; replan and obtain new review')
    return verify_review(actual, request)
