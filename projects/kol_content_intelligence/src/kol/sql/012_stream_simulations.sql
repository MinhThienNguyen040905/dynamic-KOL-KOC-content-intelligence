CREATE TABLE v2_stream_simulations (
  simulation_id text PRIMARY KEY, run_id text NOT NULL UNIQUE,
  source_run text NOT NULL, content_limit integer NOT NULL CHECK(content_limit BETWEEN 1 AND 1000),
  interval_seconds integer NOT NULL CHECK(interval_seconds BETWEEN 1 AND 3600),
  policy jsonb NOT NULL, state text NOT NULL DEFAULT 'queued'
    CHECK(state IN ('queued','preparing','running','sent','stopped','failed')),
  prepared jsonb, sent integer NOT NULL DEFAULT 0, report jsonb, error_code text,
  claim_token text, lease_until timestamptz, next_send_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX v2_stream_simulation_active ON v2_stream_simulations((true))
  WHERE state IN ('queued','preparing','running');
