"""Dashboard contract and point-level evidence against the supplied extract."""

import sqlite3

from scripts.seed_users import AUTH_DB
from src.etl.config import DATABASE
from test_api import client, headers


def test_dashboard_contract_for_every_role(client):
    for role in ("DEVOPS", "CXO", "PM", "SM", "TEAM"):
        auth = headers(client, role)
        team = "&team_id=1" if role == "SM" else ""
        response = client.get("/api/v1/newspaper?as_of=2026-12-24&include_sources=false" + team, headers=auth)
        assert response.status_code == 200, (role, response.text)
        paper = response.json()
        assert len(paper["editions"]) == 3
        assert paper["editions"][1]["story"]["headline"]
        assert paper["editions"][1]["charts"]
        assert paper["editions"][1]["comparison"]["available"]
        assert not paper["editions"][2]["comparison"]["available"]
        assert all(not metric["sources"] for edition in paper["editions"] for metric in edition["metrics"])
        assert client.get("/api/v1/sprints" + ("?team_id=1" if role == "SM" else ""), headers=auth).json()["sprints"]


def test_devops_chart_values_and_paged_evidence(client):
    auth = headers(client, "DEVOPS")
    paper = client.get("/api/v1/newspaper?include_sources=false", headers=auth).json()
    current = paper["editions"][1]
    charts = {chart["id"]: chart for chart in current["charts"]}
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as db:
        merged = db.execute("SELECT count(*) FROM pull_request WHERE date(merged_at) BETWEEN ? AND ?", (current["start_date"], current["end_date"])).fetchone()[0]
        assert charts["pr_activity_comparison"]["points"][1]["secondary"] == merged
        assert sum(point["value"] for point in charts["cycle_distribution"]["points"]) <= merged
        tokens = db.execute("SELECT sum(tokens) FROM copilot_token_daily WHERE usage_date BETWEEN ? AND ?", (current["start_date"], current["end_date"])).fetchone()[0]
        assert sum(point["value"] for point in charts["tokens_daily"]["points"]) == tokens
    query = f"section=weekly&metric_id=prs_merged&start_date={current['start_date']}&end_date={current['end_date']}"
    first = client.get("/api/v1/evidence?" + query + "&page=1&page_size=10", headers=auth).json()
    second = client.get("/api/v1/evidence?" + query + "&page=2&page_size=10", headers=auth).json()
    assert first["total"] == merged
    assert len(first["records"]) == 10
    assert set(r["id"] for r in first["records"]).isdisjoint(r["id"] for r in second["records"])
    point = charts["tokens_daily"]["points"][0]
    day = client.get("/api/v1/evidence", params={"section": "chart", "metric_id": "tokens_daily", "point_label": point["label"], "start_date": current["start_date"], "end_date": current["end_date"]}, headers=auth).json()
    assert day["total"] > 0
    assert client.get("/api/v1/evidence?" + query + "&page_size=100", headers=auth).status_code == 422


def test_attention_and_export_scope(client):
    team_auth = headers(client, "TEAM")
    me = client.get("/api/v1/auth/me", headers=team_auth).json()
    other = 1 if me["team_id"] != 1 else 2
    assert client.get(f"/api/v1/evidence?section=weekly&metric_id=assigned_completed&start_date=2026-12-18&end_date=2026-12-24&team_id={other}", headers=team_auth).status_code == 403
    assert client.get("/api/v1/evidence?section=weekly&metric_id=tokens&start_date=2026-12-18&end_date=2026-12-24", headers=team_auth).status_code == 404
    paper = client.get("/api/v1/newspaper?include_sources=false", headers=team_auth).json()
    for group in paper["editions"][1]["attention_groups"]:
        response = client.get("/api/v1/evidence", params={"section": "attention", "metric_id": group["id"], "start_date": "2026-12-18", "end_date": "2026-12-24"}, headers=team_auth)
        assert response.status_code == 200
        assert response.json()["total"] == group["count"]
    exported = client.get("/api/v1/newspaper/export?edition=current&sprint_id=24", headers=team_auth)
    assert exported.status_code == 200
    assert "Sprint 24" in exported.text and "Latest snapshot" in exported.text
    assert "Next: 2026-12-25" not in exported.text


def test_sprint_percentage_evidence_uses_recorded_totals(client):
    auth = headers(client, "CXO")
    response = client.get("/api/v1/evidence?section=sprint&metric_id=achievement&sprint_id=24", headers=auth)
    assert response.status_code == 200
    calculation = response.json()["calculation"]
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as db:
        done, committed = db.execute("SELECT sum(completed_points),sum(committed_points) FROM team_sprint_metric WHERE sprint_id=24").fetchone()
    assert calculation["numerator"] == done
    assert calculation["denominator"] == committed


def test_role_charts_reconcile_with_source_records(client):
    for role, chart_id, metric_id in (("PM", "feature_timeliness", "features"), ("CXO", "team_delivery", "completed_count")):
        auth = headers(client, role)
        current = client.get("/api/v1/newspaper?include_sources=false", headers=auth).json()["editions"][1]
        metric = next(m for m in current["metrics"] if m["id"] == metric_id)
        chart = next(c for c in current["charts"] if c["id"] == chart_id)
        if role == "PM":
            assert sum(point["value"] for point in chart["points"]) == metric["value"]
        for point in chart["points"][:1]:
            evidence = client.get("/api/v1/evidence", params={"section": "chart", "metric_id": chart_id, "point_label": point["label"], "start_date": current["start_date"], "end_date": current["end_date"]}, headers=auth)
            assert evidence.status_code == 200
            assert evidence.json()["total"] == point["value"]
    sm = headers(client, "SM")
    sprint = client.get("/api/v1/sprints/24?team_id=1", headers=sm).json()
    assert any(chart["id"] == "process_adherence" for chart in sprint["charts"])
    snapshot = client.get("/api/v1/snapshots", headers=headers(client, "CXO")).json()
    backlog = next(m for m in snapshot["metrics"] if m["id"] == "backlog")
    composition = next(c for c in snapshot["charts"] if c["id"] == "backlog_composition")
    assert composition["points"][0]["value"] == round(sum(r["completed_sp"] for r in backlog["value"]), 2)
    assert composition["points"][0]["secondary"] == round(sum(r["remaining_sp"] for r in backlog["value"]), 2)


def test_all_team_accounts_can_open_dashboard(client):
    with sqlite3.connect(f"file:{AUTH_DB}?mode=ro", uri=True) as db:
        accounts = db.execute("SELECT username,password,team_id FROM users WHERE role='TEAM'").fetchall()
    assert len(accounts) == 51
    for username, password, team_id in accounts:
        response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200
        cookie = {"Cookie": "prodify_session=" + response.cookies["prodify_session"]}
        paper = client.get("/api/v1/newspaper?include_sources=false", headers=cookie)
        assert paper.status_code == 200, (username, paper.text)
        assert paper.json()["team_id"] == team_id
