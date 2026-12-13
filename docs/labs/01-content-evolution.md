# Lab 1 — Content evolution

[Home](../../README.md) · [Learning path](README.md) · [Previous: Ontology representation](00-ontology-representation.md) · [Next: Ontology patch](02-ontology-patch.md)

## Learning outcome

After this lab you can:

- Recognize a content-only change: new data, the same ontology and the same local schemas.
- Explain why S0 stays readable after S1 is saved (immutable revisions and complete state membership).
- Explain what an expected parent protects against, and why replaying identical content creates no new state.

You have reached it when S1 shows four services under ontology 1.0.0, S0 still answers with three, a stale parent is rejected and an identical replay returns the existing S1.

## The graph in this lab

Rectangle = Company, rounded = Service, circle = Destination, hexagon = Training; green marks what this lab adds. All states: [Lab 5](05-historical-state-reconstruction.md#the-graph-in-this-lab).

**Starts from S0 · original catalogue · ontology 1.0.0 · 5 entities, 4 facts**

```mermaid
flowchart LR
    g["Galaxium Travels"]
    le("Lunar Excursions")
    of("Orbital Flights")
    sh("Space Hotel Stays")
    m(("Moon"))
    g -->|OFFERS| le
    g -->|OFFERS| of
    g -->|OFFERS| sh
    le -->|VISITS| m
```

**Creates S1 · after Lab 1: photography added · ontology 1.0.0 · 6 entities, 5 facts**

```mermaid
flowchart LR
    g["Galaxium Travels"]
    le("Lunar Excursions")
    of("Orbital Flights")
    sh("Space Hotel Stays")
    m(("Moon"))
    pt("Lunar Photography Tours"):::added
    g -->|OFFERS| le
    g -->|OFFERS| of
    g -->|OFFERS| sh
    g -->|OFFERS| pt
    le -->|VISITS| m
    classDef added fill:#d4edda,stroke:#2e7d32,stroke-width:2px
```

## 1. Scenario

Add Lunar Photography Tours and its OFFERS fact as S1 without changing the ontology or local schemas. Verify that S0 remains readable and that replaying S1 creates no additional state.

Complete Lab 0 first. Both tutorial stores must have **S0**, ontology
**1.0.0**, active. The runner checks the actual persisted parent.

Inputs: [ontology 1.0.0](../../data/ontologies/1.0.0.json),
[S1 content](../../data/states/S1.json), [exact export oracle](../../data/expected/S1.json),
[query catalog](../../data/queries.json). [Full identities](../../data/expected/state-identities.json).

The company adds **Lunar Photography Tours** and an OFFERS fact in one batch.
This adds a service, not a kind of service. The existing Service and OFFERS
structures already express it. A content revision identifies exact logical data;
a global state binds that content to an ontology and its parent. We retain S0
rather than modifying its membership. Photography is offered but has no VISITS
fact, so adding it does not add another Moon path.

**Scenario**

*Situation:* **S0** (original catalogue) is active with three services under ontology **1.0.0**.
Galaxium Travels now adds **Lunar Photography Tours**. The ontology already
defines companies, services and OFFERS, so no ontology or local schema change is
needed.

*Steps and what happens:*

1. Add the service Lunar Photography Tours and an **OFFERS** relationship from
   Galaxium Travels to it, in one operation.
   - **Result:** Both are saved together as **S1**; S0 stays available.
2. Ask which services Galaxium Travels offers now.
   - **Result:** Four services.
3. Ask the same question for S0.
   - **Result:** Still three services.
4. Ask which destinations Galaxium Travels can reach.
   - **Result:** **Moon once**: the photography service has no destination relationship.
5. Submit the same catalogue again.
   - **Result:** S1 is reused; no new saved state is created.

## 2. Run it

1. Use the same `learning-reader` instance, port offset 9200 and `.venv` as in Lab 0, and a new `--report` path for every command.
   The read-only mongo-express UI that `start` launched in Lab 0 stays available at
   <http://localhost:57281> (user `lab`, password `MONGODB_PASSWORD` from
   `code/automations/.env`): open the
   `semantic_evolution` database after each step to see the new documents.
   Neo4j Browser from Lab 0 stays available at
   <http://localhost:46674/browser/?connectURL=bolt://neo4j@localhost:46887> (user
   `neo4j`, password `NEO4J_PASSWORD`): section 3 lists the queries that show this
   lab's state as a graph.

