# Licensing and source provenance

[Home](../README.md) · [Labs](labs/README.md) · [Architecture](architecture.md) · [Key learnings](key-learnings.md) · [Evidence](../data/evaluation/README.md)

This inventory is AI-assisted documentation based on the workspace, the pinned
upstream archive and official license sources. The user asked for open-source
licensing and transparent documentation; Apache-2.0 was selected under that request.
The user did not name this particular license or review its application to every file.

## Project license

Project-authored code, tests, fixtures and documentation are offered under the
[Apache License 2.0](../LICENSE), unless a file or this inventory names another
origin or license. [NOTICE](../NOTICE) records attribution. Apache-2.0 is
[OSI-approved](https://opensource.org/license/apache-2.0); section 4 of the
[license text](https://www.apache.org/licenses/LICENSE-2.0) sets the license-copy,
modified-file and NOTICE obligations. Keep the supplied notices and modification
records when distributing. The project license is an explicit choice, not an
inference from the upstream license.

The grant covers rights contributors can grant. No claim is made that an AI
contribution alone establishes copyright, that all supplied text has verified
authorship, or that uninspected third-party files can be relicensed.

| Material | License / evidence | Treatment |
| --- | --- | --- |
| `code/applications/`, tests and automation | Apache-2.0, SPDX file headers | Written with an AI coding assistant; no upstream Python copied |
| `data/` ontologies, states, expected outputs, query catalog | Apache-2.0; adapted upstream data plus new definitions | Mapping below; modification notice in [data/README.md](../data/README.md) |
| `third_party/graphrag-ontology-evolution-example/` | Apache-2.0 LICENSE and NOTICE, unmodified | The root NOTICE links the full upstream NOTICE |
| Project documents | Apache-2.0 | AI-assisted; see [how this project was built](../agentic-ide-provenance/PROVENANCE.md) |
| `AGENTS.md` | Apache-2.0 | Project-specific instructions for coding agents. A review-toolkit template (Apache-2.0, checked at commit `c49e22c2d95efa4f26deddf1c4b7c1163f2a3318`, [license documentation](https://github.com/thomassuedbroecker/review_and_sdd_custom_ibm_bob_configuration_template/blob/c49e22c2d95efa4f26deddf1c4b7c1163f2a3318/LICENSE_DOCUMENTATION.md)) was supplied during development; its text is not part of this file |
| `.github/modernize/` | Pre-existing local tooling; license not established | Not tracked by git: it holds only ignored local runtime files, so it is not part of the repository. Left unchanged |
| Python 3.14.2 | External runtime | Not bundled |
| Neo4j Community 5.26.0 image | GPL-3.0 server with separately licensed bundled components | External container; notices retained below |
| `neo4j` 6.4.0 / `pytz` 2026.6 | `Apache-2.0 AND Python-2.0` / MIT | Pinned dependencies; licenses retained below |
| MongoDB Community 8.0.17 image | SSPL-1.0 server; separately licensed components | External container; Apache-2.0 does not replace SSPL |
| `pymongo` 4.20.2 / `dnspython` 2.9.2 | Apache-2.0 / ISC | Pinned dependencies; licenses retained below |
| mongo-express 1.0.2 image | MIT application; Node.js 18 and npm dependencies separately licensed | Optional external container for browsing MongoDB read-only ([mongo-ui.sh](../code/automations/mongo-ui.sh)); not used by any check; license retained below |

No model weights, training data, embeddings or hosted AI services ship with the
project. The AI tool's terms, public-code-match settings and legal rights in its
output were not independently audited.

## Pinned upstream adaptation

Source: [graphrag-ontology-evolution-example at 42243f927d5ef05964766bfb9914bcb3bd03f0cd](https://github.com/thomassuedbroecker/graphrag-ontology-evolution-example/tree/42243f927d5ef05964766bfb9914bcb3bd03f0cd).
Files and the Apache-2.0 LICENSE and NOTICE were inspected in a local source archive
before adaptation; input SHA-256 hashes are in
[source-hashes.json](../data/source-hashes.json). This shows which local inputs were
used; it does not cryptographically verify the archive's origin. The upstream
repository was not changed.

| Upstream path | Destination | Changes made |
| --- | --- | --- |
| `data/ontologies/v1.json` | `data/ontologies/1.0.0.json`, `1.0.1.json`; expected exports | Keep Company/Service/Destination and OFFERS/VISITS; map version 1 to 1.0.0; add local versions, explicit properties, ownership and the incoming OFFERS dependency; add the documentation-only patch |
| `data/documents/company.json`, `lunar.json` | `data/states/S0.json`; `expected/S0.json`, query oracles | Keep entity names, IDs and facts; merge shared ownership; add stable fact IDs and boolean `confirmed`; omit prose, fingerprints and source-version fields |
| `data/scenarios/new-service/documents/company.json`, `lunar.json` | `data/states/S1.json`, `S2.json`; expected exports and oracles | Keep the photography service and its OFFERS fact; S2 binds the same data to ontology 1.0.1 |
| `data/ontologies/v2.json` | `data/ontologies/1.1.0.json`, `expected/S3.json` | Keep Training and Service REQUIRES Training; add explicit properties, local 1.0.0 schemas and the Training dependency; drop upstream approval strings |
| `data/scenarios/training-requirement/candidates/training.json` | `data/states/S3.json`, `expected/S3.json`, `expected/S3-queries.json` | Keep IDs, names and one requirement; merge ownership into Lunar Excursions; add stable fact ID and boolean `confirmed` |
| `data/scenarios/training-requirement/{v1-passage/training.json,lunar-training-policy.md}` | Inspection only | Context for text-only versus structured meaning; no prose copied |
| `data/scenarios/breaking-change/v3-breaking.json` | `data/ontologies/2.0.0.json`, `states/S4.json`, `expected/S4*.json` | Adapt the TRAVELS_TO rename over S3; new local schema 1.0.0; keep fact ID, owners, properties and endpoints; omit upstream approval and extends |
| Same source | `data/proposals/upstream-endpoint-rejection.json`, `expected/impact-endpoint.json` | The separate Destination REQUIRES Training proposal, reported and rejected without an invented transformation |
| `labs/09-breaking-ontology-change.md` | Inspection only | Context for rename versus meaning change; no text or code copied |
| `LICENSE`, `NOTICE` | `third_party/graphrag-ontology-evolution-example/` | Unmodified copies |

The original NOTICE credits the fictional company overview to
`thomassuedbroecker/galaxium-travels-graph-rag-watsonx-ai-example` under Apache-2.0;
that attribution is kept in full. No upstream Python, GraphRAG stack, model assets or
runtime configuration was copied.

## Retained third-party notices

Compatibility and license sources inspected before pinning:
[Neo4j driver compatibility](https://neo4j.com/docs/python-manual/current/install/),
[driver 6.4.0](https://pypi.org/project/neo4j/6.4.0/),
[pytz 2026.6](https://pypi.org/project/pytz/2026.6/),
[Neo4j Docker editions](https://neo4j.com/docs/operations-manual/current/docker/introduction/),
[MongoDB image](https://hub.docker.com/_/mongo),
[PyMongo compatibility](https://www.mongodb.com/docs/drivers/compatibility/?driver-language=python&python-driver-framework=pymongo),
[PyMongo 4.20.2](https://pypi.org/project/pymongo/4.20.2/),
[dnspython 2.9.2](https://pypi.org/project/dnspython/2.9.2/),
[MongoDB SSPL text](https://github.com/mongodb/mongo/blob/r8.0.17/LICENSE-Community.txt),
[mongo-express image](https://hub.docker.com/_/mongo-express),
[mongo-express repository](https://github.com/mongo-express/mongo-express).

| Origin | Retained in | Modifications |
| --- | --- | --- |
| Installed `neo4j-6.4.0.dist-info/licenses/` (LICENSE.txt, LICENSE.APACHE2.txt, LICENSE.PYTHON.txt, NOTICE.txt) | [third_party/neo4j-6.4.0/](../third_party/neo4j-6.4.0/) | None; byte-equal to the installed wheel |
| Installed `pytz-2026.6.dist-info/licenses/LICENSE.txt` | [third_party/pytz-2026.6/](../third_party/pytz-2026.6/) | None |
| `neo4j:5.26.0-community@sha256:5a015e53…`, `/var/lib/neo4j/{LICENSE.txt,LICENSES.txt,NOTICE.txt}` | [third_party/neo4j-5.26.0-community/](../third_party/neo4j-5.26.0-community/) | None; copied with read-only container commands |
| Installed `pymongo-4.20.2.dist-info/licenses/LICENSE` | [third_party/pymongo-4.20.2/](../third_party/pymongo-4.20.2/) | None |
| Installed `dnspython-2.9.2.dist-info/licenses/LICENSE` | [third_party/dnspython-2.9.2/](../third_party/dnspython-2.9.2/) | None |
| `mongo:8.0.17@sha256:9814652e…`, `/usr/share/doc/mongodb-org-server/copyright`; `mongodb/mongo` tag `r8.0.17` `LICENSE-Community.txt`, `README.third_party.md` | [third_party/mongodb-8.0.17/](../third_party/mongodb-8.0.17/) | None |
| `mongo-express:1.0.2@sha256:1b23d797…`, `/app/LICENSE.md` (SHA-256 `dc347f62…`) | [third_party/mongo-express-1.0.2/](../third_party/mongo-express-1.0.2/) | None; copied with a read-only container command |

Exact versions, source paths and hashes are recorded in
[runtime-inventory.json](../data/evaluation/result/runtime-inventory.json),
[mongodb-runtime-inventory.json](../data/evaluation/result/mongodb-runtime-inventory.json)
and [mongodb-notices.json](../data/evaluation/result/mongodb-notices.json). The
[runtime inspection](../data/evaluation/result/regression-runtime.json) confirmed that
the running images match the pinned digests and that the four server notices match
bytes read from those images. The
[regression audit](../code/automations/audit-regression.py) compares executed package
versions with the pins and the retained wheel, server and upstream notices with these
hash inventories.

## Known gaps before any release

| Gap | Impact | Action before release |
| --- | --- | --- |
| No complete image, OS, Java, mongosh or Node SBOM; no license or similarity scan | Component and source-match review incomplete | Generate an image and dependency inventory and review it |
| Supplied material and archive origin not independently authenticated; no generated-code similarity review | Ownership and attribution assurance partial; no specific infringement known | Review supplied rights and source evidence |
| Local files outside git (`.github/modernize/`, `.venv/`, `.env`, `reader-*` lab outputs) | Packaging the working folder instead of the git tree could add unreviewed or private content | Publish from the git tree only |
| Human review of this inventory pending | Not legal certification or permission to publish | Review before relying on it |

Jurisdiction-specific legal effects were not assessed.

## Contributions

Contributions use Apache-2.0 unless agreed otherwise. Keep copyright and SPDX
notices, and record any copied source with its revision, license and modifications.
Record AI assistance and human review separately. Do not assert a CLA, DCO sign-off,
rights assignment or review that has not happened.
