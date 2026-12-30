"""Generate local demo credentials for all registered teams and four personas."""
import argparse
import os
import re
import sqlite3
import tempfile
import unicodedata
from pathlib import Path

from src.etl.config import DATABASE, ROOT
from src.reporting.role_mapping import ROLES

CREDENTIALS = ROOT / "config" / "credentials.txt"
HEADER = "user_id|username|password|role|team_id"
PERSONAS = (("cxo", "CXO"), ("pm", "PM"), ("devops", "DEVOPS"), ("scrum", "SM"))
EXPECTED_TEAMS = 51


def registered_teams(db: Path = DATABASE):
    """Read the team table directly; reporting data does not determine accounts."""
    db = Path(db)
    if not db.is_file():
        raise FileNotFoundError(db)
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute("SELECT team_id, name FROM team ORDER BY team_id").fetchall()


def slug(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name)
    base = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "", base) or "team"


def build_records(teams):
    teams = list(teams)
    if len(teams) != EXPECTED_TEAMS:
        raise ValueError(f"Expected {EXPECTED_TEAMS} teams; found {len(teams)}")
    if len({int(t["team_id"]) for t in teams}) != len(teams):
        raise ValueError("Duplicate team IDs")
    if len({str(t["name"]).casefold() for t in teams}) != len(teams):
        raise ValueError("Duplicate team names")
    if set(ROLES) != {"CXO", "PM", "DEVOPS", "SM", "TEAM"}:
        raise ValueError("Reporting roles changed")

    used = {name for name, _ in PERSONAS}
    records = [(i, name, f"{name}@123", role, None)
               for i, (name, role) in enumerate(PERSONAS, 1)]
    for team in sorted(teams, key=lambda row: int(row["team_id"])):
        base = slug(team["name"])
        username = base
        suffix = 2
        while username in used:
            username = f"{base}{suffix}"
            suffix += 1
        used.add(username)
        records.append((len(records) + 1, username, f"{username}@123",
                        "TEAM", int(team["team_id"])))
    return records


def generate(db: Path = DATABASE, output: Path = CREDENTIALS, reset: bool = False):
    output = Path(output)
    if output.exists() and not reset:
        raise FileExistsError(f"{output} exists; use --reset to replace it")
    records = build_records(registered_teams(db))
    body = HEADER + "\n" + "".join(
        f"{user_id}|{username}|{password}|{role}|{team_id or ''}\n"
        for user_id, username, password, role, team_id in records)
    output.parent.mkdir(parents=True, exist_ok=True)
    if reset:
        with tempfile.NamedTemporaryFile("w", dir=output.parent, prefix=".credentials-",
                                         delete=False, encoding="utf-8") as file:
            temporary = Path(file.name)
            file.write(body)
            file.flush()
            os.fchmod(file.fileno(), 0o600)
        try:
            os.replace(temporary, output)
        finally:
            temporary.unlink(missing_ok=True)
    else:
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(body)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="Replace existing credentials.txt")
    args = parser.parse_args()
    records = generate(reset=args.reset)
    print(f"Wrote {len(records)} accounts ({len(records)-4} teams, 4 personas) to {CREDENTIALS}.")


if __name__ == "__main__":
    main()
