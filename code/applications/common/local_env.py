# SPDX-License-Identifier: Apache-2.0
"""Database passwords for local runs, read only from code/automations/.env.

Every lab, test, regression, migration and browser-UI instance uses these two
passwords and MONGODB_USER, so the values a person chose in .env are the ones
that open Neo4j, MongoDB and mongo-express. A missing file or a short password
fails closed. pinned_image() reads the digest-pinned image references from
compose.yaml for evidence lookups. Run as a script with `neo4j`, `mongodb` or `mongodb-user` to print
one value for shell use.
"""
from pathlib import Path
import re
import sys

ENV_FILE = Path(__file__).resolve().parents[2]/'automations/.env'
KEYS = {'neo4j': 'NEO4J_PASSWORD', 'mongodb': 'MONGODB_PASSWORD'}
MIN_LENGTH = 8  # Neo4j rejects shorter passwords.


def read_env(path=ENV_FILE):
    """Parse KEY=VALUE lines; blank lines and # comments are skipped."""
    if not path.is_file():
        raise RuntimeError(f'Missing {path}: copy .env.example to .env and set '
                           + ' and '.join(KEYS.values()))
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key, value = key.strip().removeprefix('export ').strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        values[key] = value
    return values


def passwords(path=ENV_FILE):
    """Return {'neo4j': ..., 'mongodb': ...} from .env or raise RuntimeError."""
    values = read_env(path)
    result = {}
    for name, key in KEYS.items():
        if len(values.get(key, '')) < MIN_LENGTH:
            raise RuntimeError(f'{key} in {path} must be set (minimum {MIN_LENGTH} characters)')
        result[name] = values[key]
    return result


def pinned_image(image, compose=ENV_FILE.parent/'compose.yaml'):
    """The tag@digest reference compose.yaml pins for `image` (e.g. 'mongo:8.0.17').

    Compose pulls by digest, so the bare tag may not exist locally; inspecting the
    pinned reference always finds the image the containers run.
    """
    for line in compose.read_text().splitlines():
        reference = line.strip().removeprefix('image:').strip()
        if reference.startswith(image + '@sha256:'):
            return reference
    raise RuntimeError(f'{image} is not pinned by digest in {compose}')


def mongodb_user(path=ENV_FILE):
    """MONGODB_USER from .env (default "lab"); it creates and opens MongoDB and the UI."""
    user = read_env(path).get('MONGODB_USER') or 'lab'
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', user):
        raise RuntimeError(f'MONGODB_USER in {path} may only use letters, digits, _ . -')
    return user


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in (*KEYS, 'mongodb-user'):
        sys.exit('Usage: local_env.py neo4j|mongodb|mongodb-user')
    try:
        print(mongodb_user() if sys.argv[1] == 'mongodb-user' else passwords()[sys.argv[1]], end='')
    except RuntimeError as error:
        sys.exit(str(error))
