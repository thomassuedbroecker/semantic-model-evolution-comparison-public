# Lab 4 — Major ontology change

[Home](../../README.md) · [Learning path](README.md) · [Previous: Minor ontology change](03-minor-ontology-change.md) · [Next: Historical state reconstruction](05-historical-state-reconstruction.md)

## Learning outcome

After this lab you can:

- Run a read-only impact analysis for a breaking change and read which facts and queries it affects.
- Explain why a breaking change needs a concrete, reviewed plan and an atomic commit, and why an upstream approval string is not a review.
- Explain how each store applies the same rename differently while S3 stays readable with VISITS.

You have reached it when planning leaves the inventory unchanged, S4 shows TRAVELS_TO under ontology 2.0.0, the Moon answer is the same, and S3 still shows VISITS.

## The graph in this lab

Rectangle = Company, rounded = Service, circle = Destination, hexagon = Training; this lab adds nothing: it renames VISITS to TRAVELS_TO. All states: [Lab 5](05-historical-state-reconstruction.md#the-graph-in-this-lab).

**Starts from S3 · after Lab 3: safety training added · ontology 1.1.0 · 7 entities, 6 facts**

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
    le -->|VISITS| m
    le -->|REQUIRES| ls
```

**Creates S4 · after Lab 4: journey renamed · ontology 2.0.0 · 7 entities, 6 facts**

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

## 1. Scenario

Plan the breaking VISITS → TRAVELS_TO rename without changing stored data. Inspect its affected fact and queries, then apply only the exact reviewed migration as S4 under ontology 2.0.0 while preserving S3.

Complete Lab 3 first. Both tutorial stores must have **S3**, ontology
**1.1.0**, active. The runner checks the actual persisted parent.

Inputs: [ontology 2.0.0](../../data/ontologies/2.0.0.json),
[S4 content](../../data/states/S4.json), [exact export oracle](../../data/expected/S4.json),
[query catalog](../../data/queries.json). [Full identities](../../data/expected/state-identities.json).

Renaming VISITS to TRAVELS_TO breaks a query contract even though its endpoints
and itinerary meaning remain the same. Impact analysis identifies the fact,
endpoint context, owners and affected queries before writing. A saved concrete plan
binds the S3 parent, both ontology hashes, transformation bytes and expected result.
In this lab **you** are the reviewer: you read the plan and record your decision in
a review file bound to that exact plan. Application recomputes and checks these
bindings inside each backend transaction. A nonempty approval string or an upstream
approval field cannot replace this review.

**Scenario**

*Situation:* **S3** (safety training added) is active under ontology **1.1.0**. The relationship from
Lunar Excursions to the Moon should be called **TRAVELS_TO** instead of
**VISITS**. Renaming breaks every query that uses VISITS, so this is a major change.

*Steps and what happens:*

1. Produce a migration plan.
   - **Result:** It shows the affected fact and destination query; neither database changes.
2. Review the plan and record your decision.
   - **Result:** Your review record names the exact plan and its starting state S3;
     an approval string alone does not count.
3. Apply the plan.
   - **Result:** Only if plan and starting state match the review: ontology **2.0.0** and the
     migrated graph are saved as **S4**.
4. Ask which destinations Galaxium Travels can reach in S4.
   - **Result:** The query uses TRAVELS_TO and still returns Moon.
5. Inspect the migrated fact.
   - **Result:** Same logical identity, endpoints, owner and confirmed value.
6. Read the retained S3.
   - **Result:** It still shows VISITS.
7. Let application fail part-way.
   - **Result:** No part of the new ontology or state remains committed.

Planning is read-only; application requires the exact matching review and parent.

```mermaid
flowchart TD
    A["Read S3 and plan rename"] --> B["Inspect fact and query impact"]
    B --> C{"Review and parent match?"}
    C -->|yes| D["Commit S4 atomically"]
    C -->|no| E["Reject; retain S3"]
    D --> F["Retain S3 and its VISITS fact"]
```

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

The lab has four steps: **plan** (read-only), **review**, **record your
decision**, **apply**. Steps 2–4 only touch files in your own folder
`data/evaluation/result/reader-learning/migration/`, which git ignores; only step 5
writes to the databases.

```mermaid
flowchart LR
    P["2 · plan<br/>saves major-….json"] --> R["3 · review<br/>summary + template"]
    R --> D["4 · decide<br/>status: approved"]
    D --> A["5 · apply<br/>stores check plan + review"]
```

2. **Plan the migration (read-only).** Both adapters compute the plan from their
   persisted S3; the runner saves it into your folder:

```sh
.venv/bin/python code/automations/learning-runner.py plan --instance learning-reader --port-offset 9200 --review-dir data/evaluation/result/reader-learning/migration --report data/evaluation/result/reader-learning/04-plan.json
```

Output example:

```sh
plan saved: data/evaluation/result/reader-learning/migration/major-c2bb91e39eb704ef1aeea8fbf62bc08a0b234bb38d8da98c538e7d7890682250.json
neo4j active: a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17
mongodb active: a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17
exit: 0 report: data/evaluation/result/reader-learning/04-plan.json
```

Without the `plan saved:` line nothing was saved, and step 3 fails with
`ValueError: not enough values to unpack`. If `04-plan.json` already exists from an
earlier run, the runner refuses to overwrite it; use a new `--report` name.

Both stores still have S3 active, and the report records `inventory_unchanged: true`:
planning wrote nothing. The file name is the plan ID, a hash over everything in the
plan: the starting state, both ontologies, the transformation rules, a hash of the
migration code in [migration.py](../../code/applications/common/migration.py), the
impact and the expected S4. If any of these changes, the plan ID changes, and a
review of the old ID no longer applies.

The separate [endpoint proposal](../../data/proposals/upstream-endpoint-rejection.json)
changes REQUIRES from Service → Training to Destination → Training. The existing
training fact starts at Lunar Excursions, a Service. Renaming VISITS does not fix
that mismatch, and there is no evidence that Moon requires training. The planner
rejects this proposal; its impact is [explicit](../../data/expected/impact-endpoint.json).

3. **Review the plan.** You are the reviewer. This prints what the plan would do
and creates a review template next to it (it does not touch the databases):

```sh
.venv/bin/python - <<'PYCODE'
import json
from pathlib import Path
folder = Path('data/evaluation/result/reader-learning/migration')
plan_file, = folder.glob('major-*.json')
plan = json.loads(plan_file.read_text())
t = plan['transformation']
print('plan:          ', plan['plan_id'])
print('starts from:   ', plan['expected_parent'], '(your active S3)')
print('ontology:      ', plan['source_ontology']['version'], '->', plan['target_ontology']['version'])
print('change:        ', t['from'], '->', t['to'], '; keeps', ', '.join(t['preserve']))
for fact in plan['impact']['details']['facts']:
    print('changed fact:  ', fact['id'], 'owned by', ', '.join(fact['owners']))
for name, change in plan['query_changes'].items():
    print('query:         ', name, '| S3:', change['at_S3'], '| S4:', change['at_S4'])
print('result state:  ', plan['expected_manifest']['state_id'])
review = folder/'reviews'/'rename-review.json'
review.parent.mkdir(exist_ok=True)
review.write_text(json.dumps({
    'plan_id': plan['plan_id'], 'expected_parent': plan['expected_parent'],
    'source_ontology_revision': plan['source_ontology']['revision'],
    'target_ontology_revision': plan['target_ontology']['revision'],
    'transformation_revision': plan['transformation_revision'],
    'status': 'pending', 'origin': 'human',
    'reviewer': '', 'evidence': '', 'reviewed_at': ''}, indent=2) + '\n')
print('review template:', review)
PYCODE
```

Output example:

```text
plan:           major-c2bb91e39eb704ef1aeea8fbf62bc08a0b234bb38d8da98c538e7d7890682250
starts from:    a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17 (your active S3)
ontology:       1.1.0 -> 2.0.0
change:         VISITS -> TRAVELS_TO ; keeps id, source, target, properties, owners
changed fact:   lunar-itinerary:lunar-excursions:VISITS:moon owned by lunar-itinerary
query:          company_destinations | S3: ['OFFERS', 'VISITS'] | S4: UnsupportedQuery
query:          company_travel_destinations | S3: UnsupportedQuery | S4: ['OFFERS', 'TRAVELS_TO']
result state:   480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
review template: data/evaluation/result/reader-learning/migration/reviews/rename-review.json
```

Check each line before you accept:

| Line | What to confirm |
| --- | --- |
| `starts from` | It is the S3 ID that step 2 printed as active. A plan for another state would be rejected anyway. |
| `ontology`, `change` | Only the relationship type is renamed; ID, endpoints, properties and owners stay. |
| `changed fact` | Exactly one fact changes, Lunar Excursions → Moon. No entity changes. |
| `query` | The old destination query stops working on S4; the new one replaces it. Anyone using `company_destinations` must switch, which is why this is a major change. |
| `result state` | The S4 the migration will create. It matches the S4 in [state-identities.json](../../data/expected/state-identities.json). |

For the full detail, open the `major-….json` file itself: `impact` lists definitions,
owners and dependencies, `expected_export` is S4 record by record.

4. **Record your decision.** Your decision goes into the small review file that
step 3 created, not into the large `04-plan…json` report or the `major-….json` plan:

```text
data/evaluation/result/reader-learning/migration/
├── major-c2bb91….json          the plan (step 2); read it, do not edit
└── reviews/
    └── rename-review.json      your review (step 3); edit this one
```

Open `data/evaluation/result/reader-learning/migration/reviews/rename-review.json`
in any editor. It has eleven lines:

```json
{
  "plan_id": "major-c2bb91e39eb704ef1aeea8fbf62bc08a0b234bb38d8da98c538e7d7890682250",
  "expected_parent": "a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17",
  "source_ontology_revision": "72e2516025d0516f2043304c59ddbe62a405c56830fda8bca1377331e096b565",
  "target_ontology_revision": "70c0034412506e115afdde79964efbf3723d4eb37230ccccfbb8dc9b1b9f7e70",
  "transformation_revision": "2004af0fd1cca0aa24bff0db1c4bbef51931e94ab4995c69f399ccfa05d2113c",
  "status": "pending",
  "origin": "human",
  "reviewer": "",
  "evidence": "",
  "reviewed_at": ""
}
```

The first five lines bind the review to this exact plan; leave them as they are. To
accept, change the four lines `status`, `reviewer`, `evidence` and `reviewed_at`
and save the file. Afterwards the bottom of the file looks like this:

```json
  "status": "approved",
  "origin": "human",
  "reviewer": "your name",
  "evidence": "checked the step 3 summary of major-c2bb91….json",
  "reviewed_at": "the date you reviewed"
}
```

Keep the quotes and commas; the file must stay valid JSON. To reject, leave
`status` at `pending`. Try step 5 once before you edit the file:
it refuses with `ReviewRequired: Exact explicit human review pending or mismatched`.

5. **Apply the reviewed migration (writes).**

```sh
.venv/bin/python code/automations/learning-runner.py commit --instance learning-reader --port-offset 9200 --state S4 --expected-parent S3 --review-dir data/evaluation/result/reader-learning/migration --report data/evaluation/result/reader-learning/04-S4.json
```

Output example:

```sh
neo4j active: 480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_training_requirements: [{"id": "lunar-surface-safety", "name": "Lunar Surface Safety"}]
  company_travel_destinations: [{"id": "moon", "name": "Moon"}]
