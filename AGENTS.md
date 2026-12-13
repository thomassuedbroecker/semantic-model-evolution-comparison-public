# Agent instructions

## Purpose

A local, deterministic comparison of Neo4j and MongoDB for ontology
representation, evolution, versioning and historical state reconstruction. Both
stores get the same semantic inputs and the same acceptance checks. Implementation
is authorized; that does not approve individual design choices, a concrete major
migration, test interpretations or publication. Keep those scopes separate.

## Documentation layout

The repository is documented in three pillars plus evidence. Add to these; do not
create new standalone documents.

- [Labs](docs/labs/README.md): setup and the seven labs. Every lab keeps the nine
  numbered sections that [check-learning-docs.py](code/automations/check-learning-docs.py) verifies.
- [Architecture](docs/architecture.md): shared model, storage, runtime, working with
  the code, design choices, decision guide.
- [Key learnings](docs/key-learnings.md): the takeaways.
- [Evidence](data/evaluation/README.md): one entry per recorded run, with raw files
  under `data/evaluation/result/`.

The [README](README.md#all-documentation) is the central navigation: its
"All documentation" table lists every Markdown file, and
[check-learning-docs.py](code/automations/check-learning-docs.py) fails when one is
missing. Add a row there whenever a Markdown file is added, moved or removed.

Write plain language and link to the lab, code, test or evidence a statement
concerns. Do not reintroduce requirement, acceptance or decision IDs, specification
files or traceability matrices. Documentation and records carry no concrete dates,
so they do not reveal when the project was developed; outputs of new lab runs keep
their actual run date.

## Implementation rules

- Keep the layout: shared logic in `code/applications/common/`, adapters in
  `code/applications/neo4j/` and `code/applications/mongodb/`, fixtures in `data/`,
  tests in `code/tests/`, automation in `code/automations/`.
- Keep ontology version, local schema version, content revision and global state
  revision independent.
- Keep historical records immutable and state membership complete. Historical reads
  use the selected state's ontology and never change the live state.
- Commit revisions, ontology activation, membership and active pointer atomically.
  Reject stale parents and invalid batches without partial history. Identical replay
  creates no new state.
- Validate properties, endpoints, ownership and dependencies. Preserve types,
  null versus missing and multiplicity in exports and query comparisons.
- Backend acceptance uses real Cypher and MongoDB queries over persisted data;
  in-memory results never substitute for a backend.
- Run both databases in local containers, pinned by version and digest; MongoDB as a
  single-node replica set. Keep startup and restart separate from destructive resets.
- Keep checks local and independent of hosted AI, embeddings or generated answers.
- Migration planning is read-only; applying a concrete major migration needs an
  explicit human review bound to the exact plan. Upstream approval strings are not reviews.
- Verify compatibility and licenses before adding a dependency or copied material;
  record source, revision and modifications in the [license inventory](docs/licenses.md).
- Preserve unrelated files, including `.github/modernize/`.

## Evidence and records

- Run checks that fit the change and keep offline checks apart from real backend
  tests. Never report a planned or skipped check as passed; record failures as failures.
- New run reports go under `data/evaluation/result/` with fresh names; existing
  reports are never overwritten. Add the run to the [evidence index](data/evaluation/README.md)
  only if the documentation relies on it.
- Keep contribution origin separate from human review and approval. Do not inspect
  private assistant histories or invent model identifiers, timing, costs or
  contribution percentages.
- [How this project was built](agentic-ide-provenance/PROVENANCE.md) is a short
  summary. Update it when the kind of AI assistance, a human approval or an open
  review item changes; do not add step-by-step development records.
- Report what changed, how it was checked and any material limits.
