# Lab 5 — Historical state reconstruction

[Home](../../README.md) · [Learning path](README.md) · [Previous: Major ontology change](04-major-ontology-change.md) · [Next: Regression and comparison](06-regression-and-comparison.md)

## Learning outcome

After this lab you can:

- Reconstruct any saved state (S0–S4) with that state's own ontology and complete membership.
- Write or read a historical query that filters by state, in Cypher and in a MongoDB aggregation.
- Show that historical reads, and a container restart, leave the active state and all history unchanged.

You have reached it when after a restart all five states return their recorded answers in both stores, and the active pointer is still S4.

## The graph in this lab

Rectangle = Company, rounded = Service, circle = Destination, hexagon = Training; green marks what is new in that state.

S4 stays active; the lab reads every state with its own ontology and creates none.

**Active: S4 · after Lab 4: journey renamed · ontology 2.0.0 · 7 entities, 6 facts**

```mermaid
flowchart LR
    g["Galaxium Travels"]
    le("Lunar Excursions")
    of("Orbital Flights")
    sh("Space Hotel Stays")
    m(("Moon"))
    pt("Lunar Photography Tours")
    ls{{"Lunar Surface Safety"}}
    g -->|OFFERS| le
    g -->|OFFERS| of
    g -->|OFFERS| sh
    g -->|OFFERS| pt
    le -->|"TRAVELS_TO (renamed from VISITS)"| m
    le -->|REQUIRES| ls
```

The states read in this lab (expand):

<details>
<summary><b>S0 · original catalogue · ontology 1.0.0 · 5 entities, 4 facts</b></summary>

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

</details>

<details>
<summary><b>S1 · after Lab 1: photography added · ontology 1.0.0 · 6 entities, 5 facts</b></summary>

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

</details>

<details>
<summary><b>S2 · after Lab 2: same data as S1 · ontology 1.0.1 · VISITS description reworded</b></summary>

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

</details>

<details>
<summary><b>S3 · after Lab 3: safety training added · ontology 1.1.0 · 7 entities, 6 facts</b></summary>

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

</details>

<details>
<summary><b>S4 · after Lab 4: journey renamed · ontology 2.0.0 · 7 entities, 6 facts</b></summary>

```mermaid
flowchart LR
    g["Galaxium Travels"]
    le("Lunar Excursions")
    of("Orbital Flights")
    sh("Space Hotel Stays")
    m(("Moon"))
    pt("Lunar Photography Tours")
    ls{{"Lunar Surface Safety"}}
    g -->|OFFERS| le
    g -->|OFFERS| of
    g -->|OFFERS| sh
    g -->|OFFERS| pt
    le -->|"TRAVELS_TO (renamed from VISITS)"| m
    le -->|REQUIRES| ls
```

</details>

## 1. Scenario

Restart both databases and reconstruct S0–S4 using each state’s own ontology and complete membership. Execute the supported historical queries and verify that reads leave active S4 and all stored history unchanged.

Complete Lab 4 first: S4 / ontology 2.0.0 is active and S0–S3 history is retained.

Inputs: the persisted states S0–S4, their [expected exports](../../data/expected/) and the [query catalog](../../data/queries.json). [Full identities](../../data/expected/state-identities.json).

A historical state is a complete membership selection, not “all records older
than a timestamp.” S4 remains active while we read earlier states. Each state's
manifest selects its own ontology and exact entity/fact revisions. Reusing the
current ontology for old content would incorrectly reject VISITS in S3, or let
future Training semantics leak into S0. No event replay or live-state replacement
is needed in these adapters.

**Scenario**

