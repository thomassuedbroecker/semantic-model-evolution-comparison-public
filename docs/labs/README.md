# Learn ontology evolution with Neo4j and MongoDB

[Home](../../README.md) · **Labs** · [Architecture](../architecture.md) · [Key learnings](../key-learnings.md) · [Evidence](../../data/evaluation/README.md)

How do we represent one semantic model, change it safely, and query its past?
Follow the same Galaxium Travels scenario in two local databases. Each lab explains
what changes, what stays fixed, what each database stores, and how the result was
checked. Begin with [Lab 0](00-ontology-representation.md).

**Recorded results:** the worked answers in every lab come from the recorded
`final01` run, which passed on both stores. That run used an earlier, generic Neo4j
design; the current Neo4j design, a typed property graph, reproduced the same states,
exports and answers in the [`graph-model01` run](../../data/evaluation/README.md#typed-neo4j-model-graph-model01).
A later fresh step-by-step run reached S4 on MongoDB but not on Neo4j; see
[fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs).

## Learning outcomes

After the seven labs you can:

1. **Explain** how one ontology and its data become a typed Neo4j graph (labels,
   relationship types, native properties) and MongoDB documents, and which rules
   each database enforces itself.
2. **Distinguish** the four version dimensions (ontology version, local schema
   version, content revision, global state revision) and say which move for a change.
3. **Classify** a change as content-only, patch, minor or major, and justify it with
   a compatibility check rather than the version label.
4. **Carry out** a breaking change safely: read-only impact, a reviewed plan, and one
   atomic commit that keeps the old state readable.
5. **Reconstruct** any past state with its own ontology, also after a restart,
   without changing the live state.
6. **Show** that two backends return equal results, and say what that does and does
   not prove.
7. **Operate** one isolated pair of database containers: start, inspect, restart, stop.

## Setup: prepare your machine once

Before Lab 0 you need two things installed, then you run **one script**. No
database is installed on your machine and no hosted AI service is used.

**1. Install the prerequisites.**

- A Docker-compatible container engine with Compose, for example Rancher Desktop
  (with the `dockerd (moby)` engine) or Docker Desktop. Start it.
- Python **3.14.2** as `python3`.

**2. Run the setup script** from the repository root:

```sh
./code/automations/setup.sh
```

Example result:

![](../../images/01-setup.jpg)

[setup.sh](../../code/automations/setup.sh) does everything else and stops with a
clear message at the first problem:

| Step | What it does |
| --- | --- |
| 1/5 | Checks that `python3` is Python 3.14 (warns if it is not exactly 3.14.2). |
| 2/5 | Creates the virtual environment `.venv` in the repository root, or reuses it if it already exists with the same Python. |
| 3/5 | Installs the pinned drivers from [requirements-neo4j.txt](../../code/requirements-neo4j.txt) (`neo4j` 6.4.0, `pytz` 2026.6) and [requirements-mongodb.txt](../../code/requirements-mongodb.txt) (`pymongo` 4.20.2, `dnspython` 2.9.2), then verifies the installed versions. |
| 4/5 | Runs the 36 offline tests and checks that the learning runner starts. Their full output goes to `.venv/setup-offline-check.log`. |
| 5/5 | Checks that Docker and Compose answer. It **starts no container**; a missing engine is only a warning. |

It ends with `Setup complete.` Running it again is safe: it reuses `.venv` and
keeps the pinned versions. Packages are downloaded from PyPI the first time.
The database images are not pulled here; Docker pulls them the first time you
run `start` in Lab 0.

If `python3` is another version, name a 3.14 interpreter:
`PYTHON=/path/to/python3.14 ./code/automations/setup.sh`. `.venv` is not part of
the repository. Pins and licenses: [runtime](../architecture.md#runtime) and
[license inventory](../licenses.md). The per-database scripts
[setup-neo4j.sh](../../code/automations/setup-neo4j.sh) and
[setup-mongodb.sh](../../code/automations/setup-mongodb.sh) install into the same
`.venv`; the recorded runs used them.

**3. Set the two database passwords.** Every instance, the tests and the
mongo-express UI use the passwords from `code/automations/.env`; nothing else
generates or stores a password. Create the file once and fill in both values
(at least 8 characters each). `MONGODB_USER` (default `lab`) is the MongoDB and
mongo-express user name:

```sh
cp code/automations/.env.example code/automations/.env
```

`.env` is ignored by Git and never hashed into reports. The runner refuses to
start when the file or a password is missing. A database keeps the password it
was created with, so set both before the first `start`; changing them later
needs a new instance.

**4. Choose an instance name and a port offset.** First read
[What runs on your machine](#what-runs-on-your-machine). In short:

- An **instance** is your own pair of database containers (one Neo4j, one MongoDB).
  Its name must start with `learning`.
- The **port offset** is a number that is added to the default ports, so that your
  instance does not collide with other databases on your machine.

The walkthroughs use the instance name `learning-reader` and the offset **9200**.
That gives these ports:

| Port | Used for | Value with offset 9200 |
| --- | --- | --- |
| Bolt (Neo4j) | the runner talks to Neo4j | 37687 + 9200 = **46887** |
| HTTP (Neo4j) | the Neo4j browser | 37474 + 9200 = **46674** |
| MongoDB | the runner talks to MongoDB | 47017 + 9200 = **56217** |
| mongo-express | the read-only MongoDB browser UI, started with the instance | 48081 + 9200 = **57281** |

Check that the name and the ports are still free. First list all containers:

```sh
docker ps --all --format '{{.Names}} {{.Ports}}'
```

The name is free if no container name contains `learning-reader`. Then check that
nothing else on your machine listens on the four ports:

```sh
for p in 46887 46674 56217 57281; do
  lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null && echo "$p in use" || echo "$p free"
done
```

- **All free:** use `learning-reader` and `9200` exactly as written in the labs.
- **Something is taken:** choose another name (for example `learning-reader2`) and
  another offset (for example `9300`). Then replace both in **every** command you
  copy from the labs.

Use the same name and offset from Lab 0 to Lab 5. The read-only mongo-express UI is
available in every lab: `start` (Lab 0) and `restart` (Lab 5) start it with the
learning instance, and the regression runner (Lab 6) starts one for its own
instance at 48081 + its offset. You cannot change the ports of
an existing instance, because MongoDB stores its port when the instance is
created.

**Where your results go.** Every runner command in the labs writes a JSON report
into the folder `data/evaluation/result/reader-learning/`, one file per command.
The file name starts with the lab number and names the step, for example
`00-S0.json` (Lab 0, commit S0), `01-S1.json` (Lab 1, commit S1) or `04-plan.json`
(Lab 4, migration plan); `start.json` comes from the first start in Lab 0. Open these
files to see what each step did. The folder is ignored by git, so your runs stay
local.

The runner refuses to overwrite a report. If the folder already holds files from an
earlier run, use a new folder (for example `reader-learning2`) and replace the path
in **every** command, just like the instance name and offset.

**5. Start Lab 0.** The first command that starts containers is step 2 of
[Lab 0, section 2](00-ontology-representation.md#2-run-it).

### Runner commands at a glance

`start` starts both database containers plus the read-only mongo-express UI and
initializes physical schemas idempotently.
`commit --state S0..S3 --expected-parent ...` writes exactly one step (or a replay).
`commit --state S4` calls the reviewed migration. `inspect` and `plan` read persisted
state without initializing or writing. `restart` restarts only the selected pair
and preserves volumes (and starts the UI again). `stop` removes the UI container,
stops only that pair and preserves volumes. There is
no reset action in the learning runner. The passwords stay private in `code/automations/.env`;
do not paste them into commands or evidence.

Every command requires a **new** `--report` JSON path. Existing files are refused
before lifecycle or data actions. Default `--backend both` uses actual adapters;
`--backend neo4j` or `--backend mongodb` selects one. A failure exits nonzero and
saves its reason; commits to separate stores are not a distributed transaction.
If one fails, inspect both before continuing. Expected parents and adapter review
checks prevent blindly advancing from an unexpected state.

## What runs on your machine

Read this before you start any container. Every lab talks to **two real database
servers running in Docker containers**. A Python program on your machine (the
*learning runner*) sends the same commands to both.

```mermaid
flowchart LR
    subgraph host["Your machine"]
        runner["learning-runner.py"]
        browser["Web browser<br/>(optional)"]
    end
    subgraph docker["Docker containers"]
        neo["Neo4j"]
        mongo["MongoDB"]
        ui["mongo-express<br/>read-only UI"]
    end
    v1[("neo4j-data")]
    v2[("mongodb-data<br/>mongodb-config")]

    runner -->|"Bolt"| neo
    runner -->|"MongoDB"| mongo
    browser -.->|"HTTP"| ui
    ui --> mongo
    neo --- v1
    mongo --- v2
```

*Caption:* the runner on your machine talks to two database containers; each
keeps its data in named volumes (cylinders). The read-only UI is optional (dotted)
and is not part of any lab check. All ports listen on `127.0.0.1` only.

| Part | Where it runs | Details |
| --- | --- | --- |
| `learning-runner.py` | your machine, in `.venv` (Python 3.14.2) | reads `data/*.json` (ontologies, states, oracles) and the two passwords in `code/automations/.env`; writes one new `--report` JSON file per command |
| Neo4j | container `…-neo4j-1`, image `neo4j:5.26.0-community` | Bolt at 37687 + offset, HTTP browser at 37474 + offset; volume `neo4j-data` |
| MongoDB | container `…-mongodb-1`, image `mongo:8.0.17` | single-node replica set `rs0` at 47017 + offset; volumes `mongodb-data` and `mongodb-config` |
| mongo-express | container `…-mongo-express-1`, image `mongo-express:1.0.2` | HTTP at 48081 + offset; started by the runner through `mongo-ui.sh up`; reaches MongoDB over the instance network `…-INSTANCE_default`; no volume |

Neo4j and MongoDB form one **instance**: the Compose project
`semantic-evolution-parity-INSTANCE`, with exactly two database containers and
three named volumes. The UI lives in its own project `…-INSTANCE-mongo-ui`. The
containers keep no state of their own; the data lives in the volumes. The Docker
engine may run inside a VM, for example Rancher Desktop.
[mongo-ui.sh](../../code/automations/mongo-ui.sh) starts the read-only mongo-express
container in its **own** Compose project
([compose.mongo-ui.yaml](../../code/automations/compose.mongo-ui.yaml)). It joins
the instance's network, reads `MONGODB_PASSWORD` from `.env`,
has no volume, and `stop` (or `mongo-ui.sh down`) removes only that container. See
[Lab 0, section 2](00-ontology-representation.md#2-run-it).

**What `start` does, step by step** ([learning-runner.py](../../code/automations/learning-runner.py),
[containers.sh](../../code/automations/containers.sh), [compose.yaml](../../code/automations/compose.yaml)):

1. It reads `NEO4J_PASSWORD` and `MONGODB_PASSWORD` from `code/automations/.env`
   and stops if either is missing.
2. It runs `docker compose -p semantic-evolution-parity-<instance> up -d --wait`
   with the instance's ports. The first time, Docker pulls the two pinned images
   and creates the three volumes.
3. MongoDB starts as a one-node replica set `rs0`, which its health check
   initializes, because multi-document transactions need a replica set. Compose
   waits until both health checks pass. The MongoDB port inside the container
   equals the host port, because the replica set records it. That is why an
   instance keeps its ports for its whole life.
4. It runs [mongo-ui.sh](../../code/automations/mongo-ui.sh) `up`, which starts the
   read-only mongo-express UI at `127.0.0.1:48081+offset`. If the UI fails to start,
   the runner prints a warning and records it under `mongo_ui` in the report, but
   continues: the UI is not needed for any lab step.
5. The runner connects through the published ports and creates the physical
   schema: Neo4j uniqueness constraints, and MongoDB collections with validators.
   It also creates an empty active pointer. Both stores are now at **S-empty**.

All later commands (`commit`, `inspect`, `plan`) connect to the same two running
containers. `stop` and `restart` act only on this instance's pair and keep its
volumes. Nothing in the learning runner deletes a volume.

**Port arithmetic.** You choose an instance name (it must start with `learning`)
and a port offset. Bolt = 37687 + offset, HTTP = 37474 + offset, MongoDB =
47017 + offset. Offset 9200 gives 46887 / 46674 / 56217. The mongo-express UI uses
48081 + offset (57281).

### Why you may see many containers

Every instance name creates a **separate** pair of containers and three volumes,
and stopping it keeps them, so each new instance name adds a pair. In a container
viewer such as Rancher Desktop you will see them by name:

| Container name pattern | Created by |
| --- | --- |
| `semantic-evolution-parity-learning…-neo4j-1` / `-mongodb-1` | [learning-runner.py](../../code/automations/learning-runner.py), [verify-learning.py](../../code/automations/verify-learning.py) (Labs 0–5) |
| `semantic-evolution-parity-learning…-mongo-ui-mongo-express-1` | [learning-runner.py](../../code/automations/learning-runner.py) or [run-regression.py](../../code/automations/run-regression.py) via [mongo-ui.sh](../../code/automations/mongo-ui.sh) (read-only browser UI, started with the instance in every lab) |
| `semantic-evolution-parity-regression…` | [run-regression.py](../../code/automations/run-regression.py) (Lab 6) |
| `semantic-evolution-parity-…` with another name | [test-parity.sh](../../code/automations/test-parity.sh) |
| `semantic-evolution-local-…` | [containers.sh](../../code/automations/containers.sh) `up local` (a manual start; the labs do not use it) |
| `k8s_…` | **Not this project:** Rancher Desktop's built-in Kubernetes |

Stopped pairs use no CPU or memory, but their volumes keep their disk space and
their recorded evidence. Running pairs need memory: Neo4j alone is configured
with a 512 MiB heap plus a 256 MiB page cache. With many pairs running at once,
Neo4j failed its readiness checks on a 7.7 GiB VM (see
[Fresh tutorial runs](../../data/evaluation/README.md#fresh-tutorial-runs)). **Run one
instance at a time.** If you do not need Kubernetes, you can switch it off in
Rancher Desktop's preferences to free memory.

These commands only read; they change nothing:

```sh
docker compose ls --all
docker ps --all --filter name=semantic-evolution --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker volume ls --filter name=semantic-evolution
```

To stop a pair you no longer need while keeping its data, stop both of its
containers, for example
`docker stop semantic-evolution-parity-regression02-neo4j-1 semantic-evolution-parity-regression02-mongodb-1`.
Removing volumes deletes the stored states and the retained evidence behind
recorded reports. It is a separate, explicit decision and is not part of these labs.

## The labs and states

A **state** is a saved, unchangeable snapshot of the whole catalogue together with
the ontology version it uses. Each of Labs 0–4 saves one new state; earlier states
stay readable. Lab 5 reads them all while S4 stays active; Lab 6 rebuilds them in
fresh databases. State IDs show the first twelve characters;
[state-identities.json](../../data/expected/state-identities.json) has the full values and memberships.

| Lab | Question | Creates | Ontology | State ID | Entities / facts | Recorded result |
| --- | --- | --- | --- | --- | --- | --- |
| [0 — Representation](00-ontology-representation.md) | How can different stores represent one ontology? | S0 · original catalogue | 1.0.0 | eaaf20756319 | 5 / 4 | Equal S0; Moon once; semantic rules need application validation |
| [1 — Content](01-content-evolution.md) | Can data evolve without schema changes? | S1 · photography added | 1.0.0 | 76269b640a4d | 6 / 5 | 4 services; ontology and Moon answer unchanged; replay is a no-op |
| [2 — Patch](02-ontology-patch.md) | Can the state change while content stays identical? | S2 · VISITS wording clarified | 1.0.1 | 51b228edf552 | 6 / 5 | Same content as S1; incompatible counterexample rejected; wording review open |
| [3 — Minor](03-minor-ontology-change.md) | How can new vocabulary keep old contracts? | S3 · safety training added | 1.1.0 | a4023df969b0 | 7 / 6 | Lunar Surface Safety added; earlier answers preserved |
| [4 — Major](04-major-ontology-change.md) | What does a reviewed breaking change require? | S4 · journey renamed | 2.0.0 | 480d64fb2a42 | 7 / 6 | One fact becomes TRAVELS_TO; S3 keeps VISITS |
| [5 — History](05-historical-state-reconstruction.md) | Can we query the past without changing the present? | — | per state | — | — | S0–S4 rebuilt after restart; S4 stays active |
| [6 — Comparison](06-regression-and-comparison.md) | What does parity prove? | S0–S4 again, fresh | all | same IDs | — | Both stores match independent oracles; wrong expectations fail |

## How each lab is organized

Every lab starts with its learning outcome and a graph of the states it starts from
and creates (green marks what is new). Then: **1** scenario, **2** commands to run,
**3** what each store holds and answers, with Neo4j Browser queries that show the
lab's state as a graph, **4** the four version dimensions, **5** the
rules it checks with the recorded result, **6** the tests and rejection cases with
their check names, **7** pointers into the raw evidence, **8** two exercises with
answers, **9** the takeaway. Diagrams are Mermaid; view them in a renderer that
supports it.

## How the labs are tested

| Layer | What it proves | Code | Needs databases |
| --- | --- | --- | --- |
| Offline | Shared rules: validation, hashing, classification, planning, runner logic | [test_common.py](../../code/tests/test_common.py), [test_migration.py](../../code/tests/test_migration.py) and the other `test_*.py` | No |
| Backend acceptance | Real writes, transactions and native Cypher/aggregation, per store | [baseline](../../code/tests/baseline_acceptance.py) (Labs 0–1), [evolution](../../code/tests/evolution_acceptance.py) (Labs 2–3), [planning](../../code/tests/planning_acceptance.py) and [migration](../../code/tests/migration_acceptance.py) (Labs 4–5) | Yes |
| Audit | Native enforcement, extra validation classes, mismatch probe, input hashes, notices | [audit-regression.py](../../code/automations/audit-regression.py) | Yes |

[run-regression.py](../../code/automations/run-regression.py) runs all three layers on
fresh stores and restarts the containers. Every rejection test snapshots the complete
inventory, attempts the bad operation, expects the named error and compares the
inventory again: a rejected change must leave **no** new ontology, revision, state or
pointer. All inputs are JSON files under [data/](../../data/README.md); negative cases
are built in the test code by mutating them. In the recorded `final01` run every
backend check passed (Neo4j 419/419, MongoDB 420/420), as did the audit (64 Neo4j,
66 MongoDB checks); the typed Neo4j design passed the same counts in `graph-model01`.

To run the whole tutorial sequence in another unused instance (writes, rejection
probes and a restart; ports 47287 / 47074 / 56617):

```sh
.venv/bin/python code/automations/verify-learning.py --instance learning-reader-auto --port-offset 9600 --report-dir data/evaluation/result/reader-learning-auto
```

It compares both stores with the oracles and with each other, saves every command's
output and exit code, and checks that historical reads leave the inventory unchanged.
