# Lab 6 — Regression and comparison

[Home](../../README.md) · [Learning path](README.md) · [Previous: Historical state reconstruction](05-historical-state-reconstruction.md) · [Next: Key learnings](../key-learnings.md)

## Learning outcome

After this lab you can:

- Rebuild the whole story S0–S4 in fresh, empty databases with one command.
- Read the regression report and its comparison of Neo4j, MongoDB and the expected results.
- Say what a passing comparison proves (both stores keep the same meaning on this
  scenario) and what it does not (speed, scale, cost or a winner).

You have reached it when you can produce the report for a run, point to the row that
compares a state, and explain why a deliberately wrong expected answer must fail.

## The graph in this lab

Lab 6 rebuilds all five states S0–S4 in a fresh pair of databases. Their graphs are
drawn in [Lab 5](05-historical-state-reconstruction.md#the-graph-in-this-lab).

## 1. Scenario

### Why this lab

Labs 0–5 build the history one step at a time in your tutorial instance and look at
one idea per lab. Lab 6 adds no new idea. It answers the question the whole project
asks: **starting from empty databases, do Neo4j and MongoDB give the same, correct
answers for every state?** The [key learnings](../key-learnings.md) rest on this
answer.

### What is compared with what

Each store is compared with two things:

| Comparison | Why it is needed |
| --- | --- |
| Store ↔ hand-written expected result in [data/expected/](../../data/expected/) | Two stores can share the same bug. Expected results written independently of both adapters are a third reference. |
| Neo4j ↔ MongoDB | Shows that both stores hold the same states, exports, query rows and migration plan. |

The comparison is exact: JSON types, null versus missing, array order and duplicate
rows all count. Rows of unordered queries may be sorted; nothing else is normalized.

### What one run does

| Step | What happens | Report file |
| --- | --- | --- |
| 1. Offline | The shared rules are tested without databases. | `offline.json` |
| 2. Backends | A fresh Neo4j and MongoDB pair is started. S0–S4 are committed, invalid changes and injected commit failures are rejected, the containers are restarted, and every export and query is compared. Neo4j runs first, then MongoDB. | `backends.json` |
| 3. Audit | Direct writes test what each database enforces itself, input hashes are re-checked, and a deliberately wrong expected answer must fail. Runs only if step 2 passed. | `audit.json` |

[run.json](../../data/evaluation/result/regression-check01/run.json) lists the three
steps with their exit codes. Inputs are all [ontologies](../../data/ontologies/),
[states](../../data/states/), [expected outputs](../../data/expected/) and the
[query catalog](../../data/queries.json); [full identities](../../data/expected/state-identities.json).

Lab 6 needs no earlier lab: it replays S0–S4 in its own fresh regression instance and
never changes the tutorial instance.

## 2. Run it

**1. Stop the other pairs.** Lab 6 starts its own Neo4j and MongoDB pair. Several
running pairs can exhaust the container VM's memory, and Neo4j then fails to start
(see [Run one instance at a time](README.md#why-you-may-see-many-containers)).
Stop your tutorial pair and, if you ran it, the optional Lab 0 example pair. Their
data is kept; `restart` with the same arguments brings a pair back:

```sh
.venv/bin/python code/automations/learning-runner.py stop --instance learning-reader --port-offset 9200 --report data/evaluation/result/reader-learning/06-stop.json
.venv/bin/python code/automations/learning-runner.py stop --instance learning-lab0-reader --port-offset 9700 --report data/evaluation/result/reader-lab0/06-stop.json
```

Output example:

```text
exit: 0 report: data/evaluation/result/reader-learning/06-stop.json
exit: 0 report: data/evaluation/result/reader-lab0/06-stop.json
```

**2. Check that the ports are free.** Lab 6 uses its own instance `regression-reader`
and offset 9800: Bolt 47487, HTTP 47274, MongoDB 56817 and 57881 for the UI. It
differs from the tutorial offset 9200 and from the optional Lab 0 example offset
9700; if you skipped step 1, those pairs may still be running, but they do not
hold these ports. This prints nothing when the ports are free:

```sh
docker ps --format '{{.Names}} {{.Ports}}' | grep -E '47487|47274|56817|57881'
```

**3. Run the regression.** The instance name must be unused and the report folder
must not exist yet:

```sh
.venv/bin/python code/automations/run-regression.py --instance regression-reader --port-offset 9800 --report-dir data/evaluation/result/reader-regression
```

Output example:

```text
offline: exit 0
backends: exit 0
mongo-express (read-only): http://localhost:57881  user: lab  password: MONGODB_PASSWORD from code/automations/.env
audit: exit 0
```

It takes a few minutes. Any `exit 1` is a failed run; step 4 shows where it stopped.

**Optional UI.** After the backend step the runner starts the read-only
mongo-express UI at <http://localhost:57881> (user `lab`, password `MONGODB_PASSWORD`
from `code/automations/.env`). It never changes the run's result.

**4. Produce the regression report.** This reads the folder and prints the report
described in [section 5](#5-the-regression-report-and-the-comparison). It changes
nothing:

```sh
.venv/bin/python code/automations/summarize-regression.py data/evaluation/result/reader-regression
```

Output example:

```text
# Regression report: data/evaluation/result/reader-regression

## 1. Run steps

| Step | Exit | Meaning |
| --- | --- | --- |
| offline | 0 | shared rules without databases |
| backends | 0 | S0–S4 on fresh Neo4j and MongoDB |
| audit | 0 | native probes, input hashes, notices |

## 2. Checks per store

| Group | neo4j | mongodb |
| --- | --- | --- |
| Rejections leave history unchanged | 195/195 | 195/195 |
| Restart and historical reads | 103/103 | 104/104 |
| Correct answers (exports and queries) | 49/49 | 49/49 |
| Commits, versions and replay | 72/72 | 72/72 |
| **All checks** | **419/419** | **420/420** |

## 3. Comparison per state

Each store is compared with the hand-written expected result and with the other store.

| State | Neo4j export = expected | MongoDB export = expected | Neo4j queries = expected | MongoDB queries = expected | Same state identity in both |
| --- | --- | --- | --- | --- | --- |
| S0 | yes | yes | 2/2 | 2/2 | yes |
| S1 | yes | yes | 2/2 | 2/2 | yes |
| S2 | yes | yes | 2/2 | 2/2 | yes |
| S3 | yes | yes | 3/3 | 3/3 | yes |
| S4 | yes | yes | 3/3 | 3/3 | yes |

## 4. Whole-store comparison

| Comparison | Result |
| --- | --- |
| exact normalized backend states | PASS |
| exact normalized backend outputs | PASS |
| exact normalized backend migration_plan | PASS |

## 5. Can the check fail?

- neo4j: actual [{'id': 'moon', 'name': 'Moon'}] vs deliberately wrong [{'id': 'deliberately-wrong-oracle', 'name': 'Counterexample'}] → FAIL (deliberate)
- mongodb: actual [{'id': 'moon', 'name': 'Moon'}] vs deliberately wrong [{'id': 'deliberately-wrong-oracle', 'name': 'Counterexample'}] → FAIL (deliberate)

## 6. First failure

None.

## 7. Verdict

PASS: both stores match the expected results and each other on S0–S4.
This covers the curated scenario only. It says nothing about speed, scale or cost, and it is not a human review.
```

**The S4 step replays Lab 4.** Lab 6 migrates nothing new: S3 → S4 is the reviewed
journey rename from [Lab 4](04-major-ontology-change.md#2-run-it), replayed
automatically. Because the run cannot ask you, it uses the review stored in the
project, [rename-review-c2bb91.json](../migrations/reviews/rename-review-c2bb91.json),
which is bound to the exact current plan. If the code or the ontologies change, the
plan identity changes, the run stops at S4 with `ReviewRequired`, and the plan needs
a new review.

**5. Stop the regression pair when you are done.** After the run the pair keeps
running, so you can inspect it as described in [section 3](#3-what-the-stores-hold-and-answer).
Stop it afterwards: first the UI, then both databases. The learning runner accepts
only `learning…` instances, so the regression pair is stopped directly. Its data
stays. `--time 60` gives Neo4j time to shut down cleanly; with the default
10 seconds it is killed and shows `Exited (137)`:

```sh
code/automations/mongo-ui.sh down regression-reader 9800
docker stop --time 60 semantic-evolution-parity-regression-reader-neo4j-1 semantic-evolution-parity-regression-reader-mongodb-1
```

**Running Lab 6 again.** Every run, passed or failed, leaves its report folder and the
instance's volumes behind, and the runner refuses both. A second run needs a new
instance name and a new report folder, for example `regression-reader2` and
`data/evaluation/result/reader-regression2`, with the same offset once the first
pair is stopped.

## 3. What the stores hold and answer

The adapters run the same typed Cypher pattern and aggregation pipeline as in [Lab 0](00-ontology-representation.md#3-what-the-stores-hold-and-answer); only the state, start and path parameters change.

### What Neo4j stores after this lab

The regression pair stays after the run, so you can look at it like the tutorial
pair. Open
<http://localhost:47274/browser/?connectURL=bolt://neo4j@localhost:47487> (user
`neo4j`, password `NEO4J_PASSWORD`). After a complete run it holds 21 nodes and 89
relationships, the same graph as the tutorial pair after Lab 4: the catalogue of each
state as typed `:Entity` nodes and fact relationships, five `:State` nodes linked by
`PREVIOUS`, four `Ontology` nodes and three `Source` nodes. The history queries of
[Lab 5, section 3](05-historical-state-reconstruction.md#3-what-the-stores-hold-and-answer)
return the same rows here.

Query `company_travel_destinations` uses `start = "galaxium"`, `path = ["OFFERS", "TRAVELS_TO"]` and
`state = "480d64fb2a422a47261a125988824725a77eae79ca58678803425a6b92ded8e6"`. In your tutorial instance from Labs 0–5, the same query is
`learning-runner.py inspect --instance learning-reader --port-offset 9200 --state S4 --query company_travel_destinations`;
the regression run executes it itself and stores the rows in `backends.json`.

Expected rows from the [independent oracle](../../data/expected/S4-queries.json), also observed in the recorded `regression-check01` run:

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
Lab 6 starts empty and ends at S4.

| Dimension | Before | After |
| --- | --- | --- |
| Global ontology | none (empty stores) | 2.0.0 |
| Local schemas | none | 7 structures, all 1.0.0; includes Training/REQUIRES; TRAVELS_TO replaces VISITS |
| Content revision | none | b526edf35078 |
| Global state revision | S-empty | S4 / 480d64fb2a42 |

## 5. The regression report and the comparison

[summarize-regression.py](../../code/automations/summarize-regression.py) turns a
report folder into a report with seven parts, always in this order:

| Part | Question it answers |
| --- | --- |
| 1. Run steps | Did offline, backends and audit finish, and with which exit code? |
| 2. Checks per store | How many checks passed on each store, grouped into rejections, restart and history, correct answers, and commits and replay? |
| 3. Comparison per state | For S0–S4: does each store's export and query rows equal the expected result, and do both stores have the same state identity? |
| 4. Whole-store comparison | Are all states, outputs and the migration plan equal across the stores? |
| 5. Can the check fail? | Does a deliberately wrong expected answer really fail on each store? |
| 6. First failure | Where did the run stop, if it did? |
| 7. Verdict | PASS only if every part above passed. |

A dash (–) means *not tested*, never *passed*.

### Recorded complete run

The output example in [step 4 of section 2](#2-run-it) is a complete run of this lab:
all three steps exited 0, Neo4j passed 419/419 and MongoDB 420/420 checks, all five
states equal the expected results in both stores, and the verdict is PASS. The
recorded run
[regression-check01](../../data/evaluation/result/regression-check01/run.json) gives
the identical report.

MongoDB has one more check because "old history is unchanged after the migration"
is checked per storage structure: three collections (ontologies, states, revisions)
in MongoDB, two (nodes, edges) in Neo4j. In part 5, the real answer `Moon` is
compared with the deliberately wrong row `Counterexample` on both stores, and the
probe exits with 1 as it should.

### What a failed run looks like

If a run stops, for example at S4 because the plan has no matching review, the
report shows Neo4j with its passed checks, S0–S3 equal to the expected results,
MongoDB **did not run**, parts 4 and 5 not tested and the verdict FAIL. That is a
failed run, not a partial pass.

## 6. Tests and rejection cases

| What was tested | Input data | How it ran | Expected | Check name in the report |
| --- | --- | --- | --- | --- |
| Offline contract | All fixtures under [data/](../../data/README.md) | [check_offline.py](../../code/automations/check_offline.py) | All offline tests pass | [offline.json](../../data/evaluation/result/regression-check01/offline.json) |
| Both stores, full sequence | Ontologies 1.0.0–2.0.0, states S0–S4, all oracles | [test-parity.sh](../../code/automations/test-parity.sh) `--regression` runs Labs 0–5 suites on fresh stores | Every check passes on each store | [backends.json](../../data/evaluation/result/regression-check01/backends.json) |
| Cross-store parity | Both stores' exports and rows | Type-sensitive comparison, no deduplication | Equal canonical results | Top-level `checks` in backends.json |
| Native enforcement | Direct store writes | Duplicate identity (both stores), wrong BSON shape (MongoDB only), semantically invalid record (both stores; in Neo4j an `:Entity:Unknown` node without a name) | Duplicate and wrong shape rejected by the database itself; the invalid record accepted by the database, then rolled back | Audit: `native duplicate ontology identity rejected`, `native physical BSON shape rejected`, `native physical storage accepts semantically invalid record` |
| Semantic rule classes | Generated invalid records (unknown entity or relationship type and more) | Plan and commit on each store | Rejected, history unchanged | Audit: `unknown entity type plan rejected`, `unknown relationship type commit rejected` |
| The check can fail | Real S4 answer of `company_travel_destinations` (Moon) versus a deliberately wrong oracle | Mismatch probe | Exit 1 (expected failure) | Audit: `mismatch_probe` |
| Inputs unchanged | Source and fixture hashes recorded by the backend run | Audit recomputes hashes | Same bytes as executed | Audit: `executed source and fixture hashes still match` |

The third native probe shows a limit of both databases: they store a semantically
invalid record if asked directly. The shared validation in front of them rejects the
same kind of record.

**Test code:** [run-regression.py](../../code/automations/run-regression.py), [check_parity.py](../../code/tests/check_parity.py), [audit-regression.py](../../code/automations/audit-regression.py), [summarize-regression.py](../../code/automations/summarize-regression.py).

## 7. Evidence

- **Current complete run:** [regression-check01](../../data/evaluation/result/regression-check01/backends.json)
  passed on both stores (Neo4j 419/419, MongoDB 420/420) with the current code, the
  typed Neo4j model and the real project review; its
  [audit](../../data/evaluation/result/regression-check01/audit.json) adds 64 Neo4j and
  66 MongoDB checks. See the
  [evidence index](../../data/evaluation/README.md#fresh-full-regression-regression-check01).
- **Earlier complete run:** [regression-final01](../../data/evaluation/result/regression-final01/backends.json)
  gave the same numbers with an earlier, generic Neo4j design.
- **Current Neo4j model:** [graph-model01](../../data/evaluation/result/graph-model01/backends.json)
  reproduced the same states, exports, query rows and check names with a synthetic
  migration review; see the
  [evidence index](../../data/evaluation/README.md#typed-neo4j-model-graph-model01).
- **Failed fresh attempt:** [learning-regression01](../../data/evaluation/result/learning-regression01/run.json)
  exited 1 after the offline pass because Neo4j did not finish starting; no backend
  check ran and the audit was skipped.

To find a single assertion, open backends.json at
`/backends/{backend}/checks/63` (“typed duplicate-path transaction rollback”), the
state identities at `/backends/{backend}/states/S4`, and the query rows at
`/backends/{backend}/outputs/S4/queries`.

## 8. Exercises

**Exercise A — predict/inspect:** Would equal answers from both stores alone detect an identically wrong implementation?

<details><summary>Answer</summary>

No. Two adapters can implement the same mistake and still agree. That is why part 3
of the report compares each store with the hand-written expected result, not only
with the other store. Exact, type-sensitive comparison without removing duplicate
rows also keeps “normalization” from hiding a difference.

</details>

**Exercise B — hands-on:** Produce the report for the recorded complete run and find part 5.

```sh
.venv/bin/python code/automations/summarize-regression.py data/evaluation/result/regression-check01
```

<details><summary>Answer</summary>

Part 5 shows, for both stores, the real answer `Moon` next to the deliberately wrong
row `deliberately-wrong-oracle / Counterexample`, with the result `FAIL (deliberate)`.
The audit expects this failure; it shows that a wrong expected answer is caught. The
verdict is still PASS, because the deliberate failure is part of the test, not a
failure of the scenario.

</details>

## 9. Takeaway

A regression run is only meaningful with three comparisons: each store against
independent expected results, the stores against each other, and a proof that a
wrong expectation fails. Passing them shows that both stores keep the same meaning
on this small scenario. It does not show speed, scale, lower cost, less development
effort or a universal winner, and it does not replace human review.

[Home](../../README.md) · [Learning path](README.md) · [Previous: Historical state reconstruction](05-historical-state-reconstruction.md) · [Next: Key learnings](../key-learnings.md)
