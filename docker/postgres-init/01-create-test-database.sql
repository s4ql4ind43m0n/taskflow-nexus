-- Runs once, when the Postgres volume is first initialised.
-- A separate database for the test suite (TEST_DATABASE_URL), so running the
-- tests never touches the application's data in the `taskflow` database.
CREATE DATABASE taskflow_test OWNER taskflow;
