-- Runs once, when the database is first created.
CREATE TABLE predictions (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    question TEXT NOT NULL,
    as_of DATE NOT NULL,
    text_version TEXT,
    basis TEXT NOT NULL,
    model_version TEXT NOT NULL
);

-- The MLflow server's records (Session 06).
CREATE DATABASE mlflow;
