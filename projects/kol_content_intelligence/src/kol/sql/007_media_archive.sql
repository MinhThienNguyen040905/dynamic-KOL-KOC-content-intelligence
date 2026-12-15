CREATE TABLE v2_media_archives (
  original_uri text PRIMARY KEY,
  sha256 text NOT NULL,
  size_bytes bigint NOT NULL CHECK (size_bytes > 0),
  archive_relative text NOT NULL,
  state text NOT NULL CHECK (state IN ('copied','archived')),
  copied_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz
);

CREATE TABLE v2_media_archive_checks (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  checked_at timestamptz NOT NULL DEFAULT now(),
  report jsonb NOT NULL
);
