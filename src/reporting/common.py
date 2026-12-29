"""Shared query and response helpers."""


def rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params)]


def scalar(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


def card(name, value, source, *, unit=None, kind="actual", detail=None, coverage=None):
    return {"name": name, "value": value, "unit": unit, "source": source,
            "kind": kind, "detail": detail, "coverage": coverage}


def optional_team(team_id, column):
    return (f" AND {column} = ?", (team_id,)) if team_id is not None else ("", ())