2. Commit only S1 on both actual backends. This writes one transaction per
store; there is no distributed transaction between the two stores.

```sh
.venv/bin/python code/automations/learning-runner.py commit --instance learning-reader --port-offset 9200 --state S1 --expected-parent S0 --report data/evaluation/result/reader-learning/01-S1.json
```

Example result:

```sh
neo4j active: 76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: 76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
exit: 0 report: data/evaluation/result/reader-learning/01-S1.json
```

Neo4j:

![](../../images/05-container-lab-1-neo4j.jpg)

3. Replay the same logical S1 (a write transaction that creates no state):

```sh
.venv/bin/python code/automations/learning-runner.py commit --instance learning-reader --port-offset 9200 --state S1 --expected-parent S1 --report data/evaluation/result/reader-learning/01-replay.json
.venv/bin/python code/automations/learning-runner.py inspect --instance learning-reader --port-offset 9200 --state S0 --report data/evaluation/result/reader-learning/01-old.json
```

Example result:

```sh
neo4j active: 76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: 76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
exit: 0 report: data/evaluation/result/reader-learning/01-replay.json
neo4j active: 76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: 76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
exit: 0 report: data/evaluation/result/reader-learning/01-old.json
```

The first command returns S1 again. The second reads three services in S0 while
S1 remains active. A stale parent is rejected even for a no-op; `--expected-parent`
is a condition, not a request to switch the live state.

## 3. What the stores hold and answer

