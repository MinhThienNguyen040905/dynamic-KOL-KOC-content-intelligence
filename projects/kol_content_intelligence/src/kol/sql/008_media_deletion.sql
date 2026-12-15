CREATE TABLE v2_media_deletions (
  original_uri text NOT NULL,
  sha256 text NOT NULL,
  state text NOT NULL CHECK (state IN ('planned','purged')),
  size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
  planned_at timestamptz NOT NULL DEFAULT now(),
  purged_at timestamptz,
  PRIMARY KEY(original_uri,sha256)
);
