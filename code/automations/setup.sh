#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# One-step preparation for the labs: check Python, create the shared .venv,
# install both pinned driver sets, verify them and run the offline checks.
# It never starts, stops or removes a container and never touches volumes.
#
# Usage: ./code/automations/setup.sh
#   PYTHON=/path/to/python3.14 ./code/automations/setup.sh   (other interpreter)
#   VENV=/some/dir ./code/automations/setup.sh               (other location)
set -eu
cd "$(dirname "$0")/../.."
python=${PYTHON:-python3}
venv=${VENV:-.venv}
required=3.14.2

step() { printf '\n==> %s\n' "$*"; }
fail() { printf 'setup: %s\n' "$*" >&2; exit 1; }

step "1/5 Python interpreter ($python)"
command -v "$python" >/dev/null 2>&1 || fail "'$python' not found; install Python $required or set PYTHON=/path/to/python3.14"
found=$("$python" -c 'import platform; print(platform.python_version())')
case "$found" in
  "$required") echo "Python $found (pinned $required)" ;;
  3.14.*) echo "warning: Python $found found; the labs were recorded with $required" ;;
  *) fail "Python $found found; Python 3.14 (pinned $required) is required. Set PYTHON=/path/to/python3.14" ;;
esac

step "2/5 Virtual environment $venv"
if [ -x "$venv/bin/python" ]; then
  existing=$("$venv/bin/python" -c 'import platform; print(platform.python_version())')
  [ "$existing" = "$found" ] || fail "$venv exists with Python $existing, not $found; move it away or set VENV to a new directory"
  echo "reusing existing $venv (Python $existing)"
else
  "$python" -m venv "$venv"
  echo "created $venv"
fi

step "3/5 Pinned drivers (Neo4j and MongoDB)"
"$venv/bin/python" -m pip install --disable-pip-version-check --quiet \
  -r code/requirements-neo4j.txt -r code/requirements-mongodb.txt
"$venv/bin/python" -m pip check --disable-pip-version-check
"$venv/bin/python" - <<'EOF'
from importlib.metadata import version
from pathlib import Path
pinned = dict(line.split('==') for f in ('code/requirements-neo4j.txt', 'code/requirements-mongodb.txt')
              for line in Path(f).read_text().split() if '==' in line)
wrong = {name: version(name) for name, want in pinned.items() if version(name) != want}
for name in pinned:
    print(f'{name} {version(name)}')
if wrong:
    raise SystemExit(f'setup: unexpected versions {wrong}; expected {pinned}')
EOF

step "4/5 Offline checks (no database needed)"
log="$venv/setup-offline-check.log"
if "$venv/bin/python" code/automations/check_offline.py >"$log" 2>&1; then
  grep '^Ran ' "$log" || true
  echo "offline checks passed (full output: $log)"
else
  tail -n 20 "$log" >&2
  fail "offline checks failed; full output: $log"
fi
"$venv/bin/python" code/automations/learning-runner.py --help >/dev/null
echo "learning runner ready"

step "5/5 Container engine (checked only, nothing started)"
if docker version --format 'Docker server {{.Server.Version}}' 2>/dev/null && docker compose version 2>/dev/null; then
  echo "container engine reachable"
else
  echo "warning: Docker or Docker Compose is not reachable. The Python setup is done,"
  echo "but the labs need a running Docker-compatible engine with Compose before 'start'."
fi

printf '\nSetup complete. Next: read docs/labs/README.md#what-runs-on-your-machine, then Lab 0.\n'