*Situation:* **S4** (journey renamed, ontology 2.0.0) is active, and S0–S3 are retained
(see the [state table](README.md#the-labs-and-states)). We want
to read past catalogues without changing the present.

*Steps and what happens:*

1. Restart both databases.
   - **Result:** S4 is still active and all history is retained.
2. Read the saved catalogues in the order **S4, S1, S0, S3, S2, S4**, each with
   its own ontology.
   - **Result:** S0 shows three services; S1 adds Photography Tours; S3 introduces Lunar
     Surface Safety; only S4 uses TRAVELS_TO for the Moon journey.
3. Check the live state after every read.
   - **Result:** S4 stays active; no stored record changes and no new state is created.
4. Request an unknown state.
   - **Result:** The read fails explicitly.
5. Ask a question whose vocabulary the selected ontology lacks (for example
   TRAVELS_TO in S3).
   - **Result:** The read fails explicitly.

## 2. Run it

1. Use the same `learning-reader` instance, port offset 9200 and `.venv` as in Lab 0, and a new `--report` path for every command.
   The read-only mongo-express UI that `start` launched in Lab 0 stays available at
   <http://localhost:57281> (user `lab`, password `MONGODB_PASSWORD` from
   `code/automations/.env`): open the
   `semantic_evolution` database to browse the history; `restart` below starts the UI again with the databases.
   Neo4j Browser from Lab 0 stays available at
   <http://localhost:46674/browser/?connectURL=bolt://neo4j@localhost:46887> (user
   `neo4j`, password `NEO4J_PASSWORD`): section 3 lists the queries that show this
   lab's state as a graph.

2. Restart only this tutorial's containers, preserving volumes, then read states:

```sh
.venv/bin/python code/automations/learning-runner.py restart --instance learning-reader --port-offset 9200 --report data/evaluation/result/reader-learning/05-restart.json
for state in S4 S1 S0 S3 S2; do
  .venv/bin/python code/automations/learning-runner.py inspect --instance learning-reader --port-offset 9200 --state "$state" --report "data/evaluation/result/reader-learning/05-$state.json" || break
done
```

Output example:

```text
mongo-express (read-only): http://localhost:57281  user: lab  password: MONGODB_PASSWORD from code/automations/.env
neo4j active: 480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
mongodb active: 480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
exit: 0 report: data/evaluation/result/reader-learning/05-restart.json
neo4j active: 480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_training_requirements: [{"id": "lunar-surface-safety", "name": "Lunar Surface Safety"}]
  company_travel_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: 
...
```

Each inspect is read-only and saves the manifest, semantic export, native rows and
`inventory_unchanged`. `active_before` and `active_after` must both identify S4.
`inventory_sha256` must stay identical across all reads within each backend.
Hashes differ between backends because physical inventories differ.

3. Ask for an unknown state; this intentionally exits 1:

```sh
.venv/bin/python code/automations/learning-runner.py inspect --instance learning-reader --port-offset 9200 --state unknown-state --report data/evaluation/result/reader-learning/05-unknown.json
```

Output example:

```sh
UnknownState: 'unknown-state'
neo4j active: 480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
exit: 1 report: data/evaluation/result/reader-learning/05-unknown.json
```

There is no fallback to current state: the read fails, and S4 stays active. Only
`neo4j` is listed because the runner stops at the first store that fails; MongoDB
is not asked. The saved failure in the report is `UnknownState`.
Reinspect S4 under a fresh report filename to confirm the same inventory hash.

## 3. What the stores hold and answer

