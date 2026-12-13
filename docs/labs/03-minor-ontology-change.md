# Lab 3 — Minor ontology change

[Home](../../README.md) · [Learning path](README.md) · [Previous: Ontology patch](02-ontology-patch.md) · [Next: Major ontology change](04-major-ontology-change.md)

## Learning outcome

After this lab you can:

- Add new vocabulary (Training, REQUIRES) as a minor, backward-compatible ontology change.
- Explain why new structures start at local schema 1.0.0 while existing ones keep their versions.
- Explain why compatibility is directional: old data and old queries remain valid under 1.1.0, but not the other way round.

You have reached it when S3 answers “Which training does Lunar Excursions require?” with Lunar Surface Safety, the S2 answers are unchanged, and the five existing local schemas keep their versions.

## The graph in this lab

Rectangle = Company, rounded = Service, circle = Destination, hexagon = Training; green marks what this lab adds. All states: [Lab 5](05-historical-state-reconstruction.md#the-graph-in-this-lab).

**Starts from S2 · after Lab 2: same data as S1 · ontology 1.0.1 · VISITS description reworded**

```mermaid
flowchart LR
    g["Galaxium Travels"]
    le("Lunar Excursions")
    of("Orbital Flights")
    sh("Space Hotel Stays")
    m(("Moon"))
    pt("Lunar Photography Tours")
    g -->|OFFERS| le
    g -->|OFFERS| of
    g -->|OFFERS| sh
    g -->|OFFERS| pt
    le -->|"VISITS (description reworded)"| m
```

**Creates S3 · after Lab 3: safety training added · ontology 1.1.0 · 7 entities, 6 facts**

```mermaid
flowchart LR
    g["Galaxium Travels"]
    le("Lunar Excursions")
    of("Orbital Flights")
    sh("Space Hotel Stays")
    m(("Moon"))
    pt("Lunar Photography Tours")
    ls{{"Lunar Surface Safety"}}:::added
    g -->|OFFERS| le
    g -->|OFFERS| of
    g -->|OFFERS| sh
    g -->|OFFERS| pt
    le -->|VISITS| m
    le -->|REQUIRES| ls
    classDef added fill:#d4edda,stroke:#2e7d32,stroke-width:2px
```

## 1. Scenario

Extend the ontology to 1.1.0 with Training and REQUIRES, then commit S3. Query Lunar Surface Safety while preserving the previous service and destination answers and existing local schema versions.

Complete Lab 2 first. Both tutorial stores must have **S2**, ontology
**1.0.1**, active. The runner checks the actual persisted parent.

Inputs: [ontology 1.1.0](../../data/ontologies/1.1.0.json),
[S3 content](../../data/states/S3.json), [exact export oracle](../../data/expected/S3.json),
[query catalog](../../data/queries.json). [Full identities](../../data/expected/state-identities.json).

Ontology 1.1.0 adds Training and Service REQUIRES Training. The new entity
**Lunar Surface Safety** is required by Lunar Excursions. Training needs an incoming
REQUIRES fact. The training-policy source also becomes an owner of the shared
Lunar Excursions entity, changing that entity's revision although its name stays
unchanged. All old definitions and schema bindings remain exact. The implemented
minor classifier is conservative: it supports new types/rules on new types, not
every conceivable compatible extension.

**Scenario**

*Situation:* **S2** (VISITS wording clarified) is active under ontology **1.0.1** with four offered
services. Galaxium Travels now requires travellers on **Lunar Excursions** to
complete **Lunar Surface Safety**; the ontology has no vocabulary for training yet.

*Steps and what happens:*

1. Extend the ontology with the entity type **Training** and the relationship
   **REQUIRES**, saved as ontology **1.1.0**.
   - **Result:** All existing definitions stay exactly as they were.
2. Add the course Lunar Surface Safety and connect Lunar Excursions to it with
   REQUIRES. Record lunar-training-policy as the source that owns this requirement
   and now shares ownership of Lunar Excursions.
   - **Result:** The ontology and expanded graph are saved together as **S3**.
3. Ask which training Lunar Excursions requires.
   - **Result:** Lunar Surface Safety.
4. Run the existing questions.
   - **Result:** Still four offered services and Moon once.
5. Validate earlier data against 1.1.0, and the new vocabulary against 1.0.1.
   - **Result:** Earlier data stays valid; the old ontology explicitly rejects Training and
     REQUIRES.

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

2. Commit only S3 on both actual backends. This writes one transaction per
store; there is no distributed transaction between the two stores.

```sh
.venv/bin/python code/automations/learning-runner.py commit --instance learning-reader --port-offset 9200 --state S3 --expected-parent S2 --report data/evaluation/result/reader-learning/03-S3.json
```

Example output:

```sh
neo4j active: a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
  company_training_requirements: [{"id": "lunar-surface-safety", "name": "Lunar Surface Safety"}]
mongodb active: a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
  company_training_requirements: [{"id": "lunar-surface-safety", "name": "Lunar Surface Safety"}]
exit: 0 report: data/evaluation/result/reader-learning/03-S3.json
```

Neo4j:

![](../../images/14-container-lab-3-neo4.jpg)

3. Validate S3 content against the old ontology without changing either store:

```sh
PYTHONPATH=code/applications .venv/bin/python - <<'PYCODE'
import json
from pathlib import Path
from common.model import validate, ValidationError
p = Path('data')
try:
    validate(json.loads((p/'ontologies/1.0.1.json').read_text()),
             json.loads((p/'states/S3.json').read_text()))
except ValidationError as error:
    print(type(error).__name__, str(error))
else:
    raise AssertionError('Old ontology incorrectly accepted new vocabulary')
PYCODE
```

Example output:

```sh
ValidationError Undeclared record type
```

Training is undeclared in 1.0.1, so rejection is correct. The full suite separately
stages old S2 content under 1.1.0, runs the old queries and rolls the probe back.
Compatibility means old inputs remain valid; it does not mean new inputs fit old rules.

## 3. What the stores hold and answer

The adapters run the same typed Cypher pattern and aggregation pipeline as in [Lab 0](00-ontology-representation.md#3-what-the-stores-hold-and-answer); only the state, start and path parameters change.

### What Neo4j stores after this lab

S3 as a graph in Neo4j Browser:

```cypher
MATCH (s:State {id: 'a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a, f, b
```

Neo4j:

![](../../images/15-container-lab-3-neo4-query.jpg)

The query returns 6 relationships ("Displaying 7 nodes, 6 relationships"). Neo4j
Browser also draws the OFFERS edges of earlier states between the same nodes while
its *Connect result nodes* setting is on; turn it off to see only S3.

The same as a table:

```cypher
MATCH (s:State {id: 'a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a.name AS from, type(f) AS relation, b.name AS to
ORDER BY relation, to
```

MongoDB:

![](../../images/17-container-lab-3-mongo-db-table.jpg)

The `revisions` collection now holds 14 documents for all states. mongo-express shows
10 per page and, with 14, offers no second page; open
<http://localhost:57281/db/semantic_evolution/revisions?skip=10> to see the other four,
including Lunar Surface Safety, the REQUIRES fact and the new Lunar Excursions revision.

Expected result:

| from | relation | to |
| --- | --- | --- |
| Galaxium Travels | OFFERS | Lunar Excursions |
| Galaxium Travels | OFFERS | Lunar Photography Tours |
| Galaxium Travels | OFFERS | Orbital Flights |
| Galaxium Travels | OFFERS | Space Hotel Stays |
| Lunar Excursions | REQUIRES | Lunar Surface Safety |
| Lunar Excursions | VISITS | Moon |

What the commit added to the graph:

- **A new label and a new relationship type.** `(:Entity:Training {name: "Lunar
  Surface Safety"})` and the `REQUIRES` relationship exist as soon as they are
  written; nothing is declared in the database first.
- **A new source**, `lunar-training-policy`, with `MENTIONS` to the training and to
  Lunar Excursions.
- **A new revision of Lunar Excursions.** Its owners now include
  `lunar-training-policy`, so its content, and with it its revision hash, changed.
  S3's `MEMBER` arrow points to the new node; S0–S2 keep pointing to the old one.
  Both nodes have `id: "lunar-excursions"`:

  ```cypher
  MATCH (e:Service {id: 'lunar-excursions'})<-[:MEMBER]-(s:State)
  RETURN e._revision AS revision, count(s) AS states
  ```

  returns two rows: one revision in three states (S0–S2), one in S3 (after Lab 4
  in S3 and S4, because the migration does not change this entity).
- **A new `Ontology` node** (1.1.0), a new `:State` node, and six fact relationships
  with `_state` = S3.

The database now holds 19 nodes and 71 relationships.


Query `company_training_requirements` uses `start = "galaxium"`, `path = ["OFFERS", "REQUIRES"]` and
`state = "a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17"`. The runner command is `learning-runner.py inspect --state S3 --query company_training_requirements`.

Expected rows from the [independent oracle](../../data/expected/S3-queries.json), also observed in the recorded `final01` run:

```json
[
  {
    "id": "lunar-surface-safety",
    "name": "Lunar Surface Safety"
  }
]
```

## 4. Versions

Display hashes below use the first 12 hexadecimal characters. Full values and
all local/member bindings are in [state-identities.json](../../data/expected/state-identities.json).

| Dimension | Before | After |
| --- | --- | --- |
| Global ontology | 1.0.1 | 1.1.0 |
| Local schemas | 5 structures, all 1.0.0 | 7 structures, all 1.0.0; includes Training/REQUIRES |
| Content revision | 243a5ea7c7b3 | 8f561fa604e6 |
| Global state revision | S2 / 51b228edf552 | S3 / a4023df969b0 |

New or changed member revisions (old revisions remain retained):

- `lunar-excursions` (entities): `5a3d5ff2df50`.
- `lunar-surface-safety` (entities): `25ded0fba7c9`.
- `lunar-training-policy:lunar-excursions:REQUIRES:lunar-surface-safety` (relationships): `eb4d8cce2039`.

## 5. Rules and recorded result

The right column is what the recorded `final01` run showed on both Neo4j and MongoDB.

| Rule | What you see in the result |
| --- | --- |
| Adding to the ontology creates a minor version. | Ontology 1.1.0 is classified as minor. S3 has 7 entities, 6 relationships and 3 sources. |
| Old data and old queries keep working. | S2 data is valid under 1.1.0. Four offered services and one Moon row remain. |
| New structures answer new questions. | The training query returns Lunar Surface Safety. |
| New data needs the new ontology. | The new S3 facts are rejected under the old ontology 1.0.1. |
| Only new or changed structures get a new local schema version. | Training and REQUIRES start at local schema 1.0.0. The five existing structure definitions are unchanged. |
| A record gets a new revision when anything about it changes, including its owners. | Lunar Excursions gets a new revision because lunar-training-policy now also owns it. Its name is unchanged. |
| Invalid new data is rejected. | An orphan Training, wrong endpoints, unknown owners and wrong types are rejected; nothing is stored. |

**Worked result.** Expected: **7 entities, 6 relationships, 3 sources**. Observed training query:
Lunar Surface Safety. The four-service and Moon results remain unchanged. Two new
members appear (Training entity and REQUIRES fact), and Lunar Excursions gets a new
revision because its owners now include lunar-training-policy. Five old structure
definitions remain identical; Training and REQUIRES each start at local 1.0.0.

## 6. Tests and rejection cases

S3 facts reject under 1.0.1; orphan Training, invalid new properties/endpoints
and forged commits reject under 1.1.0. Injected failure rolls back S3 staging.
Old inputs and old native query contracts continue to work under the extension.

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Compatible extension | [ontology 1.1.0](../../data/ontologies/1.1.0.json), [S3 content](../../data/states/S3.json) | Classify as minor, commit with parent S2 | 7 entities, 6 facts; Training and REQUIRES added | `S3 classification`, `S3 commits` |
| Export and query oracles | [S3 export](../../data/expected/S3.json), [S3 queries](../../data/expected/S3-queries.json) | Export and native queries | Lunar Surface Safety once; Moon once | `S3 explicit export oracle`, `S3 native after evolution restart company_training_requirements` |
| New facts need the new ontology | S3 content under ontology 1.0.1 | Plan and commit | Rejected | `S3 facts invalid under 1.0.1` |
| Old data still valid | S2 content under ontology 1.1.0 | Staged commit, native queries, rollback | Old queries return the same rows | `minor preserves old input/query …`, `new ontology without training facts` |
| Invalid Training data | S3 mutated in code: orphan Training, wrong endpoint, unknown owner, wrong type | Plan and forged commit | `ValidationError`, inventory unchanged | `invalid Training orphan plan`, `… endpoint commit`, `… owner …`, `… type …` |
| Atomic commit, stale parent, replay | S3 inputs | Injected exception; old parent; identical replay | Nothing persisted; rejected; returns S3 | `S3 staged evolution rollback`, `S3 stale evolution`, `S3 no-op returns current` |

**Test code:** [evolution_acceptance.py](../../code/tests/evolution_acceptance.py). The recorded run was started by `run-regression.py` ([Lab 6](06-regression-and-comparison.md)).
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

- `neo4j`: `/backends/neo4j/checks/116` (“S3 facts invalid under 1.0.1”); `/backends/neo4j/checks/118` (“minor preserves old input/query company_services”); `/backends/neo4j/checks/148` (“S3 commits”).
- `mongodb`: `/backends/mongodb/checks/116` (“S3 facts invalid under 1.0.1”); `/backends/mongodb/checks/118` (“minor preserves old input/query company_services”); `/backends/mongodb/checks/148` (“S3 commits”).

Observed bindings: `/backends/{backend}/states/S3`; query rows: `/backends/{backend}/outputs/S3/queries`; oracle: [expected export](../../data/expected/S3.json). Native and nonmutation checks: [audit.json](../../data/evaluation/result/regression-final01/audit.json), `/backends/{backend}/checks`.

A later fresh MongoDB-only commit of S3 also matched the oracles: [comparison](../../data/evaluation/result/learning-observed-results.json), checks `LEARN-S3-mongodb-export` and `LEARN-S3-mongodb-queries`, from the [raw command report](../../data/evaluation/result/learning-mongodb01/S3.json). The matching fresh Neo4j run did not complete; see [fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs).

## 8. Exercises

**Exercise A — predict/inspect:** Which old entity revision changes even though its name does not change?

<details><summary>Answer</summary>

Lunar Excursions changes revision because lunar-training-policy joins its
owners, even though its name stays unchanged. Two new members are added: the
Training entity and REQUIRES fact. Ownership is logical content in this contract.

</details>

**Exercise B — hands-on:** Run the old-ontology validation snippet and inspect the S3 export; find the REQUIRES fact and its source owner.

<details><summary>Answer</summary>

Old 1.0.1 rejects undeclared Training/REQUIRES. In S3,
`lunar-training-policy:lunar-excursions:REQUIRES:lunar-surface-safety` starts at
Lunar Excursions, targets Lunar Surface Safety, has `confirmed: true`, and is owned
by lunar-training-policy. New 1.1.0 accepts old S2 content as well, which is the
direction required for backward compatibility.

</details>

## 9. Takeaway

Backward compatibility is directional. Both stores can retain old definitions
and add new structures without rewriting old states. The document adapter needs
explicit joins; the graph adapter needs state-scoped edges and membership filters.

[Home](../../README.md) · [Learning path](README.md) · [Previous: Ontology patch](02-ontology-patch.md) · [Next: Major ontology change](04-major-ontology-change.md)
