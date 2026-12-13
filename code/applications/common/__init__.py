# SPDX-License-Identifier: Apache-2.0
"""Deterministic shared contract; no persistence or backend query execution."""
from .model import (
    ChangePlan, Manifest, Snapshot, ValidationError, canonical_json, canonical_rows,
    content_revision, export_state, patch_report, plan_change, validate,
    validate_ontology, compatibility_report,
)
from .adapter import Adapter, ReviewedMigration, StaleParent, UnknownState
