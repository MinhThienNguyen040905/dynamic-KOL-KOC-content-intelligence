ALTER TABLE v2_imports ADD COLUMN attempts integer NOT NULL DEFAULT 0;
ALTER TABLE v2_imports ADD COLUMN lease_until timestamptz;
