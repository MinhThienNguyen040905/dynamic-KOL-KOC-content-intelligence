ALTER TABLE v2_comment_collections DROP CONSTRAINT v2_comment_collections_sample_limit_check,
    ADD CHECK (sample_limit BETWEEN 1 AND 100);
ALTER TABLE v2_comment_attempts DROP CONSTRAINT v2_comment_attempts_job_id_key,
    ADD COLUMN provider text NOT NULL DEFAULT 'claude',
    ADD COLUMN retry_at timestamptz;
CREATE INDEX v2_comment_attempts_job ON v2_comment_attempts(job_id);
CREATE INDEX v2_comment_reuse ON v2_comment_items(comment_key,revision);
