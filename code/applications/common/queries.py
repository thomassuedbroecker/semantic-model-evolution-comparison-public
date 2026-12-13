# SPDX-License-Identifier: Apache-2.0
"""Selected-ontology query capability resolution; no query answers computed here."""
import json
from pathlib import Path


class UnsupportedQuery(ValueError):
    """Known catalog query has no meaning in the selected ontology."""


def resolve_query(query_id, ontology):
    catalog = json.loads((Path(__file__).resolve().parents[3] / 'data/queries.json').read_text())
    if query_id not in catalog:
        raise KeyError(f'Unknown query: {query_id}')
    spec = catalog[query_id]
    endpoint = 'Company'
    for relation in spec['path']:
        schema = ontology['relationships'].get(relation)
        if not schema or schema['source'] != endpoint:
            raise UnsupportedQuery(f'{query_id} unsupported by ontology {ontology["version"]}')
        endpoint = schema['target']
    return spec
