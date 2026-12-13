# How this project was built

[Home](../README.md) · [Labs](../docs/labs/README.md) · [Architecture](../docs/architecture.md) · [Key learnings](../docs/key-learnings.md) · [Evidence](../data/evaluation/README.md)

This project was developed with AI coding assistants under the direction of the
project owner. This page states who contributed what and what has been reviewed.
It is a practical note, not a legal certification or a complete session audit.

**Why this page exists.** The project owner provides it to show how AI was
integrated into the development of this material. It follows the transparency
described in
[From idea to responsibility: why AI coding needs engineering provenance](https://suedbroecker.net/2026/08/12/from-idea-to-responsibility-why-ai-coding-needs-engineering-provenance/),
in a lightweight form rather than a full provenance record.

## Contributions

| Contributor | Contribution |
| --- | --- |
| Project owner (human) | The project idea, as an additional experiment to the owner's GraphRAG work; the content of the [author's conclusion](../docs/key-learnings.md#authors-conclusion), drafted by an assistant from the owner's notes; the comparison objective, scope and constraints; the decision to implement; the requests for each lab, document and change; the explicit approval of the one concrete migration; the decision to rebuild the Neo4j model as a typed property graph after the generic design hid the catalogue graph |
| AI coding assistants | The code, tests, automation, fixture adaptations and documentation; the runtime and design choices, including the MongoDB storage design and the earlier generic Neo4j design; the implementation of the typed Neo4j model; running the checks and recording their results |

The tools and models behind the AI assistance are not named. No session exports
are kept, so no session counts, timing, costs or contribution percentages are
stated.

## Reviews and approvals

| Item | Status |
| --- | --- |
| Starting the implementation | Approved by the project owner |
| Applying the exact VISITS → TRAVELS_TO migration | Approved by the project owner; [approval record](../docs/migrations/reviews/user-approval.md) |
| Renewing that approval's binding: it hashes [migration.py](../code/applications/common/migration.py), whose docstring was later edited, so a fresh regression stopped at "Concrete project plan missing" | Approved by the project owner: their Lab 4 review of the current plan, confirmed for the project registry; [approval record](../docs/migrations/reviews/user-approval.md#renewed-binding-for-the-current-plan) |
| Meaning of the patched VISITS wording | Approved by the project owner |
| Typed Neo4j model (labels, relationship types, native properties) | Requested by the project owner; the implementation details await review |
| The [design choices](../docs/architecture.md#design-choices) | Approved by the project owner |
| Interpretation of the comparison (the AI-assisted learnings) | Approved by the project owner |
| [Author's conclusion](../docs/key-learnings.md#authors-conclusion) | Written from the project owner's notes; wording reviewed by the project owner |
| Publication | A separate decision; not made |

A passing test is not a human review, and the open items above are not closed by
automated results. See [coverage and open reviews](../data/evaluation/README.md#coverage-and-open-reviews).

## How results were recorded

Every recorded run keeps its commands, exit codes, versions, hashes and expected and
actual values; failed runs are kept as failures. The [evidence](../data/evaluation/README.md)
page lists them. Upstream material and third-party notices are recorded in the
[license inventory](../docs/licenses.md). The detailed step-by-step development log
was condensed into this summary.
