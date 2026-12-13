# Fixtures and expected outputs

[Home](../README.md) · [Labs](../docs/labs/README.md) · [Architecture](../docs/architecture.md) · [Key learnings](../docs/key-learnings.md) · [Evidence](evaluation/README.md)

Modified and adapted from Apache-2.0 upstream material. See the
[license and source mapping](../docs/licenses.md), the [root NOTICE](../NOTICE) and the
[original NOTICE](../third_party/graphrag-ontology-evolution-example/NOTICE). This
notice applies to the JSON files in this directory and its subdirectories.

| Path | Contents |
| --- | --- |
| [ontologies/](ontologies/) | Ontology 1.0.0, 1.0.1, 1.1.0 and 2.0.0 |
| [states/](states/) | The content of S0–S4, each a complete batch |
| [queries.json](queries.json) | The query catalog: start entity and relationship path per query |
| [expected/](expected/) | Independent oracles: exact exports and query rows per state, and the two impact reports |
| [proposals/](proposals/) | The upstream endpoint proposal that the planner rejects |
| [source-hashes.json](source-hashes.json) | SHA-256 of the upstream inputs |
| [evaluation/](evaluation/README.md) | The recorded runs and their raw reports |

These files are inputs and oracles only. Backend results always come from real
Cypher and MongoDB queries over persisted data; the offline fixture check is not
backend acceptance.

## The states

- **S0** is the baseline. **S1** adds Lunar Photography Tours and its OFFERS fact;
  the new service has no VISITS destination, because the source adds only OFFERS.
- **S2** keeps S1's content under ontology 1.0.1, which changes only the VISITS
  description. Machine checks cannot establish that the new wording means the same;
  that review is open.
- **S3** (ontology 1.1.0) adds the Training `lunar-surface-safety` and a Service
  REQUIRES Training fact. The new source `lunar-training-policy` owns the Training,
  the REQUIRES fact and a shared declaration of Lunar Excursions; merging that
  ownership changes the Lunar Excursions record revision in S3. No course duration,
  completion status or certification facts are invented.
- **S4** (ontology 2.0.0) renames VISITS to TRAVELS_TO. The fact keeps its logical
  ID (which still contains the old name), its owners, endpoints and properties; only
  its type and content revision change. TRAVELS_TO starts at local schema 1.0.0.
- [proposals/upstream-endpoint-rejection.json](proposals/upstream-endpoint-rejection.json)
  would move REQUIRES to Destination → Training. It has no valid transformation; the
  exact impacts are in `expected/impact-rename.json` and `expected/impact-endpoint.json`.

## Rules the fixtures follow

- Entities and facts share one ID namespace. A shared entity is declared once with
  all its owners; duplicate IDs are rejected, even identical ones. Each owner is a
  declared source.
- Every entity requires a string `name` and allows an optional nullable
  `description`; an empty string is still a string. Every relationship requires a
  boolean `confirmed`. Both endpoints must be owned by every owner of a relationship.
- Every Service needs at least one incoming OFFERS; every Training at least one
  incoming REQUIRES. Not every Service needs training.
- Local schemas start at 1.0.0. A documentation change does not change a local schema.
- Sources, owners and membership are unordered; property arrays keep order and
  duplicates. Separate facts stay separate even with equal endpoints. Unknown fields,
  including physical timestamps or storage IDs, are rejected.
- A content ID hashes the whole accepted data document, including ownership but not
  ontology bindings. A record revision hashes one record. A state ID hashes the
  parent, the ontology definition and the content.

## Queries

| Query | Path from `galaxium` | Supported in |
| --- | --- | --- |
| `company_services` | OFFERS | S0–S4 |
| `company_destinations` | OFFERS, VISITS | S0–S3 |
| `company_training_requirements` | OFFERS, REQUIRES | S3–S4 |
| `company_travel_destinations` | OFFERS, TRAVELS_TO | S4 |

All return `{id, name}` rows, one row per matched path, sorted for comparison.
Missing versus null and number versus boolean stay distinct. A query whose path the
selected ontology does not define raises `UnsupportedQuery` rather than returning an
empty list; an unknown query ID raises `KeyError`.
