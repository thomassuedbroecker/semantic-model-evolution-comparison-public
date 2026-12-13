# Evidence

[Home](../../README.md) · [Labs](../../docs/labs/README.md) · [Architecture](../../docs/architecture.md) · [Key learnings](../../docs/key-learnings.md) · **Evidence**

This page lists every recorded run behind the labs, what it showed, and where its
raw files are. Raw JSON and captured output live in [result/](result/). Every
report keeps the exact commands, exit codes, Python/driver/server versions, image
digests, fixture and source hashes, state IDs, and expected and actual values.
Check names and JSON pointers in the labs point into these files.

Raw reports keep the command strings and paths of their original execution. Old
`docs/evaluation/` paths now live in `data/evaluation/result/`, old `code/data/`
paths in `data/`.

**On this page:** [Full regression `final01`](#full-regression-final01) ·
[Typed Neo4j model `graph-model01`](#typed-neo4j-model-graph-model01) ·
[Fresh full regression `regression-check01`](#fresh-full-regression-regression-check01) ·
[Approved migration applied](#approved-migration-applied) ·
[Fresh tutorial runs](#fresh-tutorial-runs) ·
[Runtime and license inventories](#runtime-and-license-inventories) ·
[Coverage and open reviews](#coverage-and-open-reviews) ·
[Method](#method)

## Full regression `final01`

The worked results in every lab come from this run. It replayed S0–S4 on a fresh
Neo4j and MongoDB pair, restarted both, and ran native enforcement and mismatch probes.

```sh
.venv/bin/python code/automations/run-regression.py --instance regression02 --port-offset 8000 --report-dir docs/evaluation/regression-final01
```

The command exited 0:

| Step | Result |
| --- | --- |
| Offline tests | 27 passed |
| Neo4j backend suite | 419 / 419 checks passed |
| MongoDB backend suite | 420 / 420 checks passed |
| Cross-store comparisons | 3 of 3 equal: states, outputs, migration plan |
| Supplementary audit | 64 Neo4j and 66 MongoDB checks passed; deliberate wrong-oracle probes exit 1 |
| Final state on both stores | S4 `480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6` |

The backend counts differ because of store-specific inventory and validator
checks, not different semantic oracles.

| File | Contents |
| --- | --- |
| [run.json](result/regression-final01/run.json) | Each step's command, exit code and log path |
| [backends.json](result/regression-final01/backends.json) | Named expected/actual checks, S0–S4 manifests (`/backends/{backend}/states`), exports and query rows (`/outputs`), the migration plan, executed source hashes |
| [audit.json](result/regression-final01/audit.json) | Native enforcement probes, extra validation classes, mismatch probes, notice and inventory checks |
| [offline.json](result/regression-final01/offline.json), [offline.stderr.txt](result/regression-final01/offline.stderr.txt) | Offline test results and test method names |

Runtime: Python 3.14.2; Neo4j Community 5.26.0 with driver 6.4.0 and pytz 2026.6;
MongoDB Community 8.0.17 with PyMongo 4.20.2 and dnspython 2.9.2; Docker 29.9.2,
Compose 5.7.0. The [runtime inspection](result/regression-runtime.json) passed eight
checks: the running images match the pinned digests, and four server notice files
match the retained copies.

Source size at the time of this run (physical / nonblank lines of `.py`, `.sh`,
`.js`, `.yaml`, including comments): shared model 600 / 512 (6 files), Neo4j
adapter 228 / 205, MongoDB adapter 240 / 215, tests 1338 / 1249 (10 files),
automation 823 / 785 (16 files). These describe one snapshot, not effort or
maintainability.

This run used the earlier generic Neo4j design. Its source hashes no longer match
the current Neo4j adapter; the docs check uses the
[`graph-model01` run](#typed-neo4j-model-graph-model01) instead.

## Typed Neo4j model `graph-model01`

The Neo4j adapter was rebuilt as a typed property graph: entity types as labels,
relationship types as Neo4j relationship types, native properties, sources linked
by `MENTIONS` and states by `PREVIOUS`
([design choices](../../docs/architecture.md#design-choices)). The `final01` run
above used the earlier generic design (JSON in `:Revision` nodes, untyped `FACT`
edges). The shared model, the MongoDB adapter, the fixtures and the oracles are
unchanged. This run replayed S0–S4 on a fresh Neo4j and MongoDB pair, including
restarts, rollback probes and the S4 migration:

```sh
./code/automations/test-parity.sh --migration-synthetic --instance migration-graph01 --port-offset 9600 --report data/evaluation/result/graph-model01/backends.json
PYTHONPATH=code:code/applications .venv/bin/python code/automations/audit-regression.py --run data/evaluation/result/graph-model01/backends.json --report data/evaluation/result/graph-model01/audit.json
```

Both commands exited 0:

| Step | Result |
| --- | --- |
| Offline tests (run separately, `test-offline.sh`) | 36 passed |
| Neo4j backend suite | 419 / 419 checks passed |
| MongoDB backend suite | 420 / 420 checks passed |
| Cross-store comparisons | 3 of 3 equal: states, outputs, migration plan |
| Supplementary audit | 64 Neo4j and 66 MongoDB checks and 25 artifact checks passed; deliberate wrong-oracle probes exit 1 |
| Compared with `final01` | Identical S0–S4 manifests, exports and query rows on both stores; identical check names in the same order, so the lab pointers apply to both runs |
| Final state on both stores | S4 `480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6` |

**Limit: synthetic migration review.** The migration ran with a temporary
synthetic review, never written to `docs/migrations/`. The recorded human approval
([rename-review.json](../../docs/migrations/reviews/rename-review.json)) binds plan
`major-e91d6938…`; the current code computes plan `major-c2bb91e3…`, because the
plan identity includes the bytes of [migration.py](../../code/applications/common/migration.py),
which changed when requirement IDs were removed from its docstring. A full
`run-regression.py` with the project review therefore stopped at the migration until
the new plan was reviewed; see
[`regression-check01`](#fresh-full-regression-regression-check01). Two audit checks were renamed with the probe:
`native physical storage accepts semantically invalid record` and
`invalid semantic probe rolled back` (formerly “opaque …”).

| File | Contents |
| --- | --- |
| [backends.json](result/graph-model01/backends.json) | Named expected/actual checks, S0–S4 manifests, exports and query rows, the migration plan, executed source hashes |
| [audit.json](result/graph-model01/audit.json) | Native enforcement probes, extra validation classes, mismatch probes, inventory checks |

The [docs check](../../code/automations/check-learning-docs.py) now compares the
shared model, adapters, fixtures and Compose file with the source hashes recorded
in this run's `backends.json`.

## Fresh full regression `regression-check01`

The first complete fresh regression with the current code, the typed Neo4j model and
the real project review of the current plan
([rename-review-c2bb91.json](../../docs/migrations/reviews/rename-review-c2bb91.json),
[renewed binding](../../docs/migrations/reviews/user-approval.md#renewed-binding-for-the-current-plan)).
No synthetic review was used for the S4 migration.

```sh
.venv/bin/python code/automations/run-regression.py --instance regression-check --port-offset 9900 --report-dir data/evaluation/result/regression-check01
.venv/bin/python code/automations/summarize-regression.py data/evaluation/result/regression-check01
```

| Check | Neo4j | MongoDB |
| --- | --- | --- |
| Run steps offline / backends / audit | exit 0 / 0 / 0 | same run |
| Backend checks | 419/419 | 420/420 |
| S0–S4 exports and query rows equal to expected | all five states | all five states |
| Same state identity in both stores | all five states | all five states |
| Whole-store comparison (states, outputs, migration plan) | PASS | PASS |
| Deliberately wrong expected answer | exits 1 as required | exits 1 as required |

| File | Contents |
| --- | --- |
| [run.json](result/regression-check01/run.json) | The three steps with commands and exit codes |
| [backends.json](result/regression-check01/backends.json) | Named expected/actual checks, S0–S4 manifests, exports, query rows, migration plan and the persisted project review |
| [audit.json](result/regression-check01/audit.json) | Native enforcement probes, mismatch probes, input hashes, notices |

## Approved migration applied

The user approved the exact VISITS → TRAVELS_TO plan
([approval record](../../docs/migrations/reviews/user-approval.md),
[review registry](../../docs/migrations/reviews/rename-review.json)). It was then
applied to a retained store pair (`planning02`) that held S3:

```sh
.venv/bin/python code/automations/apply-reviewed-migration.py --instance planning02 --port-offset 4000 --plan-id major-e91d693876093414642593a12cb53ee49c10ad763cbddda3716d9571bfcb22b1 --report data/evaluation/result/reviewed-application-run02.json
```

| Check | Neo4j | MongoDB |
| --- | --- | --- |
| Application and regression checks | 87 passed | 88 passed |
| States before → after | 4 → 5 | 4 → 5 |
| Current ontology, records | 2.0.0; 7 entities, 6 relationships | same |
| Destination / services / training queries | Moon / same four services / Lunar Surface Safety | same |
| S0–S3 data, manifests and queries | preserved exactly | preserved exactly |
| Failure after staged writes | full rollback | full rollback |
| Identical replay; stale parent or changed transformation | no new history; rejected without writes | same |
| Restart | history and queries retained | same |

Both stores moved from S3 `a4023df9…` to S4 `480d64fb…`, and the persisted migration
reports are equal across stores. Raw evidence:
[reviewed-application-run02.json](result/reviewed-application-run02.json). Each
store committed on its own; there is no distributed transaction.

## Fresh tutorial runs

A later attempt to repeat the tutorial step by step on a new instance did **not**
complete on both stores. The worked results in the labs therefore stay attributed to
`final01`.

| Run | Exit | What happened | Raw files |
| --- | --- | --- | --- |
| MongoDB-only S0–S4 (`--backend mongodb`) | 0 per step | Each state matched its export and query oracles and expected state ID; S1 replay was a no-op; S4 used the project review. The following pair restart exited 1 because Neo4j did not become ready. | [learning-mongodb01/](result/learning-mongodb01/) |
| Derived comparison of those reports | — | 10 typed comparisons pass (export and queries per state); derived from captured outputs, not another database run | [learning-observed-results.json](result/learning-observed-results.json) |
| Both stores, step by step | 1 | Neo4j failed during S0 staging with `ServiceUnavailable` (incomplete handshake); MongoDB was not reached | [learning-sequence01/](result/learning-sequence01/) |
| Fresh full regression | 1 | Offline tests passed; Neo4j initialization failed with the same handshake error; zero backend checks, audit not run | [learning-regression01/run.json](result/learning-regression01/run.json) |
| MongoDB historical reads after restart | 1 | S4 active pointer read, then the first historical read failed with `NetworkTimeout`; later reads not reached | [learning-mongodb-history01/](result/learning-mongodb-history01/) |
| Lab 2 and Lab 3 Python examples | 0 | The patch passes machine checks; the required-description counterexample is rejected; ontology 1.0.1 rejects S3 vocabulary | [learning-examples01/commands.json](result/learning-examples01/commands.json) |

**Cause of the Neo4j failures (diagnosis, not a controlled test).** In a later
Lab 0 run, 17 retained project containers ran on a Docker VM with 3 CPUs and
about 7.7 GiB. The MongoDB containers used about 6 GiB, and Neo4j's startup step
`set-initial-password` was repeatedly `Killed`. After those containers were
stopped (not removed; volumes kept), a fresh pair became healthy in about 13
seconds. The raw files of that run are not kept.

## Runtime and license inventories

| File | Contents |
| --- | --- |
| [runtime-inventory.json](result/runtime-inventory.json) | Neo4j server edition and version, driver versions, notice hashes |
| [mongodb-runtime-inventory.json](result/mongodb-runtime-inventory.json) | MongoDB server, driver and replica-set observations |
| [mongodb-notices.json](result/mongodb-notices.json) | MongoDB notice sources and hashes |
| [mongodb-native-constraints.json](result/mongodb-native-constraints.json) | Installed validators and indexes; native rejections (code 121 for a malformed revision, 11000 for a duplicate singleton) with history unchanged |
| [regression-runtime.json](result/regression-runtime.json) | Running image digests and notice bytes, compared with the pins |

The [license inventory](../../docs/licenses.md) explains these files.

## Coverage and open reviews

Thirteen topics were assessed against code, tests and the `final01` results. This is
an artifact-level assessment, not percentage code coverage.

| Topic | Lab | Status |
| --- | --- | --- |
| Shared representation | 0 | Passed within the curated scenario; Neo4j now as a typed property graph (`graph-model01`) |
| Validation and rejection | 0, 6 | Passed; native and application enforcement kept apart |
| Content evolution | 1 | Passed |
| Ontology patch | 2 | Passed; the project owner approved the meaning of the new wording |
| Minor ontology change | 3 | Passed for the conservative additive rule implemented |
| Major ontology change | 4 | Passed for the exact reviewed rename; the endpoint proposal is rejected. The project owner renewed the approval's binding after a later docstring edit to [migration.py](../../code/applications/common/migration.py) ([renewed binding](../../docs/migrations/reviews/user-approval.md#renewed-binding-for-the-current-plan)); the fresh run [`regression-check01`](#fresh-full-regression-regression-check01) passes the migration with that review |
| Historical reconstruction | 5 | Passed |
| Atomic history | 1, 4, 6 | Passed in the linear, single-writer scope |
| Backend parity | 6 | Passed; wrong-oracle probes fail as intended |
| Local runtime | 0, 6 | Passed for the lab prerequisites; no full SBOM |
| Provenance | all | **Partly covered:** no complete session export; model, time and cost unknown |
| Design choices and approvals | all | **Partly covered:** the project owner approved the design choices; the implementation details of the typed Neo4j model await review |
| Comparison and its interpretation | 6 | Passed; the project owner approved the interpretation |

Open item for the project owner: review the implementation details of the typed
Neo4j model. Publication is a separate decision. Automated passes do not close
these items, and the open items do not invalidate the observed results.

## Method

- Both stores are compared with independent expected outputs in
  [data/expected/](../expected/) and with each other, using exact canonical values:
  types, null versus missing, and duplicate rows all count.
- Persisted Cypher and MongoDB aggregation supply backend answers; in-memory results
  never replace them. Offline results are not backend acceptance.
- Failed and skipped runs are recorded as such. Deliberate rejection probes are
  expected to exit 1 inside a passing run.
- Nothing measures latency, storage, scale, cost or development effort.
- A new run needs an unused instance name, free ports and a new report path. Reports
  are never overwritten, and new reports record their run date.
