# Lab 2 — Ontology patch

[Home](../../README.md) · [Learning path](README.md) · [Previous: Content evolution](01-content-evolution.md) · [Next: Minor ontology change](03-minor-ontology-change.md)

## Learning outcome

After this lab you can:

- Tell the four version dimensions apart in a case where only the ontology moves: a new state and ontology 1.0.1, identical content.
- Explain why a compatible-looking version number does not prove compatibility, using the rejected required-property counterexample.
- Read a compatibility report before committing a patch.

You have reached it when S2 has a new state ID and ontology 1.0.1, its content revision equals S1's, all answers are unchanged, and you can say why the counterexample is not a patch.

## The graph in this lab

Rectangle = Company, rounded = Service, circle = Destination, hexagon = Training; this lab adds nothing: only the VISITS description changes, so both graphs look the same. All states: [Lab 5](05-historical-state-reconstruction.md#the-graph-in-this-lab).

**Starts from S1 · after Lab 1: photography added · ontology 1.0.0 · 6 entities, 5 facts**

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
    le -->|VISITS| m
```

**Creates S2 · after Lab 2: same data as S1 · ontology 1.0.1 · VISITS description reworded**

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

## 1. Scenario

Apply a compatible documentation correction as ontology 1.0.1 and state S2. Verify that content, member revisions, local schemas and query answers stay unchanged, and reject a correction that introduces a required property.

Complete Lab 1 first. Both tutorial stores must have **S1**, ontology
**1.0.0**, active. The runner checks the actual persisted parent.

Inputs: [ontology 1.0.1](../../data/ontologies/1.0.1.json),
[S2 content](../../data/states/S2.json), [exact export oracle](../../data/expected/S2.json),
[query catalog](../../data/queries.json). [Full identities](../../data/expected/state-identities.json).

The VISITS description changes from “Service visits destination.” to
“The service itinerary includes the destination; this does not assert permanent
presence.” The machine contract is identical. The ontology hash/version changes,
so a new state S2 records the new binding even though its content hash and every
member revision equal S1. A version number cannot make an incompatible rule
compatible. Whether this wording preserves intended meaning still needs a human
review; a classifier can only check the encoded rules and supplied fixtures.

**Scenario**

*Situation:* **S1** (photography added, four services) is active under ontology **1.0.0**. The description of
**VISITS** is misleading: a service's itinerary includes a destination; it does
not assert permanent presence there.

*Steps and what happens:*

1. Change only the VISITS description and save it as ontology **1.0.1**.
   - **Result:** A new state **S2** binds the unchanged catalogue to ontology 1.0.1.
2. Compare S2 with S1.
   - **Result:** All entities, relationships, local schemas and query answers are the same.
3. Propose a second “patch” that makes a description property mandatory.
   - **Result:** Existing data lacks that value, so it is rejected as a compatible patch;
     the saved history is unchanged.
4. Check the revised wording.
   - **Result:** Automated rule checks and human review of the wording are recorded as
     separate outcomes.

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

2. Commit only S2 on both actual backends. This writes one transaction per
store; there is no distributed transaction between the two stores.

```sh
.venv/bin/python code/automations/learning-runner.py commit --instance learning-reader --port-offset 9200 --state S2 --expected-parent S1 --report data/evaluation/result/reader-learning/02-S2.json
```

Example result:

```sh
neo4j active: 51b228edf552bb6b9d1cd30c82ca8d88d323c46da4907d002f79fc024baec0e2
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: 51b228edf552bb6b9d1cd30c82ca8d88d323c46da4907d002f79fc024baec0e2
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_destinations: [{"id": "moon", "name": "Moon"}]
exit: 0 report: data/evaluation/result/reader-learning/02-S2.json
```

![](../../images/09-container-lab-2-neo4j.jpg)

3. Inspect the documentation change and run a counterexample locally (read-only,
no database mutation). This uses the shared classifier rather than editing fixtures:

```sh
PYTHONPATH=code/applications .venv/bin/python - <<'PYCODE'
import json
from copy import deepcopy
from pathlib import Path
from common.model import patch_report
p = Path('data')
old = json.loads((p/'ontologies/1.0.0.json').read_text())
new = json.loads((p/'ontologies/1.0.1.json').read_text())
data = json.loads((p/'states/S1.json').read_text())
print('documentation patch:', patch_report(old, new, [data]))
bad = deepcopy(new)
bad['entities']['Service']['properties']['description']['required'] = True
print('required-property counterexample:', patch_report(old, bad, [data]))
PYCODE
```

Example output:

```sh
documentation patch: {'is_patch': True, 'machine_contract_unchanged': True, 'fixture_failures': [], 'fixtures_checked': 1, 'meaning_review': 'pending'}
required-property counterexample: {'is_patch': False, 'machine_contract_unchanged': False, 'fixture_failures': [{'fixture': 0, 'error': 'Missing required property: description'}], 'fixtures_checked': 1, 'meaning_review': 'pending'}
```

Existing services omit description. Making it required invalidates old data.
The first report is compatible; the second is incompatible. The persisted commit
report is available through the adapter's `compatibility_report(state_id)`;
transaction-time rejection is exercised in the full regression.

## 3. What the stores hold and answer

The adapters run the same typed Cypher pattern and aggregation pipeline as in [Lab 0](00-ontology-representation.md#3-what-the-stores-hold-and-answer); only the state, start and path parameters change.

### What Neo4j stores after this lab

S2 as a graph in Neo4j Browser:

```cypher
MATCH (s:State {id: '51b228edf552bb6b9d1cd30c82ca8d88d323c46da4907d002f79fc024baec0e2'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a, f, b
```

Neo4j:

![](../../images/10-container-lab-2-neo4-queryj.jpg)

The query returns 5 relationships. The tripled arrows are the S0 and S1 facts
between the same nodes, which Browser adds while its *Connect result nodes* setting
is on: the selected VISITS arrow in the picture has `_state` = S0 (`eaaf2075…`), not S2.

The same as a table:

```cypher
MATCH (s:State {id: '51b228edf552bb6b9d1cd30c82ca8d88d323c46da4907d002f79fc024baec0e2'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a.name AS from, type(f) AS relation, b.name AS to
ORDER BY relation, to
```

![](../../images/11-container-lab-2-neo4-table.jpg)

Expected result: the same five rows as S1.

| from | relation | to |
| --- | --- | --- |
| Galaxium Travels | OFFERS | Lunar Excursions |
| Galaxium Travels | OFFERS | Lunar Photography Tours |
| Galaxium Travels | OFFERS | Orbital Flights |
| Galaxium Travels | OFFERS | Space Hotel Stays |
| Lunar Excursions | VISITS | Moon |

What the commit added to the graph:

- **No new entity node.** S2's six `MEMBER` arrows point to exactly S1's entity
  nodes, because the content is identical.
- **A new `Ontology` node**, version 1.0.1, and a new `:State` node for S2 with
  `USES` to it and `PREVIOUS` to S1. The patched VISITS wording lives only in the
  ontology node's `json`; the relationship type stays `VISITS`.
- **Five new fact relationships** with `_state` = S2, between the same nodes as
  S1's.

The database now holds 14 nodes and 49 relationships. The catalogue graph of S2
looks exactly like S1's; the difference is one hop away, at the ontology node:

```cypher
MATCH (s:State)-[:USES]->(o:Ontology)
WHERE s.id IN ['76269b640a4d5dc55a725f42a7ef34b03a927fcbc9847d900bc034c46cf0db90', '51b228edf552bb6b9d1cd30c82ca8d88d323c46da4907d002f79fc024baec0e2']
RETURN s, o
```

Neo4j:

![](../../images/13-container-lab-2-neo4-version.gif)


Query `company_destinations` uses `start = "galaxium"`, `path = ["OFFERS", "VISITS"]` and
`state = "51b228edf552bb6b9d1cd30c82ca8d88d323c46da4907d002f79fc024baec0e2"`. The runner command is `learning-runner.py inspect --state S2 --query company_destinations`.

Expected rows from the [independent oracle](../../data/expected/S2-queries.json), also observed in the recorded `final01` run:

```json
[
  {
    "id": "moon",
    "name": "Moon"
  }
]
```

## 4. Versions

Display hashes below use the first 12 hexadecimal characters. Full values and
all local/member bindings are in [state-identities.json](../../data/expected/state-identities.json).

| Dimension | Before | After |
| --- | --- | --- |
| Global ontology | 1.0.0 | 1.0.1 |
| Local schemas | 5 structures, all 1.0.0 | 5 structures, all 1.0.0 |
| Content revision | 243a5ea7c7b3 | 243a5ea7c7b3 |
| Global state revision | S1 / 76269b640a4d | S2 / 51b228edf552 |

New or changed member revisions (old revisions remain retained):

- None: complete member list is identical to S1.

## 5. Rules and recorded result

The right column is what the recorded `final01` run showed on both Neo4j and MongoDB.

| Rule | What you see in the result |
| --- | --- |
| A patch clarifies the ontology without changing which data is valid. | The compatibility report classifies ontology 1.0.1 as a patch. All S1 data and queries stay valid. |
| The content stays the same, but the state is new. | S2 has the same content revision, the same eleven record revisions and the same local schemas as S1. Only the ontology (1.0.1) and the state ID differ. |
| Answers do not change. | Four offered services and one Moon row, exactly as in S1. |
| A change that makes old data invalid is not a patch. | Making the Service description required gives `is_patch: false`, old data fails with `Missing required property: description`, and the commit is rejected. S1 stays active. |
| A machine cannot judge a change of meaning. | The reworded VISITS description is recorded as pending human review, not as passed. The project owner later approved the wording ([provenance](../../agentic-ide-provenance/PROVENANCE.md#reviews-and-approvals)). |

**Worked result.** Expected: **6 entities, 5 relationships**, exactly the S1 content. Observed:
all eleven record revisions, the content revision and local schemas are identical
to S1; ontology 1.0.1 and state S2 differ. Services and Moon rows stay identical.
The required-description counterexample blocks classification and commit without
adding history. Automated compatibility does not settle the wording's meaning.

The separately executed classifier exercise printed the following (fresh offline
observation, not a backend query):

```json
{"is_patch": true, "machine_contract_unchanged": true, "fixture_failures": [], "fixtures_checked": 1, "meaning_review": "pending"}
```

Its required-description counterexample printed `is_patch: false`,
`machine_contract_unchanged: false` and fixture error `Missing required property:
description`. [Exact stdin/stdout/exit evidence](../../data/evaluation/result/learning-examples01/commands.json)
contains both reports. The persisted backend rejection remains the recorded final01
observation linked below.

## 6. Tests and rejection cases

A proposed required description blocks patch classification and ordinary commit.
Both stores retain S1 after the rejected proposal. A valid S2 commit has a persisted
compatibility report; stale/no-op/restart checks retain the same history.

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Patch commit | [ontology 1.0.1](../../data/ontologies/1.0.1.json), [S2 content](../../data/states/S2.json) | Classify, commit with parent S1, persist compatibility report | Patch; new state S2 | `S2 classification`, `S2 commits`, `S2 persisted report` |
| Same content as S1 | [S2 export](../../data/expected/S2.json), [S2 queries](../../data/expected/S2-queries.json) | Compare S1 and S2 manifests and exports | Same content hash, revisions and local schemas | `S2 same content`, `S2 same record revisions`, `S2 same local schemas` |
| Incompatible “patch” counterexample | Copy of ontology 1.0.1 that adds a required Service property, built in code | `patch_report`, then commit | Not a patch; old S1 data fails; commit rejected; inventory unchanged | `required-property counterexample blocks patch`, `counterexample old fixture fails`, `required-property patch commit rejected` |
| Atomic commit | S2 inputs plus an injected exception | `_after_staged` hook | Nothing persisted | `S2 staged evolution rollback` |
| Stale parent and replay | S2 plan with old parent; identical S2 again | Commit | Stale rejected; replay returns S2 | `S2 stale evolution`, `S2 no-op returns current` |
| Meaning is not machine-proven | Changed VISITS description | Recorded as a pending human review | Marked pending, not passed | `S2 meaning review pending` |

**Test code:** [evolution_acceptance.py](../../code/tests/evolution_acceptance.py), offline patch tests in [test_common.py](../../code/tests/test_common.py). The recorded run was started by `run-regression.py` ([Lab 6](06-regression-and-comparison.md)).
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

- `neo4j`: `/backends/neo4j/checks/91` (“required-property counterexample blocks patch”); `/backends/neo4j/checks/95` (“S2 same content”); `/backends/neo4j/checks/102` (“S2 commits”).
- `mongodb`: `/backends/mongodb/checks/91` (“required-property counterexample blocks patch”); `/backends/mongodb/checks/95` (“S2 same content”); `/backends/mongodb/checks/102` (“S2 commits”).

Observed bindings: `/backends/{backend}/states/S2`; query rows: `/backends/{backend}/outputs/S2/queries`; oracle: [expected export](../../data/expected/S2.json). Native and nonmutation checks: [audit.json](../../data/evaluation/result/regression-final01/audit.json), `/backends/{backend}/checks`.

A later fresh MongoDB-only commit of S2 also matched the oracles: [comparison](../../data/evaluation/result/learning-observed-results.json), checks `LEARN-S2-mongodb-export` and `LEARN-S2-mongodb-queries`, from the [raw command report](../../data/evaluation/result/learning-mongodb01/S2.json). The matching fresh Neo4j run did not complete; see [fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs).

## 8. Exercises

**Exercise A — predict/inspect:** Why can S1 and S2 have the same content revision but different state IDs?

<details><summary>Answer</summary>

S1 and S2 have identical logical content and eleven member revisions, so
their content hashes match. S2 binds that content to a different ontology hash and
parent, producing a different global state. Its ontology is 1.0.1, not a content
revision called 1.0.1.

</details>

**Exercise B — hands-on:** Run the required-description counterexample; compare its classification to the unchanged fixture and record which old property is absent.

<details><summary>Answer</summary>

Service.description is absent in existing fixtures. Making it required
violates those previously valid inputs, so `patch_report` returns incompatible.
The documentation correction passes machine checks because validation rules,
endpoints, dependencies and structure schemas remain exact. A human must still
review whether “itinerary includes” preserves intended VISITS meaning.

</details>

## 9. Takeaway

Ontology identity, content identity and state identity answer different questions.
The description correction needs a new binding even when content stays exact.
Native constraints in neither store determine whether prose meaning is compatible.

[Home](../../README.md) · [Learning path](README.md) · [Previous: Content evolution](01-content-evolution.md) · [Next: Minor ontology change](03-minor-ontology-change.md)
