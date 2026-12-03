-- Bootstrap local roles matching AWS RDS dev (infra/bootstrap/README.md)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_user') THEN
        CREATE ROLE app_user LOGIN PASSWORD 'app_password';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crawler_writer') THEN
        CREATE ROLE crawler_writer LOGIN PASSWORD 'crawler_password';
    END IF;
END
$$;

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS ingestion;

GRANT ALL PRIVILEGES ON DATABASE medibridge TO app_user;
GRANT ALL ON SCHEMA public TO app_user;
GRANT ALL ON SCHEMA ingestion TO app_user;
GRANT USAGE ON SCHEMA ingestion TO crawler_writer;
ALTER DEFAULT PRIVILEGES IN SCHEMA ingestion
    GRANT SELECT, INSERT, UPDATE ON TABLES TO crawler_writer;
