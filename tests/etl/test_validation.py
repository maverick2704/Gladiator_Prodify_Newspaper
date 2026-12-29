import sqlite3
from contextlib import closing

import pytest

from src.etl.config import ROOT, SCHEMA
from src.etl.loading.load import run
from src.etl.logging_utils import DataError, Record, Source
from src.etl.validation.validate import compare_table, validate

DATA = ROOT / "data" / "raw"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    db = tmp_path_factory.mktemp("validation") / "prodify.db"
    run(DATA, db)
    return db


def test_schema_verbatim():
    ddl = (ROOT / "docs" / "database" / "report.md").read_bytes().split(b"```sql\n", 1)[1].split(b"```", 1)[0]
    assert SCHEMA.read_bytes() == ddl


def test_full_validation_and_preserved_anomalies(built):
    counts = validate(DATA, built)
    assert counts["pr_reviewer"] == 243 and counts["pr_co_author"] == 116
    with closing(sqlite3.connect(built)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        def one(sql):
            return conn.execute(sql).fetchone()[0]

        assert one("SELECT count(*) FROM sqlite_master WHERE type='view'") == 6
        assert one("SELECT count(*) FROM team WHERE project_id IS NULL AND organization_id IS NULL") == 16
        assert one("SELECT count(*) FROM work_item WHERE story_points IS NULL") == 725
        assert one("SELECT count(*) FROM work_item WHERE tested_by IS NOT NULL") == 0
        assert one("SELECT count(*) FROM backlog_snapshot WHERE sprints_required IS NULL") == 15
        assert one("SELECT count(*) FROM pull_request WHERE merged_by_login IS NULL") == 14
        assert one("SELECT count(*) FROM sprint_stability_event WHERE event_at IS NOT NULL") == 42
        assert one("SELECT count(*) FROM capacity WHERE capacity_per_day_hrs IS NULL") == 0
        assert one("SELECT count(*) FROM copilot_cost_daily WHERE team_label='InsightHub, QuickLedger'") == 36
        assert one("""SELECT count(*) FROM (SELECT 1 FROM copilot_token_daily
            GROUP BY login,usage_date,repository_id,branch HAVING count(*)=2)""") == 2
        assert one("""SELECT human_pickup_time_hrs FROM pull_request JOIN repository USING(repository_id)
            WHERE name='mobile-app' AND pr_number=511""") == 20.1
        assert one("SELECT count(*) FROM etl_issue WHERE rule_code='Q04' AND severity='warning'") == 1
        assert one("SELECT count(*) FROM etl_issue WHERE rule_code='Q33' AND message LIKE '%#511 %'") == 1
        assert one("SELECT count(*) FROM etl_issue WHERE rule_code='Q39'") == 1015


def test_detects_same_count_same_sum_tampering(built, tmp_path):
    db = tmp_path / "tampered.db"
    db.write_bytes(built.read_bytes())
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("UPDATE work_item SET title='changed' WHERE source_row=2")
        conn.commit()
    with pytest.raises(DataError, match="column title") as err:
        validate(DATA, db)
    assert err.value.source.ref == "Project Data!2"


def test_missing_key_despite_equal_row_counts():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO sample VALUES (2)")
        with pytest.raises(DataError, match="source key"):
            compare_table(conn, "sample", [Record(Source("test"), {"id": 1})])


def test_raw_work_item_fields_and_links(built):
    # Independently verify the mappings most susceptible to null substitution,
    # accidentally deriving ownership from area, and quarter-point rounding.
    from openpyxl import load_workbook

    with closing(load_workbook(DATA / "Project_data.xlsx", read_only=True)) as book:
        rows = book["Project Data"].values
        headers = next(rows)
        items, links = [], []
        for number, values in enumerate(rows, 2):
            raw = dict(zip(headers, values, strict=True))
            items.append((number, raw["ID"], raw["Team Name"].strip(), raw["Area"].strip(),
                          raw["Title"].strip(), raw["SP"], raw["Original Estimate(Hrs)"],
                          raw["Completed Work(Hrs)"], raw["Remaining work(Hrs)"]))
            for col in ("Predecessor", "Successor", "Related"):
                if raw[col] is not None:
                    links.extend((raw["ID"], col.lower(), int(v)) for v in raw[col].split(","))
    with closing(sqlite3.connect(built)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        actual = conn.execute("""SELECT w.source_row, work_item_id, name, area_path, title,
             story_points, original_estimate_hrs, completed_work_hrs, remaining_work_hrs
             FROM work_item w JOIN team USING(team_id) ORDER BY w.source_row""")
        assert actual.fetchall() == items
        assert conn.execute("SELECT * FROM work_item_link ORDER BY 1,2,3").fetchall() == sorted(links)
