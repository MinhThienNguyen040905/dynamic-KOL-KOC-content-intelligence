-- Optional, externally served comment analysis. Never contributes to content topic profiles.
CREATE TABLE v2_comment_collections (
  collection_id text PRIMARY KEY, content_key text NOT NULL,
  source text NOT NULL, source_id text NOT NULL, creator_id text NOT NULL,
  post_revision text NOT NULL, post_context jsonb NOT NULL,
  state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','completed','failed')),
  sample_limit integer NOT NULL CHECK(sample_limit BETWEEN 1 AND 20),
  sampling_policy text NOT NULL DEFAULT 'platform_default_top_level',
  report jsonb, error_code text, claim_token text, lease_until timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz
);
CREATE UNIQUE INDEX v2_comment_collection_active ON v2_comment_collections(content_key)
  WHERE state IN ('queued','running');
CREATE INDEX v2_comment_collection_post ON v2_comment_collections(content_key,created_at DESC);
CREATE TABLE v2_comment_dispatches (
  dispatch_id text PRIMARY KEY, collection_ids jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE v2_comment_jobs (
  job_id text PRIMARY KEY, provider_fingerprint text NOT NULL,
  request jsonb NOT NULL, result jsonb,
  state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','completed','failed','budget_wait')),
  error_code text, claim_token text, lease_until timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz
);
CREATE TABLE v2_comment_items (
  collection_id text NOT NULL REFERENCES v2_comment_collections(collection_id),
  comment_key text NOT NULL, revision text NOT NULL, position integer NOT NULL,
  body jsonb NOT NULL, job_id text REFERENCES v2_comment_jobs(job_id), ref text,
  PRIMARY KEY(collection_id,comment_key)
);
CREATE TABLE v2_comment_attempts (
  attempt_id text PRIMARY KEY, job_id text NOT NULL UNIQUE REFERENCES v2_comment_jobs(job_id),
  budget_day date NOT NULL, state text NOT NULL DEFAULT 'reserved',
  http_status integer, error_code text, usage jsonb,
  created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz
);
CREATE INDEX v2_comment_budget ON v2_comment_attempts(budget_day);
CREATE TABLE v2_comment_workers (
  name text PRIMARY KEY, heartbeat timestamptz NOT NULL DEFAULT now(), details jsonb NOT NULL
);
