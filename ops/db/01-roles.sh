#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname estate <<'SQL'
CREATE ROLE estate_migrator LOGIN;
CREATE ROLE estate_app LOGIN;
DO $$ BEGIN EXECUTE format('ALTER ROLE estate_migrator PASSWORD %L',trim(pg_read_file('/run/secrets/migrator')));EXECUTE format('ALTER ROLE estate_app PASSWORD %L',trim(pg_read_file('/run/secrets/app'))); END $$;
REVOKE ALL ON DATABASE estate FROM PUBLIC;
GRANT CONNECT ON DATABASE estate TO estate_migrator,estate_app;
GRANT TEMPORARY ON DATABASE estate TO estate_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE,CREATE ON SCHEMA public TO estate_migrator;
GRANT USAGE ON SCHEMA public TO estate_app;
ALTER DEFAULT PRIVILEGES FOR ROLE estate_migrator IN SCHEMA public GRANT SELECT,INSERT,UPDATE,DELETE ON TABLES TO estate_app;
ALTER DEFAULT PRIVILEGES FOR ROLE estate_migrator IN SCHEMA public GRANT USAGE,SELECT ON SEQUENCES TO estate_app;
SQL
