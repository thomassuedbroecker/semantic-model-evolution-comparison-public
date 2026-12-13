# Human application approval

Source: the development conversation in which the approval was given; recorded by
the AI assistant. Reviewer: the user of that conversation, the project owner
(identity not independently verified). No date or time is recorded here.

The assistant asked: “Do you approve applying this change to the project’s local
Neo4j and MongoDB databases?” The preceding explanation identified the prepared
VISITS → TRAVELS_TO migration, preservation of existing data/earlier states and
project stores at S3; the earlier message linked the exact plan below.

The user replied verbatim:

> Shure I want to see the results for the tests and the comarisons

In context this authorizes application of the described concrete migration and
showing the observed test/comparison results. It does not assert independent
inspection of every JSON field, approval of individual design choices, human
acceptance of test results, or publication approval. The design choices and the
interpretation of the results were approved separately later; see
[how this project was built](../../../agentic-ide-provenance/PROVENANCE.md#reviews-and-approvals).

Plan: `major-e91d693876093414642593a12cb53ee49c10ad763cbddda3716d9571bfcb22b1`.
Expected parent: `a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17`.
Source ontology: `72e2516025d0516f2043304c59ddbe62a405c56830fda8bca1377331e096b565`.
Target ontology: `70c0034412506e115afdde79964efbf3723d4eb37230ccccfbb8dc9b1b9f7e70`.
Transformation: `5f205f83f4563b0414c2d84fcba62dd1e1db6c43a354fc5e24d9ea91d2328325`.

Scope: retained `planning02` local pair; S3 → S4; exact mechanical rename with
unchanged stable fact ID/endpoints/properties/owners/dependencies and immutable
S0–S3 history. The unsupported REQUIRES endpoint proposal is excluded.

## Renewed binding for the current plan

The approval above binds plan `major-e91d6938…`. That plan's identity includes the
bytes of [migration.py](../../../code/applications/common/migration.py), which were
later edited (requirement IDs removed from a docstring). Replanning gives
`major-c2bb91e39eb704ef1aeea8fbf62bc08a0b234bb38d8da98c538e7d7890682250`; the two plan
files differ only in `transformation_revision`.

The project owner reviewed the new plan in [Lab 4](../../labs/04-major-ontology-change.md)
step 3 and recorded an approved human review. The owner then explicitly confirmed
using that review for the project registry. The plan was copied byte for byte to
[docs/migrations](../major-c2bb91e39eb704ef1aeea8fbf62bc08a0b234bb38d8da98c538e7d7890682250.json),
the review to [rename-review-c2bb91.json](rename-review-c2bb91.json) with the date
removed. The earlier plan and [rename-review.json](rename-review.json) stay unchanged
because recorded runs pinned their bytes. The regression selects the one review
whose `plan_id` matches the plan it computes.

Scope is unchanged: S3 → S4, exact mechanical rename, immutable S0–S3 history.
