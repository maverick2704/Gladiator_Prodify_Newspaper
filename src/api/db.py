"""Read-only connections to the analytics and demo account databases."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from scripts.seed_users import AUTH_DB
from src.etl.config import DATABASE


@contextmanager
def connect(which="analytics"):
    default = DATABASE if which == "analytics" else AUTH_DB
    setting = "PRODIFY_ANALYTICS_DB" if which == "analytics" else "PRODIFY_AUTH_DB"
    path = Path(os.environ.get(setting, str(default))).resolve()
    if not path.is_file():
        raise HTTPException(status_code=503, detail=f"{which.title()} database is unavailable")
    db = None
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        yield db
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail=f"{which.title()} database is unavailable") from exc
    finally:
        if db is not None:
            db.close()


def extract_as_of(db):
    row = db.execute("SELECT as_of_date FROM etl_load_run WHERE status='success' ORDER BY run_id DESC LIMIT 1").fetchone()
    if row is None:
        raise HTTPException(status_code=503, detail="No successful data load")
    return row["as_of_date"]
