#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Scope all lifecycle operations to this project's own volumes.
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
  up) action=up ;;
  stop) action=stop ;;
  restart) action=restart ;;
  status) action=ps ;;
  reset) action=down ;;
  *) echo 'Usage: containers.sh up|stop|restart|status|reset [local|parity]' >&2; exit 2 ;;
esac
mode=${2:-local}
case "$mode" in local|parity) ;; *) echo 'Expected local or parity' >&2; exit 2 ;; esac
if [ "$mode" = parity ]; then
  export NEO4J_BOLT_PORT=${PARITY_BOLT_PORT:-37687} NEO4J_HTTP_PORT=${PARITY_HTTP_PORT:-37474} MONGODB_PORT=${PARITY_MONGODB_PORT:-47017}
  export COMPOSE_PROFILES=mongodb
fi
if [ "${COMPOSE_PROFILES:-}" = mongodb ]; then
  : "${MONGODB_PASSWORD:?Export MONGODB_PASSWORD}"
fi
# Missing credentials fail closed. No default credential is committed.
: "${NEO4J_PASSWORD:?Export NEO4J_PASSWORD (or use Compose directly with a local .env)}"
project="semantic-evolution-$mode"
if [ "$mode" = parity ] && [ -n "${PARITY_INSTANCE:-}" ]; then
  case "$PARITY_INSTANCE" in *[!a-z0-9-]*) echo 'Invalid parity instance' >&2; exit 2 ;; esac
  project="$project-$PARITY_INSTANCE"
fi
case "$action" in
  up) exec docker compose -p "$project" -f compose.yaml up -d --wait --wait-timeout 360 ;;
  restart)
    docker compose -p "$project" -f compose.yaml restart
    exec docker compose -p "$project" -f compose.yaml up -d --wait --wait-timeout 360 ;;
  down) exec docker compose -p "$project" -f compose.yaml down --volumes ;;
  *) exec docker compose -p "$project" -f compose.yaml "$action" ;;
esac
