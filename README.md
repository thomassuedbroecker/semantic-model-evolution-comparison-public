# Neo4j vs. MongoDB: evolving a semantic model

**Hands-on labs that compare how a graph database and a document database store an
ontology, change it safely, and answer questions about its past.**

Knowledge graphs, GraphRAG pipelines and AI agents depend on a semantic model: the
types, relationships and rules that give data its meaning. That model changes over
time. This project follows one small, fictional company, Galaxium Travels, through
five saved states in **Neo4j** and **MongoDB**. Both stores receive the same inputs
and must pass the same checks.

The result in one sentence: **both stores reproduced the same answers for every
state; what differed was how they stored the data, how they followed relationships,
and how they ran transactions. Neither is a universal winner.**

**About this project.** This is my own experiment, built with the help of AI
assistants. It extends my post
[From knowledge discovery to knowledge governance: what I learned about maintaining GraphRAG](https://suedbroecker.net/2026/11/14/from-knowledge-discovery-to-knowledge-governance-what-i-learned-about-maintaining-graphrag/)
and its companion
[GraphRAG ontology evolution example](https://github.com/thomassuedbroecker/graphrag-ontology-evolution-example).
[How this project was built](agentic-ide-provenance/PROVENANCE.md) shows how I used
AI along the way, a lightweight form of the transparency I argue for in
[From idea to responsibility: why AI coding needs engineering provenance](https://suedbroecker.net/2026/08/12/from-idea-to-responsibility-why-ai-coding-needs-engineering-provenance/).
What I take away from it is in [my conclusion](docs/key-learnings.md#authors-conclusion).
The labs say “we” to walk you through the steps.

**What this project shows, and what it does not.** The question is *whether* a
versioned semantic graph can be represented, evolved and reconstructed in each
store, not *which representation is best*. In particular, the MongoDB graph design
(separate revision documents, full state manifests, application-side traversal) is
one possible approach. It was proposed by the AI coding assistant during
development, not chosen by the author, and it is not claimed to be the most
effective one. The labs show that it works and how much code it needs; other
MongoDB designs were not built or measured. See
[Scope of the MongoDB design](docs/architecture.md#scope-of-the-mongodb-design).

Everything runs locally in containers. There are no hosted AI services, embeddings or
API keys. The companion GraphRAG example explores *answering* with an LLM over an evolving graph; this one
looks at the *storage and versioning* layer underneath.

**On this page:** [Where to start](#where-to-start) ·
[All documentation](#all-documentation) ·
[The story](#the-story-in-one-picture) ·
[How each store holds the graph](#how-each-store-holds-the-graph) ·
[Key learnings](#key-learnings) · [Quick start](#quick-start) ·
[Limitations](#limitations) · [Project layout](#project-layout)

## Where to start

| Document | What it gives you |
| --- | --- |
| [Labs](docs/labs/README.md) | Setup, then seven hands-on labs from an empty database to a reviewed breaking change and historical reads |
| [Architecture](docs/architecture.md) | The shared model, how each store holds the graph, runtime, design choices and a decision guide |
| [Key learnings](docs/key-learnings.md) | The takeaways, with evidence, misconceptions and short explanations to present |
| [Evidence](data/evaluation/README.md) | Every recorded run behind the results, its raw files and open review items |

Hands-on learners start with [Lab 0](docs/labs/00-ontology-representation.md);
architects with the [architecture](docs/architecture.md); presenters with the
[30-second and 3-minute explanations](docs/key-learnings.md#explain-it-in-30-seconds-or-3-minutes).
You need basic Python, JSON and shell skills, and Docker with Compose.

## All documentation

This page is the central navigation. Every Markdown file in the repository is
listed here; [check-learning-docs.py](code/automations/check-learning-docs.py)
fails if one is missing.

| Area | Document | Content |
| --- | --- | --- |
| Labs | [Labs overview and setup](docs/labs/README.md) | Prepare your machine, what runs locally, how the labs fit together |
| Labs | [Lab 0: Ontology representation](docs/labs/00-ontology-representation.md) | Load the company, its services and the Moon as S0 |
| Labs | [Lab 1: Content evolution](docs/labs/01-content-evolution.md) | Add a service without changing the ontology (S1) |
| Labs | [Lab 2: Ontology patch](docs/labs/02-ontology-patch.md) | Reword a definition, data unchanged (S2) |
| Labs | [Lab 3: Minor ontology change](docs/labs/03-minor-ontology-change.md) | Add training vocabulary and a required course (S3) |
| Labs | [Lab 4: Major ontology change](docs/labs/04-major-ontology-change.md) | Rename VISITS to TRAVELS_TO after a reviewed plan (S4) |
| Labs | [Lab 5: Historical state reconstruction](docs/labs/05-historical-state-reconstruction.md) | Read S0–S4, each with its own ontology |
| Labs | [Lab 6: Regression and comparison](docs/labs/06-regression-and-comparison.md) | Rebuild all states in fresh databases and compare the stores |
| Architecture | [Architecture](docs/architecture.md) | Shared model, storage in each store, runtime, design choices, decision guide |
| Learnings | [Key learnings](docs/key-learnings.md) | Takeaways with evidence, misconceptions and short explanations |
| Evidence | [Evidence index](data/evaluation/README.md) | Recorded runs, raw reports and open review items |
| Data | [Fixtures and expected outputs](data/README.md) | Ontologies, states, queries and independent expected results |
| Review | [Human application approval](docs/migrations/reviews/user-approval.md) | The human approval bound to the reviewed major migration plan |
| Licensing | [Licensing and source provenance](docs/licenses.md) | License inventory for dependencies and adapted material |
| Licensing | [MongoDB third-party dependencies](third_party/mongodb-8.0.17/README.third_party.md) | Upstream notice shipped with the pinned MongoDB image (generated, unmodified) |
| Licensing | [mongo-express license](third_party/mongo-express-1.0.2/LICENSE.md) | MIT license of the optional MongoDB browser UI image (unmodified) |
| Provenance | [How this project was built](agentic-ide-provenance/PROVENANCE.md) | Kind of AI assistance, human approvals and open review items |
| Contributing | [Agent instructions](AGENTS.md) | Rules for coding assistants working in this repository |

## The story in one picture

Galaxium Travels sells space trips. Its catalogue is stored in both databases and
changes five times. Each change is saved as a new **state** (S0–S4): an
unchangeable snapshot of the whole catalogue together with the ontology version
that defines its vocabulary.

```mermaid
flowchart TD
    E["S-empty<br/>empty databases"]
    S0["S0 · original catalogue<br/>3 services; Lunar Excursions VISITS Moon<br/>ontology 1.0.0"]
    S1["S1 · photography added<br/>4 services<br/>ontology 1.0.0, unchanged"]
    S2["S2 · VISITS wording clarified<br/>same data as S1<br/>ontology 1.0.1"]
    S3["S3 · safety training added<br/>Lunar Excursions REQUIRES Lunar Surface Safety<br/>ontology 1.1.0"]
    S4["S4 · journey renamed<br/>Lunar Excursions TRAVELS_TO Moon<br/>ontology 2.0.0"]
    E -->|"Lab 0 · starts from: empty databases<br/>change: load the company,<br/>3 services and the Moon"| S0
    S0 -->|"Lab 1 · starts from: S0, 3 services<br/>change: add the service<br/>Lunar Photography Tours"| S1
    S1 -->|"Lab 2 · starts from: S1, ontology 1.0.0<br/>change: reword the VISITS<br/>description, data unchanged"| S2
    S2 -->|"Lab 3 · starts from: S2, no training vocabulary<br/>change: add a mandatory safety<br/>course for Lunar Excursions"| S3
    S3 -->|"Lab 4 · starts from: S3, Lunar Excursions VISITS Moon<br/>change: rename VISITS to TRAVELS_TO<br/>after a reviewed plan"| S4
```

| Lab | Starting point | What happens | Result | What stays the same |
| --- | --- | --- | --- | --- |
| [0](docs/labs/00-ontology-representation.md) | **S-empty:** both databases empty, nothing saved | Load Galaxium Travels, its 3 services and the Moon, with ontology 1.0.0 | **S0**: 5 entities, 4 facts | — |
| [1](docs/labs/01-content-evolution.md) | **S0:** 3 services; Lunar Excursions VISITS Moon; ontology 1.0.0 | Add the service Lunar Photography Tours, offered by Galaxium Travels | **S1**: 4 services | Ontology 1.0.0; Moon answer; S0 still readable |
| [2](docs/labs/02-ontology-patch.md) | **S1:** 4 services; VISITS described as “service visits destination”; ontology 1.0.0 | Reword the VISITS description: the itinerary includes the destination, no permanent presence | **S2**: ontology 1.0.1 | All data and query answers |
| [3](docs/labs/03-minor-ontology-change.md) | **S2:** 4 services; the ontology has no way to express training; ontology 1.0.1 | Travellers on Lunar Excursions must complete the course Lunar Surface Safety; the ontology gains the types Training and REQUIRES | **S3**: ontology 1.1.0, 7 entities, 6 facts | All earlier types and answers |
| [4](docs/labs/04-major-ontology-change.md) | **S3:** the Moon journey is stored as Lunar Excursions VISITS Moon; ontology 1.1.0 | Rename the relationship VISITS to TRAVELS_TO, applied only after a reviewed migration plan | **S4**: ontology 2.0.0; Lunar Excursions TRAVELS_TO Moon | Moon answer; S3 still shows VISITS |
| [5](docs/labs/05-historical-state-reconstruction.md) | **S4** active; S0–S3 retained | Restart and read S0–S4, each with its own ontology | No new state | S4 stays active; nothing is changed |
| [6](docs/labs/06-regression-and-comparison.md) | **S-empty** in a separate, fresh pair of databases | Rebuild S0–S4 and compare both stores with independent expected results | Comparison report | The tutorial databases are not touched |

*Each change creates a new state, so every earlier state can still be queried. The
graph of every state is drawn in [Lab 5](docs/labs/05-historical-state-reconstruction.md#the-graph-in-this-lab).*

The question asked throughout is: **“Which destinations can Galaxium Travels
reach?”** The answer is always **Moon**. What changes is how the stores reach that
answer, and which vocabulary each state uses.

## How each store holds the graph

The same five links connect the current state, its parent, its ontology and its
records in both stores. MongoDB keeps every link as an ID value in a field. Neo4j
stores links 2 to 5 as real edges, and its entity nodes and fact edges carry the
ontology's names: `:Entity:Destination {name: "Moon"}`, `-[:VISITS]->`. The numbers
match across both diagrams. Neo4j also links a state to its sources (`HAS_SOURCE`)
and a source to the entities it owns (`MENTIONS`); MongoDB keeps both as values, in
`states.sources` and inside each revision's `json`.

<table>
<tr>
<th>MongoDB: documents linked by ID fields</th>
<th>Neo4j: nodes linked by stored edges</th>
</tr>
<tr>
<td valign="top">

```mermaid
erDiagram
    active |o--o| states : "1 state = _id"
    states |o--o| states : "3 parent = _id"
    states }o--|| ontologies : "2 ontology = _id"
    states }|--|{ revisions_entity : "4 members[] = _id"
    states }|--|{ revisions_relationship : "4 members[] = _id"
    revisions_relationship }o--|| revisions_entity : "5 source, target = logical"

    active {
        string state FK
    }
    states {
        string _id PK
        string parent FK
        string ontology FK
        array members FK
    }
    ontologies {
        string _id PK "1.0.0"
    }
    revisions_entity {
        string _id PK
        string kind "entities"
        string logical "moon"
    }
    revisions_relationship {
        string _id PK
        string kind "relationships"
        string type "VISITS"
        string source FK
        string target FK
    }
```

*Both `revisions_*` boxes are the one `revisions` collection, split by `kind`.*

</td>
<td valign="top">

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
        string state FK
    }
    State {
        string id PK
        string parent FK
    }
    Ontology {
        string version PK "1.0.0"
    }
    Source {
        string id PK "lunar-itinerary"
    }
    Entity {
        string _revision PK
        string id "moon"
        string name "Moon"
    }
```

*The typed fact edge is `OFFERS`, `VISITS`, `REQUIRES` or `TRAVELS_TO`.*

</td>
</tr>
</table>

| # | Link | MongoDB | Neo4j |
| --- | --- | --- | --- |
| 1 | Current state | `active.state` holds the state `_id` | `Active.state` holds the state `id` |
| 2 | State → ontology | `states.ontology` holds the version | `USES` edge |
| 3 | State → parent | `states.parent` holds the parent `_id` (`null` for S0) | `PREVIOUS` edge, plus the `State.parent` property (both absent for S0) |
| 4 | State → its records | `states.members[]` array of revision hashes | One `MEMBER` edge per entity revision, plus the fact edges tagged with the state |
| 5 | Fact → its endpoints | `source`/`target` values, matched with `$lookup` when the query runs | A relationship of the fact's type (`OFFERS`, `VISITS` …) between entity revisions, tagged with the state |

**The database elements used, in the official documentation** (Neo4j 5.x and
MongoDB 8.0, the pinned server versions):

| Element in the diagrams | MongoDB | Neo4j |
| --- | --- | --- |
| Record (`states`, `revisions` / `State`, `Entity`, `Source`) | [Documents](https://www.mongodb.com/docs/v8.0/core/document/) in [collections](https://www.mongodb.com/docs/v8.0/core/databases-and-collections/) | [Nodes with labels and properties](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/) |
| Primary key (PK) | [`_id` field](https://www.mongodb.com/docs/v8.0/core/document/#the-_id-field), plus [unique indexes](https://www.mongodb.com/docs/v8.0/core/index-unique/) | [Property uniqueness constraints](https://neo4j.com/docs/cypher-manual/5/constraints/) |
| Link held as an ID value (FK; link 1 and MongoDB 2 to 5) | [Document references](https://www.mongodb.com/docs/v8.0/tutorial/model-referenced-one-to-many-relationships-between-documents/) | A plain [property](https://neo4j.com/docs/cypher-manual/5/values-and-types/property-structural-constructed/) |
| Stored edge (`USES`, `PREVIOUS`, `MEMBER`, `HAS_SOURCE`, `MENTIONS`, `VISITS` …; Neo4j links 2 to 5) | — | [Relationships](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/#graphdb-relationship), written with [`CREATE`](https://neo4j.com/docs/cypher-manual/5/clauses/create/) |
| Following a link at query time | [`$lookup`](https://www.mongodb.com/docs/v8.0/reference/operator/aggregation/lookup/) and [`$unwind`](https://www.mongodb.com/docs/v8.0/reference/operator/aggregation/unwind/) | [Fixed-length patterns](https://neo4j.com/docs/cypher-manual/5/patterns/fixed-length-paths/) over typed relationships |
| Field shape | [`$jsonSchema` validation](https://www.mongodb.com/docs/v8.0/core/schema-validation/specify-json-schema/) | None in Community; [type and existence constraints are Enterprise](https://neo4j.com/docs/cypher-manual/5/constraints/) |
| Atomic commit | [Transactions](https://www.mongodb.com/docs/v8.0/core/transactions/) on a [replica set](https://www.mongodb.com/docs/v8.0/replication/) | [Driver transactions](https://neo4j.com/docs/python-manual/current/transactions/) |

Every setting and the file that configures it:
[Official database documentation](docs/architecture.md#official-database-documentation).

Details, with real JSON and the adapter code lines:
[How the documents are connected](docs/architecture.md#how-the-documents-are-connected)
(MongoDB) and
[What is a node, an edge and a graph in Neo4j](docs/architecture.md#definition-what-is-a-node-an-edge-and-a-graph-in-neo4j).

## Key learnings

| # | Learning | Why it matters |
| --- | --- | --- |
| 1 | **Same meaning, different shape.** Both stores produced identical exports and query answers for S0–S4. | Choose a store for workload shape and operations, not for “semantic capability.” |
| 2 | **The database does not know your ontology.** Native constraints enforce identity and shape; type, endpoint, ownership and dependency rules lived in application code in both stores. | Budget for a validation layer whichever store you pick. |
| 3 | **One version number is not enough.** Ontology, local schema, content and global state are versioned independently. S2 has a new state and ontology but exactly S1's content. | Mixing these dimensions hides real changes or invents fake ones. |
| 4 | **A version label does not prove compatibility.** A “patch” that makes an optional property required breaks old data, so it is rejected. | Test compatibility against existing data, not against the version number. |
| 5 | **History is membership, not timestamps.** Each state records exactly which record revisions belong to it: a member list in MongoDB, member edges and a state tag on each fact in Neo4j. | “All records before date X” is not a reliable past state. |
| 6 | **Read the past with the past's ontology.** S3 answers the old VISITS question; S4 rejects it as unsupported rather than returning empty. | Agents and APIs must tell “no answer” apart from “not a valid question here.” |
| 7 | **Breaking changes need an exact, reviewed plan.** Impact analysis is read-only; approval binds to one plan and parent; the write is atomic. | A passing test is not a human review, and a stale plan must fail. |
| 8 | **Parity needs a third reference.** Two adapters on shared code can share a bug, so independent expected outputs and a deliberate mismatch probe are needed. | “Both backends agree” is weak evidence on its own. |
| 9 | **A document store can hold a versioned graph, but you build the graph yourself.** MongoDB needed adapter code for edges, membership and per-hop joins; Neo4j stored the catalogue as a typed graph (labels, relationship types, native properties) and walked it as one pattern. Both stores keep all versions in one database, and the ontology made MongoDB no more flexible than Neo4j. | Pick the store for how you inspect and traverse history. Schema freedom does not buy semantic flexibility. |
| 10 | **Passing tests do not prove a good design.** An earlier Neo4j version stored everything as generic nodes holding JSON. It passed every test, but Neo4j Browser showed boxes labelled `entities` instead of the catalogue. The typed version passes the same tests and shows the catalogue. | Tests check what a store returns, not how it stores the data. Use each store the way it is designed to be used, and look at the stored data in its own tool, such as Neo4j Browser or MongoDB Compass. |

Read the [key learnings](docs/key-learnings.md) for each learning with its evidence,
a lab-by-lab comparison, common misconceptions, guidance for AI engineers, and a
30-second and 3-minute explanation.

## Quick start

Requirements: Python 3.14.2 and a Docker-compatible engine with Compose. Pinned
runtime: Neo4j Community 5.26.0 with driver 6.4.0, and MongoDB Community 8.0.17
(single-node replica set) with PyMongo 4.20.2.

Set up everything with one script. It creates `.venv`, installs the pinned
drivers, runs the offline checks and checks that Docker answers, without starting
any container:

```sh
./code/automations/setup.sh
```

Details: [setup](docs/labs/README.md#setup-prepare-your-machine-once).

Before you start any container, read
[What runs on your machine](docs/labs/README.md#what-runs-on-your-machine). It
explains which containers, volumes and ports one instance creates, and why a
container viewer may list many of them. Then follow
[Lab 0](docs/labs/00-ontology-representation.md). Every command takes
an unused instance name, free ports and a **new** report path; the runner refuses
to overwrite existing reports and has no reset action. To run the whole S0–S4
regression in one step (it writes all states and restarts containers):

```sh
.venv/bin/python code/automations/run-regression.py --instance regression-reader --port-offset 9800 --report-dir data/evaluation/result/reader-regression
```

## Limitations

- **Small curated scenario.** Seven entities at most. Nothing here measures
  latency, storage, scalability or cost.
- **One physical design per store.** Neo4j uses a typed property graph with
  per-state fact relationships; MongoDB uses revision documents plus joins. A
  different design could shift the trade-offs. An earlier generic Neo4j design
  (JSON in revision nodes, untyped `FACT` edges) passed the same checks but hid the
  catalogue graph; see [design choices](docs/architecture.md#design-choices).
- **Validation checks structure, not truth.** Whether the wording of a definition
  means what was intended is a human judgment.
- **One conservative migration.** A single reviewed rename is implemented; generic
  ontology migration is not evaluated.
- **No distributed transaction.** Each store commits atomically, but a lab step that
  writes to both stores is two separate commits.
- **Recorded evidence, partial fresh reproduction.** The worked results come from
  the recorded `final01` run on both stores. The current typed Neo4j model was
  verified in the [`graph-model01` run](data/evaluation/README.md#typed-neo4j-model-graph-model01)
  with identical states, exports and query rows, but with a synthetic migration
  review. After the project owner renewed the approval for the recomputed plan, the
  fresh [`regression-check01` run](data/evaluation/README.md#fresh-full-regression-regression-check01)
  passed the migration with the real review. A later fresh tutorial run reached S4 on MongoDB but
  hit Neo4j startup failures, later traced to memory pressure; see the
  [evidence](data/evaluation/README.md#fresh-tutorial-runs).
- **Human review partly open.** Of thirteen coverage topics, eleven passed and two
  are partly covered. The project owner approved the design choices and the
  AI-assisted learnings; the implementation details of the typed Neo4j model still
  await review.
  [My conclusion](docs/key-learnings.md#authors-conclusion) reflects my own view.

## Project layout

```text
code/applications/common/   shared semantic model, validation, migration planning
code/applications/neo4j/    Neo4j adapter (Cypher)
code/applications/mongodb/  MongoDB adapter (aggregation pipelines)
code/automations/           setup, learning runner, regression and audit scripts
code/tests/                 offline tests and real-backend acceptance suites
data/                       ontologies, states S0–S4, queries, expected outputs
data/evaluation/            evidence index; result/ keeps the raw reports
docs/                       architecture, key learnings, license inventory
docs/labs/                  Labs 0–6
docs/migrations/            the reviewed migration plan and its approval
```

## License and attribution

Apache-2.0; see [LICENSE](LICENSE) and [NOTICE](NOTICE). The scenario selectively
adapts the [GraphRAG ontology evolution example](https://github.com/thomassuedbroecker/graphrag-ontology-evolution-example)
at `42243f927d5ef05964766bfb9914bcb3bd03f0cd`. Neo4j, MongoDB and the drivers keep
their own licenses; see the [license inventory](docs/licenses.md). The
project was built with an AI coding assistant; see
[how this project was built](agentic-ide-provenance/PROVENANCE.md).
