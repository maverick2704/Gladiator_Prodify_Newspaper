import pytest

from src.etl.processing.clean import boolean, integer, login, repository, team_name, text, unique_slugs
from src.etl.extraction.extract_json import decode
from src.etl.processing.transform import event_time, intervals, parse_date, sprint_costs, sprint_id, timestamp


def test_names_logins_and_exact_match_only():
    assert team_name(" METROLINK ") == "MetroLink"
    assert team_name("UpliftHR") == "UpliftHR"
    assert login(" KiarA-sethi ") == "kiara-sethi"
    assert login("ELla-barker") == "ella-barker"
    assert repository("Northwind-Digital-Engineering-AI/widget") == "widget"
    assert unique_slugs({"First Last": 1, "First-Last": 2, "Real Name": 3}) == {"real-name": 3}
    assert text("  A  –  B ’  ") == "A  –  B ’"


def test_placeholders_are_field_specific():
    assert text(" N/A ", "N/A") is None
    assert text("none", "none") is None
    assert text("none") == "none"
    assert login("") is None
    assert text("   ") is None and text(None) is None
    assert text(0) == 0
    assert integer(" 123 ") == 123
    with pytest.raises(ValueError):
        integer(1.5)
    assert [boolean(x) for x in ("Yes", "No", True, False, "true", "false")] == [1, 0, 1, 0, 1, 0]


def test_sprint_and_date_parsing():
    assert sprint_id(r"Prodify\Sprint 23") == sprint_id("Sprint 23") == 23
    assert sprint_id("Prodify") is None and sprint_id(None) is None
    with pytest.raises(ValueError):
        sprint_id("Sprint 23 extra")
    assert parse_date("16-Dec-2026") == "2026-12-16"
    assert parse_date("2026-12-16T15:51:00Z") == "2026-12-16"
    assert timestamp("2026-12-16T10:11:12.999+00:00") == "2026-12-16T10:11:12Z"
    assert timestamp("2026-12-16T00:10:00+02:00") == "2026-12-15T22:10:00Z"
    assert event_time("2026-11-19") == ("2026-11-19", None)
    assert event_time("2026-11-20T05:21:00.737000") == ("2026-11-20", "2026-11-20T05:21:00")
    with pytest.raises(ValueError):
        parse_date("31-Feb-2026")
    with pytest.raises(ValueError):
        timestamp("2026-12-16T01:00:00")


def test_nested_json_and_duplicate_key_rejection():
    raw = """{"New":[{"start":"2026-12-01 00:00","end":"2026-12-01 03:00","hrs":1.5},
                     {"start":"2026-12-01 03:00","end":"2026-12-01 04:00","hrs":0.4}],
              "Active":[{"start":"2026-12-01 05:00","end":"2026-12-01 06:00","hrs":1}]}"""
    rows = list(intervals(raw))
    assert [r["seq"] for r in rows] == [1, 2, 1]
    assert rows[0]["started_at"] == "2026-12-01T00:00:00"
    assert rows[0]["hours"] == 1.5
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        decode('{"a":{"x":1,"x":2}}', dict)


def test_cost_dimensions_and_labels():
    amounts = {"net_usd": 1.123456}
    sprint = {"Sprint 24": amounts}
    cost = {"by_sprint": sprint, "by_sprint_by_sku": {"Sprint 24": {"SKU": amounts}},
            "by_team_by_sprint": {"InsightHub, QuickLedger": sprint},
            "by_org_by_sprint": {"(other orgs)": sprint}}
    rows = list(sprint_costs(cost))
    assert [(r[0], r[1]) for r in rows] == [
        ("total", "total"), ("sku", "SKU"), ("team", "InsightHub, QuickLedger"), ("org", "(other orgs)")]
    assert all(r[-1] == amounts for r in rows)
