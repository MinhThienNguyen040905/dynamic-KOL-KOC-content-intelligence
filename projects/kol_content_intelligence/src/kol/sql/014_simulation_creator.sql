ALTER TABLE v2_stream_simulations
  ADD COLUMN creator_source text,
  ADD COLUMN creator_id text,
  ADD CONSTRAINT v2_stream_simulation_creator_pair
    CHECK ((creator_source IS NULL AND creator_id IS NULL) OR
           (creator_source IS NOT NULL AND creator_id IS NOT NULL AND creator_id <> ''));
