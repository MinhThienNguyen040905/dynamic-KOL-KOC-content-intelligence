ALTER TABLE v2_stream_simulations
  ADD COLUMN continuous boolean NOT NULL DEFAULT false,
  ADD COLUMN next_scan_at timestamptz,
  ADD COLUMN resume_state text;
ALTER TABLE v2_stream_simulations DROP CONSTRAINT v2_stream_simulations_state_check,
  ADD CHECK(state IN ('queued','preparing','running','waiting','paused','sent','stopped','failed'));
DROP INDEX v2_stream_simulation_active;
CREATE UNIQUE INDEX v2_stream_simulation_active ON v2_stream_simulations((true))
  WHERE state IN ('queued','preparing','running','waiting','paused');
