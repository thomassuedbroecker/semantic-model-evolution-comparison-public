#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Start or stop a read-only mongo-express browser UI next to a running learning,
# regression or parity instance. learning-runner.py and run-regression.py call it
# automatically, so the UI is available in every lab. The UI holds no data of its own; stopping it leaves the
# instance's containers and volumes untouched.
set -eu
cd "$(dirname "$0")"
usage() { echo 'Usage: mongo-ui.sh up|down|status <instance> <port-offset>' >&2; exit 2; }
[ $# -eq 3 ] || usage
action=$1 instance=$2 offset=$3
case "$action" in up|down|status) ;; *) usage ;; esac
case "$instance" in ''|*[!a-z0-9-]*) echo 'Invalid instance' >&2; exit 2 ;; esac
case "$offset" in ''|*[!0-9]*) echo 'port-offset must be 0..10000' >&2; exit 2 ;; esac
[ "$offset" -le 10000 ] || { echo 'port-offset must be 0..10000' >&2; exit 2; }

target="semantic-evolution-parity-$instance"
project="$target-mongo-ui"
export MONGODB_PORT=$((47017 + offset)) MONGO_UI_PORT=$((48081 + offset)) MONGO_UI_NETWORK="${target}_default"

if [ "$action" = down ]; then
  # Compose interpolates the file even for down; dummy values never reach a container.
  MONGODB_USER=unused MONGODB_PASSWORD=unused MONGO_UI_SECRET=unused exec docker compose -p "$project" -f compose.mongo-ui.yaml down
fi
if [ "$action" = status ]; then
  # Compose interpolates the file even for ps; dummy values never reach a container.
  MONGODB_USER=unused MONGODB_PASSWORD=unused MONGO_UI_SECRET=unused exec docker compose -p "$project" -f compose.mongo-ui.yaml ps
fi

docker network inspect "$MONGO_UI_NETWORK" >/dev/null 2>&1 || { echo "Instance network $MONGO_UI_NETWORK not found; is $instance running?" >&2; exit 1; }
# The same MongoDB user and password from .env open the database and the UI login.
MONGODB_USER=$(python3 -I ../applications/common/local_env.py mongodb-user)
MONGODB_PASSWORD=$(python3 -I ../applications/common/local_env.py mongodb)
MONGO_UI_SECRET=$(openssl rand -hex 24)
export MONGODB_USER MONGODB_PASSWORD MONGO_UI_SECRET
docker compose -p "$project" -f compose.mongo-ui.yaml up -d
echo "mongo-express (read-only): http://localhost:$MONGO_UI_PORT  user: $MONGODB_USER  password: MONGODB_PASSWORD from code/automations/.env"
