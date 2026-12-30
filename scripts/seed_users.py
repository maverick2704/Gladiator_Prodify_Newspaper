"""Seed the local demo SQLite database from config/credentials.txt."""
import argparse
import os
import sqlite3
import tempfile
from collections import Counter
from pathlib import Path

from scripts.generate_credentials import (
    CREDENTIALS, DATABASE, EXPECTED_TEAMS, HEADER, ROOT, registered_teams,
)
from src.reporting.role_mapping import ROLES

AUTH_DB = ROOT / "data" / "processed" / "auth.db"
AUTH_SCHEMA = ROOT / "database" / "sql" / "auth_schema.sql"


def read_credentials(path: Path, teams):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != HEADER:
        raise ValueError("Invalid credentials header")
    team_by_id = {int(t["team_id"]): str(t["name"]) for t in teams}
    if len(team_by_id) != EXPECTED_TEAMS:
        raise ValueError(f"Expected {EXPECTED_TEAMS} teams; found {len(team_by_id)}")
    records = []
    ids, names, assigned = set(), set(), set()
    roles = Counter()
    for line_number, line in enumerate(lines[1:], 2):
        fields = line.split("|")
        if len(fields) != 5:
            raise ValueError(f"Malformed credential on line {line_number}")
        raw_id, username, password, role, raw_team_id = fields
        try:
            user_id = int(raw_id)
            team_id = int(raw_team_id) if raw_team_id else None
        except ValueError as exc:
            raise ValueError(f"Invalid ID on line {line_number}") from exc
        if (user_id < 1 or not username or username != username.strip()
                or password != f"{username}@123"):
            raise ValueError(f"Invalid account on line {line_number}")
        if role not in ROLES:
            raise ValueError(f"Invalid role on line {line_number}")
        if user_id in ids or username.casefold() in names:
            raise ValueError(f"Duplicate user on line {line_number}")
        if role == "TEAM":
            if team_id not in team_by_id or team_id in assigned:
                raise ValueError(f"Invalid team assignment on line {line_number}")
            assigned.add(team_id)
        elif team_id is not None:
            raise ValueError(f"Non-team account has team ID on line {line_number}")
        ids.add(user_id)
        names.add(username.casefold())
        roles[role] += 1
        records.append((user_id, username, password, role, team_id,
                        team_by_id[team_id] if team_id is not None else None))
    expected = Counter({"CXO": 1, "PM": 1, "DEVOPS": 1, "SM": 1, "TEAM": EXPECTED_TEAMS})
    if roles != expected or assigned != set(team_by_id):
        raise ValueError("Credential roles or team coverage do not match prodify.db")
    return records


def seed(credentials: Path = CREDENTIALS, analytics_db: Path = DATABASE,
         auth_db: Path = AUTH_DB, schema: Path = AUTH_SCHEMA, reset: bool = False):
    records = read_credentials(credentials, registered_teams(analytics_db))
    auth_db = Path(auth_db)
    auth_db.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    if reset:
        fd, name = tempfile.mkstemp(prefix=".auth-", suffix=".db", dir=auth_db.parent)
        os.close(fd)
        temporary = Path(name)
    target = temporary or auth_db
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    inserted = unchanged = 0
    committed = False
    try:
        existing_columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
        if existing_columns and "password" not in existing_columns:
            raise ValueError("Existing database uses the old schema; run seed_users --reset")
        conn.executescript(Path(schema).read_text(encoding="utf-8"))
        conn.execute("BEGIN")
        for record in records:
            user_id, username, password, role, team_id, team_name = record
            existing = conn.execute("SELECT * FROM users WHERE user_id=? OR username=? COLLATE NOCASE",
                                    (user_id, username)).fetchall()
            if existing:
                if len(existing) != 1 or tuple(existing[0][field] for field in
                        ("user_id", "username", "password", "role", "team_id", "team_name")) != record:
                    raise ValueError(f"Existing account conflict for user ID {user_id}; use --reset")
                unchanged += 1
            else:
                conn.execute("INSERT INTO users "
                             "(user_id,username,password,role,team_id,team_name) "
                             "VALUES (?,?,?,?,?,?)", record)
                inserted += 1
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] != len(records):
            raise ValueError("Database contains unexpected accounts; use --reset")
        conn.commit()
        committed = True
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
        if temporary and not committed:
            temporary.unlink(missing_ok=True)
    if temporary:
        try:
            os.replace(temporary, auth_db)
        finally:
            temporary.unlink(missing_ok=True)
    auth_db.chmod(0o600)
    return inserted, unchanged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="Replace the old auth.db")
    args = parser.parse_args()
    inserted, unchanged = seed(reset=args.reset)
    print(f"Seeded auth.db: {inserted} inserted, {unchanged} unchanged.")


if __name__ == "__main__":
    main()
