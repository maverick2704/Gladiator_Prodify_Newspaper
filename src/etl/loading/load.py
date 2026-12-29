"""Build a new SQLite file and publish it only after a successful transaction."""

import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from ..validation.validate import validate_connection

from ..config import AS_OF, REPORT_VIEWS, SCHEMA
from ..logging_utils import Record, Source, at, check, log_failure, log_path, now
from ..processing.transform import Pack

# Section 8.3. Each batch uses one parameterized executemany.
ORDER = (
    "etl_load_run", "etl_source_file",
    "organization", "project", "team",
    "sprint", "team_sprint",
    "person", "repository", "github_account",
    "role", "metric", "metric_role_priority",
    "work_item", "work_item_link",
    "team_sprint_metric", "sprint_stability_event", "burndown",
    "process_adherence", "process_violation",
    "backlog_snapshot", "delivery_performance",
    "capacity", "capacity_day_off", "team_day_off",
    "flow_snapshot", "flow_state_interval",
    "team_repository", "pull_request", "pr_reviewer", "pr_co_author", "pr_work_item",
    "commit_repo_sprint", "commit_author_sprint", "merged_pr_activity",
    "copilot_token_daily", "copilot_contribution_sprint", "copilot_model_daily",
    "copilot_cost_sprint", "copilot_cost_daily", "etl_issue",
)


def insert_batch(conn, table, records):
    if not records:
        return
    columns = tuple(records[0])
    placeholders = ", ".join(f":{column}" for column in columns)
    sql = f'INSERT INTO "{table}" ({", ".join(columns)}) VALUES ({placeholders})'
    current = records[0]

    def parameters():
        nonlocal current
        for current in records:
            yield current

    try:
        conn.executemany(sql, parameters())
    except sqlite3.Error as exc:
        with at(current.source):
            raise sqlite3.DatabaseError(f"{table}: {exc}") from exc


def build(temp, data, as_of):
    started = now()
    pack = Pack(data).prepare()
    pack.tables["etl_load_run"] = [Record(Source(temp.name), dict(
        run_id=1, started_at=started, finished_at=None, as_of_date=as_of, status="running",
    ))]
    for name, digest in pack.hashes.items():
        pack.add("etl_source_file", Source(name), run_id=1, file_name=name, sha256=digest)
    check(set(pack.tables) == set(ORDER), "Prepared table list does not match section 8.3")
    with closing(sqlite3.connect(temp, isolation_level=None)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with at(Source(SCHEMA.name)):
            conn.executescript(SCHEMA.read_text(encoding="utf-8"))
            conn.executescript(REPORT_VIEWS.read_text(encoding="utf-8"))
        check(conn.execute("PRAGMA foreign_keys").fetchone() == (1,), "Foreign keys are disabled")
        conn.execute("BEGIN")
        try:
            for table in ORDER:
                insert_batch(conn, table, pack.tables[table])
            conn.execute("UPDATE etl_load_run SET finished_at=?, status='success' WHERE run_id=1", (now(),))
            counts = validate_connection(conn, data, as_of)
            conn.commit()
            return counts
        except BaseException:
            conn.rollback()
            raise


def run(data: Path, db: Path, as_of: str = AS_OF):
    data, db = Path(data), Path(db)
    temp = db.with_name(db.name + ".tmp")
    log = log_path(db)
    for path in (db, temp, log):
        check(not path.resolve().is_relative_to(data.resolve()), f"Output inside data folder: {path}")
        check(not path.is_symlink(), f"Output cannot be a symbolic link: {path}")
    check(db != log, "Database and error log must be distinct")
    created = False
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.touch(exist_ok=True)
        check(date.fromisoformat(as_of).isoformat() == as_of, "Use --as-of YYYY-MM-DD")
        # Exclusive creation prevents two writers from sharing a temporary DB.
        temp.touch(exist_ok=False)
        created = True
        counts = build(temp, data, as_of)
        os.replace(temp, db)
        created = False  # Another writer may now own this temporary path.
        return counts
    except Exception as exc:
        log_failure(log, exc, db)
        raise
    finally:
        if created:
            temp.unlink(missing_ok=True)
