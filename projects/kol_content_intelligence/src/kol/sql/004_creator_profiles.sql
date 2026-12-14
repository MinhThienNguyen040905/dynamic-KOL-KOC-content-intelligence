-- Read indexes only: historical runs/jobs remain unchanged.
CREATE INDEX v2_contents_creator_observed
  ON v2_contents(source,creator_id,observed_at DESC);
CREATE INDEX v2_contents_content_observed
  ON v2_contents(content_key,observed_at DESC);
CREATE INDEX v2_jobs_content_history
  ON v2_jobs(content_key,sequence DESC) WHERE state='completed';