The adapters run the same typed Cypher pattern and aggregation pipeline as in [Lab 0](00-ontology-representation.md#3-what-the-stores-hold-and-answer); only the state, start and path parameters change.

### What Neo4j stores after this lab

S1 as a graph in Neo4j Browser:

```cypher
MATCH (s:State {id: '76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a, f, b
```

![](../../images/06-container-lab-1-neo4j-query.jpg)

The query returns 5 relationships. The doubled OFFERS and VISITS arrows are S0's
facts between the same nodes, which Browser adds while its *Connect result nodes*
setting is on; click an arrow and check its `_state` to see which state it belongs to.

The same as a table:

```cypher
MATCH (s:State {id: '76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a.name AS from, type(f) AS relation, b.name AS to
ORDER BY relation, to
```

Neo4j:

![](../../images/07-container-lab-1-neo4j-table.jpg)

Expected result:

| from | relation | to |
| --- | --- | --- |
| Galaxium Travels | OFFERS | Lunar Excursions |
| Galaxium Travels | OFFERS | Lunar Photography Tours |
| Galaxium Travels | OFFERS | Orbital Flights |
| Galaxium Travels | OFFERS | Space Hotel Stays |
| Lunar Excursions | VISITS | Moon |

What the commit added to the graph:

- **One new entity node**, `(:Entity:Service {name: "Lunar Photography Tours"})`,
  with a `MENTIONS` arrow from the source `company-overview`.
- **A new `:State` node** for S1, with `PREVIOUS` to S0, `USES` to the same
  `Ontology` 1.0.0 node, two `HAS_SOURCE` arrows and six `MEMBER` arrows. Five of
  them point to the **same** entity nodes as S0: unchanged entities are shared, not
  copied.
- **Five new fact relationships** with `_state` = S1: four `OFFERS` and one
  `VISITS`. Four of them repeat S0's facts between the same nodes. S0's own
  relationships are not touched, which is why S0 still reads exactly as before.

The database now holds 12 nodes and 34 relationships (S0 alone: 10 and 18). Run
the two queries again with S0's ID, `eaaf20756319d8afcdb3affbf7997c88374afd1e2db7b1dbd7e1529de48e48ec`, and you get S0's four rows.
In the picture of the whole database (`MATCH (n) RETURN n`) you see two parallel
arrows between `Galaxium Travels` and each of its first three services, one per
state.


Query `company_services` uses `start = "galaxium"`, `path = ["OFFERS"]` and
`state = "76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90"`. The runner command is `learning-runner.py inspect --state S1 --query company_services`.

Expected rows from the [independent oracle](../../data/expected/S1-queries.json), also observed in the recorded `final01` run:

```json
[
  {
    "id": "lunar-excursions",
    "name": "Lunar Excursions"
  },
  {
    "id": "lunar-photography-tours",
    "name": "Lunar Photography Tours"
  },
  {
    "id": "orbital-flights",
    "name": "Orbital Flights"
  },
  {
    "id": "space-hotel-stays",
    "name": "Space Hotel Stays"
  }
]
```

## 4. Versions

Display hashes below use the first 12 hexadecimal characters. Full values and
all local/member bindings are in [state-identities.json](../../data/expected/state-identities.json).

| Dimension | Before | After |
| --- | --- | --- |
| Global ontology | 1.0.0 | 1.0.0 |
| Local schemas | 5 structures, all 1.0.0 | 5 structures, all 1.0.0 |
| Content revision | cf78c86e57d1 | 243a5ea7c7b3 |
| Global state revision | S0 / eaaf20756319 | S1 / 76269b640a4d |

New or changed member revisions (old revisions remain retained):

- `lunar-photography-tours` (entities): `25050f6e7c66`.
- `company-overview:galaxium:OFFERS:lunar-photography-tours` (relationships): `64b3d5ab08e5`.

## 5. Rules and recorded result

The right column is what the recorded `final01` run showed on both Neo4j and MongoDB.

| Rule | What you see in the result |
| --- | --- |
| Changing content does not change the ontology. | The ontology stays 1.0.0, and every local schema version stays the same. |
| One change creates exactly one new state. | S1 has 6 entities and 5 relationships. The new service and its OFFERS fact arrive together: the nine existing revisions are reused and two are added. |
| Answers follow the content. | Offered services grow from three to four (Lunar Photography Tours). The Moon query still returns one row, because the new service has no VISITS fact. |
| Replaying the same change does nothing. | Committing S1 again returns S1; no new state appears. |
| The old state stays readable. | S0 still exports five entities and three services while S1 is active. |
| A change based on an outdated state is rejected. | A commit with a stale expected parent is rejected, and the history is unchanged. |

**Worked result.** Expected: **6 entities, 5 relationships, 2 sources**. Observed services change
from Lunar Excursions, Orbital Flights, Space Hotel Stays to those three plus
Lunar Photography Tours. The Moon result stays one row. The original nine record
revisions are reused; two members are added. Replay returns the existing state,
and old S0 still exports five entities. No new ontology or local schema is needed.

## 6. Tests and rejection cases

The baseline suite injects a failure after staging revisions, state and pointer,
then compares the complete inventory. Stale parents reject. Identical replay
creates no state; old S0 exports/queries remain intact.

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Content-only commit | [S1 content](../../data/states/S1.json) with unchanged [ontology 1.0.0](../../data/ontologies/1.0.0.json) | Commit with expected parent S0 | 6 entities, 5 facts; ontology and schemas unchanged | `commit S1`, `S1 four version dimensions / exact membership` |
| Export and query oracles | [S1 export](../../data/expected/S1.json), [S1 queries](../../data/expected/S1-queries.json) | Export and native queries | 4 services; Moon still once | `S1 explicit export oracle`, `S1 native query …` |
| Identical replay | The same S1 inputs again | Commit with parent S1 | Returns S1; no new history | `replay detected as no-op`, `replay returns S1`, `replay creates no history` |
| Stale parent | S1 plan submitted with an outdated parent | Commit | `StaleParent`, inventory unchanged | `stale content plan`, `stale no-op plan` |
| Atomic commit | S1 inputs plus an injected exception after staging | `_after_staged` hook | Nothing persisted | `S1 staged rollback` |
| Version number must change with the ontology | Ontology 1.0.0 with an edited description but the same version number | Commit | `ValidationError`, inventory unchanged | `ontology version rebinding` |
| History survives restart | Persisted S0 and S1 | Restart containers, export and query both states | Exact S0 and S1 answers; active still S1 | `restart retains exact active pointer and history`, `S0 export after restart` |

**Test code:** [baseline_acceptance.py](../../code/tests/baseline_acceptance.py). The recorded run was started by `run-regression.py` ([Lab 6](06-regression-and-comparison.md)).
**Recorded result:** every listed check passed on both stores in the recorded
[final01 backend report](../../data/evaluation/result/regression-final01/backends.json) (Neo4j 419/419, MongoDB 420/420
checks). Search the report for the check names above.

## 7. Evidence

The `final01` run used an earlier, generic Neo4j design. The current typed Neo4j
model reproduced the same states, exports, query rows and check names (same
pointers) in the [graph-model01 backend report](../../data/evaluation/result/graph-model01/backends.json),
with a synthetic migration review; see the
[evidence index](../../data/evaluation/README.md#typed-neo4j-model-graph-model01).

Recorded run: [final01 backend report](../../data/evaluation/result/regression-final01/backends.json). Pointers to the matching assertions:

- `neo4j`: `/backends/neo4j/checks/14` (“stale no-op plan”); `/backends/neo4j/checks/12` (“stale content plan”); `/backends/neo4j/checks/5` (“S1 staged rollback”).
- `mongodb`: `/backends/mongodb/checks/14` (“stale no-op plan”); `/backends/mongodb/checks/12` (“stale content plan”); `/backends/mongodb/checks/5` (“S1 staged rollback”).

Observed bindings: `/backends/{backend}/states/S1`; query rows: `/backends/{backend}/outputs/S1/queries`; oracle: [expected export](../../data/expected/S1.json). Native and nonmutation checks: [audit.json](../../data/evaluation/result/regression-final01/audit.json), `/backends/{backend}/checks`.

A later fresh MongoDB-only commit of S1 also matched the oracles: [comparison](../../data/evaluation/result/learning-observed-results.json), checks `LEARN-S1-mongodb-export` and `LEARN-S1-mongodb-queries`, from the [raw command report](../../data/evaluation/result/learning-mongodb01/S1.json). The matching fresh Neo4j run did not complete; see [fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs).

## 8. Exercises

**Exercise A — predict/inspect:** Why is there still only one Moon row after adding a fourth offered service?

<details><summary>Answer</summary>

The photography service has an OFFERS fact but no VISITS fact. The two-hop
Moon question follows only complete OFFERS/VISITS paths. Thus services increase
from three to four while Moon stays one row.

</details>

**Exercise B — hands-on:** Run the replay and historical inspection commands above; compare S1-replay and S0 queries and active pointers.

<details><summary>Answer</summary>

Replay returns `76269b640a4d…` again, with no logical history addition.
Selecting S0 returns three services; its `active_after` still identifies S1.
The old state and the live pointer answer different questions. Full identities
are in the [manifest ledger](../../data/expected/state-identities.json).

</details>

## 9. Takeaway

An ordinary content addition reuses schemas and ontology. Immutable revisions
and full membership preserve the old answer in either store. These are explicit
adapter responsibilities, not automatic temporal database features.

[Home](../../README.md) · [Learning path](README.md) · [Previous: Ontology representation](00-ontology-representation.md) · [Next: Ontology patch](02-ontology-patch.md)