The adapters run the same typed Cypher pattern and aggregation pipeline as in [Lab 0](00-ontology-representation.md#3-what-the-stores-hold-and-answer); only the state, start and path parameters change.

### What Neo4j stores after this lab

Nothing: this lab only reads. The whole history is in one database, and every
state can be shown with the queries of Labs 0–4 by putting its ID into
`MATCH (s:State {id: …})`. Two queries show the history itself.

The chain of states, newest first, with their ontology:

```cypher
MATCH p = (s:State)-[:PREVIOUS*0..]->(first:State)
WHERE first.parent IS NULL
MATCH (s)-[:USES]->(o:Ontology)
RETURN 'S' + toString(length(p)) AS state, o.version AS ontology, s.id AS id
ORDER BY state DESC
```

Neo4j:

![](../../images/21-container-lab-5-neo4j-query.jpg)

Expected result:

| state | ontology | id |
| --- | --- | --- |
| S4 | 2.0.0 | 480d64fb2a42… |
| S3 | 1.1.0 | a4023df969b0… |
| S2 | 1.0.1 | 51b228edf552… |
| S1 | 1.0.0 | 76269b640a4d… |
| S0 | 1.0.0 | eaaf20756319… |

The labels come from the path length to the first state, not from a stored name;
the IDs are the ones the runner printed in Labs 0–4.

How many facts of each type every state has:

```cypher
MATCH p = (s:State)-[:PREVIOUS*0..]->(first:State)
WHERE first.parent IS NULL
MATCH (s)-[:MEMBER]->(:Entity)-[f]->(:Entity)
WHERE f._state = s.id
RETURN 'S' + toString(length(p)) AS state, type(f) AS relation, count(*) AS facts
ORDER BY state, relation
```

Neo4j:

![](../../images/22-container-lab-5-neo4j-query2.jpg)

The screenshot shows the first 6 of the 12 rows; scroll in the result to see S3
and S4.

Expected result:

| state | relation | facts |
| --- | --- | --- |
| S0 | OFFERS | 3 |
| S0 | VISITS | 1 |
| S1 | OFFERS | 4 |
| S1 | VISITS | 1 |
| S2 | OFFERS | 4 |
| S2 | VISITS | 1 |
| S3 | OFFERS | 4 |
| S3 | REQUIRES | 1 |
| S3 | VISITS | 1 |
| S4 | OFFERS | 4 |
| S4 | REQUIRES | 1 |
| S4 | TRAVELS_TO | 1 |

The database holds 21 nodes and 89 relationships after S4, and reading any state
changes none of them. Without the `f._state = s.id` filter, a query would mix the
facts of all states, because unchanged entities are shared between states.


Query `company_travel_destinations` uses `start = "galaxium"`, `path = ["OFFERS", "TRAVELS_TO"]` and
`state = "480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6"`. The runner command is `learning-runner.py inspect --state S4 --query company_travel_destinations`.

Expected rows from the [independent oracle](../../data/expected/S4-queries.json), also observed in the recorded `final01` run:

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
| Global ontology | 2.0.0 | 2.0.0 |
| Local schemas | 7 structures, all 1.0.0; includes Training/REQUIRES; TRAVELS_TO replaces VISITS | 7 structures, all 1.0.0; includes Training/REQUIRES; TRAVELS_TO replaces VISITS |
| Content revision | b526edf35078 | b526edf35078 |
| Global state revision | S4 / 480d64fb2a42 | S4 / 480d64fb2a42 |

## 5. Rules and recorded result

The right column is what the recorded `final01` run showed on both Neo4j and MongoDB.

| Rule | What you see in the result |
| --- | --- |
| Every state can be rebuilt exactly, also after a restart. | After a container restart, S0–S4 each export exactly their expected content: S0 has three services, S1–S4 have four (table below). |
| Each state is read with its own ontology. | The destination query uses VISITS up to S3 and TRAVELS_TO in S4. |
| A question the state's ontology cannot answer is an error, not an empty answer. | The training query raises `UnsupportedQuery` in S0–S2 and returns Lunar Surface Safety in S3 and S4. |
| A past state contains no later data. | Each state's membership holds only its own revisions. |
| An unknown state fails clearly. | A state ID that does not exist raises `UnknownState`. |
| Reading history does not change the live state. | After all historical reads, including failed ones, S4 is still active and the inventory is unchanged. |
| A commit is all-or-nothing, and one batch is one state. | Failures injected in Labs 1–4 left no partial history. S1's two new records arrived as one state. |

**Limit:** a fresh tutorial run of the after-restart check is not complete yet.

**Worked result.** Expected and observed after restart:

| Selected state | Services | Photography | Training result | Destination relation/query |
| --- | ---: | --- | --- | --- |
| S0 / 1.0.0 | 3 | absent | unsupported | VISITS / company_destinations → Moon |
| S1 / 1.0.0 | 4 | present | unsupported | VISITS / company_destinations → Moon |
| S2 / 1.0.1 | 4 | present | unsupported | VISITS / company_destinations → Moon |
| S3 / 1.1.0 | 4 | present | Lunar Surface Safety | VISITS / company_destinations → Moon |
| S4 / 2.0.0 | 4 | present | Lunar Surface Safety | TRAVELS_TO / company_travel_destinations → Moon |

“Unsupported” raises `UnsupportedQuery`; it is not an empty result. Every selected
ontology is checked before backend query execution. All repeated reads preserve
S4 and the entire logical inventory.

## 6. Tests and rejection cases

Unknown state IDs raise UnknownState. The wrong destination query for the
selected ontology raises UnsupportedQuery. Repeated historical reads, including
failed ones, must leave S4 and all history unchanged. Compare inventory hashes
before/after, and use the full regression inventories for stronger raw evidence.

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Every state reconstructs exactly | Persisted S0–S4, [export oracles](../../data/expected/) `S0.json`–`S4.json` | Export each state before and after a container restart | Exact export per state | `before restart S# exact export`, `after restart S# exact export` |
| Native answers per state | [query catalog](../../data/queries.json), `S0-queries.json`–`S4-queries.json` | Native queries for each supported query in each state | Same rows as the oracle | `after restart S# native company_destinations`, `… company_travel_destinations` |
| Each state uses its own ontology | Ontologies 1.0.0–2.0.0 as bound to each state | Resolve every catalog query per state | Supported queries answer; others raise `UnsupportedQuery` | `after restart S# ontology query mapping`, `S# future travel query unsupported`, `S# unsupported after restart` |
| No future data leaks into the past | Persisted manifests | Compare membership with later states | Only that state's revisions | `after restart S# immutable manifest`, `after restart S# no future facts` |
| Unknown inputs | A state ID that does not exist | Export and query | `UnknownState`, inventory unchanged | `after restart  unknown state`, `after restart  unknown query state` |
| Reads do not move the live state | All of the above, in any order | Compare active pointer and inventory before and after | S4 stays active | `after restart  historical reads preserve S4 pointer` |

**Test code:** [migration_acceptance.py](../../code/tests/migration_acceptance.py) (before/after restart reads), [evolution_acceptance.py](../../code/tests/evolution_acceptance.py), tutorial check [verify-learning.py](../../code/automations/verify-learning.py). The recorded run was started by `run-regression.py` ([Lab 6](06-regression-and-comparison.md)).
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

- `neo4j`: `/backends/neo4j/checks/381` (“after restart S0 exact export”); `/backends/neo4j/checks/388` (“after restart S4 exact export”); `/backends/neo4j/checks/86` (“historical reads preserve active pointer”).
- `mongodb`: `/backends/mongodb/checks/382` (“after restart S0 exact export”); `/backends/mongodb/checks/389` (“after restart S4 exact export”); `/backends/mongodb/checks/86` (“historical reads preserve active pointer”).

Observed bindings: `/backends/{backend}/states/S4`; query rows: `/backends/{backend}/outputs/S4/queries`; oracle: [expected export](../../data/expected/S4.json). Native and nonmutation checks: [audit.json](../../data/evaluation/result/regression-final01/audit.json), `/backends/{backend}/checks`.

Fresh post-restart inspection did **not** complete: MongoDB's S4 active pointer
was read, but the subsequent historical inspection failed with `NetworkTimeout:
operation cancelled`. [Raw failed read](../../data/evaluation/result/learning-mongodb-history01/read-S4.json)
and [command manifest](../../data/evaluation/result/learning-mongodb-history01/commands.json)
are retained. Other new historical/unknown/unsupported reads were not reached.
The successful historical table above remains the recorded final01 observation.

## 8. Exercises

**Exercise A — predict/inspect:** Why is the training question unsupported at S0 rather than an empty answer?

<details><summary>Answer</summary>

Ontology 1.0.0 has no REQUIRES relationship, so the training query's path is
undefined. The resolver rejects it before answering. An empty answer would mean a
supported question has zero matching facts, which is a different claim.

</details>

**Exercise B — hands-on:** Run an S4 inspect with `--query company_destinations` under a fresh report name, expect exit 1, then inspect S3 with that same query and explain the Moon result.

<details><summary>Answer</summary>

S4 rejects `company_destinations` because VISITS is absent from 2.0.0. S3
supports it and returns `[{"id":"moon","name":"Moon"}]`. The selected state
controls ontology resolution, not the current active pointer. Failed reads and
out-of-order successful reads leave S4 and complete history unchanged.

</details>

## 9. Takeaway

History requires ontology plus complete membership, not just revision timestamps.
Graph traversal must filter state-specific edges and members; document aggregation
must restrict both facts and endpoints to members. Historical reads remain reads.

[Home](../../README.md) · [Learning path](README.md) · [Previous: Major ontology change](04-major-ontology-change.md) · [Next: Regression and comparison](06-regression-and-comparison.md)
