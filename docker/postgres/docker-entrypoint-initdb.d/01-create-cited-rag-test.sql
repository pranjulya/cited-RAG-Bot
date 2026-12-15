-- Disposable database for the README integration-test command.
-- The Postgres image runs this only when the data directory is first created.
-- cited_rag stays the application database that Compose migrates.
CREATE DATABASE cited_rag_test OWNER cited_rag;
