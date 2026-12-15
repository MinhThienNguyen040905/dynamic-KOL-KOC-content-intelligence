"""Run pytest in a newly owned PostgreSQL schema, inaccessible to live workers."""

import os
import subprocess
import sys
import uuid

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from kol.config import settings


def main():
    config = conninfo_to_dict(settings.database_url)
    # Docker's published port may have no IPv6 listener on Windows localhost.
    if config.get("host") == "localhost":
        config["host"] = "127.0.0.1"
    dsn = make_conninfo(**config)
    schema = "creator_checks_" + uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        env = dict(
            os.environ,
            RUN_DB_TESTS="1",
            AUTOMATION_TEST_ISOLATED="1",
            DATABASE_URL=make_conninfo(dsn, options="-c search_path=" + schema),
        )
        return subprocess.call(
            [sys.executable, "-m", "pytest", "-q", "--tb=short", *sys.argv[1:]], env=env
        )
    finally:
        # Drop only the exact random schema this invocation created, never public.
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


if __name__ == "__main__":
    raise SystemExit(main())
