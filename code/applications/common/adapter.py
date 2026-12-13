# SPDX-License-Identifier: Apache-2.0
"""Persistence boundary implemented separately by each backend."""
from dataclasses import dataclass
from typing import Protocol
from .model import ChangePlan


class UnknownState(KeyError):
    """Historical state ID does not exist; never fall back to active state."""


class StaleParent(RuntimeError):
    """Expected parent differs from active pointer; no writes may survive."""


@dataclass(frozen=True)
class ReviewedMigration:
    plan_id: str
    expected_parent: str
    target_ontology_revision: str
    transformation_revision: str
    review_record: str
    # A nonempty review string alone is not authorization. Adapters must resolve
    # the concrete project review record and match these exact plan identities.


class Adapter(Protocol):
    def initialize(self) -> None:
        """Create schema and S-empty idempotently; preserve any existing history."""
        ...

    def validate(self, ontology: dict, data: dict) -> None: ...

    def plan_change(self, ontology: dict, data: dict) -> ChangePlan:
        """Read only; capture expected parent; validate complete candidate."""
        ...

    def commit(self, plan: ChangePlan, expected_parent: str | None) -> str:
        """Revalidate and compare parent inside the transaction, including no-ops.

        Atomically persist revisions, ontology, membership and active pointer.
        Reject stale parents with StaleParent and preserve all history on failure.
        Identical replay returns existing state ID without creating a new state.
        Prevent rebinding an existing ontology version to a different definition.
        """
        ...

    def export_state(self, state_id: str) -> dict:
        """Resolve selected ontology and complete membership; raise UnknownState."""
        ...

    def query(self, query_id: str, state_id: str) -> list[dict]:
        """Execute real backend query; preserve multiplicity/types; unknown IDs fail.

        Historical reads must not change the active pointer or any stored state.
        """
        ...

    def impact(self, target_ontology: dict) -> dict:
        """Read-only compatibility and detailed breaking-change impact."""
        ...

    def plan_migration(self, target_ontology: dict) -> dict:
        """Read-only concrete plan with exact parent, target and transformation binding."""
        ...

    def verify_migration(self, reviewed_plan: ReviewedMigration, expected_parent: str) -> dict:
        """Resolve project review without applying a migration."""
        ...

    def compatibility_report(self, state_id: str) -> dict | None:
        """Persisted transaction-time report; None for content/initial states."""
        ...

    def migrate(self, reviewed_plan: ReviewedMigration, expected_parent: str) -> str:
        """Resolve concrete review, reject invalid/stale plans; commit atomically."""
        ...
