# SPDX-License-Identifier: Apache-2.0
"""Transaction-time application of the separately reviewed transform.

Keep the concrete transformation module unchanged: its bytes bind existing plans.
Call only after acquiring the backend active-pointer write lock.
"""
from dataclasses import asdict
import json
from .adapter import ReviewedMigration, StaleParent
from . import migration
from .migration import ReviewRequired, verify_request, plan_migration
from .model import canonical_json, plan_change


def prepare_application(current, request, expected_parent, read_snapshot):
    if not isinstance(request, ReviewedMigration):
        raise ReviewRequired('A concrete migration request is required')
    if current is None or request.expected_parent != expected_parent:
        raise StaleParent('Migration parent is stale')
    replay = current.manifest.state_id != expected_parent
    if replay:
        # Only the immediate, byte-identical result of this exact plan is replay.
        if current.manifest.parent != expected_parent:
            raise StaleParent('Migration parent is stale')
        source = read_snapshot(expected_parent)
    else:
        source = current
    review = verify_request(source, request, expected_parent)
    saved = json.loads((migration.PLAN_DIR / (request.plan_id + '.json')).read_text())
    # Recompute after review resolution too; never trust edited saved output data.
    actual = plan_migration(source, saved['target_definition'])
    if canonical_json(saved) != canonical_json(actual):
        raise ReviewRequired('Concrete plan changed during review resolution')
    exported = actual['expected_export']
    candidate = plan_change(source, exported['ontology'], exported['data'])
    if canonical_json(json.loads(json.dumps(asdict(candidate.snapshot.manifest)))) != canonical_json(actual['expected_manifest']):
        raise ReviewRequired('Transformed manifest differs from reviewed result')
    if replay and candidate.snapshot != current:
        raise StaleParent('Active state differs from reviewed migration result')
    report = {'kind': 'reviewed-major-migration', 'plan_id': actual['plan_id'],
              'expected_parent': expected_parent,
              'resulting_state_id': candidate.snapshot.manifest.state_id,
              'source_ontology': actual['source_ontology'],
              'target_ontology': actual['target_ontology'],
              'transformation_revision': actual['transformation_revision'],
              'query_changes': actual['query_changes'], 'review': review}
    return candidate, report, replay
