-- Each Airflow dispatcher run owns an immutable batch for safe task retries.
CREATE TABLE v2_collection_dispatches (
  dispatch_id text PRIMARY KEY,
  task_ids jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
