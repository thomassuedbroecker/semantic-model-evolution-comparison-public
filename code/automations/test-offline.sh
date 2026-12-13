#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Dependency-free offline contract checks only.
set -eu
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/code/applications${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1
export OFFLINE_COMMAND="./code/automations/test-offline.sh $*"
exec "${PYTHON:-python3}" code/automations/check_offline.py "$@"
