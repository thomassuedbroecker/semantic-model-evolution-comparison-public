#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
cd "$(dirname "$0")/../.."
"${PYTHON:-python3}" -m venv .venv
exec .venv/bin/python -m pip install -r code/requirements-mongodb.txt
