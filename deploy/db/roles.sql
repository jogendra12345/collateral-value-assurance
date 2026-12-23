-- DB-002: the two roles of CVA. The postgres image runs this once, with psql, when
-- the data volume is first created. Passwords come from the secret files (PLT-016).
\set migration_password `cat /run/secrets/db_migration_password`
\set runtime_password `cat /run/secrets/db_runtime_password`
CREATE ROLE cva_migration LOGIN PASSWORD :'migration_password';
CREATE ROLE cva_runtime LOGIN PASSWORD :'runtime_password';
REVOKE ALL ON DATABASE :"DBNAME" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"DBNAME" TO cva_migration, cva_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO cva_migration;
GRANT USAGE ON SCHEMA public TO cva_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE cva_migration IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO cva_runtime;
