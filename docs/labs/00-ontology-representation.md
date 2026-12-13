# Lab 0 — Ontology representation

[Home](../../README.md) · [Learning path](README.md) · Start here · [Next: Content evolution](01-content-evolution.md)

## Learning outcome

After this lab you can:

- Describe what starting a lab creates on your machine: one Compose project with a Neo4j and a MongoDB container, three volumes and four local ports.
- Explain how the same ontology (Company, Service, Destination, OFFERS, VISITS) and its data become Neo4j nodes and edges, and MongoDB documents.
- Tell which rules each database enforces itself (uniqueness, document shape) and which only the application's validation enforces (types, endpoints, ownership, dependencies).
- Read a commit report and find the export, the query answer and the four version dimensions of S0.

You have reached it when three things hold. Both stores report the same S0 export. “Which destinations can Galaxium Travels reach?” returns Moon exactly once in each. And you can explain why both databases still accept an invalid record that is written to them directly.

New to the setup? Read [What runs on your machine](README.md#what-runs-on-your-machine)
before step 2 of section 2. It shows which containers, volumes and ports
`start` creates and why you may already see many containers.

## The graph in this lab

Rectangle = Company, rounded = Service, circle = Destination, hexagon = Training; everything shown is loaded in this lab. All states: [Lab 5](05-historical-state-reconstruction.md#the-graph-in-this-lab).

Starts from **S-empty**: both databases are empty, there is no graph yet.

**Creates S0 · original catalogue · ontology 1.0.0 · 5 entities, 4 facts**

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

## 1. Scenario

Build S0 in Neo4j and MongoDB from the same ontology and content. Compare the stored entities, facts, properties and ownership, and identify which rules each database enforces natively and which the adapters enforce.

Begin at S-empty: the initialized active singleton has no selected state. Use
an unused tutorial instance and free ports.

Inputs: [ontology 1.0.0](../../data/ontologies/1.0.0.json),
[S0 content](../../data/states/S0.json), [exact export oracle](../../data/expected/S0.json),
[query catalog](../../data/queries.json). [Full identities](../../data/expected/state-identities.json).

Galaxium Travels offers services; Lunar Excursions visits the Moon. The ontology
is the vocabulary and its rules: Company, Service, Destination, OFFERS and VISITS.
A fact has its own identity, properties and source ownership. `lunar-excursions`
is one shared entity owned by company-overview and lunar-itinerary, not two copies.
Every entity needs a non-null string `name`; every fact needs a non-null boolean
`confirmed`. OFFERS connects Company → Service; VISITS connects Service → Destination.
Every Service needs at least one incoming OFFERS. These rules describe valid data,
not the storage engine's built-in interpretation of a label.

**Scenario**

*Situation:* Both databases are empty. Galaxium Travels offers three services —
Lunar Excursions, Orbital Flights and Space Hotel Stays — and Lunar Excursions
visits the Moon. Ontology **1.0.0** defines the vocabulary for this.

*Steps and what happens:*

1. Load ontology 1.0.0 with five entities (Galaxium Travels, the three services,
   Moon) and four relationships (three OFFERS, one VISITS) into both databases.
   - **Result:** Both store the same first saved state, **S0**.
2. Export S0 from each database.
   - **Result:** Both show the same names, relationship properties and source ownership.
3. Ask “Which services does Galaxium Travels offer?”
   - **Result:** Three services.
4. Ask “Which destinations can Galaxium Travels reach?”
   - **Result:** **Moon**, exactly once.
5. Submit invalid input, or a commit that fails part-way.
   - **Result:** It is rejected and no part of the graph is saved.

The shared **type graph** (the ontology, not a physical layout):

```mermaid
flowchart TD
    C["Company"] -->|OFFERS| S["Service"]
    S -->|VISITS| D["Destination"]
```

## 2. Run it

1. Run `./code/automations/setup.sh` once ([setup](README.md#setup-prepare-your-machine-once)):
it creates `.venv` with the pinned drivers. Run commands from the repository root using that `.venv`. Keep the same
`learning-reader` instance and port offset 9200 through Labs 0–5. Choose different
free ports/unused names if these are occupied; replace them consistently. Every
`--report` must be a new filename; old evidence is never overwritten.

2. Start both containers (preserves any existing volumes), initialize S-empty,
then commit only S0. This writes data but does not execute Labs 1–6.

```sh
.venv/bin/python code/automations/learning-runner.py start --instance learning-reader --port-offset 9200 --report data/evaluation/result/reader-learning/start.json
.venv/bin/python code/automations/learning-runner.py commit --instance learning-reader --port-offset 9200 --state S0 --expected-parent S-empty --report data/evaluation/result/reader-learning/00-S0.json
```

![](../../images/02-container-started.jpg)

3. Inspect the baseline without writing:

```sh
.venv/bin/python code/automations/learning-runner.py inspect --instance learning-reader --port-offset 9200 --state S0 --query company_destinations --report data/evaluation/result/reader-learning/00-moon.json
```

Example result:

```sh
neo4j active: eaaf20756319d8afcdb3affbf7997c88374afd1e2db7b1dbd7e1529de48e48ec
  company_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: eaaf20756319d8afcdb3affbf7997c88374afd1e2db7b1dbd7e1529de48e48ec
  company_destinations: [{"id": "moon", "name": "Moon"}]
exit: 0 report: data/evaluation/result/reader-learning/00-moon.json
```

This selects S0 explicitly and executes the persisted two-hop query on both stores.
It does not run later labs. Inspect the `export` in the commit report to see source
ownership and relationship properties alongside the human-readable query rows.
A passing run ends with `exit: 0` and the same `company_destinations` row for both stores.

4. Optional: look at the stored S0 yourself. The passwords are the ones you set in
`code/automations/.env`; offset 9200 gives Neo4j HTTP port 46674, Bolt port
46887 and MongoDB port 56217. Only read here. A write made by hand bypasses the
adapters and makes later lab reports meaningless.

- **Neo4j Browser** (built into the container): open
  <http://localhost:46674/browser/?connectURL=bolt://neo4j@localhost:46887>, which
  fills in `bolt://localhost:46887` and user `neo4j`. Enter your `NEO4J_PASSWORD`
  from `code/automations/.env`. If you open the plain address instead and the form
  shows `localhost:7687`, that is a URL your web browser remembered; change it to
  `localhost:46887`. Then run
  `MATCH (n) RETURN n` to see everything stored for S0 (explained in
  [How to read the Neo4j picture](#how-to-read-the-neo4j-picture)). To see only
  the catalogue of the active state (the five entities and four facts), run

  ```cypher
  MATCH (act:Active)
  MATCH (s:State {id: act.state})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
  WHERE f._state = s.id
  RETURN a, f, b
  ```

  You see the graph from [The graph in this lab](#the-graph-in-this-lab): the nodes
  are labelled `Company`, `Service` and `Destination` and captioned with their
  `name`, and the arrows are the relationship types `OFFERS` and `VISITS`. If a node
  shows another property, click its label in the result's overview and choose
  `name` as the caption. To add the sources and their ownership, run

  ```cypher
  MATCH (act:Active)
  MATCH (s:State {id: act.state})-[:MEMBER]->(e:Entity)<-[m:MENTIONS]-(x:Source)
  OPTIONAL MATCH (e)-[f]->(b:Entity) WHERE f._state = s.id
  RETURN e, m, x, f, b
  ```

  The same catalogue as a table:

  ```cypher
  MATCH (act:Active)
  MATCH (s:State {id: act.state})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
  WHERE f._state = s.id
  RETURN a.name AS from, type(f) AS relation, f.confirmed AS confirmed, b.name AS to
  ORDER BY relation, to
  ```

  Expected result for S0:

  | from | relation | confirmed | to |
  | --- | --- | --- | --- |
  | Galaxium Travels | OFFERS | true | Lunar Excursions |
  | Galaxium Travels | OFFERS | true | Orbital Flights |
  | Galaxium Travels | OFFERS | true | Space Hotel Stays |
  | Lunar Excursions | VISITS | true | Moon |

  All three queries start from `:Active`, so they show the current state; replace
  `act.state` with another state ID to look at an earlier state. The
  `f._state = s.id` filter keeps only that state's relationships. From Lab 1 on,
  entity revisions are shared by several states, so the same two nodes can be joined
  by one `OFFERS` relationship per state. Browser's *Connect result nodes* setting
  (gear icon) then also draws the other states' relationships between the returned
  nodes; switch it off to see only the returned ones.
  See the [Neo4j Browser manual](https://neo4j.com/docs/browser/).
- **MongoDB shell** (no web UI ships with MongoDB; `mongosh` is in the container and
  takes the port and password from the container's environment). You do not need to
  source any `.env` file: the single quotes pass `$MONGODB_PORT`,
  `$MONGO_INITDB_ROOT_USERNAME` and `$MONGO_INITDB_ROOT_PASSWORD` unexpanded into the container, where the runner set
  them when it started this instance. Do not source `code/automations/.env`: its
  `MONGODB_PORT` belongs to the manual Compose setup, not to this instance.
  Open the shell:

  ```sh
  docker exec -it semantic-evolution-parity-learning-reader-mongodb-1 sh -c 'mongosh --port "$MONGODB_PORT" --username "$MONGO_INITDB_ROOT_USERNAME" --password="$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin semantic_evolution'
  ```

  The shell prints a few server startup warnings (filesystem, memory allocator,
  `vm.max_map_count`); they are production tuning hints and do not affect the lab.
  When the prompt `rs0 [direct: primary] semantic_evolution>` appears, you are
  connected. Type these lines one at a time. If you paste them together, mongosh
  joins them into one input (continuation prompt `...`), runs only
  `show collections` and silently drops the rest:

  ```js
  show collections
  db.states.find({}, {ontology: 1, parent: 1})
  db.revisions.find({kind: "relationships"}, {_id: 0, source: 1, type: 1, target: 1})
  exit
  ```

  To paste everything in one go instead, run the same queries without an interactive
  shell:

  ```sh
  docker exec semantic-evolution-parity-learning-reader-mongodb-1 sh -c 'mongosh --quiet --port "$MONGODB_PORT" --username "$MONGO_INITDB_ROOT_USERNAME" --password="$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin semantic_evolution --eval "
  printjson(db.getCollectionNames().sort());
  printjson(db.states.find({}, {ontology: 1, parent: 1}).toArray());
  printjson(db.revisions.find({kind: \"relationships\"}, {_id: 0, source: 1, type: 1, target: 1}).toArray())"'
  ```

  Example result:

  ```text
  active
  ontologies
  revisions
  states
  [
    {
      _id: 'eaaf20756319d8afcdb3affbf7997c88374afd1e2db7b1dbd7e1529de48e48ec',
      parent: null,
      ontology: '1.0.0'
    }
  ]
  [
    { source: 'galaxium', target: 'lunar-excursions', type: 'OFFERS' },
    { source: 'galaxium', target: 'orbital-flights', type: 'OFFERS' },
    { source: 'galaxium', target: 'space-hotel-stays', type: 'OFFERS' },
    { source: 'lunar-excursions', target: 'moon', type: 'VISITS' }
  ]
  ```

  The state's `_id` is the same S0 state id the runner printed in step 3, and the four
  relationship revisions are the edges of the two-hop query. Run `db.states.find()`
  without the second argument to see the full manifest and the nine member revision
  ids. See the [mongosh documentation](https://www.mongodb.com/docs/mongodb-shell/).
- **MongoDB Compass** (separate desktop app, if you prefer a UI): connect with
  `mongodb://lab:<password>@localhost:56217/?directConnection=true&authSource=admin`,
  using your `MONGODB_PASSWORD` from `code/automations/.env`,
  and open the `semantic_evolution` database. See the
  [Compass documentation](https://www.mongodb.com/docs/compass/current/).
- **mongo-express** (browser UI in its own container): `start` already started it
  next to the instance, and printed its address. Open <http://localhost:57281> (port 48081 + offset) and log in as user `lab` with
  your `MONGODB_PASSWORD` from `code/automations/.env`.
  The UI is bound to localhost and runs read-only, so it cannot edit or delete
  documents. It joins the instance's Compose network but keeps its own Compose project.
  The runner's `stop` removes it; `restart` starts it again. You can also manage it by
  hand with the same instance name and port offset:
  `code/automations/mongo-ui.sh up|down|status learning-reader 9200`. Removing it
  leaves the databases and their volumes untouched. The settings are in
  [compose.mongo-ui.yaml](../../code/automations/compose.mongo-ui.yaml). See the
  [mongo-express repository](https://github.com/mongo-express/mongo-express).

### Lab 0-only acceptance command

For automated acceptance on initialized **S-empty** stores, use the action below
instead of the S0 commit in step 2. Choose an unused instance and verify free ports
first; the example offset 9700 maps to Bolt 47387, HTTP 47174 and MongoDB 56717.

```sh
.venv/bin/python code/automations/learning-runner.py start --instance learning-lab0-reader --port-offset 9700 --report data/evaluation/result/reader-lab0/start.json
.venv/bin/python code/automations/learning-runner.py accept-s0 --instance learning-lab0-reader --port-offset 9700 --report data/evaluation/result/reader-lab0/accept.json
```

Example result started containers:

![](../../images/03-container-lab-0.jpg)

Extract `accept.json`:

```json
"backends": {
    "neo4j": {
      "active_before": null,
      "checks": [ ...
      ]
      ...
    "mongodb": {
      "active_before": null,
      "checks":[ ...
      ]
      ...
```

* Neo4j UI: 

![](../../images/04-container-lab-0-neo4j.jpg)

#### How to read the Neo4j picture

`MATCH (n) RETURN n` shows everything stored for S0, not only the catalogue. The
catalogue is the middle of the picture; around it sit the records that make
history possible:

| What you see | Label | What it is | Count in S0 |
| --- | --- | --- | --- |
| `Galaxium Travels`, `Lunar Excursions`, `Moon` … | `Entity` plus `Company`, `Service` or `Destination` | One entity revision, with `name` and its other properties as native properties | 5 |
| Arrows `OFFERS`, `VISITS` between entities | relationship type = ontology relationship type | One fact, with `confirmed`, its `id`, `_owners`, `_revision` and the state in `_state` | 4 |
| `company-overview`, `lunar-itinerary` | `Source` | A source document; `MENTIONS` arrows point to the entities it owns | 2 |
| The state node | `State` | S0, with `MEMBER` arrows to its five entities, `HAS_SOURCE` to its sources and `USES` to its ontology | 1 |
| The ontology node | `Ontology` | Ontology 1.0.0; its full definition is in the `json` property | 1 |
| The pointer node | `Active` | Names the current state in its `state` property; it has no arrows | 1 |

That makes 10 nodes and 18 relationships: 4 facts (3 `OFFERS`, 1 `VISITS`),
6 `MENTIONS` (Lunar Excursions has two owners), 5 `MEMBER`, 2 `HAS_SOURCE` and
1 `USES`. From Lab 1 on, a `PREVIOUS` arrow links each new state to its parent.
The overview may say "Displaying 10 nodes, 0 relationships", because the query
returns only nodes. Browser draws the arrows between them on its own
(*Connect result nodes*) and does not count them as results.

The stored layout of S0 and how it contains the catalogue graph:

```mermaid
flowchart LR
    A["Active<br/>state = S0 id"]
    S["State S0"]
    O["Ontology 1.0.0"]
    A -.->|"state property, no edge"| S
    S -->|USES| O
    S -->|"MEMBER × 5"| E
    S -->|"HAS_SOURCE × 2"| X
    subgraph X["Source nodes"]
        co["company-overview"]
        li["lunar-itinerary"]
    end
    subgraph E["Entity nodes of S0, linked by typed fact relationships"]
        g["Company<br/>Galaxium Travels"]
        le["Service<br/>Lunar Excursions"]
        of["Service<br/>Orbital Flights"]
        sh["Service<br/>Space Hotel Stays"]
        m["Destination<br/>Moon"]
        g -->|OFFERS| le
        g -->|OFFERS| of
        g -->|OFFERS| sh
        le -->|VISITS| m
    end
    X -.->|"MENTIONS × 6"| E
```

Why the facts carry `_state`: entity revision nodes are immutable and shared by
every state that contains them, but each state gets its own set of fact
relationships. A fact that does not change between S0 and S1 therefore exists twice,
once with `_state` = S0 and once with `_state` = S1. Old relationships are never
changed, so S0 stays readable exactly as it was, and every query filters on
`_state`. The properties whose names start with `_` and `id` are this bookkeeping;
all other properties are the ontology's.

* MongoDB UI:

![](../../images/02-2-container-started-mongo-db.jpg)

`accept-s0` commits only S0. It compares all nine exact member revisions and four
version dimensions with the retained manifest, exports and every applicable native
query with independent fixture oracles, then compares both backends. It exercises
17 invalid batches at both planning and forged-commit boundaries, forged manifest,
stale parent, identical replay, initial staged rollback and native enforcement.
An aborted candidate checks false/null/absence preservation and duplicate OFFERS →
VISITS paths (two Moon rows); complete inventory comparisons check rollback.
The report includes expected/actual assertions, native schema metadata, server
versions and final physical inventory. It requires S-empty and refuses reuse after
S0 is committed; inspect retained S0 or choose another unused instance.

No recorded run of this action is kept; the worked results in this lab come from
the full regression.

## 3. What the stores hold and answer

| Neo4j | MongoDB |
| --- | --- |
| `(:State {id})-[:USES]->(:Ontology {version,json})`, `[:MEMBER]->(:Entity:<type> {id, name, …, _revision})`, `[:HAS_SOURCE]->(:Source {id})`, `[:PREVIOUS]->(:State)`; `(:Source)-[:MENTIONS]->(:Entity)` for ownership | `states` documents hold `_id`, `ontology`, `members`; `ontologies` hold version `_id` and canonical `json`; `revisions` hold revision `_id`, `logical`, `kind`, `type`, `json` |
| State-specific fact relationships typed by the ontology (`-[:OFFERS {id, confirmed, _owners, _revision, _state}]->`) connect entity revisions; properties are native | Fact revisions have `source`/`target` logical IDs; entity revisions have queryable `name`; semantic payload remains canonical JSON |

**How the graph is realized in MongoDB, in short:**

- A node is a `revisions` document with `kind: "entities"`.
- An edge is a `revisions` document with `kind: "relationships"`. Its `source` and
  `target` hold node logical IDs.
- A graph is a `states` document. Its `members` array lists every node and edge
  revision it contains.

Edges are not stored references; `$lookup` matches them at query time.
See the [full definition](../architecture.md#definition-what-is-a-node-an-edge-and-a-graph-in-mongodb)
and the [file dependency diagram](../architecture.md#file-dependencies), then
[How a graph becomes MongoDB documents](../architecture.md#how-a-graph-becomes-mongodb-documents)
for the S0 documents and code models.

**In Neo4j, for comparison:**

- A node is an `:Entity` node labelled with its ontology type
  (`:Entity:Destination`). It carries `name` and its other properties natively.
- An edge is a native relationship between the two entity revisions, typed with the
  ontology relationship type (`VISITS`). Its `_state` property holds the state ID.
- Ownership is `(:Source)-[:MENTIONS]->(:Entity)`.
- A graph is a `:State` node with `MEMBER` edges to all its entity revisions, plus
  the relationships tagged with its ID.

No configuration file declares the ontology in either store:
`compose.yaml` only configures the servers, and Neo4j does not check labels or
relationship types against the ontology. See
[How the same graph becomes Neo4j nodes and edges](../architecture.md#how-the-same-graph-becomes-neo4j-nodes-and-edges).

Native enforcement installed by `initialize`:

| Store | Physical constraints | Application enforcement |
| --- | --- | --- |
| Neo4j | Unique `Active.id`, `State.id`, `Ontology.version`, `Source.id`, `Entity._revision`; labels and relationship types exist once written | Full ontology/data validation and plan recomputation inside the locked transaction; Neo4j Community has no property-type or required-property constraints, so nothing native checks labels, properties or endpoints against the ontology |
| MongoDB | `_id` uniqueness in `active`, `ontologies`, `states`, `revisions`; unique `ontologies.revision`, unique `states.parent`, compound nonunique `revisions(kind,logical)` index | Same semantic validation/recomputation inside a replica-set transaction; physical validators do not enforce ontology rules |

MongoDB strict/error `$jsonSchema` validators reject extra fields and require
string IDs/JSON, string state members, valid revision kind, string-or-null parent
and active state, and integer active lock. Revision source/target/name and state
compatibility are optional projections/metadata. Exact installed validators and
indexes are captured in `physical_schema` by `accept-s0`. Neo4j's corresponding
field lists and uniqueness types come from `SHOW CONSTRAINTS`. Both stores still
require application checks for property declarations/types/required values,
endpoint types, owner membership and incoming OFFERS dependencies.

Both retain full property and owner payloads. Take the lunar-excursions
entity revision as an example. In Neo4j it is the node `(:Entity:Service {id: "lunar-excursions",
name: "Lunar Excursions", _revision: "4e11aa98…"})`, with `MENTIONS` from both of
its sources. In MongoDB it is a document with logical ID `lunar-excursions`, kind
`entities`, type Service and JSON containing `properties.name: Lunar Excursions`.
The revision hash is the same in both and selects the exact owner set. MongoDB's
lookup fields are projections of that payload. The two stores share semantic IDs
and revision hashes, not physical document/node IDs.

Query `company_destinations` uses `start = "galaxium"`, `path = ["OFFERS", "VISITS"]` and
`state = "eaaf20756319d8afcdb3affbf7997c88374afd1e2db7b1dbd7e1529de48e48ec"`. This full state parameter is mandatory.
These are the actual [Neo4j](../../code/applications/neo4j/adapter.py) and
[MongoDB](../../code/applications/mongodb/adapter.py) adapter query semantics.
The snippets explain what `learning-runner.py inspect --state S0 --query company_destinations`
executes; both adapters normalize rows.

Neo4j (Cypher, with `$state` and `$start` set to the values above). The adapter
builds the typed path from `path`, because Cypher cannot take a relationship type
as a parameter:

```cypher
MATCH (s:State {id:$state})-[:MEMBER]->(a:Entity {id:$start})
MATCH p=(a)-[:`OFFERS`]->(:Entity)-[:`VISITS`]->(b:Entity)
WHERE all(f IN relationships(p) WHERE f._state=$state)
AND all(n IN nodes(p) WHERE EXISTS { MATCH (s)-[:MEMBER]->(n) })
RETURN b.id AS id, b.name AS name
```

MongoDB (Python aggregation construction; `db` is the adapter's database,
`state`, `start` and `path` use the parameter values above):

```python
pipeline = [{'$match': {'_id': state}}, {'$set': {'endpoint': start}}]
for relation in path:
    pipeline += [
        {'$lookup': {'from': 'revisions',
            'let': {'members': '$members', 'source': '$endpoint'},
            'pipeline': [{'$match': {'$expr': {'$and': [
                {'$in': ['$_id', '$$members']},
                {'$eq': ['$kind', 'relationships']},
                {'$eq': ['$type', relation]},
                {'$eq': ['$source', '$$source']}]}}}], 'as': 'fact'}},
        {'$unwind': '$fact'},
        {'$lookup': {'from': 'revisions',
            'let': {'members': '$members', 'target': '$fact.target'},
            'pipeline': [{'$match': {'$expr': {'$and': [
                {'$in': ['$_id', '$$members']},
                {'$eq': ['$kind', 'entities']},
                {'$eq': ['$logical', '$$target']}]}}}], 'as': 'entity'}},
        {'$unwind': '$entity'}, {'$set': {'endpoint': '$entity.logical'}}]
pipeline += [{'$project': {'_id': 0, 'id': '$entity.logical', 'name': '$entity.name'}}]
rows = list(db.states.aggregate(pipeline))
```

The Cypher state/member predicates exclude future and superseded revisions.
Each aggregation hop joins only revisions listed in the selected state's members,
then joins the matching endpoint revision. Neither query uses DISTINCT or `$group`:
two qualifying paths to one entity yield two rows. The regression's temporary
duplicate-path probe checks this rather than silently deduplicating results.

Expected rows from the [independent oracle](../../data/expected/S0-queries.json), also observed in the recorded `final01` run:

```json
[
  {
    "id": "moon",
    "name": "Moon"
  }
]
```

Both adapters return this same typed row shape; Neo4j reads `name` as a native
property, MongoDB from its `name` projection. Normalization sorts rows without
changing multiplicity. For S0–S3 the Moon question is `company_destinations`
(OFFERS/VISITS); for S4 it is `company_travel_destinations`
(OFFERS/TRAVELS_TO). Using the other catalog ID raises UnsupportedQuery.

## 4. Versions

Display hashes below use the first 12 hexadecimal characters. Full values and
all local/member bindings are in [state-identities.json](../../data/expected/state-identities.json).

| Dimension | Before | After |
| --- | --- | --- |
| Global ontology | none | 1.0.0 |
| Local schemas | none | Company, Service, Destination, OFFERS, VISITS: each 1.0.0 |
| Content revision | none | cf78c86e57d1 |
| Global state revision | none | S0 / eaaf20756319 |

New or changed member revisions (old revisions remain retained):

- `galaxium` (entities): `49ab2a35120b`.
- `lunar-excursions` (entities): `4e11aa988474`.
- `moon` (entities): `34b6699095a2`.
- `orbital-flights` (entities): `2b0e247347d1`.
- `space-hotel-stays` (entities): `15333b409523`.
- `company-overview:galaxium:OFFERS:lunar-excursions` (relationships): `db324bb4fe26`.
- `company-overview:galaxium:OFFERS:orbital-flights` (relationships): `de372770dcaf`.
- `company-overview:galaxium:OFFERS:space-hotel-stays` (relationships): `4a216c46ca4c`.
- `lunar-itinerary:lunar-excursions:VISITS:moon` (relationships): `a1edf1e29f43`.

## 5. Rules and recorded result

The right column is what the recorded `final01` run showed on both Neo4j and MongoDB.

| Rule | What you see in the result |
| --- | --- |
| Both stores hold the same model and the same data. | The S0 export is identical in Neo4j and MongoDB: 5 entities, 4 relationships, 2 sources. |
| One entity keeps one ID, even when two sources describe it. | Lunar Excursions appears once in the export and lists both of its source owners. |
| The same question gets the same answer in both stores. | Real Cypher and MongoDB queries both return three offered services and the Moon once. |
| Invalid data is rejected and leaves nothing behind. | Undeclared types, wrong properties, wrong endpoints, unknown owners, missing dependencies and conflicting IDs are rejected. The stored inventory is the same before and after. |
| The database alone does not enforce the model. | Both stores physically accept a semantically invalid record that is written to them directly. Only the application's validation rejects it, which is why that validation is needed. |

**Worked result.** Expected baseline: **5 entities, 4 relationships, 2 sources**. Observed in the
recorded backend run: three offered services and one Moon destination row. Company,
Service and Destination definitions have local schema 1.0.0. The native duplicate
ontology identity probe rejects in both stores. MongoDB additionally rejects an
invalid BSON physical shape. Both stores accept a semantically invalid record
(in Neo4j an `:Entity:Unknown` node without a name; in MongoDB an undeclared type
with opaque JSON) through a direct administrative transaction; the probe
deliberately aborts it.
That demonstrates why application validation remains necessary.

## 6. Tests and rejection cases

Baseline tests reject invalid properties, wrong endpoints, undeclared owners,
missing dependencies and conflicting shared IDs during planning and again on forged
commit. Full inventory comparisons verify no partial state or revision survives.

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Same S0 in both stores | [ontology 1.0.0](../../data/ontologies/1.0.0.json), [S0 content](../../data/states/S0.json), [expected identities](../../data/expected/state-identities.json) | Commit S0 on each store, read the persisted manifest | State `eaaf2075…`, 9 member revisions, four version dimensions | `S0 four version dimensions / exact membership` |
| Export equals the oracle | [S0 export oracle](../../data/expected/S0.json) | Export persisted S0; type-sensitive comparison | 5 entities, 4 facts, all owners | `S0 explicit export oracle` |
| Native queries | [query catalog](../../data/queries.json), [S0 query oracle](../../data/expected/S0-queries.json) | Real Cypher and aggregation on stored data | 3 services; Moon once | `S0 native query company_services`, `… company_destinations` |
| Atomic first commit | S0 inputs plus an exception injected after all writes are staged | Adapter test hook `_after_staged`, then inventory compare | Nothing persisted | `initial ontology/state staged rollback` |
| Invalid batches rejected twice | S0 mutated in code: undeclared type, invalid property, wrong endpoint, unknown owner, missing OFFERS dependency, conflicting duplicate ID | Once at planning, once as a forged commit that skips planning | `ValidationError`, inventory unchanged | `invalid … batch`, `commit revalidates invalid …` |
| Forged manifest | Valid S0 plan with a falsified state ID | Commit | Rejected | `forged manifest rejected` |
| Types and duplicate paths kept | S0 plus `description: null` and a second OFFERS fact with `confirmed: false` | Staged, queried natively, then rolled back | null kept; duplicate rows kept | `staged typed/null/absent export`, `staged duplicate-path …` |
| Native versus application enforcement | Probes in [native_acceptance.py](../../code/tests/native_acceptance.py) | Write directly to the store, then roll back | Duplicate identity rejected natively (MongoDB also rejects wrong shape); a semantically invalid record is accepted physically | Audit: `native duplicate ontology identity rejected`, `native physical storage accepts semantically invalid record` |

**Test code:** [baseline_acceptance.py](../../code/tests/baseline_acceptance.py), [native_acceptance.py](../../code/tests/native_acceptance.py), offline [test_common.py](../../code/tests/test_common.py). The recorded run was started by `run-regression.py` ([Lab 6](06-regression-and-comparison.md)).
**Recorded result:** every listed check passed on both stores in the recorded
[final01 backend report](../../data/evaluation/result/regression-final01/backends.json) (Neo4j 419/419, MongoDB 420/420
checks) and the [audit report](../../data/evaluation/result/regression-final01/audit.json). Search the report for the check names above.

**Lab 0-only action:** the bounded `accept-s0` action
([lab0_acceptance.py](../../code/tests/lab0_acceptance.py)) adds 17 generated invalid batches and
captures the physical schema. No recorded run of it is kept; the results above
come from the full regression.

## 7. Evidence

The `final01` run used an earlier, generic Neo4j design. The current typed Neo4j
model reproduced the same states, exports, query rows and check names (same
pointers) in the [graph-model01 backend report](../../data/evaluation/result/graph-model01/backends.json),
with a synthetic migration review; see the
[evidence index](../../data/evaluation/README.md#typed-neo4j-model-graph-model01).

Recorded run: [final01 backend report](../../data/evaluation/result/regression-final01/backends.json). Pointers to the matching assertions:

- `neo4j`: `/backends/neo4j/checks/4` (“commit S0”); `/backends/neo4j/checks/48` (“invalid owner batch”); `/backends/neo4j/checks/36` (“invalid property batch”); `/backends/neo4j/checks/40` (“invalid endpoint batch”).
- `mongodb`: `/backends/mongodb/checks/4` (“commit S0”); `/backends/mongodb/checks/48` (“invalid owner batch”); `/backends/mongodb/checks/36` (“invalid property batch”); `/backends/mongodb/checks/40` (“invalid endpoint batch”).

Observed bindings: `/backends/{backend}/states/S0`; query rows: `/backends/{backend}/outputs/S0/queries`; oracle: [expected export](../../data/expected/S0.json). Native and nonmutation checks: [audit.json](../../data/evaluation/result/regression-final01/audit.json), `/backends/{backend}/checks`.

A later fresh MongoDB-only commit of S0 also matched the oracles: [comparison](../../data/evaluation/result/learning-observed-results.json), checks `LEARN-S0-mongodb-export` and `LEARN-S0-mongodb-queries`, from the [raw command report](../../data/evaluation/result/learning-mongodb01/S0.json). The matching fresh Neo4j run did not complete; see [fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs).

## 8. Exercises

**Exercise A — predict/inspect:** Would two copies of lunar-excursions, one per owner, preserve shared identity?

<details><summary>Answer</summary>

Two independent copies would break the one-definition-per-shared-ID contract.
Ownership lists who supplied a shared entity; it does not create another entity.
Conflicting definitions of one ID reject the complete batch.

</details>

**Exercise B — hands-on:** Inspect S0 using `--backend mongodb` with a fresh report filename; locate the two owners of lunar-excursions in its export.

<details><summary>Answer</summary>

In the S0 export, lunar-excursions has owners `company-overview` and
`lunar-itinerary`. MongoDB's physical revision has one logical identity and its
canonical JSON contains both owners. Neo4j stores the same semantic revision.
Native identity indexes alone do not validate this owner list.

</details>

## 9. Takeaway

Equivalent semantics can use different physical layouts. Neo4j gives an explicit
path over revision nodes; MongoDB expresses that same path as joins. Native
uniqueness/physical validation helps but does not encode this ontology.

[Home](../../README.md) · [Learning path](README.md) · Start here · [Next: Content evolution](01-content-evolution.md)
