#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v cp="$CATALOG_PASSWORD" -v pp="$PLAYLIST_PASSWORD" -v wp="$WORKER_PASSWORD" -v rp="$REPLICATION_PASSWORD" <<'SQL'
CREATE ROLE catalog_app LOGIN PASSWORD :'cp';
CREATE ROLE playlist_app LOGIN PASSWORD :'pp';
CREATE ROLE worker_app LOGIN PASSWORD :'wp';
CREATE ROLE replicator LOGIN REPLICATION PASSWORD :'rp';
SQL
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f /schema.sql
printf '\nhost replication replicator 172.30.62.0/24 scram-sha-256\n' >> "$PGDATA/pg_hba.conf"
