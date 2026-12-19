#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -U postgres -d musichub -v ap="$AUTH_PASSWORD" -v mp="$MONITOR_PASSWORD" <<'SQL'
CREATE ROLE auth_app LOGIN PASSWORD :'ap';
CREATE ROLE monitor LOGIN PASSWORD :'mp';
GRANT pg_monitor TO monitor;
CREATE SCHEMA identity AUTHORIZATION auth_app;
CREATE TABLE identity.users (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 username varchar(80) UNIQUE NOT NULL,
 password_hash text NOT NULL,
 role text NOT NULL CHECK(role IN ('viewer','editor','admin')),
 active boolean NOT NULL DEFAULT true
);
CREATE TABLE identity.sessions (
 token_hash char(64) PRIMARY KEY,
 user_id bigint NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL
);
CREATE TABLE identity.role_permissions (
 role text NOT NULL, permission text NOT NULL, PRIMARY KEY(role,permission)
);
INSERT INTO identity.role_permissions VALUES
 ('viewer','catalog:read'),('viewer','playlist:read'),('viewer','statistics:read'),
 ('editor','catalog:read'),('editor','catalog:write'),('editor','playlist:read'),
 ('editor','playlist:write'),('editor','statistics:read'),
 ('admin','catalog:read'),('admin','catalog:write'),('admin','playlist:read'),
 ('admin','playlist:write'),('admin','statistics:read'),('admin','users:manage');
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA identity TO auth_app;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA identity TO auth_app;
SQL
printf '\nhost replication replicator 172.28.62.0/24 scram-sha-256\n' >> "$PGDATA/pg_hba.conf"
