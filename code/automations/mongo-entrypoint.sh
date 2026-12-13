#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
if [ ! -s /data/configdb/replica-key ]; then
  umask 077
  openssl rand -base64 512 > /data/configdb/replica-key
fi
chown mongodb:mongodb /data/configdb/replica-key
chmod 400 /data/configdb/replica-key
exec /usr/local/bin/docker-entrypoint.sh mongod --replSet rs0 --bind_ip_all --port "$MONGODB_PORT" --keyFile /data/configdb/replica-key
