import json
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from src.etl.loading import load
from src.etl.config import EXPECTED_ROWS, PRS, ROOT
from src.etl.logging_utils import DataError, Record, Source

DATA = ROOT / "data" / "raw"


def test_repeatable_refresh(tmp_path):
    db = tmp_path / "prodify.db"
    first = load.run(DATA, db)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        old = conn.execute("SELECT * FROM team ORDER BY team_id").fetchall()
        assert conn.execute("SELECT count(*) FROM report_completed_item").fetchone() == (1033,)
    second = load.run(DATA, db)
    assert first == second
    assert all(second[k] == n for k, n in EXPECTED_ROWS.items())
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        assert conn.execute("SELECT * FROM team ORDER BY team_id").fetchall() == old
        assert conn.execute("SELECT count(*) FROM etl_load_run").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM report_completed_item").fetchone() == (1033,)
    assert not (tmp_path / "prodify.db.tmp").exists()


def test_validation_failure_rolls_back_and_keeps_existing_db(tmp_path, monkeypatch):
    db = tmp_path / "prodify.db"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE previous (id INTEGER PRIMARY KEY)")
    old = db.read_bytes()
    statements = []

    def reject(conn, data, as_of):
        assert conn.in_transaction
        assert conn.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM work_item").fetchone() == (1670,)
        conn.set_trace_callback(statements.append)
        raise ValueError("forced validation failure")

    monkeypatch.setattr(load, "validate_connection", reject)
    with pytest.raises(ValueError, match="forced validation"):
        load.run(DATA, db)
    assert "ROLLBACK" in statements
    assert db.read_bytes() == old
    assert not (tmp_path / "prodify.db.tmp").exists()
    assert "forced validation" in (tmp_path / "logs" / "etl_errors.log").read_text()


def test_corrupted_input_returns_nonzero_and_logs(tmp_path):
    data = tmp_path / "damaged-copy"
    shutil.copytree(DATA, data)
    (data / PRS).write_text('{"prs": [', encoding="utf-8")
    db = tmp_path / "prodify.db"
    result = subprocess.run([sys.executable, "-m", "src.etl", "--data", str(data), "--db", str(db)],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode != 0
    entry = json.loads((tmp_path / "logs" / "etl_errors.log").read_text())
    assert entry["file"] == PRS and "SHA-256 mismatch" in entry["exception"]
    assert "sha256" in entry["raw_record"]
    assert not db.exists() and not (tmp_path / "prodify.db.tmp").exists()


def test_bad_insert_reports_the_specific_record():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY)")
        rows = [Record(Source("source.xlsx", "example", n, {"ID": 4}), {"id": 4}) for n in (2, 3)]
        with pytest.raises(DataError, match="UNIQUE") as err:
            load.insert_batch(conn, "sample", rows)
        assert err.value.source.row == 3
        assert err.value.source.raw == {"ID": 4}


def test_rejects_destination_inside_source_folder(tmp_path):
    with pytest.raises(ValueError, match="inside data"):
        load.run(tmp_path, tmp_path / "output.db")
    assert not list(tmp_path.iterdir())


def test_does_not_overwrite_another_build(tmp_path):
    db = tmp_path / "prodify.db"
    pending = tmp_path / "prodify.db.tmp"
    pending.write_bytes(b"another build")
    with pytest.raises(FileExistsError):
        load.run(DATA, db)
    assert pending.read_bytes() == b"another build"
    assert not db.exists()
