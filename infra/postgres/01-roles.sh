#!/bin/sh
set -eu
# Official Postgres entrypoint runs this only for a new data directory.
# psql variable quoting avoids interpreting special characters as SQL.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv identity_password IDENTITY_DB_PASSWORD
\getenv reader_password READER_DB_PASSWORD
CREATE ROLE bizops_identity LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS PASSWORD :'identity_password';
CREATE ROLE bizops_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS PASSWORD :'reader_password';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE CONNECT, TEMPORARY ON DATABASE :"DBNAME" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"DBNAME" TO bizops_identity, bizops_reader;
SQL
