import sqlite3
from collections import Counter

import pytest

from scripts.generate_credentials import build_records, generate, registered_teams
from scripts.seed_users import read_credentials, seed
from src.etl.config import DATABASE


def test_all_registered_teams_get_predictable_credentials(tmp_path):
    teams = registered_teams(DATABASE)
    assert len(teams) == 51
    with sqlite3.connect(DATABASE) as conn:
        with_work = {row[0] for row in conn.execute("SELECT DISTINCT team_id FROM work_item")}
    assert len(with_work) == 23
    credentials = tmp_path / "credentials.txt"
    records = generate(DATABASE, credentials)
    assert len(records) == 55
    assert len({r[1] for r in records}) == 55
    assert all(r[2] == f"{r[1]}@123" for r in records)
    assert Counter(r[3] for r in records) == Counter(
        {"CXO": 1, "PM": 1, "DEVOPS": 1, "SM": 1, "TEAM": 51})
    assert {r[4] for r in records if r[3] == "TEAM"} == {
        row["team_id"] for row in teams}
    assert len({r[4] for r in records if r[3] == "TEAM"} - with_work) == 28
    assert records[0][:3] == (1, "cxo", "cxo@123")
    with pytest.raises(FileExistsError):
        generate(DATABASE, credentials)


def test_seed_is_idempotent_and_stores_plaintext(tmp_path):
    credentials = tmp_path / "credentials.txt"
    auth = tmp_path / "auth.db"
    generate(DATABASE, credentials)
    assert seed(credentials, DATABASE, auth) == (55, 0)
    assert seed(credentials, DATABASE, auth) == (0, 55)
    with sqlite3.connect(auth) as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 55
        assert conn.execute("SELECT password FROM users WHERE username='cxo'").fetchone()[0] == "cxo@123"
        assert conn.execute("SELECT COUNT(DISTINCT team_id) FROM users WHERE role='TEAM'").fetchone()[0] == 51
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
        assert "password" in columns and "password_hash" not in columns


@pytest.mark.parametrize("change", [
    lambda rows: rows[1].__setitem__(1, rows[0][1]),
    lambda rows: rows[5].__setitem__(4, rows[4][4]),
    lambda rows: rows[5].__setitem__(4, "999"),
    lambda rows: rows[5].__setitem__(3, "INVALID"),
    lambda rows: rows[5].__setitem__(2, "wrong"),
    lambda rows: rows[5].append("extra"),
])
def test_invalid_credentials_do_not_change_database(tmp_path, change):
    credentials = tmp_path / "credentials.txt"
    auth = tmp_path / "auth.db"
    generate(DATABASE, credentials)
    seed(credentials, DATABASE, auth)
    before = auth.read_bytes()
    rows = [line.split("|") for line in credentials.read_text().splitlines()[1:]]
    change(rows)
    bad = tmp_path / "bad.txt"
    bad.write_text("user_id|username|password|role|team_id\n" +
                   "\n".join("|".join(row) for row in rows) + "\n")
    with pytest.raises(ValueError):
        read_credentials(bad, registered_teams(DATABASE))
    with pytest.raises(ValueError):
        seed(bad, DATABASE, auth)
    assert auth.read_bytes() == before


def test_username_collisions_are_deterministic():
    teams = [{"team_id": i, "name": f"Team {i}"} for i in range(1, 52)]
    teams[1]["name"] = "Team-1"
    records = build_records(teams)
    assert records[4][1] == "team1"
    assert records[5][1] == "team12"


def test_old_schema_requires_explicit_reset(tmp_path):
    credentials = tmp_path / "credentials.txt"
    auth = tmp_path / "auth.db"
    generate(DATABASE, credentials)
    with sqlite3.connect(auth) as conn:
        conn.execute("CREATE TABLE users (user_id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT)")
    with pytest.raises(ValueError, match="--reset"):
        seed(credentials, DATABASE, auth)
    assert seed(credentials, DATABASE, auth, reset=True) == (55, 0)
