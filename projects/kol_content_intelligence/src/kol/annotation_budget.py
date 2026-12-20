"""Count HTTP reservations separately from item reservations in legacy/batch journals."""


def http_reservations(connection, start=None, end=None, round_number=None):
    tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    params = () if start is None else (start, end)
    period = "" if start is None else " AND reserved_at>=? AND reserved_at<?"
    if round_number is not None:
        period += " AND round=?"
        params += (round_number,)
    if "batches" not in tables or "batch_items" not in tables:
        return connection.execute(
            "SELECT count(*) FROM calls WHERE 1=1" + period, params
        ).fetchone()[0]
    singles = connection.execute(
        "SELECT count(*) FROM calls WHERE key NOT IN (SELECT key FROM batch_items)" + period, params
    ).fetchone()[0]
    batches = connection.execute(
        "SELECT count(*) FROM batches WHERE 1=1" + period, params
    ).fetchone()[0]
    return singles + batches
