#!/bin/sh
set -eu
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  # Dedicated, initially empty volume; never remove another node's data.
  export PGPASSWORD="$REPLICATION_PASSWORD"
  until pg_isready -h postgres -U postgres; do sleep 1; done
  pg_basebackup -h postgres -U replicator -D "$PGDATA" -Fp -Xs -P -R --checkpoint=fast
  chmod 700 "$PGDATA"
fi
exec postgres -c hot_standby=on
