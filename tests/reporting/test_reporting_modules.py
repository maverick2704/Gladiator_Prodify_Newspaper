"""The extracted modules keep calculation separate from role visibility."""

import sqlite3
from datetime import date

from src.etl.config import DATABASE
from src.reporting.date_utils import date_range, previous_week
from src.reporting.role_mapping import ROLES, SNAPSHOTS, SPRINT, WEEKLY, visible
from src.reporting.weekly import CALCULATORS, weekly
from src.reporting.weekly import work_items
from src.reporting.snapshots import additional_insights
from src.reporting.sprint import sprint_insights
from src.reporting.sprint import planning


def test_all_visible_weekly_metrics_have_one_calculator():
    assert set(ROLES) == set(WEEKLY) == set(SPRINT) == set(SNAPSHOTS)
    for metrics in WEEKLY.values():
        keys = [key for key, _ in metrics]
        assert len(keys) == len(set(keys))
        assert all(key in CALCULATORS for key in keys)


def test_date_windows_and_role_labels_are_independent():
    assert date_range(date(2026, 12, 24), -7) == ("2026-12-11", "2026-12-17")
    assert previous_week("2026-12-18") == ("2026-12-11", "2026-12-17")
    calculated = {"completed_count": {"name": "Completed work items", "value": 5}}
    assert visible((("completed_count", "Team work items completed"),), calculated) == [
        {"name": "Team work items completed", "value": 5}]
    assert calculated["completed_count"]["name"] == "Completed work items"


def test_shared_work_item_and_sprint_calculations():
    with sqlite3.connect(DATABASE) as conn:
        conn.row_factory = sqlite3.Row
        count = work_items.completed_count(conn, "2026-12-18", "2026-12-24", 1)
        expected = conn.execute("SELECT count(*) FROM report_completed_item WHERE "
                                "event_date BETWEEN '2026-12-18' AND '2026-12-24' AND team_id=1").fetchone()[0]
        assert count["value"] == expected
        values = planning.metrics(conn, 24, 1)
        if values:
            expected_points = conn.execute("SELECT committed_points FROM team_sprint_metric "
                                           "WHERE sprint_id=24 AND team_id=1").fetchone()[0]
            assert values["committed_points"]["value"] == expected_points


def test_reporting_sections_work_without_an_app():
    with sqlite3.connect(DATABASE) as conn:
        conn.row_factory = sqlite3.Row
        for role in ROLES:
            team_id = 1 if role in ("SM", "TEAM") else None
            start, end = date_range(date(2026, 12, 24), 0)
            weekly_metrics = weekly(conn, role, start, end, date(2026, 12, 24),
                                    date(2026, 12, 24), team_id)
            sprint_metrics = sprint_insights(conn, role, 24, team_id)["metrics"]
            snapshots = additional_insights(conn, role, team_id)
            assert all(m["name"] for m in weekly_metrics + sprint_metrics + snapshots)
