#!/bin/sh
# Create the restricted application runtime role.
#
# Executed by the official PostgreSQL entrypoint only on first initialization
# of an empty data volume. If a persistent volume already exists, this script
# does not run again; recreate the role manually or reset the volume
# deliberately (see docs/development/database-and-migrations.md).
set -eu

: "${POSTGRES_DB:?POSTGRES_DB must be set}"
: "${APP_DB_USER:?APP_DB_USER must be set}"
: "${APP_DB_PASSWORD:?APP_DB_PASSWORD must be set}"

psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=runtime_user="$APP_DB_USER" \
  --set=runtime_password="$APP_DB_PASSWORD" \
  --set=database_name="$POSTGRES_DB" <<'EOSQL'
SELECT format(
  'CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS',
  :'runtime_user',
  :'runtime_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'runtime_user')
\gexec

-- Keep the attributes correct even if the role already existed.
ALTER ROLE :"runtime_user"
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

GRANT CONNECT ON DATABASE :"database_name" TO :"runtime_user";
GRANT USAGE ON SCHEMA public TO :"runtime_user";
REVOKE CREATE ON SCHEMA public FROM :"runtime_user";

-- Future tables created by the migration role are usable by the runtime role,
-- but RLS policies still decide which rows are visible.
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"runtime_user";
EOSQL

echo "Runtime role ${APP_DB_USER} is ready (no superuser, no BYPASSRLS)."
