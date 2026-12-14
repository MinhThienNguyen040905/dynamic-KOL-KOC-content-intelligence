CREATE TABLE v2_watches (
  watch_id text PRIMARY KEY, url text NOT NULL UNIQUE, source text NOT NULL,
  enabled boolean NOT NULL DEFAULT true, interval_hours integer NOT NULL DEFAULT 6,
  content_limit integer NOT NULL DEFAULT 10, policy jsonb NOT NULL,
  root_watch_id text, discover_related boolean NOT NULL DEFAULT true,
  next_run_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (interval_hours BETWEEN 1 AND 168), CHECK (content_limit BETWEEN 1 AND 30)
);
CREATE TABLE v2_collection_tasks (
  task_id text PRIMARY KEY, watch_id text NOT NULL REFERENCES v2_watches(watch_id),
  state text NOT NULL DEFAULT 'queued', attempts integer NOT NULL DEFAULT 0,
  claim_token text, lease_until timestamptz, report jsonb, error jsonb,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK(state IN ('queued','running','completed','partial','failed','cancelled'))
);
CREATE UNIQUE INDEX v2_collection_active ON v2_collection_tasks(watch_id)
  WHERE state IN ('queued','running');
CREATE TABLE v2_collection_items (
  task_id text NOT NULL REFERENCES v2_collection_tasks(task_id), item_key text NOT NULL,
  line_number integer NOT NULL,
  content_key text, job_id text, creator_key text, source_revision text,
  disposition text NOT NULL, error_type text, raw_sha256 text NOT NULL,
  PRIMARY KEY(task_id,item_key)
);
CREATE TABLE v2_account_profiles (
  creator_key text PRIMARY KEY, source text NOT NULL, creator_id text NOT NULL,
  url text NOT NULL, display_name text NOT NULL, aliases jsonb NOT NULL, links jsonb NOT NULL,
  snapshot jsonb NOT NULL, observed_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
  UNIQUE(source,creator_id)
);
CREATE TABLE v2_identity_edges (
  left_key text NOT NULL REFERENCES v2_account_profiles(creator_key),
  right_key text NOT NULL REFERENCES v2_account_profiles(creator_key),
  active boolean NOT NULL, evidence jsonb NOT NULL, policy_version text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(left_key,right_key),
  CHECK(left_key<right_key)
);
CREATE TABLE v2_profile_history (
  snapshot_sha text PRIMARY KEY, creator_key text NOT NULL,
  snapshot jsonb NOT NULL, observed_at timestamptz NOT NULL
);
CREATE TABLE v2_identity_audit (
  id bigserial PRIMARY KEY, left_key text NOT NULL, right_key text NOT NULL,
  active boolean NOT NULL, evidence jsonb NOT NULL, policy_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE v2_collector_status (
  name text PRIMARY KEY, heartbeat timestamptz NOT NULL DEFAULT now(),
  available boolean NOT NULL, detail text NOT NULL
);
