# Architecture

[Home](../README.md) · [Labs](labs/README.md) · **Architecture** · [Key learnings](key-learnings.md) · [Evidence](../data/evaluation/README.md)

One shared semantic model decides what is valid. Two thin adapters decide how it
is stored and queried. Neo4j and MongoDB therefore receive identical inputs, apply
identical rules, and are compared against identical expected outputs.

```mermaid
flowchart TD
    F["Fixtures<br/>ontologies, states, queries"] --> M["Shared model<br/>validate, hash, plan"]
    M --> N["Neo4j adapter<br/>Cypher"]
    M --> D["MongoDB adapter<br/>aggregation"]
    N --> NS[("Neo4j 5.26<br/>container")]
    D --> DS[("MongoDB 8.0<br/>replica set")]
    NS --> O["Exports and query rows"]
    DS --> O
    O -->|"compare"| X["Independent<br/>expected outputs"]
```

**On this page**

- [Principles](#principles) · [The example states S0–S4](#the-example-states-s0s4) · [Components](#components) · [Storage models side by side](#storage-models-side-by-side)
- MongoDB: [How a graph becomes MongoDB documents](#how-a-graph-becomes-mongodb-documents) · [Scope of the design](#scope-of-the-mongodb-design) · [How the documents are connected](#how-the-documents-are-connected)
- Neo4j: [How the same graph becomes Neo4j nodes and edges](#how-the-same-graph-becomes-neo4j-nodes-and-edges) · [The same VISITS edge in Neo4j](#the-same-visits-edge-in-neo4j) · [One node or many?](#one-node-or-many) · [Code models in Neo4j](#code-models-you-need-for-graph-behavior-in-neo4j)
- [Four version dimensions](#four-version-dimensions) · [Shared model](#shared-model) · [Workflows](#workflows) · [Runtime](#runtime) · [Working with the code](#working-with-the-code) · [Design choices](#design-choices) · [Decision guide](#decision-guide) · [Boundaries](#boundaries-and-non-goals)

## Principles

1. **Semantics in one place.** Validation, canonical identities, compatibility
   checks and migration planning live in the shared model. Adapters do not
   reinterpret meaning.
2. **Real queries on real stores.** Acceptance runs actual Cypher and MongoDB
   aggregation over persisted data. An in-memory result never stands in for a backend.
3. **Immutable history.** Records are never updated in place; a change creates a new
   revision and a new state that lists its complete membership.
4. **All or nothing.** A state's ontology, new revisions, membership and the active
   pointer commit in one transaction. Invalid batches and stale parents leave no trace.
5. **Review before breaking changes.** Planning is read-only. Applying a major change
   requires an approval bound to the exact plan and parent state.
6. **Independent versions.** Ontology version, local schema version, content
   revision and global state revision change independently (see below).
7. **Read the past with its own ontology.** A historical read selects that state's
   ontology and membership, survives restarts and never moves the active pointer.
8. **Exact comparison.** Types, null versus missing, array order and duplicate rows
   are preserved in exports and query results.
9. **Local and deterministic.** Containers only; no hosted AI, embeddings or
   generated answers in any check. Linear history and a single writer are in scope;
   branching and distributed atomicity are not.

## The example states S0–S4

Every diagram and extract below uses the same Galaxium Travels example. A
**state** is a saved, unchangeable snapshot of the whole catalogue together with
the ontology version it uses. Each state points to its parent, so the states form
one history; exactly one state is **active** (the current catalogue), and every
earlier state stays readable.

```mermaid
flowchart TD
    E["S-empty · nothing saved"]
    S0["S0 · original catalogue · 1.0.0"]
    S1["S1 · photography added · 1.0.0"]
    S2["S2 · VISITS wording clarified · 1.0.1"]
    S3["S3 · safety training added · 1.1.0"]
    S4["S4 · journey renamed · 2.0.0"]
    E -->|"Lab 0 · initial load"| S0
    S0 -->|"Lab 1 · content only"| S1
    S1 -->|"Lab 2 · patch"| S2
    S2 -->|"Lab 3 · minor"| S3
    S3 -->|"Lab 4 · major, reviewed"| S4
```

*The number after each state is its ontology version. The table below lists what
each state contains.*

| State | Name | What it contains | Ontology | Kind of change | Workflow |
| --- | --- | --- | --- | --- | --- |
| S-empty | Empty databases | Nothing saved yet | — | — | — |
| S0 | Original catalogue | Galaxium Travels offers 3 services; Lunar Excursions VISITS the Moon (5 entities, 4 facts) | 1.0.0 | Initial load | [Commit](#commit-a-new-state-labs-03) |
| S1 | Photography added | S0 plus Lunar Photography Tours and its OFFERS fact (6 / 5) | 1.0.0 | Content only; ontology unchanged | [Commit](#commit-a-new-state-labs-03) |
| S2 | VISITS wording clarified | Same data as S1; only the VISITS description changes (6 / 5) | 1.0.1 | Ontology patch; content identical | [Commit](#commit-a-new-state-labs-03) |
| S3 | Safety training added | S2 plus Training and REQUIRES: Lunar Excursions requires Lunar Surface Safety (7 / 6) | 1.1.0 | Minor: new vocabulary, old contracts kept | [Commit](#commit-a-new-state-labs-03) |
| S4 | Journey renamed | S3 with the Moon fact renamed from VISITS to TRAVELS_TO (7 / 6) | 2.0.0 | Major: breaking rename, needs review | [Reviewed change](#apply-a-reviewed-breaking-change-lab-4) |

The entity graph of each state is drawn in
[Lab 5](labs/05-historical-state-reconstruction.md#the-graph-in-this-lab).

After Lab 4, S4 stays active. [Lab 5](labs/05-historical-state-reconstruction.md)
reads S0–S4 with their own ontologies ([historical read](#read-a-historical-state-lab-5)),
and [Lab 6](labs/06-regression-and-comparison.md) rebuilds them in fresh databases.
Content and state IDs for each state are listed under
[four version dimensions](#four-version-dimensions).

## Components

| Component | Responsibility | Code |
| --- | --- | --- |
| Shared model | Validate ontology and data, canonical JSON, content and state hashes, change classification | [model.py](../code/applications/common/model.py) |
| Query resolver | Accept a query only if the selected state's ontology defines its path | [queries.py](../code/applications/common/queries.py) |
| Migration planner | Read-only impact analysis, deterministic plan, review verification | [migration.py](../code/applications/common/migration.py) |
| Migration application | Recompute and check the reviewed plan inside the write transaction | [migration_application.py](../code/applications/common/migration_application.py) |
| Adapter contract | The interface both stores implement | [adapter.py](../code/applications/common/adapter.py) |
| Local settings | Passwords and MongoDB user from `code/automations/.env`; digest-pinned image references from `compose.yaml` | [local_env.py](../code/applications/common/local_env.py) |
| Neo4j adapter | Typed property graph (labels per entity type, relationship types per fact type), state-scoped Cypher, locked transactions | [neo4j/adapter.py](../code/applications/neo4j/adapter.py) |
| MongoDB adapter | Revision documents, member-restricted aggregation, replica-set transactions | [mongodb/adapter.py](../code/applications/mongodb/adapter.py) |
| Learning runner | Step through the labs: start, commit, inspect, plan, accept-s0, restart, stop | [learning-runner.py](../code/automations/learning-runner.py) |
| Regression | Full S0–S4 run, restart, rejection probes, comparison | [run-regression.py](../code/automations/run-regression.py) |
| Regression report | Read-only report of a run folder: steps, checks per store, comparison per state, verdict | [summarize-regression.py](../code/automations/summarize-regression.py) |
| Fixtures and oracles | Ontologies 1.0.0–2.0.0, states S0–S4, query catalog, expected outputs | [data/](../data/README.md) |

## Storage models side by side

Both stores keep the same logical concepts: an **ontology**, immutable **revisions**
of entities and facts, and **states** that select an ontology and a complete set of
revisions. Only the physical shape differs.

**Neo4j: a typed property graph with state membership.**

```mermaid
flowchart TD
    A["Active (state = S4)"] -.->|"ID property"| S["State S4"]
    S -->|USES| O["Ontology 2.0.0"]
    S -->|PREVIOUS| S3["State S3"]
    S -->|MEMBER| R1["Entity:Service<br/>name: Lunar Excursions"]
    S -->|MEMBER| R2["Entity:Destination<br/>name: Moon"]
    S -->|HAS_SOURCE| SRC["Source lunar-itinerary"]
    SRC -->|MENTIONS| R1
    SRC -->|MENTIONS| R2
    R1 -->|"TRAVELS_TO<br/>confirmed: true, _state: S4"| R2
```

*Simplified: one state, one of its sources and two members. Entities are nodes
labelled with their ontology type and carry their properties natively; facts are
relationships typed with their ontology relationship type. Each state links to its
sources with `HAS_SOURCE`; a source owns entities through `MENTIONS`. Every state
has its own fact relationships, so a traversal filtered by `_state` sees only that
state's facts. The singleton `Active` node stores the live state ID as a property.
See [Runtime](#runtime).*

**MongoDB: revision documents and member lists.**

```mermaid
flowchart TD
    A["active: state, lock"] -->|"state ID"| S["states: ontology, members"]
    S -->|"version"| O["ontologies: json"]
    S -->|"member IDs"| R["revisions: kind, type,<br/>source, target, json"]
```

*Each hop of a query is a `$lookup` into `revisions`, restricted to the IDs in the
selected state's `members` array, followed by a second `$lookup` for the endpoint
entity. See [Runtime](#runtime).*

### The example edge in the input file

The extracts in this page follow **one edge**, *Lunar Excursions VISITS Moon* in
S0. In [data/states/S0.json](../data/states/S0.json) the edge and its two nodes are:

```json
{
  "sources": ["company-overview", "lunar-itinerary"],
  "entities": [
    {"id": "lunar-excursions", "type": "Service",
     "properties": {"name": "Lunar Excursions"},
     "owners": ["company-overview", "lunar-itinerary"]},
    {"id": "moon", "type": "Destination",
     "properties": {"name": "Moon"},
     "owners": ["lunar-itinerary"]}
  ],
  "relationships": [
    {"id": "lunar-itinerary:lunar-excursions:VISITS:moon", "type": "VISITS",
     "source": "lunar-excursions", "target": "moon",
     "properties": {"confirmed": true},
     "owners": ["lunar-itinerary"]}
  ]
}
```

*3 of 5 entities and 1 of 4 relationships shown. The edge refers to its nodes by
their `id` values. [S0 as documents](#s0-as-documents) shows how MongoDB stores
them; [the same VISITS edge in Neo4j](#the-same-visits-edge-in-neo4j) shows Neo4j.
[Lab 0, section 3](labs/00-ontology-representation.md#3-what-the-stores-hold-and-answer)
shows the actual Cypher and aggregation for "Which destinations can Galaxium
Travels reach?" Both return `[{"id": "moon", "name": "Moon"}]`.*

## How a graph becomes MongoDB documents

MongoDB has no ontology, no relationship type and no graph traversal of its own.
The graph behavior comes from two things: a fixed set of **document shapes** and
**Python models** that validate, identify and query those documents.

### Scope of the MongoDB design

The design below is **one possible approach**. It was proposed by the AI coding
assistant during development; the author did not choose it over
alternatives. The project asks **whether** this approach can do the job (the same
exports, query answers, history and migration checks as Neo4j), **not whether it is
the best or most effective** MongoDB design. The labs show that it works. They
also show that it needs a lot of application code: validation, the links between
documents, and graph traversal through `$lookup` joins.

The following approaches were **not built or measured** here. They remain open
questions:

| Alternative | Idea | Open question |
| --- | --- | --- |
| Embedded adjacency | Each entity document carries its outgoing relationships | Less joining, but every relationship change creates a new entity revision |
| `$graphLookup` traversal | Recursive traversal inside one aggregation stage | Can it be restricted to one state's members without first copying them? |
| One document per state | A full snapshot of the state in a single document | Simple reads, but duplicated content and the 16 MiB document limit |
| Validity intervals | `valid_from`/`valid_to` per revision instead of member lists | Smaller states, but the past is a time query instead of explicit membership (see key learning 5) |
| Event log | Store changes and replay them to rebuild a state | Reconstruction depends on replay order and replay cost |

The labs continue with the current approach. Any comparison with these
alternatives would be separate future work.

### Definition: what is a node, an edge and a graph in MongoDB

| Graph concept | MongoDB realization | Written by | Read by |
| --- | --- | --- | --- |
| **Node** (entity) | One document in `revisions` with `kind: "entities"`. Identity = `logical` (e.g. `moon`), label = `type` (e.g. `Destination`), properties and owners in `json`, `name` copied out for queries | `MongoDBAdapter._commit()` | `_snapshot()`, `_query()` |
| **Edge** (relationship, fact) | One document in **the same** `revisions` collection with `kind: "relationships"`. Direction = `source` → `target`, both are **logical IDs of nodes**; label = `type` (e.g. `VISITS`); own properties and owners in `json` | `MongoDBAdapter._commit()` | `_query()`: matched on `source`, then `target` joined to node `logical` |
| **Graph** (one saved state) | One document in `states`. Its `members` array lists the `_id` of **every** node and edge revision that belongs to the graph; `ontology` names the schema version | `MongoDBAdapter._commit()` | Every read starts here and joins only `members` |
| **Schema** (type graph) | One document in `ontologies`, `_id` = version, full definition in `json` | `MongoDBAdapter._commit()` | `_snapshot()` → `validate()`, `resolve_query()` |
| **Current graph** | Singleton `active` document, `state` = ID of the live `states` document | `MongoDBAdapter._commit()` | `active_state`, `plan_change()` |

Three consequences follow from this definition:

1. **Edges are not stored references.** There is no `ObjectId`, `DBRef` or
   embedded child document between a node and an edge. An edge reaches a node
   only because `edge.target == node.logical`, evaluated by `$lookup` at query time.
2. **The same node can be in many graphs.** A revision `_id` is the hash of its
   content, so an unchanged node is one document listed in the `members` of several
   states. Which edges are "connected" therefore depends on the selected state.
3. **MongoDB stores the shape, Python defines the meaning.** The `$jsonSchema`
   validators only fix field names and BSON types. Which types exist, which
   endpoints an edge may connect and which properties are required is checked by
   `validate()` in [model.py](../code/applications/common/model.py) inside each commit.

### File dependencies

The diagram shows which files realize the graph in both stores and how they depend
on each other. An arrow means "imports, calls or reads".

```mermaid
flowchart TD
    subgraph ENTRY["Entry points: code/automations/"]
        RUN["learning-runner.py"]
    end
    subgraph DATA["Inputs: data/"]
        ONT["ontologies/*.json"]
        ST["states/*.json"]
        QJ["queries.json"]
    end
    subgraph ADAPTERS["Adapters: code/applications/"]
        MA["mongodb/adapter.py<br/>MongoDBAdapter"]
        NA["neo4j/adapter.py<br/>Neo4jAdapter"]
    end
    subgraph COMMON["Shared model: code/applications/common/"]
        MOD["model.py<br/>validate, Snapshot,<br/>Manifest, plan_change"]
        QRY["queries.py<br/>resolve_query"]
        ADP["adapter.py<br/>StaleParent, UnknownState,<br/>ReviewedMigration"]
        MIG["migration.py and<br/>migration_application.py"]
        ENV["local_env.py<br/>passwords, MongoDB user"]
    end
    subgraph RT["Runtime"]
        PYM["pymongo 4.20.2<br/>requirements-mongodb.txt"]
        DB[("mongo:8.0.17 container<br/>collections: active, ontologies,<br/>states, revisions")]
        DRV["neo4j driver 6.4.0<br/>requirements-neo4j.txt"]
        NDB[("neo4j:5.26.0 container<br/>Active, State, Ontology, Source,<br/>Entity:&lt;type&gt;; typed fact relationships")]
    end

    RUN -->|"reads"| ONT
    RUN -->|"reads"| ST
    RUN -->|"Snapshot.build"| MOD
    RUN -->|"creates"| MA
    RUN -->|"creates"| NA
    RUN -->|"credentials"| ENV
    NA --> MOD
    NA --> QRY
    NA --> ADP
    NA -.->|"major change only"| MIG
    NA --> DRV
    DRV -->|"Bolt, Cypher"| NDB
    MA --> MOD
    MA --> QRY
    MA --> ADP
    MA -.->|"major change only"| MIG
    MIG --> MOD
    MIG --> ADP
    ADP --> MOD
    QRY -->|"reads"| QJ
    MA --> PYM
    PYM -->|"transactions,<br/>$lookup"| DB
```

*Solid arrows are module-level imports or file reads; the dotted arrows are lazy
imports used only by `migrate()` and migration planning. `model.py` has no project
imports: it is the root of the dependency tree, and neither adapter reaches the
data files directly. Everything under `common/` and `data/` is shared, so both
stores apply the same ontology in the same code.*

Two groups of files sit around this core: the container files that start both
databases and the MongoDB browser UI, and the test modules that drive the adapters.

**How the containers start.** The runners reach the containers only through two
shell scripts, and each script starts one Compose file. Edge labels are the
commands each script receives.

```mermaid
flowchart TB
    accTitle: Container start-up for both databases
    accDescr: The learning runner calls containers.sh with up, restart or stop, and mongo-ui.sh with up or down. The regression runner starts the databases through test-parity.sh and check_parity.py, which call containers.sh with up and restart, and then calls mongo-ui.sh with up. containers.sh starts Neo4j and MongoDB from compose.yaml; mongo-ui.sh starts the read-only mongo-express UI from compose.mongo-ui.yaml.

    LRUN["learning-runner.py<br/>Labs 0–5"]
    RREG["run-regression.py<br/>Lab 6"]
    TPAR["test-parity.sh<br/>check_parity.py"]
    CSH["containers.sh"]
    UISH["mongo-ui.sh"]
    CYML["compose.yaml<br/>Neo4j and MongoDB"]
    UIYML["compose.mongo-ui.yaml<br/>mongo-express UI"]

    LRUN -->|"up, restart, stop"| CSH
    LRUN -->|"up, down"| UISH
    RREG -->|"backends step"| TPAR
    TPAR -->|"up, restart"| CSH
    RREG -->|"up"| UISH
    CSH --> CYML
    UISH --> UIYML
```

Every runner calls `containers.sh` in `parity` mode, which enables the `mongodb`
Compose profile, so both databases start; the default `local` mode starts Neo4j
only ([containers.sh](../code/automations/containers.sh)). The learning runner's
`start` action sends `up`. Inside `compose.yaml`, [mongo-entrypoint.sh](../code/automations/mongo-entrypoint.sh)
starts `mongod` as replica set `rs0`, and the healthcheck
[mongo-health.js](../code/automations/mongo-health.js) initiates that replica set.
The mongo-express UI (version 1.0.2, read-only) joins the network of the same
instance; `run-regression.py` starts it only after both backends are up.

**How the tests reach the adapters.** Read top to bottom: entry points at the top,
the adapters they all end in at the bottom.

```mermaid
flowchart TB
    accTitle: Test modules and the adapters
    accDescr: The learning runner's accept-s0 action runs lab0_acceptance, which also runs native_acceptance. check_parity always runs baseline_acceptance and, depending on its options, evolution_acceptance, planning_acceptance and migration_acceptance. audit-regression runs native_acceptance. The entry points create both adapters, and every test module calls methods on the adapter it receives, Neo4jAdapter or MongoDBAdapter.

    subgraph ENTRYPTS["Entry points"]
        LRUN2["learning-runner.py<br/>accept-s0"]
        PARITY["tests/check_parity.py"]
        AUDIT["audit-regression.py"]
    end
    subgraph SUITES["Test modules: code/tests/"]
        LAB0["lab0_acceptance.py"]
        NATIVE["native_acceptance.py"]
        BASE["baseline_acceptance.py"]
        OPT["evolution_acceptance.py<br/>planning_acceptance.py<br/>migration_acceptance.py"]
    end
    ADAPTS["neo4j/adapter.py, mongodb/adapter.py<br/>Neo4jAdapter, MongoDBAdapter"]

    LRUN2 -->|"runs"| LAB0
    LAB0 -->|"runs"| NATIVE
    AUDIT -->|"runs"| NATIVE
    PARITY -->|"runs"| BASE
    PARITY -->|"runs, per option"| OPT
    ENTRYPTS -->|"create"| ADAPTS
    SUITES -->|"call"| ADAPTS
```

*Test modules receive an adapter instance and call its methods; only
`check_parity.py` and the automations import the adapter classes directly.
The optional suites follow `check_parity.py`'s options: `--evolution`,
`--planning`, `--migration-synthetic`, or `--regression`, which adds planning and
migration (as in Lab 6). The
learning runner (Labs 0–5) and the regression runner (Lab 6) start the mongo-express
UI with their instance, so it is available in every lab; the learning runner's `stop`
removes it. It only reads the MongoDB of the running instance and no test depends on it.*

| File | What it contributes to the MongoDB graph |
| --- | --- |
| [mongodb/adapter.py](../code/applications/mongodb/adapter.py) | The only file that knows the collections: validators and indexes (`initialize`), document writes (`_commit`), graph read-back (`_snapshot`), traversal (`_query`) |
| [common/model.py](../code/applications/common/model.py) | Ontology rules, canonical JSON, revision and state hashes, `Snapshot`, `Manifest`, `ChangePlan` |
| [common/queries.py](../code/applications/common/queries.py) | Checks that a query path exists in the selected ontology before any `$lookup` runs |
| [common/adapter.py](../code/applications/common/adapter.py) | Store contract and the errors both adapters raise |
| [common/local_env.py](../code/applications/common/local_env.py) | `MONGODB_USER` and `MONGODB_PASSWORD` from `.env` for the adapter and the mongo-express UI |
| [common/migration.py](../code/applications/common/migration.py), [migration_application.py](../code/applications/common/migration_application.py) | Plan and check a reviewed breaking change before `_commit` writes it |
| [data/ontologies/](../data/ontologies/), [data/states/](../data/states/), [data/queries.json](../data/queries.json) | The schema, the nodes and edges, and the allowed traversal paths |
| [learning-runner.py](../code/automations/learning-runner.py) | Loads the inputs, builds the snapshot, creates the adapter, writes reports |
| [compose.yaml](../code/automations/compose.yaml), [mongo-entrypoint.sh](../code/automations/mongo-entrypoint.sh), [mongo-health.js](../code/automations/mongo-health.js), [containers.sh](../code/automations/containers.sh) | Pinned MongoDB container as a single-node replica set, needed for transactions |

`apply-reviewed-migration.py` and `audit-regression.py` also create a
`MongoDBAdapter`; they follow the same path as `learning-runner.py`.

### From JSON files to collections

A state needs only **two input files**: one ontology and one content file. The
query catalog is shared by all states. Everything else in `data/` (expected
outputs, proposals, hashes) is test data, not part of the graph.

```mermaid
flowchart TD
    subgraph IN["Input JSON files in data/"]
        F1["ontologies/1.0.0.json<br/>types and rules"]
        F2["states/S0.json<br/>entities and<br/>relationships"]
        F3["queries.json<br/>start, path"]
    end
    subgraph PY["Python models in code/applications/common/"]
        V["validate()<br/>ontology rules"]
        B["Snapshot.build()<br/>Manifest, hashes"]
        Q["resolve_query()"]
    end
    subgraph DB["MongoDB collections"]
        C["ontologies · revisions<br/>states · active"]
    end
    F1 --> V
    F2 --> V
    V --> B
    B -->|"MongoDBAdapter.commit()<br/>one transaction"| C
    F3 --> Q
    Q -->|"$lookup pipeline"| C
```

*The ontology file declares types, properties, endpoints and dependencies. The
content file lists sources, entities and relationships; every relationship is a
plain object with `id`, `type`, `source`, `target`, `properties` and `owners`.
The number of files and collections does not grow with the ontology: adding the
Training type in Lab 3 adds documents, not collections.*

### S0 as documents

These are the documents stored for S0 (observed on the recorded Lab 0
instance): 1 active, 1 ontology, 1 state and 9 revisions. Five of the nine
revisions are shown; hashes are shortened.

```mermaid
flowchart TD
    A["active<br/>state: eaaf2075…"] --> S["states / eaaf2075…<br/>ontology: 1.0.0<br/>members: 9 revision IDs"]
    S -->|"ontology"| O["ontologies / 1.0.0"]
    S -->|"members"| R
    subgraph R["revisions (5 of 9 shown)"]
        direction TB
        G["49ab2a35… entity Company<br/>logical: galaxium"]
        F1["db324bb4… relationship OFFERS<br/>source: galaxium<br/>target: lunar-excursions"]
        L["4e11aa98… entity Service<br/>logical: lunar-excursions"]
        F2["a1edf1e2… relationship VISITS<br/>source: lunar-excursions<br/>target: moon"]
        M["34b66990… entity Destination<br/>logical: moon"]
        G -.->|"source of"| F1
        F1 -.->|"target"| L
        L -.->|"source of"| F2
        F2 -.->|"target"| M
    end
```

*Solid arrows are stored IDs. The dotted arrows inside `revisions` are not stored
links; they are matches on `source`/`target` that the aggregation computes at query
time.*

Abbreviated real documents (`json` shortened):

```json
[
{"_id": "eaaf2075…", "parent": null, "ontology": "1.0.0",
 "sources": "[\"company-overview\",\"lunar-itinerary\"]",
 "members": ["49ab2a35…", "4e11aa98…", "34b66990…", "…6 more"]},

{"_id": "4e11aa98…", "kind": "entities", "logical": "lunar-excursions",
 "type": "Service", "name": "Lunar Excursions",
 "json": "{\"id\":\"lunar-excursions\",\"owners\":[\"company-overview\",\"lunar-itinerary\"],…}"},

{"_id": "a1edf1e2…", "kind": "relationships",
 "logical": "lunar-itinerary:lunar-excursions:VISITS:moon",
 "type": "VISITS", "source": "lunar-excursions", "target": "moon",
 "json": "{\"id\":\"lunar-itinerary:lunar-excursions:VISITS:moon\",\"owners\":[\"lunar-itinerary\"],…}"}
]
```

A revision `_id` is the hash of its record, so an unchanged entity keeps the same
document across states. A new state adds only the revisions that changed. Its
`members` list still names the full set.

### One document or many?

Many. Nothing is stored as a file, and the graph is not one big document. MongoDB
holds **one database** (`semantic_evolution`) with **four collections**. A
collection works like a table, and each document in it works like one JSON row:

| Collection | After S0 | After S1 | What changes |
| --- | --- | --- | --- |
| `active` | 1 | 1 | The same document; its `state` field is overwritten |
| `ontologies` | 1 (`1.0.0`) | 1 | S1 uses the same ontology, so nothing is added |
| `states` | 1 (S0) | 2 (S0, S1) | One new document per commit; old ones never change |
| `revisions` | 9 (5 entities, 4 relationships) | 11 | Only the 2 changed records are added |
| **Total** | **12** | **15** | |

The S0 column was counted on the local Lab 0 instance. The S1
column follows from the S1 hashes below, without a run against S1. So `active` is
one small document, `states` holds one document per saved state, and each entity
or relationship is its own document in `revisions`. The next section shows how
these separate documents point at each other.

### How the documents are connected

MongoDB stores no links between documents. Each connection is a **field whose
value equals the `_id` or `logical` of another document**. The adapter writes these
values in one transaction and follows them when it reads. There are five such links:

```mermaid
erDiagram
    active |o--o| states : "1 state = _id"
    states |o--o| states : "3 parent = _id"
    states }o--|| ontologies : "2 ontology = _id"
    states }|--|{ revisions_entity : "4 members[] = _id"
    states }|--|{ revisions_relationship : "4 members[] = _id"
    revisions_relationship }o--|| revisions_entity : "5 source, target = logical"

    active {
        string _id "always active"
        string state FK "live state"
        int lock "write counter"
    }
    states {
        string _id PK "state hash"
        string parent FK "previous state or null"
        string ontology FK "ontology version"
        array members FK "revision hashes"
        string manifest
        string sources
        string compatibility "report JSON or null"
    }
    ontologies {
        string _id PK "version, e.g. 1.0.0"
        string revision "definition hash"
        string json "types and rules"
    }
    revisions_entity {
        string _id PK "content hash"
        string kind "entities"
        string logical "node ID, e.g. moon"
        string type "e.g. Destination"
        string name
        string json
    }
    revisions_relationship {
        string _id PK "content hash"
        string kind "relationships"
        string logical "fact ID"
        string type "e.g. VISITS"
        string source FK "node logical ID"
        string target FK "node logical ID"
        string json
    }
```

*`revisions_entity` and `revisions_relationship` are the same `revisions`
collection, split by `kind` to show link 5. Read the crow's feet as: a state has
one or more revisions, and a revision can belong to one or more states.*

| # | From field | To field | Stored? | Written in `_commit()` | Followed in |
| --- | --- | --- | --- | --- | --- |
| 1 | `active.state` | `states._id` | yes, ID copy | [line 163](../code/applications/mongodb/adapter.py#L163) | `_active()` [line 68](../code/applications/mongodb/adapter.py#L68), then `_snapshot()` [line 78](../code/applications/mongodb/adapter.py#L78) |
| 2 | `states.ontology` | `ontologies._id` | yes, ID copy | [lines 144–145, 159](../code/applications/mongodb/adapter.py#L144-L159) | `_snapshot()` [line 81](../code/applications/mongodb/adapter.py#L81) |
| 3 | `states.parent` | `states._id` | yes, ID copy | [line 158](../code/applications/mongodb/adapter.py#L158) | Hashed into the manifest; `_snapshot()` [line 85](../code/applications/mongodb/adapter.py#L85). A unique index allows one child per parent |
| 4 | `states.members[]` | `revisions._id` | yes, array of IDs | [lines 156–162](../code/applications/mongodb/adapter.py#L156-L162) | `_snapshot()` [line 83](../code/applications/mongodb/adapter.py#L83); `$in` filter in `_query()` |
| 5 | relationship `source`, `target` | entity `logical` | **no**, plain values | [line 153](../code/applications/mongodb/adapter.py#L153) | `$lookup` in `_query()` [lines 182–191](../code/applications/mongodb/adapter.py#L182-L191) |

Links 1–4 point at a **document** by `_id`. Link 5 points at a **node identity**
(`logical`), not at a document: the matching entity document is found only after
link 4 has narrowed `revisions` to the members of one state. That is why the same
fact can reach a different entity revision in another state.

#### The links in the adapter code

The three extracts below are shortened from
[mongodb/adapter.py](../code/applications/mongodb/adapter.py); `...` marks omitted
arguments. The numbers in the comments match the table.

**Write: `_commit()` sets every link in one transaction.**

```python
# Ontology document; its _id is the version that link 2 points to.
self.db.ontologies.update_one({'_id': manifest.ontology_version}, {'$setOnInsert': {...}}, upsert=True, session=tx)

# One revision document per entity or relationship; _id is its content hash.
doc = {'kind': kind, 'logical': record['id'], 'type': record['type'], 'json': canonical_json(record)}
if kind == 'relationships':
    doc.update(source=record['source'], target=record['target'])      # 5: logical IDs of nodes
self.db.revisions.update_one({'_id': revisions[kind, record['id']]}, {'$setOnInsert': doc}, upsert=True, session=tx)

# The state document holds three links.
self.db.states.insert_one({'_id': manifest.state_id,
    'parent': active,                                                 # 3: previous state
    'ontology': manifest.ontology_version,                            # 2: ontology version
    'members': [r[2] for r in manifest.members]}, session=tx)         # 4: every revision hash
    # (sources, manifest and compatibility fields omitted here)

# The singleton pointer moves last.
self.db.active.update_one({'_id': 'active'}, {'$set': {'state': manifest.state_id}}, session=tx)   # 1
```

`$setOnInsert` with a content-hash `_id` is what makes revisions shareable: an
unchanged entity produces the same `_id`, so the upsert finds the existing document
and the new state only adds its `_id` to `members`.

**Read: `_snapshot()` follows links 2 and 4 to rebuild one state.**

```python
state = self.db.states.find_one({'_id': state_id}, session=tx)
ontology = self.db.ontologies.find_one({'_id': state['ontology']}, session=tx)       # 2
for record in self.db.revisions.find({'_id': {'$in': state['members']}}, session=tx):  # 4
    data[record['kind']].append(json.loads(record['json']))
```

**Traverse: `_query()` resolves link 5 at query time, inside link 4.**

```python
# Hop part 1: relationship revisions of this state whose source is the current node.
{'$lookup': {'from': 'revisions', 'let': {'members': '$members', 'source': '$endpoint'},
    'pipeline': [{'$match': {'$expr': {'$and': [
        {'$in': ['$_id', '$$members']},                    # 4: only this state's revisions
        {'$eq': ['$kind', 'relationships']}, {'$eq': ['$type', relation]},
        {'$eq': ['$source', '$$source']}]}}}],             # 5: source = node logical ID
    'as': 'fact'}}
# Hop part 2: the entity revision of this state whose logical ID is the fact's target.
{'$lookup': {'from': 'revisions', 'let': {'members': '$members', 'target': '$fact.target'},
    'pipeline': [{'$match': {'$expr': {'$and': [
        {'$in': ['$_id', '$$members']},                    # 4
        {'$eq': ['$kind', 'entities']},
        {'$eq': ['$logical', '$$target']}]}}}],            # 5: target = node logical ID
    'as': 'entity'}}
```

#### Follow the links by hand

This read-only example walks all five links with plain `pymongo` calls on an
adapter returned by `connect()` in
[learning-runner.py](../code/automations/learning-runner.py). It is not part of the
project automation.

```python
db = adapter.db
active = db.active.find_one({'_id': 'active'})
state = db.states.find_one({'_id': active['state']})                    # 1
ontology = db.ontologies.find_one({'_id': state['ontology']})           # 2
parent = state['parent']                                                # 3: None for S0
members = list(db.revisions.find({'_id': {'$in': state['members']}}))   # 4
entities = {m['logical']: m for m in members if m['kind'] == 'entities'}
facts = sorted((m for m in members if m['kind'] == 'relationships'), key=lambda m: m['logical'])
for fact in facts:                                                      # 5
    print(entities[fact['source']]['name'], fact['type'], entities[fact['target']]['name'])
```

Run against the local Lab 0 instance (S0 active), it printed:

```text
Galaxium Travels OFFERS Lunar Excursions
Galaxium Travels OFFERS Orbital Flights
Galaxium Travels OFFERS Space Hotel Stays
Lunar Excursions VISITS Moon
```

with `state` = `eaaf20756319…`, `ontology` = `1.0.0`, `parent` = `None` and
9 members.

#### The links across two states

After [Lab 1](labs/01-content-evolution.md) commits S1, the same links connect
two states that share documents. The hashes below come from `Snapshot.build()`
on [S0.json](../data/states/S0.json) and [S1.json](../data/states/S1.json); they
match the S0 IDs observed above.

```mermaid
flowchart TD
    A["active<br/>state: 76269b64…"] -->|"1 state"| S1["states / 76269b64… (S1)<br/>ontology: 1.0.0<br/>11 members"]
    S1 -->|"3 parent"| S0["states / eaaf2075… (S0)<br/>parent: null<br/>9 members"]
    S0 -->|"2 ontology"| O["ontologies / 1.0.0"]
    S1 -->|"2 ontology"| O
    S0 -->|"4 members"| SH
    S1 -->|"4 members"| SH
    S1 -->|"4 members"| NEW
    subgraph SH["9 shared revisions, written once by S0"]
        G["49ab2a35… entity<br/>logical: galaxium"]
        REST["4e11aa98… lunar-excursions<br/>34b66990… moon<br/>…and 6 more"]
    end
    subgraph NEW["2 new revisions, written by S1"]
        F["64b3d5ab… relationship OFFERS<br/>source: galaxium<br/>target: lunar-photography-tours"]
        P["25050f6e… entity<br/>logical: lunar-photography-tours"]
    end
    F -.->|"5 source"| G
    F -.->|"5 target"| P
```

*Solid arrows are stored IDs (links 1–4); dotted arrows are matches computed at
query time (link 5). The new OFFERS fact reaches `galaxium` in the shared set,
because link 5 matches a logical ID, not a document. S0's `members` do not list
the two new revisions, so a query on S0 can never reach them.*

### Code models you need for graph behavior

To get graph behavior from a document store, the application must supply what a
graph database would otherwise provide. This project splits that work as follows:

| Graph capability | Code model | Where |
| --- | --- | --- |
| Ontology rules (types, properties, endpoints, dependencies) | `validate_ontology()`, `validate()`, `ValidationError` | [model.py](../code/applications/common/model.py) |
| Stable identity and versions | `canonical_json()`, `content_revision()`, `Manifest` (state, parent, ontology, content, local schemas, members) | [model.py](../code/applications/common/model.py) |
| A complete, immutable graph state | `Snapshot` (manifest plus canonical ontology and data), `Snapshot.build()` | [model.py](../code/applications/common/model.py) |
| Change planning and no-op detection | `ChangePlan`, `plan_change()` | [model.py](../code/applications/common/model.py) |
| Compatible ontology evolution | `compatibility_report()`, `patch_report()` | [model.py](../code/applications/common/model.py) |
| Allowed traversals | `resolve_query()`, query catalog | [queries.py](../code/applications/common/queries.py), [queries.json](../data/queries.json) |
| Breaking changes | `impact()`, `plan_migration()`, `verify_request()`, `prepare_application()` | [migration.py](../code/applications/common/migration.py), [migration_application.py](../code/applications/common/migration_application.py) |
| Store contract and errors | `Adapter` protocol, `StaleParent`, `UnknownState`, `ReviewedMigration` (the reviewed request that `migrate()` accepts) | [adapter.py](../code/applications/common/adapter.py) |
| Documents, transactions and traversal | `MongoDBAdapter`: `initialize()` (validators, indexes), `commit()`, `_snapshot()`, `query()` | [mongodb/adapter.py](../code/applications/mongodb/adapter.py) |

The MongoDB-specific part is small, because the shared models do the semantic
work. `MongoDBAdapter` needs five mechanisms:

1. **Document shapes.** `$jsonSchema` validators fix the physical fields of the
   four collections. They cannot express ontology rules, so `validate()` runs
   again inside every commit.
2. **Edges as documents.** Each relationship revision stores `source` and
   `target` logical IDs; a `(kind, logical)` index supports lookups.
3. **State membership.** A state's `members` array is the complete graph of that
   state. Every query restricts its joins to those IDs, which is how historical
   states stay readable.
4. **Atomic commits.** A replica-set transaction writes ontology, revisions,
   state and active pointer together; incrementing `active.lock` makes concurrent
   writers conflict and retry against a fresh snapshot.
5. **Traversal.** Each hop of a query path becomes two `$lookup` stages: one to
   find matching relationship documents, one to fetch the target entity. Rows are
   not deduplicated, so two paths to Moon return two rows.

The [Neo4j adapter](../code/applications/neo4j/adapter.py) uses the same shared
models. There, entities are labelled nodes, relationships are native edges typed by
the ontology, and traversal is a typed Cypher path. Validation and versioning are
still done by the same Python code. The next
section shows that side in the same format.

## How the same graph becomes Neo4j nodes and edges

Neo4j is a graph database, but it does **not** read the ontology either. Neither
store has a configuration file that declares Company, Service, OFFERS or VISITS.
In both, the graph is defined in the same three places: the shared ontology JSON
(meaning), the adapter (physical shape), and the shared Python model (validation).
What differs is how much of the ontology the physical shape shows: in Neo4j the
type names become labels and relationship types, so the stored graph looks like
the catalogue.

### Where each store defines the graph

| What is defined | Neo4j | MongoDB |
| --- | --- | --- |
| Entity and relationship types, properties, endpoints, dependencies | [data/ontologies/*.json](../data/ontologies/), checked by `validate()` in [model.py](../code/applications/common/model.py) | Same file, same function |
| Nodes and edges of a state | [data/states/*.json](../data/states/) | Same file |
| Allowed traversals | [data/queries.json](../data/queries.json), checked by `resolve_query()` | Same file, same function |
| Database server | `neo4j` service in [compose.yaml](../code/automations/compose.yaml): image, auth, memory, ports, volume. No `neo4j.conf` is mounted; settings are `NEO4J_*` environment variables | `mongodb` service in the same file, plus [mongo-entrypoint.sh](../code/automations/mongo-entrypoint.sh) and [mongo-health.js](../code/automations/mongo-health.js) for the replica set |
| Physical schema | Five uniqueness constraints created by `Neo4jAdapter.initialize()`. Labels (`:Company` …) and relationship types (`OFFERS` …) need no declaration; they exist once written | Four `$jsonSchema` validators and three indexes created by `MongoDBAdapter.initialize()` |
| How nodes and edges are written | Cypher `MERGE`/`CREATE` in `Neo4jAdapter._commit()` | `update_one`/`insert_one` in `MongoDBAdapter._commit()` |
| Driver pin | `neo4j==6.4.0` in [requirements-neo4j.txt](../code/requirements-neo4j.txt) | `pymongo==4.20.2` in [requirements-mongodb.txt](../code/requirements-mongodb.txt) |

### Definition: what is a node, an edge and a graph in Neo4j

The Neo4j adapter stores the catalogue as a **typed property graph**. Each entity
type of the ontology becomes a node label, and each relationship type becomes a
Neo4j relationship type. Properties are native Neo4j properties. History is added around that graph with state membership.

| Graph concept | Neo4j realization | Written by | Read by |
| --- | --- | --- | --- |
| **Node** (entity) | One node per entity revision, labelled `:Entity` plus its ontology type, e.g. `(:Entity:Destination {id: "moon", name: "Moon", _revision: "34b66990…"})`. Domain properties are native properties; `_revision` is the exact revision hash. Created once and shared by every state that contains it | `Neo4jAdapter._commit()` | `_snapshot()`, `_query()` |
| **Edge** (relationship, fact) | A native relationship whose type is the ontology relationship type, e.g. `-[:VISITS {id, confirmed: true, _owners, _revision, _state}]->`, from the source entity revision to the target entity revision | `Neo4jAdapter._commit()` | `_snapshot()`, `_query()` walks the typed path |
| **Ownership** | A `:Source {id}` node per source, with `(:Source)-[:MENTIONS]->(:Entity)` to every entity revision it owns. Fact owners are the `_owners` list on the relationship | `Neo4jAdapter._commit()` | `_snapshot()` |
| **Graph** (one saved state) | A `:State` node with `[:MEMBER]` to every entity revision, `[:HAS_SOURCE]` to its sources, `[:PREVIOUS]` to its parent state, plus the fact relationships whose `_state` equals its `id` | `Neo4jAdapter._commit()` | Every read starts at `(:State {id})` |
| **Schema** (type graph) | An `:Ontology` node, `version` and full definition in `json`, linked by `(:State)-[:USES]->(:Ontology)` | `Neo4jAdapter._commit()` | `_snapshot()` → `validate()`, `resolve_query()` |
| **Current graph** | Singleton `(:Active {id: "active"})`, property `state` = ID of the live `:State` | `Neo4jAdapter._commit()` | `active_state`, `plan_change()` |

Property names starting with `_` and the name `id` are reserved for this
bookkeeping. Neo4j cannot store a null property, so a declared property that is
explicitly `null` is listed in `_nulls`; an absent property is neither stored nor
listed. Exports are rebuilt from these native values, and `_snapshot()` recomputes
every revision hash from them, so a lossy round trip fails instead of producing an
export.

The same five links as in [How the documents are connected](#how-the-documents-are-connected),
numbered the same way. Links 2 to 5 are stored Neo4j relationships; link 1 is an ID
value held in a property, as in MongoDB:

```mermaid
erDiagram
    Active |o--o| State : "1 state = id"
    State |o--o| State : "3 PREVIOUS edge"
    State }o--|| Ontology : "2 USES edge"
    State }|--|{ Entity : "4 MEMBER edges"
    State }|--|{ Source : "HAS_SOURCE edges"
    Source }|--|{ Entity : "MENTIONS edges"
    Entity }o--o{ Entity : "5 typed fact edge"

    Active {
        string id PK "always active"
        string state FK "live state"
        int lock "write counter"
    }
    State {
        string id PK "state hash"
        string parent FK "previous state, absent for S0"
        string manifest
        string compatibility "report JSON or null"
    }
    Ontology {
        string version PK "e.g. 1.0.0"
        string revision "definition hash"
        string json "types and rules"
    }
    Source {
        string id PK "e.g. lunar-itinerary"
    }
    Entity {
        string _revision PK "content hash"
        string id "entity ID, e.g. moon"
        string name "native property"
        array _nulls "explicit nulls, if any"
    }
```

*An `Entity` node also carries its ontology type as a second label
(`:Entity:Destination`). The typed fact edge (`OFFERS`, `VISITS`, `REQUIRES`,
`TRAVELS_TO`) carries `id`, its properties (`confirmed`), `_owners`, `_revision`
and `_state`.*

Compared with MongoDB, four things differ:

1. **The ontology's names are the database's names.** `Company`, `Service` and
   `Destination` are node labels; `OFFERS` and `VISITS` are relationship types;
   `name` and `confirmed` are native properties. Neo4j Browser therefore shows the
   catalogue as the graph it is. In MongoDB the type is a field value and the
   properties sit in a JSON string, with `name` copied out for queries.
2. **Edges are stored pointers.** A fact relationship physically connects two entity
   revision nodes; Cypher follows it without a join. In MongoDB the edge is matched
   by `source`/`target` values at query time.
3. **Edges belong to one state.** Every commit creates new fact relationships tagged
   with the new state ID in `_state`, even for an unchanged fact. Entity revision
   nodes are shared between states as in MongoDB, but the relationships are not.
4. **A new relationship type is a new relationship type.** `REQUIRES` (S3) and
   `TRAVELS_TO` (S4) appear as new Neo4j relationship types; nothing is declared
   beforehand, and older states keep their `VISITS` relationships. Because Cypher
   cannot take a relationship type as a parameter, `_query()` builds the typed path
   from the validated query catalog and quotes each type.

### Configuration and schema extracts

The `neo4j` service in [compose.yaml](../code/automations/compose.yaml) configures
the server only. Nothing in it refers to the ontology:

```yaml
neo4j:
  image: neo4j:5.26.0-community@sha256:5a015e53…
  ports:
    - "127.0.0.1:${NEO4J_BOLT_PORT:-17687}:7687"
    - "127.0.0.1:${NEO4J_HTTP_PORT:-17474}:7474"
  environment:
    NEO4J_AUTH: "neo4j/${NEO4J_PASSWORD:?Set NEO4J_PASSWORD}"
    # Advertise the host-side Bolt port so Neo4j Browser's default connect URL works.
    NEO4J_server_bolt_advertised__address: "localhost:${NEO4J_BOLT_PORT:-17687}"
    NEO4J_server_memory_heap_initial__size: 256m
    NEO4J_server_memory_heap_max__size: 512m
    NEO4J_server_memory_pagecache_size: 256m
  volumes:
    - neo4j-data:/data
```

The whole physical schema is the Cypher that `Neo4jAdapter.initialize()` runs
(written out for each of its five loop values):

```cypher
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Active)   REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:State)    REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Ontology) REQUIRE n.version IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Source)   REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT IF NOT EXISTS FOR (n:Entity)   REQUIRE n._revision IS UNIQUE;
MERGE (:Active {id: 'active'});
```

*Neo4j Community has no property-type or required-property constraints, so these
five uniqueness rules are all the database itself enforces. Labels such as
`:Destination` and relationship types such as `VISITS` exist once written; Neo4j
does not check them against the ontology. MongoDB's validators additionally fix
field names and BSON types. Neither checks the ontology.*

### The same VISITS edge in Neo4j

The input is the [example edge](#the-example-edge-in-the-input-file) from `S0.json`. `Neo4jAdapter._commit()`
turns the edge *Lunar Excursions VISITS Moon* into the nodes and relationships below.
Property maps are shown as JSON; hashes are shortened with `…` and identical to
the MongoDB `_id` values.

**Nodes** (6 of the 10 S0 nodes: Active, State, Ontology, one of 2 Sources and 2 of
5 Entities):

```json
[
  {"labels": ["Active"],   "properties": {"id": "active", "state": "eaaf20756319…", "lock": 1}},
  {"labels": ["State"],    "properties": {"id": "eaaf20756319…", "manifest": "…", "compatibility": "null"}},
  {"labels": ["Ontology"], "properties": {"version": "1.0.0", "revision": "f25dad0b68f6…", "json": "{…}"}},
  {"labels": ["Source"],   "properties": {"id": "lunar-itinerary"}},
  {"labels": ["Entity", "Service"],     "properties": {"id": "lunar-excursions", "name": "Lunar Excursions", "_revision": "4e11aa988474…"}},
  {"labels": ["Entity", "Destination"], "properties": {"id": "moon", "name": "Moon", "_revision": "34b6699095a2…"}}
]
```

*The `:State` node has no `parent` property for S0: Neo4j does not store null
properties, so `parent: null` from the `CREATE` leaves it absent. MongoDB stores
`"parent": null`.*

**Relationships** for this part of S0 (endpoints written as `label(key)`):

```text
(:State eaaf2075…)-[:USES]->(:Ontology 1.0.0)
(:State eaaf2075…)-[:HAS_SOURCE]->(:Source lunar-itinerary)
(:State eaaf2075…)-[:MEMBER]->(:Entity:Service lunar-excursions)
(:State eaaf2075…)-[:MEMBER]->(:Entity:Destination moon)
(:Source lunar-itinerary)-[:MENTIONS]->(:Entity:Service lunar-excursions)
(:Source lunar-itinerary)-[:MENTIONS]->(:Entity:Destination moon)
(:Entity:Service lunar-excursions)-[:VISITS {id: "lunar-itinerary:lunar-excursions:VISITS:moon",
    confirmed: true, _owners: ["lunar-itinerary"], _revision: "a1edf1e2…", _state: "eaaf2075…"}]->(:Entity:Destination moon)
```

*S0 has 10 nodes (Active, State, Ontology, 2 Sources, 5 Entities) and 18
relationships: 1 `USES`, 2 `HAS_SOURCE`, 5 `MEMBER`, 6 `MENTIONS`, 3 `OFFERS` and 1
`VISITS`. `Active` has no edge; its `state` property names the live state, as in
MongoDB.*

**How to read it, compared with MongoDB.**

| Input field in `S0.json` | Neo4j | MongoDB |
| --- | --- | --- |
| entity `id` | `:Entity.id` | `revisions.logical` |
| entity `type` | the second node label, e.g. `:Destination` | `revisions.type` |
| relationship `type` | the relationship type, e.g. `VISITS` | `revisions.type` |
| `properties.name`, `properties.confirmed` | native properties on the node or relationship | `revisions.name` (copy) and inside `json` |
| relationship `source`, `target` | the start and end node of the relationship (entity revisions) | `revisions.source`, `revisions.target` (logical IDs) |
| entity `owners` | `(:Source)-[:MENTIONS]->` relationships | inside `json` |
| relationship `owners` | `_owners` list on the relationship | inside `json` |
| exact revision | `_revision` on the node or relationship | `revisions._id` |
| `sources` | `(:State)-[:HAS_SOURCE]->(:Source)` | `states.sources` |
| the set of all records | `[:MEMBER]` edges from the `:State` node, plus the relationships whose `_state` is the state ID | `states.members` array |

To walk the edge:

1. Read `Active.state` and match `(:State {id})`.
2. Follow `MEMBER` to the entity with `id: "lunar-excursions"`.
3. Follow a `VISITS` relationship whose `_state` is this state.
4. Arrive at the `moon` entity, which must also be a `MEMBER`.

That is one hop of the Cypher query in
[Lab 0](labs/00-ontology-representation.md#3-what-the-stores-hold-and-answer).

### One node or many?

One node per entity revision, source, state, ontology version and the pointer; one
relationship per link. Counted on the `graph-model01` stores after each commit:

| | After S0 | After S1 | After S2 | After S3 | After S4 |
| --- | --- | --- | --- | --- | --- |
| `Entity` nodes | 5 | 6 | 6 | 8 | 8 |
| `State` / `Ontology` / `Source` nodes | 1 / 1 / 2 | 2 / 1 / 2 | 3 / 2 / 2 | 4 / 3 / 3 | 5 / 4 / 3 |
| `Active` node | 1 | 1 | 1 | 1 | 1 |
| **Nodes** | **10** | **12** | **14** | **19** | **21** |
| Fact relationships (`OFFERS`, `VISITS`, `REQUIRES`, `TRAVELS_TO`) | 4 | 9 | 14 | 20 | 26 |
| `MEMBER` | 5 | 11 | 17 | 24 | 31 |
| `MENTIONS` | 6 | 7 | 7 | 11 | 11 |
| `HAS_SOURCE` / `USES` / `PREVIOUS` | 2 / 1 / 0 | 4 / 2 / 1 | 6 / 3 / 2 | 9 / 4 / 3 | 12 / 5 / 4 |
| **Relationships** | **18** | **34** | **49** | **71** | **89** |

*Entity nodes grow only when an entity's content changes: S1 adds Lunar Photography
Tours; S2 and S4 add none; S3 adds Lunar Surface Safety and a new revision of Lunar
Excursions, whose owners changed. Fact relationships grow with every state, because
each state gets its own set; that is the price of keeping older states unchanged.
MongoDB stores each fact revision once and lists it in every state's `members`.*

### Code models you need for graph behavior in Neo4j

The shared models in the [table above](#code-models-you-need-for-graph-behavior) do
the semantic work here too. `Neo4jAdapter` needs five mechanisms:

1. **Ontology names as graph names.** `_commit()` writes each entity as
   `:Entity:<type>` and each fact as a relationship of its ontology type. Cypher
   cannot take a label or relationship type as a parameter, so `_name()` quotes the
   validated type name into the statement.
2. **Native properties without loss.** `_native()` stores domain properties as Neo4j
   properties and lists explicit nulls in `_nulls`; `_domain()` rebuilds them.
   `_snapshot()` recomputes every revision hash from the graph, so a lossy round
   trip fails.
3. **State membership.** `MEMBER` edges select a state's entity revisions; `_state` on
   each fact relationship selects its facts. Every query filters on both.
4. **Atomic commits.** One driver transaction writes ontology, state, sources,
   entities, facts and the active pointer; incrementing `Active.lock` first
   serializes concurrent writers.
5. **Traversal.** `_query()` builds one typed path, e.g.
   `(a)-[:OFFERS]->(:Entity)-[:VISITS]->(b)`. Rows are not deduplicated, so two paths
   to Moon return two rows.

## Four version dimensions

| Dimension | Example | Bound to |
| --- | --- | --- |
| Ontology version | 1.0.0, 1.0.1, 1.1.0, 2.0.0 | Semantic contract: types, properties, endpoints, rules |
| Local schema version | TRAVELS_TO 1.0.0 | One entity or relationship structure |
| Content revision | hash of canonical data | Entities, facts and ownership |
| Global state revision | hash of parent + ontology + content | One point in history |

They change independently, as the example states show:

| State | Ontology | Local schemas | Content revision | Global state revision |
| --- | --- | --- | --- | --- |
| S0 | 1.0.0 | 5 structures, each 1.0.0 | cf78c86e57d1 | eaaf20756319 |
| S1 | 1.0.0 | unchanged | 243a5ea7c7b3 (new) | 76269b640a4d |
| S2 | 1.0.1 (new) | unchanged | 243a5ea7c7b3 (same as S1) | 51b228edf552 |
| S3 | 1.1.0 (new) | Training, REQUIRES added, each 1.0.0 | 8f561fa604e6 (new) | a4023df969b0 |
| S4 | 2.0.0 (new) | TRAVELS_TO 1.0.0 replaces VISITS | b526edf35078 (new) | 480d64fb2a42 |

IDs show the first twelve characters. Every state gets a new global state
revision; S2 shows that this happens even when the content is identical. Full
values are in the [state table](labs/README.md#the-labs-and-states)
and [state-identities.json](../data/expected/state-identities.json).

## Shared model

Both adapters call the same Python package, `common`:
[model.py](../code/applications/common/model.py) (validation, hashing, snapshots,
compatibility), [queries.py](../code/applications/common/queries.py) (query
resolution), [migration.py](../code/applications/common/migration.py) (impact and
planning), [migration_application.py](../code/applications/common/migration_application.py)
(applying a reviewed plan) and [adapter.py](../code/applications/common/adapter.py)
(the store contract and its errors).

**Snapshots and identities.** A snapshot stores canonical JSON and a frozen manifest
with complete, immutable membership. Validation rejects unknown fields, so physical
metadata such as timestamps cannot affect content identity. Object keys and
unordered membership are sorted; property arrays and row multiplicity are kept.
Rows are compared as canonical strings, because Python treats `True == 1`. A state ID
hashes the parent, the full ontology definition and the content, so an ontology
version can never be rebound to a different definition. Canonicalization is a
project convention, not RFC 8785.

**Planning a change.** `plan_change` is pure and writes nothing. Identical ontology
plus content is a no-op that returns the current snapshot; the adapter still checks
the expected parent inside its transaction.

**Compatible changes (patch and minor).** `patch_report` allows only the next patch
number with an identical machine contract and validates every old fixture against
both definitions; changed descriptions still need a human review of their meaning.
`compatibility_report` allows only the next minor number, keeps every existing
definition and local schema exactly, and allows new dependencies only on new types.
Changing an existing property (even adding an optional one), changing endpoints,
rebinding local schemas or removing anything fails this deliberately conservative
rule. Both adapters recompute the classification inside the commit transaction and
store the report with the state; an ordinary commit rejects incompatible changes.

**Breaking changes (major).** `impact` lists the changed definitions, affected
records, owners, properties, endpoint schemas, dependencies and old query
references, without writing. Planning supports exactly the VISITS → TRAVELS_TO
rename and rejects the separate REQUIRES endpoint proposal. A plan ID hashes the
parent, source, target, transformation (rules plus the planner's bytes), impact,
query catalog, expected manifest and export. `verify_migration` recomputes the plan
from the persisted state and requires a project review record with human evidence;
missing, arbitrary or upstream approval strings never authorize a migration.
`migrate` uses the same locked transaction as a commit: it re-resolves the review,
recomputes the plan, validates the result and writes ontology, revisions,
membership, report and pointer atomically. An identical replay returns the existing
state; a changed result, wrong parent or revoked review is rejected. The reviewed
plan is described in [Lab 4](labs/04-major-ontology-change.md#the-reviewed-plan).

**Queries.** `resolve_query` reads the [query catalog](../data/queries.json) and
checks each step of a query path against the selected state's ontology. Query IDs
differ by design: `company_destinations` (OFFERS/VISITS) for S0–S3 and
`company_travel_destinations` (OFFERS/TRAVELS_TO) for S4. A query the ontology
cannot answer raises `UnsupportedQuery`.

## Workflows

### Commit a new state (Labs 0–3)

```mermaid
sequenceDiagram
    participant U as Runner
    participant A as Adapter
    participant DB as Database
    U->>U: shared model validates and hashes
    U->>A: commit(plan, parent)
    A->>DB: begin transaction
    A->>DB: take writer lock (active.lock + 1)
    A->>DB: active = parent?
    A->>A: rebuild active state, recompute plan
    A->>DB: write all records
    A->>DB: commit
    A-->>U: state ID
```

The lock increment on the active pointer serializes writers. The adapter then
rebuilds the active state from the database and recomputes the plan; a plan that
differs from the recomputed one is rejected. “Write all records” means the ontology,
the new revisions, the state with its complete membership, and the active pointer,
in one transaction. A wrong expected parent raises `StaleParent` and nothing is
written. Replaying a step whose state already exists returns the existing state ID.

### Apply a reviewed breaking change (Lab 4)

1. `plan` reads the persisted active state and computes the impact: changed
   definitions, affected facts, owners, dependencies and query references.
2. The plan is saved with a hash. A person records a review bound to that plan hash
   and to the expected parent state.
3. `commit --state S4` recomputes the plan inside the write transaction, checks the
   review, then writes the new ontology, the transformed fact revision, the full
   membership and the active pointer in one commit.

Any mismatch rejects the change. [Lab 4](labs/04-major-ontology-change.md#the-reviewed-plan)
holds the exact plan and approval used here.

### Read a historical state (Lab 5)

The caller names a state. The resolver loads **that state's** ontology and rejects
queries it does not define. The adapter filters every node, edge or join to that
state's members. Reads never move the active pointer.

## Runtime

| Component | Pinned version | License |
| --- | --- | --- |
| Python | 3.14.2 (`.python-version`) | external runtime, not bundled |
| Neo4j server | `neo4j:5.26.0-community@sha256:5a015e53de1895e7eee1574ae0325cf8c4b89587222778108c594bdd45a474b5` | GPL-3.0, with separately licensed components |
| Neo4j driver | `neo4j==6.4.0`, `pytz==2026.6` ([requirements-neo4j.txt](../code/requirements-neo4j.txt)) | Apache-2.0 AND Python-2.0; MIT |
| MongoDB server | `mongo:8.0.17@sha256:9814652e33f0cf8b9fddea8b46dfc9d8e19b130dcfdd7b510ca58bb0d40c8b71` | SSPL-1.0 |
| MongoDB driver | `pymongo==4.20.2`, `dnspython==2.9.2` ([requirements-mongodb.txt](../code/requirements-mongodb.txt)) | Apache-2.0; ISC |

The drivers' official metadata lists Python 3.14 support, driver 6.x supports
Neo4j 5.x, and PyMongo 4.20 supports MongoDB 8.0. Both servers are fixed lab
baselines, not latest releases. No optional driver extras are installed. Details
and retained notices: [license inventory](licenses.md).

**Containers.** [compose.yaml](../code/automations/compose.yaml) defines both
services; [containers.sh](../code/automations/containers.sh) wraps Compose. All ports
bind to `127.0.0.1`. Each instance is its own Compose project with its own volumes;
`up`, `restart` and `stop` keep the volumes. `containers.sh reset MODE` deletes a
project's volumes; it is a separate, explicit action and not part of the labs.
Every instance, test and the browser UI use the two passwords from the ignored
`code/automations/.env`, read by
[local_env.py](../code/applications/common/local_env.py); a missing file or a
password shorter than 8 characters stops the run. `.env` never enters reports or
source hashes. Compose pulls images by digest, so a bare tag may not exist
locally; reports record image digests by inspecting the pinned `tag@digest`
reference read from `compose.yaml`.

**Browser UI, always available.** `learning-runner.py start` and `restart` call
[mongo-ui.sh](../code/automations/mongo-ui.sh) `up`, and `stop` calls `down`;
[run-regression.py](../code/automations/run-regression.py) calls `up` after its backend
step, so the UI is available in every lab. The script starts a
pinned mongo-express container from
[compose.mongo-ui.yaml](../code/automations/compose.mongo-ui.yaml) as a separate
Compose project (`…-INSTANCE-mongo-ui`). It joins the running instance's network
`…-INSTANCE_default`, connects to the `mongodb` service with the instance's
`MONGODB_PASSWORD` from `.env`, runs read-only with basic authentication, and publishes only
`127.0.0.1:48081+offset`. It has no volume; `mongo-ui.sh down` removes only the UI
container. Using the UI is optional: `compose.yaml` and the acceptance checks do
not depend on it. If the UI fails to start, the runner records this under `mongo_ui`
in its report (`run.json` in Lab 6) and prints a warning. The runner command itself
does not fail.

**MongoDB as a replica set.** Multi-document transactions need a replica set, so
MongoDB runs as the single-node set `rs0`
([mongo-entrypoint.sh](../code/automations/mongo-entrypoint.sh),
[mongo-health.js](../code/automations/mongo-health.js)). The member advertises
`localhost:PORT`, and the internal port equals the published port. That is why an
instance keeps its ports for its whole life, and why the adapter must run on the
host. A generated key file and SCRAM credentials protect the set. Neo4j needs no
replica set; an HTTP readiness check gates startup, and it is configured with a
512 MiB heap and a 256 MiB page cache.

**What each store enforces.**

| Concern | Neo4j (native) | MongoDB (native) | Shared application code |
| --- | --- | --- | --- |
| Identity | Uniqueness constraints on Active, State, Ontology version, Source and entity revision hash | Unique `_id` in all four collections, unique ontology revision and state parent | Canonical hashes; an ontology version binds one definition |
| Physical shape | None (Community has no type or required-property constraints) | Strict `$jsonSchema` validators: field names and BSON types | — |
| Ontology rules | — | — | Types, properties, endpoints, owners and dependencies, checked again inside every commit |
| Atomic commit | Driver transaction; a singleton lock serializes writers | Replica-set transaction with snapshot reads and majority writes; a write conflict on the singleton makes concurrent writers retry | Recheck the expected parent and revalidate the full candidate under the lock |
| History | — | — | Append-only writes and complete manifests |
| Queries | State-scoped path traversal | `$lookup` restricted to the state's members | Fixed catalog, canonical rows, unknown-state errors |

These guarantees hold through the adapters. A direct administrator write can bypass
them: both stores physically accept a semantically invalid record. An accepted no-op
may advance the internal lock counter; that counter is outside logical history.
No concurrent-writer stress test was run.

### Official database documentation

Each element and setting the project uses, where it is configured in this
repository, and the vendor documentation that describes it. Links point to the
documentation for the pinned versions: Neo4j 5.x and MongoDB 8.0.

**MongoDB 8.0**

| Element or setting | Where it is configured here | Official documentation |
| --- | --- | --- |
| Documents and the `_id` primary key | Every record in [adapter.py](../code/applications/mongodb/adapter.py) | [Documents](https://www.mongodb.com/docs/v8.0/core/document/), [`_id` field](https://www.mongodb.com/docs/v8.0/core/document/#the-_id-field) |
| Collections `active`, `states`, `ontologies`, `revisions` | `create_collection` in `MongoDBAdapter.initialize()` | [Databases and collections](https://www.mongodb.com/docs/v8.0/core/databases-and-collections/) |
| Links as ID values (references) | `states.parent`, `states.ontology`, `states.members[]`, `source`/`target` | [Model one-to-many relationships with document references](https://www.mongodb.com/docs/v8.0/tutorial/model-referenced-one-to-many-relationships-between-documents/), [data modeling](https://www.mongodb.com/docs/v8.0/data-modeling/) |
| Strict field validators | `$jsonSchema` validator, applied with `create_collection` or `collMod` | [Schema validation](https://www.mongodb.com/docs/v8.0/core/schema-validation/), [specify JSON Schema validation](https://www.mongodb.com/docs/v8.0/core/schema-validation/specify-json-schema/), [`$jsonSchema`](https://www.mongodb.com/docs/v8.0/reference/operator/query/jsonSchema/), [`collMod`](https://www.mongodb.com/docs/v8.0/reference/command/collMod/) |
| Unique ontology revision and state parent | `create_index(..., unique=True)` | [Unique indexes](https://www.mongodb.com/docs/v8.0/core/index-unique/) |
| Following an edge | `$lookup` and `$unwind` stages in `_query()` | [`$lookup`](https://www.mongodb.com/docs/v8.0/reference/operator/aggregation/lookup/), [`$unwind`](https://www.mongodb.com/docs/v8.0/reference/operator/aggregation/unwind/) |
| Multi-document transaction | `with_transaction` with `ReadConcern('snapshot')` and `WriteConcern('majority')` | [Transactions](https://www.mongodb.com/docs/v8.0/core/transactions/), [read concern `"snapshot"`](https://www.mongodb.com/docs/v8.0/reference/read-concern-snapshot/), [write concern](https://www.mongodb.com/docs/v8.0/reference/write-concern/), [PyMongo transactions](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/crud/transactions/) |
| Single-node replica set `rs0` | `--replSet rs0` in [mongo-entrypoint.sh](../code/automations/mongo-entrypoint.sh), `replSetInitiate` in [mongo-health.js](../code/automations/mongo-health.js) | [Replication](https://www.mongodb.com/docs/v8.0/replication/), [convert a standalone to a replica set](https://www.mongodb.com/docs/v8.0/tutorial/convert-standalone-to-replica-set/), [`replSetInitiate`](https://www.mongodb.com/docs/v8.0/reference/command/replSetInitiate/) |
| Key file and user credentials | `--keyFile` in [mongo-entrypoint.sh](../code/automations/mongo-entrypoint.sh), `MONGO_INITDB_ROOT_*` in [compose.yaml](../code/automations/compose.yaml) | [Deploy a replica set with key file authentication](https://www.mongodb.com/docs/v8.0/tutorial/deploy-replica-set-with-keyfile-access-control/), [`mongo` image](https://hub.docker.com/_/mongo) |

**Neo4j 5.x**

| Element or setting | Where it is configured here | Official documentation |
| --- | --- | --- |
| Nodes, labels, properties, relationships | `:Active`, `:State`, `:Ontology`, `:Source`, `:Entity:<type>`; `USES`, `MEMBER`, `HAS_SOURCE`, `PREVIOUS`, `MENTIONS` and one relationship type per ontology relationship type in [adapter.py](../code/applications/neo4j/adapter.py) | [Graph database concepts](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/), [property, structural and constructed values](https://neo4j.com/docs/cypher-manual/5/values-and-types/property-structural-constructed/) |
| Uniqueness constraints | `CREATE CONSTRAINT ... IS UNIQUE` in `Neo4jAdapter.initialize()` | [Constraints](https://neo4j.com/docs/cypher-manual/5/constraints/), [create constraints](https://neo4j.com/docs/cypher-manual/5/constraints/create-constraints/) |
| No type or existence constraints | Not used: Community Edition | [Constraints](https://neo4j.com/docs/cypher-manual/5/constraints/) (marked Enterprise Edition) |
| Writing nodes and edges | `CREATE`, `MERGE`, `SET` in `_commit()` | [`CREATE`](https://neo4j.com/docs/cypher-manual/5/clauses/create/), [`MERGE`](https://neo4j.com/docs/cypher-manual/5/clauses/merge/), [`SET`](https://neo4j.com/docs/cypher-manual/5/clauses/set/) |
| Following edges | A typed path such as `MATCH p=(a)-[:OFFERS]->(:Entity)-[:VISITS]->(b)` with a `_state` filter and an `EXISTS { }` membership check in `_query()` | [`MATCH`](https://neo4j.com/docs/cypher-manual/5/clauses/match/), [fixed-length patterns](https://neo4j.com/docs/cypher-manual/5/patterns/fixed-length-paths/), [`EXISTS` subqueries](https://neo4j.com/docs/cypher-manual/5/subqueries/existential/) |
| Transactions | `execute_write` and `execute_read` in [adapter.py](../code/applications/neo4j/adapter.py) | [Python driver: run transactions](https://neo4j.com/docs/python-manual/current/transactions/) |
| Container, authentication and memory | `NEO4J_AUTH` and `NEO4J_server_memory_*` in [compose.yaml](../code/automations/compose.yaml); `__` stands for `_` and `_` for `.` in setting names | [Neo4j in Docker](https://neo4j.com/docs/operations-manual/5/docker/), [Docker configuration](https://neo4j.com/docs/operations-manual/5/docker/configuration/), [memory configuration](https://neo4j.com/docs/operations-manual/5/performance/memory-configuration/), [`neo4j` image](https://hub.docker.com/_/neo4j) |

## Working with the code

| You want to… | Change | Check with |
| --- | --- | --- |
| Change validation or hashing rules | [model.py](../code/applications/common/model.py) | [test_common.py](../code/tests/test_common.py) |
| Add or change a query | [data/queries.json](../data/queries.json), then the expected rows in `data/expected/S*-queries.json` | Offline tests, then the parity suite |
| Add an ontology version or state | `data/ontologies/`, `data/states/`, `data/expected/` (see [fixtures](../data/README.md)) | Offline tests, then the learning runner |
| Change impact analysis or migration planning | [migration.py](../code/applications/common/migration.py) | [test_migration.py](../code/tests/test_migration.py) |
| Change how a reviewed migration is applied | [migration_application.py](../code/applications/common/migration_application.py) | [test_migration_application.py](../code/tests/test_migration_application.py), [migration_acceptance.py](../code/tests/migration_acceptance.py) |
| Change Neo4j storage or Cypher | [neo4j/adapter.py](../code/applications/neo4j/adapter.py) | Parity suite |
| Change MongoDB storage or aggregation | [mongodb/adapter.py](../code/applications/mongodb/adapter.py) | Parity suite |
| Add a third backend | Implement the [adapter contract](../code/applications/common/adapter.py) | Reuse the parity suite and its oracles |
| Change containers or ports | [compose.yaml](../code/automations/compose.yaml), [containers.sh](../code/automations/containers.sh) | Lab 0 `start` |
| Change the MongoDB browser UI | [compose.mongo-ui.yaml](../code/automations/compose.mongo-ui.yaml), [mongo-ui.sh](../code/automations/mongo-ui.sh) | `mongo-ui.sh up`, then open the page (Lab 0) |

Keep both adapters thin: a rule about meaning belongs in the shared model, not in
Cypher or an aggregation pipeline.

**Trace one question:** “Which destinations can Galaxium Travels reach?” in S3.

1. The runner calls `inspect --state S3 --query company_destinations`.
2. [`resolve_query`](../code/applications/common/queries.py) loads S3's ontology
   (1.1.0) and checks that the path OFFERS → VISITS exists. In S4 this raises
   `UnsupportedQuery`.
3. The adapter runs a state-scoped query. Neo4j matches the typed path
   `-[:OFFERS]->()-[:VISITS]->` whose relationships carry `_state = S3` and whose
   nodes are S3 members. MongoDB starts from the
   S3 document and does one fact join and one endpoint join per hop.
4. [`canonical_rows`](../code/applications/common/model.py) sorts the rows, keeping
   types and duplicates.
5. Tests compare the rows with `data/expected/S3-queries.json` and with the other store.

**Tests.** Offline results never count as backend acceptance.

| Kind | What it proves | Command |
| --- | --- | --- |
| Offline | Shared model, planning and runner logic, no database | `.venv/bin/python code/automations/check_offline.py` |
| Docs and evidence | Links, code syntax, lab structure, fixture/manifest consistency, recorded source hashes | `.venv/bin/python code/automations/check-learning-docs.py data/evaluation/result/my-docs-check.json` |
| Real backend | Persisted data and native queries in containers | `./code/automations/test-parity.sh`, the learning runner, or the full regression in [Lab 6](labs/06-regression-and-comparison.md) |

When you add a feature, add its rejection case too. Each lab's section 6 lists the
cases that must fail.

## Design choices

These are engineering choices made with AI assistance. The project owner approved
them; the implementation details of the typed Neo4j model still await review
([provenance](../agentic-ide-provenance/PROVENANCE.md#reviews-and-approvals)).

| Topic | Alternatives considered | Choice and rationale |
| --- | --- | --- |
| Core | Keep the full GraphRAG stack; a deterministic Python core | Reuse the validation and scenario concepts; keep AI retrieval outside the checks. Store-specific queries stay visible for comparison. |
| History | Full independent snapshots; append-only revisions with full state manifests; event replay | Immutable record revisions and complete manifests make membership explicit and reconstruction direct, without replay order. Full manifests cost space. |
| Neo4j model | Current-only graph plus archive; generic revision nodes holding JSON with untyped `FACT` edges; typed property graph with state membership | Typed property graph: entity types as labels, relationship types as Neo4j relationship types, native properties, sources linked by `MENTIONS`, states linked by `PREVIOUS`; per-state fact relationships keep history immutable. Chosen by the author after the generic revision model (used in the earlier `final01` run) hid the catalogue graph in Neo4j Browser. Costs: reserved property names (`id`, `_…`), an explicit null list, and Cypher built from validated type names. |
| MongoDB model | Whole state in one document; separate revisions and manifests | Collections for ontologies, revisions, states and the active pointer, with validators and a single-node replica set. Proposed by the AI assistant, not chosen by the author; the project tests that it works, not that it is the best design ([scope](#scope-of-the-mongodb-design)). |
| Commit | Best-effort staged writes; one transactional commit | Validate first, then write revisions, membership, ontology and active pointer atomically with an expected-parent check. |
| Version policy | Keep upstream numeric IDs; semantic versions with a source mapping | Upstream v1 → 1.0.0; compatible patch 1.0.1; additive v2 → 1.1.0; reviewed breaking change → 2.0.0. Local schema versions evolve independently. |

## Decision guide

Both designs passed the same semantic checks, so the choice depends on context. The
scenario measured no performance, so treat these as starting points for your own
tests.

| If your situation looks like… | Consider | Because, in this experiment… |
| --- | --- | --- |
| Questions are mostly multi-hop paths over named relationships | Neo4j | Paths were one typed pattern per query, `-[:OFFERS]->()-[:VISITS]->` |
| The application already thinks in documents and revisions | MongoDB | History was rebuilt from member lists and joins |
| You need strict physical shape validation at the store | MongoDB | `$jsonSchema` validators rejected wrong shapes |
| Developers or reviewers want to see the stored graph as the domain graph | Neo4j | Labels, relationship types and native properties showed the catalogue directly in Neo4j Browser |
| Developers must read and review traversal logic | Neo4j | Cypher paths read closer to the question |
| You need ontology rules enforced | Either, plus an application layer | Neither store enforced the full ontology natively |
| You need exact history and safe migration | Either, plus the policies above | Both succeeded only with explicit membership and reviewed atomic commits |

Validate with representative data volumes, query mixes and operations before
deciding. See [where the two stores differ](key-learnings.md#where-the-two-stores-differ).

## Boundaries and non-goals

- No distributed transaction across the two stores; each commits independently.
- No large-scale benchmark, no production availability design.
- No LLM, embeddings or answer generation; for that layer see the
  [GraphRAG ontology evolution example](https://github.com/thomassuedbroecker/graphrag-ontology-evolution-example).
- The review registry is trusted project material, not cryptographic authentication.
- Containers listen on local ports only; credentials stay in the ignored
  `code/automations/.env` file.
