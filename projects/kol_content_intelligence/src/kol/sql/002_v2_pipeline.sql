CREATE TABLE v2_taxonomies (
  taxonomy_id text NOT NULL, version text NOT NULL, document jsonb NOT NULL,
  PRIMARY KEY(taxonomy_id,version)
);
CREATE TABLE v2_contents (
  run_id text NOT NULL, content_key text NOT NULL, creator_id text NOT NULL,
  source text NOT NULL, published_at timestamptz NOT NULL, observed_at timestamptz NOT NULL,
  source_revision text NOT NULL, request jsonb NOT NULL, desired_job_id text,
  PRIMARY KEY(run_id,content_key)
);
CREATE TABLE v2_jobs (
  sequence bigserial UNIQUE, job_id text PRIMARY KEY, run_id text NOT NULL,
  content_key text NOT NULL, request jsonb NOT NULL, policy jsonb NOT NULL,
  state text NOT NULL DEFAULT 'queued', attempts integer NOT NULL DEFAULT 0,
  lease_until timestamptz, result jsonb, error jsonb, served_release text,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(run_id,content_key) REFERENCES v2_contents(run_id,content_key),
  CHECK(state IN ('queued','running','awaiting_sink','completed','failed','superseded'))
);
CREATE INDEX v2_jobs_pending ON v2_jobs(state,lease_until,sequence);
CREATE TABLE v2_current (
  run_id text NOT NULL, content_key text NOT NULL, job_id text NOT NULL REFERENCES v2_jobs(job_id),
  PRIMARY KEY(run_id,content_key)
);
CREATE TABLE v2_outbox (
  id bigserial PRIMARY KEY, event_key text UNIQUE NOT NULL,
  topic text NOT NULL, body jsonb NOT NULL, delivered boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE v2_imports (
  import_id text PRIMARY KEY, run_id text NOT NULL, source_run text NOT NULL,
  options jsonb NOT NULL, state text NOT NULL DEFAULT 'queued', report jsonb, error jsonb,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
