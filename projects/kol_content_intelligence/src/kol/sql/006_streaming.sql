-- Existing jobs deliberately keep unknown timing/mode as NULL.
ALTER TABLE v2_jobs ADD COLUMN ingested_at timestamptz;
ALTER TABLE v2_jobs ADD COLUMN started_at timestamptz;
ALTER TABLE v2_jobs ADD COLUMN finished_at timestamptz;
ALTER TABLE v2_jobs ADD COLUMN stream_mode text CHECK(stream_mode IN ('live','replay'));
CREATE INDEX v2_jobs_finished ON v2_jobs(finished_at) WHERE state='completed';
CREATE INDEX v2_raw_outbox ON v2_outbox(event_key,created_at) WHERE topic='content.v2.raw';
ALTER TABLE v2_collection_items ADD COLUMN accepted_at timestamptz;
ALTER TABLE v2_collection_items ALTER COLUMN accepted_at SET DEFAULT now();
CREATE TABLE v2_raw_receipts(
  job_id text PRIMARY KEY, received_at timestamptz DEFAULT now(),
  origin text NOT NULL DEFAULT 'normalization' CHECK(origin IN ('normalization','historical_job'))
);
INSERT INTO v2_raw_receipts(job_id,received_at,origin) SELECT job_id,NULL,'historical_job' FROM v2_jobs;

CREATE TABLE v2_profile_contributions (
  content_key text PRIMARY KEY, job_id text NOT NULL,
  source text NOT NULL, creator_id text NOT NULL, published_day date NOT NULL,
  taxonomy_id text NOT NULL, taxonomy_version text NOT NULL, model_version text NOT NULL,
  status text NOT NULL, nodes jsonb NOT NULL
);
CREATE TABLE v2_profile_buckets (
  source text NOT NULL, creator_id text NOT NULL, published_day date NOT NULL,
  taxonomy_id text NOT NULL, taxonomy_version text NOT NULL, model_version text NOT NULL,
  kind text NOT NULL CHECK(kind IN ('node','status')), label text NOT NULL,
  contents bigint NOT NULL CHECK(contents>=0),
  PRIMARY KEY(source,creator_id,published_day,taxonomy_id,taxonomy_version,model_version,kind,label)
);
-- Backfill the same cross-run source selection as creator_profiles.CANONICAL.
WITH ranked AS (
  SELECT c.*,j.state,j.result,j.sequence,
    row_number() OVER(PARTITION BY c.content_key
      ORDER BY c.observed_at DESC,j.sequence DESC NULLS LAST,c.run_id DESC) AS rank
  FROM v2_contents c LEFT JOIN v2_jobs j ON j.job_id=c.desired_job_id
), ready AS (
  SELECT *,result->'result'->'analysis' AS a FROM ranked WHERE rank=1 AND state='completed'
)
INSERT INTO v2_profile_contributions
SELECT content_key,desired_job_id,source,creator_id,
  (published_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
  a->>'taxonomy_id',a->>'taxonomy_version',a->>'model_version',a->>'status',
  COALESCE((SELECT jsonb_agg(DISTINCT node) FROM jsonb_array_elements(a->'topic_paths') p,
    LATERAL jsonb_array_elements_text(p) node),'[]'::jsonb)
FROM ready;
INSERT INTO v2_profile_buckets
SELECT source,creator_id,published_day,taxonomy_id,taxonomy_version,model_version,
  kind,label,count(*) FROM (
    SELECT c.*,'status' AS kind,status AS label FROM v2_profile_contributions c
    UNION ALL
    SELECT c.*,'node',node FROM v2_profile_contributions c,
      LATERAL jsonb_array_elements_text(nodes) node
  ) items
GROUP BY source,creator_id,published_day,taxonomy_id,taxonomy_version,model_version,kind,label;