mongodb active: 480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6
  company_services: [{"id": "lunar-excursions", "name": "Lunar Excursions"}, {"id": "lunar-photography-tours", "name": "Lunar Photography Tours"}, {"id": "orbital-flights", "name": "Orbital Flights"}, {"id": "space-hotel-stays", "name": "Space Hotel Stays"}]
  company_training_requirements: [{"id": "lunar-surface-safety", "name": "Lunar Surface Safety"}]
  company_travel_destinations: [{"id": "moon", "name": "Moon"}]
exit: 0 report: data/evaluation/result/reader-learning/04-S4.json
```

Neo4j:

![](../../images/18-container-lab-4-neo4.jpg)

The runner only passes your review to the adapter. Inside each store's transaction
the adapter recomputes the plan from the active S3, compares it with your saved
plan file, checks that your review names that plan and is `approved` by a `human`
with reviewer, evidence and date filled in, and only then writes ontology 2.0.0, the
migrated fact, S4 and the active pointer together. If something does not match,
nothing is written:

| Message | Cause | What to do |
| --- | --- | --- |
| `ReviewRequired: No review record at …` | Step 3 was not run, or the folder differs | Run step 3 with the same folder |
| `ReviewRequired: Exact explicit human review pending or mismatched` | `status` is not `approved`, a text field is empty, or a binding field was edited | Fix step 4; recreate the template if you changed a binding |
| `ReviewRequired: Plan changed; replan and obtain new review` | The plan file was edited, or code or ontology changed after you planned | Repeat steps 2–4: a new plan needs a new review |
| `StaleParent: …` | The active state is not S3 | Finish Lab 3 first |

Running step 5 again with the same review returns S4 without new history.

Without `--review-dir` the runner uses the project's own review in
[docs/migrations/reviews](../migrations/reviews/rename-review.json), which approved
plan `major-e91d6938…` for the recorded runs. `migration.py` has been edited since,
so that plan no longer matches and the command stops with `ReviewRequired: Plan
changed; replan and obtain new review`. That is the binding doing its job: a review
covers the exact code that was reviewed, not only the idea of the change. The
current plan `major-c2bb91e3…` has its own project review,
[rename-review-c2bb91.json](../migrations/reviews/rename-review-c2bb91.json); the
[approval record](../migrations/reviews/user-approval.md#renewed-binding-for-the-current-plan)
explains it. [Lab 6](06-regression-and-comparison.md) uses that review.

## 3. What the stores hold and answer

The adapters run the same typed Cypher pattern and aggregation pipeline as in [Lab 0](00-ontology-representation.md#3-what-the-stores-hold-and-answer); only the state, start and path parameters change.

### What Neo4j stores after this lab

S4 as a graph in Neo4j Browser:

```cypher
MATCH (s:State {id: '480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a, f, b
```

Neo4j:

![](../../images/19-container-lab-4-neo4-query.jpg)

The query returns 6 relationships ("Displaying 7 nodes, 6 relationships"). The other
arrows, including the `VISITS` arrow next to `TRAVELS_TO`, are earlier states' facts
between the same nodes, drawn while Browser's *Connect result nodes* setting is on;
click an arrow and check its `_state`.

The same as a table:

```cypher
MATCH (s:State {id: '480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6'})-[:MEMBER]->(a:Entity)-[f]->(b:Entity)
WHERE f._state = s.id
RETURN a.name AS from, type(f) AS relation, b.name AS to
ORDER BY relation, to
```

Expected result:

| from | relation | to |
| --- | --- | --- |
| Galaxium Travels | OFFERS | Lunar Excursions |
| Galaxium Travels | OFFERS | Lunar Photography Tours |
| Galaxium Travels | OFFERS | Orbital Flights |
| Galaxium Travels | OFFERS | Space Hotel Stays |
| Lunar Excursions | REQUIRES | Lunar Surface Safety |
| Lunar Excursions | TRAVELS_TO | Moon |

MongoDB:

![](../../images/20-container-lab-4-mongo-db.gif)

The `revisions` collection now holds 15 documents on two pages. The migration added
exactly one: `fac7ec4e05af…` with `type: TRAVELS_TO`. Its `logical` ID is still
`lunar-itinerary:lunar-excursions:VISITS:moon`, because a rename keeps the fact's
identity; the old VISITS revision `a1edf1e29f43…` stays for S0–S3.

What the reviewed migration added to the graph:

- **A new relationship type**, `TRAVELS_TO`, from Lunar Excursions to the Moon,
  with `_state` = S4. It keeps the fact's `id`, `confirmed` and owners.
- **No change to older states.** The `VISITS` relationships of S0–S3 stay where
  they are, so S3 still answers the VISITS question. Both types side by side:

  ```cypher
  MATCH (s:State)-[:MEMBER]->(a:Entity {id: 'lunar-excursions'})-[f]->(b:Entity {id: 'moon'})
  WHERE f._state = s.id
  RETURN type(f) AS relation, s.id AS state
  ```

  returns four `VISITS` rows (S0–S3) and one `TRAVELS_TO` row (S4).
- **No new entity node**, a new `Ontology` node (2.0.0), a new `:State` node and six
  fact relationships with `_state` = S4.

The database now holds 21 nodes and 89 relationships.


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
| Global ontology | 1.1.0 | 2.0.0 |
| Local schemas | 7 structures, all 1.0.0; includes Training/REQUIRES | 7 structures, all 1.0.0; includes Training/REQUIRES; TRAVELS_TO replaces VISITS |
| Content revision | 8f561fa604e6 | b526edf35078 |
| Global state revision | S3 / a4023df969b0 | S4 / 480d64fb2a42 |

New or changed member revisions (old revisions remain retained):

- `lunar-itinerary:lunar-excursions:VISITS:moon` (relationships): `fac7ec4e05af`.

## 5. Rules and recorded result

The right column is what the recorded `final01` run showed on both Neo4j and MongoDB.

| Rule | What you see in the result |
| --- | --- |
| The impact is known before anything changes. | The read-only planner names exactly one affected fact (Lunar Excursions VISITS Moon), its endpoints, its owners and the affected destination queries. Nothing is written. |
| Only the exact reviewed plan can be applied. | Missing reviews, arbitrary approval strings, reviews for a different plan and tampered plans are rejected. An ordinary commit cannot bypass the review. |
| A breaking change creates a major version and a new state. | Ontology 2.0.0 and state S4 with 7 entities and 6 relationships. TRAVELS_TO starts at local schema 1.0.0. |
| A rename keeps the fact's identity. | In S4 the fact has type TRAVELS_TO, but keeps its ID, endpoints, owner and `confirmed: true`. |
| Old history stays as it was. | S3 still contains VISITS, and the old destination query still answers in S3. |
| A migration is all-or-nothing. | A failure injected after staging leaves no S4 and no 2.0.0 ontology behind. |
| An unsafe proposal is rejected, not guessed. | The upstream endpoint proposal is rejected; no transformation is invented for it. |

**Worked result.** Expected and observed: **7 entities, 6 relationships**, still four services,
Moon and Lunar Surface Safety. Exactly one existing fact changes revision/type:
`lunar-itinerary:lunar-excursions:VISITS:moon` now has `type: TRAVELS_TO`.
The ID stays stable, as do lunar-itinerary ownership, Service → Destination
endpoints and `confirmed: true`. S3 retains its old VISITS revision. New TRAVELS_TO
starts at local schema 1.0.0; it is not a relabeling of every local schema to 2.0.0.
Staged migration rollback restores the full inventory, including ontology and pointer.

The [impact oracle](../../data/expected/impact-rename.json), matched by the
actual planner, distinguishes changed records from context:

| Impact | Concrete result |
| --- | --- |
| Changed fact | lunar-itinerary:lunar-excursions:VISITS:moon |
| Endpoint context | lunar-excursions (Service), moon (Destination); entity revisions stay unchanged |
| Fact owner | lunar-itinerary |
| Context owners | company-overview, lunar-itinerary, lunar-training-policy |
| Query affected | company_destinations: OFFERS/VISITS; new company_travel_destinations: OFFERS/TRAVELS_TO |
| Dependencies | No changed dependencies; Training's REQUIRES dependency remains |
| Definitions | Remove VISITS; add TRAVELS_TO with the same endpoints/confirmed contract |

For the recorded runs, the project review was `rename-review`, origin `human`,
reviewer `current session user` (precise response time unrecorded). The
[registry](../migrations/reviews/rename-review.json) binds it to plan
`major-e91d693876093414642593a12cb53ee49c10ad763cbddda3716d9571bfcb22b1`,
S3 parent, source/target ontology revisions and transformation revision
`5f205f83f4563b0414c2d84fcba62dd1e1db6c43a354fc5e24d9ea91d2328325`.
### The reviewed plan

This is the plan the project owner reviewed for the recorded runs. The plan you
create in step 2 differs from it only in `plan_id` and `transformation_revision`,
because `migration.py` has been edited since; the impact and the resulting S4 are
the same. The [complete plan](../migrations/major-e91d693876093414642593a12cb53ee49c10ad763cbddda3716d9571bfcb22b1.json) is the review
scope: affected records, properties, owners, schema definitions, dependencies, query
catalog hash, the full expected S4 manifest and export, and failure behavior.

| Binding | Exact identity |
| --- | --- |
| Plan | `major-e91d693876093414642593a12cb53ee49c10ad763cbddda3716d9571bfcb22b1` |
| Parent S3 | `a4023df969b05fcb2db89afaca465b979722a337e584e917af52f0fb7f13bd17` |
| Source ontology 1.1.0 | `72e2516025d0516f2043304c59ddbe62a405c56830fda8bca1377331e096b565` |
| Target ontology 2.0.0 | `70c0034412506e115afdde79964efbf3723d4eb37230ccccfbb8dc9b1b9f7e70` |
| Transformation | `5f205f83f4563b0414c2d84fcba62dd1e1db6c43a354fc5e24d9ea91d2328325` |
| Resulting S4 | `480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6` |

The [approval record](../migrations/reviews/user-approval.md) preserves the human
decision; the [review registry](../migrations/reviews/rename-review.json) binds it to
these identities. The registry is trusted project material, not cryptographic
identity; synthetic approvals exist only in temporary test directories. The approved
plan was also applied to a retained store pair outside the tutorial; see
[approved migration applied](../../data/evaluation/README.md#approved-migration-applied).

## 6. Tests and rejection cases

Missing/revoked/mismatched reviews, altered target/transformation/owner/property
and stale parents reject. Staged S4 writes are visible inside the test transaction,
then an injected exception rolls them all back. Old VISITS content and queries
remain available at S3 after successful migration and restart.

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Read-only impact | [ontology 2.0.0](../../data/ontologies/2.0.0.json), [rename impact oracle](../../data/expected/impact-rename.json) | Plan against persisted S3 | Exactly one VISITS fact affected; history unchanged | `rename detailed impact oracle`, `planning complete history unchanged`, `impact is read only` |
| Unsafe proposal rejected | [endpoint proposal](../../data/proposals/upstream-endpoint-rejection.json), [endpoint impact oracle](../../data/expected/impact-endpoint.json) | Plan | Rejected; no transformation invented | `endpoint plan rejected` |
| Stable plan | [saved plan](../migrations/major-e91d693876093414642593a12cb53ee49c10ad763cbddda3716d9571bfcb22b1.json) | Re-plan and compare bytes | Identical artifact | `replanning exact stable artifact` |
| Review is required | No review, an arbitrary approval string, a path-traversal review path | Request migration | Rejected | `unreviewed request rejected`, `arbitrary approval string`, `review path traversal` |
| Review binds the exact plan | Temporary review registries with one field changed (plan, ontology, transformation, status, reviewer, evidence, date) | Apply migration | Each rejected, history unchanged | `synthetic review mismatch …`, `synthetic request mismatch …` |
| Tampered plan | Saved plan with changed target, transform, endpoint, property, owner or dependency | Apply migration | Each rejected | `tampered concrete plan …` |
| No bypass | S4 content submitted as an ordinary commit | Commit | Rejected | `direct major commit cannot bypass review` |
| Atomic migration | Reviewed plan plus an injected exception after staging | `_after_staged` hook | No S4, no 2.0.0 ontology persisted | `migration staged migration rollback`, `rollback excludes target ontology/history` |
| Reviewed commit | [project review](../migrations/reviews/rename-review.json), [S4 content](../../data/states/S4.json), [S4 oracles](../../data/expected/S4.json) | Apply with parent S3 | One new state; old ontologies, states and revisions unchanged | `review-bound migration commits exact state`, `migration immutable old revisions`, `persisted exact selected review` |
| Replay after migration | Same reviewed request; changed, stale or revoked request | Apply again | Identical replay is a no-op; others rejected | `migration identical replay`, `replay stale parent rejected`, `replay revoked review rejected (temporary registry)` |

**Test code:** [planning_acceptance.py](../../code/tests/planning_acceptance.py), [migration_acceptance.py](../../code/tests/migration_acceptance.py), [apply-reviewed-migration.py](../../code/automations/apply-reviewed-migration.py), offline [test_migration.py](../../code/tests/test_migration.py) and [test_migration_application.py](../../code/tests/test_migration_application.py). The recorded run was started by `run-regression.py` ([Lab 6](06-regression-and-comparison.md)).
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

- `neo4j`: `/backends/neo4j/checks/306` (“migration staged migration rollback”); `/backends/neo4j/checks/309` (“review-bound migration commits exact state”); `/backends/neo4j/checks/313` (“persisted exact selected review”); `/backends/neo4j/checks/40` (“invalid endpoint batch”).
- `mongodb`: `/backends/mongodb/checks/306` (“migration staged migration rollback”); `/backends/mongodb/checks/309` (“review-bound migration commits exact state”); `/backends/mongodb/checks/314` (“persisted exact selected review”); `/backends/mongodb/checks/40` (“invalid endpoint batch”).

Observed bindings: `/backends/{backend}/states/S4`; query rows: `/backends/{backend}/outputs/S4/queries`; oracle: [expected export](../../data/expected/S4.json). Native and nonmutation checks: [audit.json](../../data/evaluation/result/regression-final01/audit.json), `/backends/{backend}/checks`.

A later fresh MongoDB-only commit of S4 also matched the oracles: [comparison](../../data/evaluation/result/learning-observed-results.json), checks `LEARN-S4-mongodb-export` and `LEARN-S4-mongodb-queries`, from the [raw command report](../../data/evaluation/result/learning-mongodb01/S4.json). The matching fresh Neo4j run did not complete; see [fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs).

## 8. Exercises

**Exercise A — predict/inspect:** Does a stable fact ID containing VISITS mean the new fact must still have type VISITS?

<details><summary>Answer</summary>

The fact ID is opaque and stable. Its text does not define its semantic
type. S4 changes `type` to TRAVELS_TO and therefore changes the content revision;
S3 retains type VISITS. Keeping the ID connects the fact's two revisions.

</details>

**Exercise B — hands-on:** Inspect S3 and S4 with fresh report names; compare the itinerary fact type, owners, endpoints and revision membership. Do not edit the project's review registry under `docs/migrations/`; your own review lives in your migration folder.

<details><summary>Answer</summary>

Endpoints remain lunar-excursions → moon; owner remains lunar-itinerary;
confirmed remains true. Exactly the itinerary fact changes revision between S3
and S4. The new query ID uses OFFERS/TRAVELS_TO, while the historical query uses
OFFERS/VISITS. A missing/mismatched review or stale plan rejects; successful
execution does not confer approval on the separate endpoint-redefinition proposal.

</details>

## 9. Takeaway

A breaking migration needs impact, a concrete transformation and an exact review.
Both adapters implement per-store atomicity and immutable history. The graph
writes S4's fact relationships, with the Moon fact now a `TRAVELS_TO`
relationship, while S3 keeps its `VISITS` relationship; the document store writes
revised membership and a new fact revision. No cross-store atomic commit is implemented.

[Home](../../README.md) · [Learning path](README.md) · [Previous: Minor ontology change](03-minor-ontology-change.md) · [Next: Historical state reconstruction](05-historical-state-reconstruction.md)
