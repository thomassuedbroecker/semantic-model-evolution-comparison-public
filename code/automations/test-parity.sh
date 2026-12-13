#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/code:$PWD/code/applications${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1
exec "${PYTHON:-.venv/bin/python}" code/tests/check_parity.py "$@"
