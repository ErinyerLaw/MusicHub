#!/bin/sh
set -eu
if [ ! -s "$PGDATA/PG_VERSION" ]; then
 export PGPASSWORD="$REPLICATION_PASSWORD"
 until pg_isready -h "$REPLICATION_SOURCE" -U postgres; do sleep 1; done
 pg_basebackup -h "$REPLICATION_SOURCE" -U replicator -D "$PGDATA" -Fp -Xs -P -R --checkpoint=fast
 chmod 700 "$PGDATA"
fi
exec postgres -c hot_standby=on
