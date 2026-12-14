# Key learnings

[Home](../README.md) · [Labs](labs/README.md) · [Architecture](architecture.md) · **Key learnings** · [Evidence](../data/evaluation/README.md)

**One takeaway:** a graph store and a document store can both hold an evolving
ontology with exact history. What makes that work is not a database feature but a
small set of explicit policies: separate version dimensions, immutable revisions,
complete state membership, a reviewed migration plan and atomic commits.

This page gives each learning in a form you can repeat to a colleague. Every claim
links to the lab where you can reproduce it, and the [evidence](../data/evaluation/README.md)
page lists the recorded runs behind it. All observations come from a small curated
scenario; none of them are performance or scale claims.

**On this page:** [30 seconds or 3 minutes](#explain-it-in-30-seconds-or-3-minutes) ·
[The learnings](#the-learnings) · [Lab by lab](#lab-by-lab) ·
[Myth and reality](#myth-and-reality) · [Where the two stores differ](#where-the-two-stores-differ) ·
[For AI engineers](#for-ai-engineers) · [Author's conclusion](#authors-conclusion) ·
[What this does not show](#what-this-does-not-show)

## Explain it in 30 seconds or 3 minutes

**30 seconds.** We loaded the same evolving ontology into Neo4j and MongoDB and took
it through five states: a baseline, a content change, a wording patch, a compatible
extension, and a reviewed breaking rename. Both stores gave identical answers for
every state, including past states after a restart. The interesting differences are
in how they store and traverse data, not in what they can mean. The real work was
the versioning and migration discipline, which neither database provides on its own.

**3 minutes.** Add three points to the 30-second version:

1. *Versions:* we track four independent versions. The wording patch (S2) creates a
   new state and a new ontology version, but the content is byte-for-byte the same as
   S1. One version number cannot express that.
2. *History:* every state lists exactly which record revisions belong to it, and a
   past query uses that state's own ontology. That is why S3 still answers the old
   VISITS question after the rename, while S4 rejects it as unsupported.
3. *Trust:* the breaking rename only runs with an approval tied to one exact plan
   and parent state, and commits everything at once. Equal results were checked
   against independent expected outputs, not just against the other database.

## The learnings

### 1. Same meaning, different shape

**Observed:** both stores produced identical canonical exports and native query
answers for S0–S4. Neo4j answered with one typed two-hop Cypher pattern,
`-[:OFFERS]->()-[:VISITS]->`; MongoDB answered with membership-restricted `$lookup`
joins.
**Why it matters:** the choice between them is about workload shape, query style
and operations, not about which one “supports semantics.”
**Try it:** [Lab 0](labs/00-ontology-representation.md), section 3, shows both queries.

### 2. The database does not know your ontology

**Observed:** native constraints covered identity (unique IDs) and, in MongoDB,
document shape (`$jsonSchema`). Ontology rules — allowed types, required typed
properties, endpoint types, ownership, “every Service needs an incoming OFFERS” —
were enforced by the shared application model in both. A deliberately aborted probe
showed both stores accept a physically valid but semantically invalid record.
**Why it matters:** plan a validation layer and its tests whichever store you choose.
**Try it:** [Lab 0](labs/00-ontology-representation.md), sections 3 and 6.

### 3. One version number is not enough

| Dimension | Names | Changes when |
| --- | --- | --- |
| Ontology version | the semantic contract (1.0.0 … 2.0.0) | vocabulary or rules change |
| Local schema version | one structure, such as the TRAVELS_TO relationship | that structure changes |
| Content revision | hash of the logical data | data or ownership changes |
| Global state revision | hash of parent + ontology + content | any of the above, or a new parent |

**Observed:** S2 has a new state ID and ontology 1.0.1 but the same content hash as S1.
**Why it matters:** if these are merged, a wording fix looks like a data change, or a
data change hides inside an ontology bump.
**Try it:** [Lab 2](labs/02-ontology-patch.md) and the
[version table](architecture.md#four-version-dimensions).

### 4. A version label does not prove compatibility

**Observed:** a counterexample “patch” that makes `Service.description` required is
rejected, because existing valid data has no description.
**Why it matters:** compatibility is a property you test against real data and
queries, not a number you assign.
**Try it:** [Lab 2](labs/02-ontology-patch.md), exercise B, and
[Lab 3](labs/03-minor-ontology-change.md) for a compatible extension.

### 5. History is membership, not timestamps

**Observed:** records are immutable revisions. Each state records its complete
membership: in MongoDB a `members` array, in Neo4j `MEMBER` edges to its entity
nodes plus a state tag on each of its fact relationships. Unchanged entities, and in
MongoDB all unchanged revisions, are reused rather than copied; Neo4j writes each
state's facts as that state's own relationships, so older states are never touched.
Replaying an identical step creates no new state.
**Why it matters:** “everything stored before date X” mixes in superseded and
rejected records; explicit membership reconstructs a state exactly.
**Try it:** [Lab 1](labs/01-content-evolution.md) (replay) and
[Lab 5](labs/05-historical-state-reconstruction.md).

### 6. Read the past with the past's ontology

**Observed:** after the rename, S3 still answers `company_destinations`
(OFFERS/VISITS) with Moon. S4 rejects that query because VISITS no longer exists, and
S0 rejects the training query because REQUIRES did not exist yet. Historical reads
never move the live pointer away from S4.
**Why it matters:** for an API or an AI agent, “this question is not valid for that
state” differs from “there are no results.” Returning empty would be a wrong answer.
**Try it:** [Lab 5](labs/05-historical-state-reconstruction.md).

### 7. Breaking changes need an exact, reviewed plan

```mermaid
flowchart TD
    A["Read-only impact analysis"] --> P["Saved plan with hash"]
    P --> R{"Review matches plan<br/>and parent?"}
    R -->|yes| C["One atomic commit"]
    R -->|no| X["Reject, keep history"]
```

**Observed:** the rename touched exactly one fact. A missing review, a changed plan or
a stale parent state was rejected without partial writes. A separate, unsafe endpoint
redefinition was rejected rather than silently transformed.
**Why it matters:** automated success is not approval. Bind the human decision to
what will actually execute.
**Try it:** [Lab 4](labs/04-major-ontology-change.md) and its
[reviewed plan](labs/04-major-ontology-change.md#the-reviewed-plan).

### 8. Parity needs a third reference

**Observed:** both adapters share one semantic model, so they could share a bug. Each
store was therefore compared to independent fixture oracles, with type-sensitive
equality (null vs. absent, boolean vs. number) and no hidden deduplication. A
deliberate mismatch probe confirmed that a wrong expectation really fails.
**Why it matters:** “the two systems agree” is weak evidence on its own.
**Try it:** [Lab 6](labs/06-regression-and-comparison.md).

### 9. A document store can hold a versioned graph, but you build the graph yourself

**Observed:** MongoDB has no nodes, edges or paths. The project had to build
them. Relationship documents carry `source` and `target` logical IDs, each state
lists its members, and every hop of a query becomes two `$lookup` stages. Strict
`$jsonSchema` validators (`additionalProperties: false`) fix field names and
types, but they cannot express the ontology. So the shared model validates every
commit, exactly as it does for Neo4j. The stored data is easy to inspect: each
revision is a plain document with its type, name and endpoints as visible fields
([real JSON example](architecture.md#s0-as-documents)).
The whole record still sits in a serialized `json` string in MongoDB. Neo4j stores
the same record as a labelled node or typed relationship with native properties,
and its path query is shorter than one join pair per hop.

**More flexible? Not here.** The ontology fixes which types, properties and
endpoints are allowed, and that contract binds both stores equally. The
validators deliberately closed MongoDB's schema freedom. New vocabulary
(REQUIRES in Lab 3, TRAVELS_TO in Lab 4) needed no validator change in MongoDB,
which stores the relationship type as a value. It needed no schema change in Neo4j
either, where a new relationship type exists as soon as it is written.

**Several versions in one database: yes, in both stores.** S0–S4 and ontologies
1.0.0–2.0.0 sit side by side in one database each. MongoDB uses only four
collections with fixed shapes. Coexisting versions come from immutable revisions
and complete membership (learning 5), not from the freedom to add document
types.

**How much extra code?** The MongoDB adapter has 240 lines and the typed Neo4j
adapter 320 (`wc -l`, including a longer module docstring that describes the
graph model). The roughly 600 lines of ontology, versioning and migration logic
in `code/applications/common/` serve both. The extra effort for MongoDB lies in
*what* the code must do (joins per hop, links matched by value), not in a
measured size difference. Only one MongoDB design was built. The AI assistant
proposed it, and it is not claimed to be the most effective one
([scope](architecture.md#scope-of-the-mongodb-design)).

**Why it matters:** whether you keep many versions of a graph in a document
database depends on the use case. It fits inspectable, document-shaped history
with strict field validation. For questions that are mostly multi-hop paths, a
graph store was more direct here. See the [decision guide](architecture.md#decision-guide).
**Try it:** [Lab 0](labs/00-ontology-representation.md), section 3, and
[code models you need for graph behavior](architecture.md#code-models-you-need-for-graph-behavior).

### 10. Passing tests do not prove a good design

**Observed:** an earlier Neo4j design stored every entity and every fact as a
generic revision node with its content in a JSON string, connected by untyped
`FACT` edges. It passed every semantic check of the [`final01` run](../data/evaluation/README.md#full-regression-final01),
yet Neo4j Browser showed nodes captioned `entities` and `relationships` instead of
the catalogue, and the data could not be filtered, indexed or shown by `name`. The
current typed design (entity types as labels, relationship types as Neo4j
relationship types, native properties, states linked to their sources by `HAS_SOURCE` and sources to
their entities by `MENTIONS`) passed the
same checks with identical states, exports and query rows in the
[`graph-model01` run](../data/evaluation/README.md#typed-neo4j-model-graph-model01).
**Why it matters:** acceptance tests on exports and answers say *what* a store
holds, not *how idiomatically*. A comparison of two stores is only meaningful if
each is used in its own idiom; check the stored shape with the store's own tools,
not only the test results.
**Try it:** [Lab 0](labs/00-ontology-representation.md), section 2, step 4: look at
S0 in Neo4j Browser.

## Lab by lab

What each lab showed, with the same result on both stores. The results come from the
recorded [`final01` run](../data/evaluation/README.md#full-regression-final01); the
Neo4j column describes the current typed model, which reproduced them in the
[`graph-model01` run](../data/evaluation/README.md#typed-neo4j-model-graph-model01):

| Lab | Neo4j | MongoDB | Shared lesson |
| --- | --- | --- | --- |
| [0](labs/00-ontology-representation.md) | Typed graph (`:Company`, `:Service`, `:Destination`; `OFFERS`, `VISITS`); a two-hop typed path returns Moon | Revision documents; a two-hop aggregation returns Moon | One ontology fits two very different layouts; neither database enforces it, the application's validation does |
| [1](labs/01-content-evolution.md) | Adds two revisions, plus S1's own fact relationships (four repeat S0's facts); S0 stays readable | Adds the same two revisions and a new member list | New data needs no ontology change; old states stay readable only because revisions are immutable and each state lists all its members |
| [2](labs/02-ontology-patch.md) | S2 uses ontology 1.0.1 with S1's revisions | Same | A new state does not imply new content; no native constraint can judge whether new wording is compatible |
| [3](labs/03-minor-ontology-change.md) | Training and REQUIRES answer Lunar Surface Safety | Same | New vocabulary can be added without rewriting old states; each new structure starts its own local schema version |
| [4](labs/04-major-ontology-change.md) | New `TRAVELS_TO` relationship for S4; the `VISITS` relationship stays in S3 | New fact revision in S4's members | A breaking change needs read-only impact, an exact review and one atomic commit per store; nothing is atomic across both stores |
| [5](labs/05-historical-state-reconstruction.md) | `_state` and member filters select the old graph after restart | Member-restricted joins select the old documents after restart | History needs the state's own ontology and complete membership; every traversal must stay inside that membership |
| [6](labs/06-regression-and-comparison.md) | Exports and native rows match the independent oracles | Same | Equal answers show equal semantics here, not speed or a winner; a parity check counts only if a wrong expectation makes it fail |

## Myth and reality

| Common assumption | What the labs show |
| --- | --- |
| A new state means the data changed | S2 is a new state with identical content |
| A patch number guarantees compatibility | A “patch” that requires a missing property breaks old data |
| A graph database enforces the ontology | Neo4j enforced uniqueness; labels and relationship types are not checked against the ontology, which was enforced in application code |
| Tests that pass on exports and answers show a good physical design | A generic Neo4j design passed them while hiding the graph |
| MongoDB's schema validator enforces the ontology | It enforced document shape, not semantic rules |
| A historical state is everything before a date | It is an explicit, complete set of record revisions |
| An empty answer means “not found” | It can also mean the question is invalid for that state's ontology |
| A schema-flexible document store is more flexible for an evolving ontology | The ontology constrains both stores equally; MongoDB's validators were made strict on purpose |
| Keeping several graph versions needs a schema-free store | Both stores keep S0–S4 in one database, through immutable revisions and membership |
| Duplicate result rows are noise | They can be distinct valid paths and were preserved |
| A passing test means the change is approved | Tests and human review are recorded separately |

## Where the two stores differ

| Topic | Neo4j | MongoDB |
| --- | --- | --- |
| Shape of the model | Typed entity nodes and typed, state-specific fact relationships with native properties | Revision documents plus a member array per state |
| Asking a two-hop question | One typed path pattern | One `$lookup` pair per hop |
| Transactions | Driver transaction; incrementing `Active.lock` serializes writers | Replica-set transaction, even with a single node; incrementing `active.lock` makes concurrent writers conflict and retry |
| Native enforcement | Uniqueness constraints | Uniqueness plus strict shape validators |
| Looking at the data | Neo4j Browser shows the catalogue graph with names and relationship types | Documents with type, name and endpoints as fields; content in a JSON string |
| History cost (source inspection) | Repeats membership and per-state edges | Repeats member arrays and resolves joins |
| Source size (current snapshot) | Adapter: 320 lines | Adapter: 240 lines; shared model 600 lines for both |
| Operations | Bolt and HTTP, one data volume | Single-node replica set, key file, a port that cannot change, data and config volumes |

None of these rows is a measured cost or speed difference, and line counts are not
a maintainability score. Neo4j's typed traversal reads closer to the question;
MongoDB's pipeline spells out a join per hop. A graph-shaped workload with many
multi-hop questions may suit the Neo4j approach; an application already organized
around document revisions may suit the MongoDB approach. Only representative
measurements can decide; see the [decision guide](architecture.md#decision-guide).

## For AI engineers

The project has no LLM in it on purpose. It covers the storage layer that a GraphRAG
system or agent reads from.

- **Bind every retrieved fact to a state.** A fact without its state and ontology
  version cannot be interpreted after the ontology changes. Pass the state ID as a
  tool parameter rather than always reading “latest.”
- **Return “unsupported” rather than empty.** A VISITS question against S4 should
  answer “this relation no longer exists in ontology 2.0.0,” not an empty list that
  a model may read as “no destinations.”
- **Keep stable IDs across renames.** The renamed fact keeps its logical ID, so
  links, citations and caches that point to it survive the major change.
- **Expect duplicate paths.** Two valid paths to one entity are two rows; hiding them
  distorts evidence counts used for ranking or citation.
- **Evaluate deterministically.** Keep expected outputs independent of the system
  under test, compare with types, and prove the check can fail.

The companion [GraphRAG ontology evolution example](https://github.com/thomassuedbroecker/graphrag-ontology-evolution-example)
shows the answering side: an agent with read-only tools over an evolving Neo4j graph.

Experiments to try:

- Add Mars as a second VISITS destination and predict the new rows first.
- Make `Destination.name` optional in a “patch” and watch the compatibility check.
- Embed services in the company document and compare the trade-offs.
- Implement the [adapter contract](../code/applications/common/adapter.py) for a
  third store.

## Author's conclusion

This is my own view, written after working through all the labs. Elsewhere the
documentation says “we” only as a guiding voice; why I started this project and
how AI assistants helped me build it is explained in
[About this project](../README.md#neo4j-vs-mongodb-evolving-a-semantic-model).

**There is no winner.** A graph database is built for graphs. In a document
database you can store anything you want. Every lab could be realized in both
stores with additional code, which is more or less what I expected. The extra code
for MongoDB is not hidden: the graph, the joins per hop and the ontology rules all
live in the application ([learning 9](#9-a-document-store-can-hold-a-versioned-graph-but-you-build-the-graph-yourself)).

**There are many, maybe too many, ways to build a graph.** Because my objective was not defined clearly
enough, the first Neo4j design stored generic entities in a graph database without
using the power of the graph. It worked and passed every check
([learning 10](#10-passing-tests-do-not-prove-a-good-design)).
When several designs give the same answers, the deciding questions move to
maintainability, performance, security and operations of the infrastructure. These
labs did not test them. Performance in particular was not measured, and the data
set is minimal in size and in relations.

**Human-readable data still matters in the AI era.** Do we need entries and data
structures that people can read? As long as we want to understand what a system
holds and does, yes. In this project the misunderstanding did not show in any test
result; it showed only when a person looked at the stored graph in Neo4j Browser.
Readable data is what lets a human review what an AI built.

**Data understanding comes first.** The ontology, the validation rules and the
version and membership policies decided the outcome, not the choice of store. Data
cleaning and understanding is the most important topic, as I also describe in
[The cup is not the coffee: what data quality means in the AI era](https://suedbroecker.net/2026/04/04/the-cup-is-not-the-coffee-what-data-quality-means-in-the-ai-era/).

## What this does not show

The scenario is small and curated. No latency, storage, scalability, cost or
developer-productivity figures were measured. One physical design per store was
tested. The worked results come from the recorded `final01` run. The current typed
Neo4j model reproduced them in the `graph-model01` run with a synthetic migration
review, and in the `regression-check01` run with the real review. A later fresh
tutorial reproduction did not complete on both stores. The learnings above are
AI-assisted interpretation, approved by the project owner; the
[author's conclusion](#authors-conclusion) is my own view. See
[coverage and open reviews](../data/evaluation/README.md#coverage-and-open-reviews).
