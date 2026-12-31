"""HTTP, role, scope, and evidence checks against the supplied local databases."""

import asyncio
import sqlite3

import httpx
import pytest

from src.api.main import app
from src.etl.config import DATABASE
from scripts.seed_users import AUTH_DB


class Client:
    def request(self, method, path, **kwargs):
        async def send():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.request(method, path, **kwargs)
        return asyncio.run(send())

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("PRODIFY_ANALYTICS_DB", str(DATABASE))
    monkeypatch.setenv("PRODIFY_AUTH_DB", str(AUTH_DB))
    return Client()


def headers(client, role):
    with sqlite3.connect(f"file:{AUTH_DB}?mode=ro", uri=True) as db:
        username, password = db.execute("SELECT username,password FROM users WHERE role=? ORDER BY user_id LIMIT 1", (role,)).fetchone()
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    assert response.json()["role"] == role
    assert "access_token" not in response.json()
    assert "httponly" in response.headers["set-cookie"].lower()
    return {"Cookie": "prodify_session=" + response.cookies["prodify_session"]}


def test_auth_and_status(client):
    assert client.get("/api/v1/health").json()["data_as_of"] == "2026-12-24"
    assert client.get("/api/v1/data-status").status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "cxo", "password": "wrong"}).status_code == 401
    auth = headers(client, "CXO")
    assert client.get("/api/v1/auth/me", headers={"Cookie": auth["Cookie"] + "x"}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=auth).json()["role"] == "CXO"
    status = client.get("/api/v1/data-status", headers=auth).json()
    assert status["load"]["status"] == "success"
    assert len(status["sources"]) == 5
    assert len(client.get("/api/v1/roles", headers=auth).json()) == 5
    assert client.get("/api/v1/roles/DEVOPS/metrics", headers=auth).json()["weekly"]
    assert client.get("/api/v1/roles/INVALID/metrics", headers=auth).status_code == 404
    logout = client.post("/api/v1/auth/logout", headers=auth)
    assert logout.status_code == 204
    assert "prodify_session=" in logout.headers["set-cookie"]
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 401


@pytest.mark.parametrize("role", ["CXO", "PM", "DEVOPS", "SM", "TEAM"])
def test_all_roles_get_rolling_editions_and_evidence(client, role):
    auth = headers(client, role)
    path = "/api/v1/newspaper?as_of=2026-12-24"
    if role == "SM":
        path += "&team_id=1"
    response = client.get(path, headers=auth)
    assert response.status_code == 200, response.text
    paper = response.json()
    assert paper["role_id"] == role
    assert [(e["name"], e["start_date"], e["end_date"]) for e in paper["editions"]] == [
        ("past", "2026-12-11", "2026-12-17"),
        ("current", "2026-12-18", "2026-12-24"),
        ("next", "2026-12-25", "2026-12-31"),
    ]
    assert paper["freshness_notices"]
    for edition in paper["editions"]:
        for metric in edition["metrics"]:
            assert "sources" in metric and "id" in metric
            assert all(ref["file"] and ref["record"] for ref in metric["sources"])
        assert all(item["sources"] for item in edition["stories"] + edition["attention"])
    first = next((ref for edition in paper["editions"] for metric in edition["metrics"]
                  for ref in metric["sources"]), None)
    assert first is not None
    source = client.get("/api/v1/sources/" + first["id"], headers=auth)
    assert source.status_code == 200, source.text
    assert source.json()["source"] == first


def test_team_access_and_portfolio_source_isolation(client):
    team_auth = headers(client, "TEAM")
    me = client.get("/api/v1/auth/me", headers=team_auth).json()
    assigned = me["team_id"]
    other = 1 if assigned != 1 else 2
    assert client.get("/api/v1/teams", headers=team_auth).json() == [{"team_id": assigned, "name": me["team_name"]}]
    assert client.get(f"/api/v1/newspaper?team_id={other}", headers=team_auth).status_code == 403
    assert client.get(f"/api/v1/sprints/24?team_id={other}", headers=team_auth).status_code == 403
    assert client.get("/api/v1/snapshots", headers=team_auth).status_code == 200
    sm_auth = headers(client, "SM")
    assert client.get("/api/v1/newspaper", headers=sm_auth).status_code == 422
    assert client.get("/api/v1/newspaper?team_id=1", headers=sm_auth).status_code == 200
    portfolio_auth = headers(client, "DEVOPS")
    paper = client.get("/api/v1/newspaper", headers=portfolio_auth).json()
    global_ref = next(ref for edition in paper["editions"] for metric in edition["metrics"]
                      for ref in metric["sources"] if ref["file"] == "Project_data.xlsx" and ref["record"].startswith("Tokens_Copilot!"))
    assert client.get("/api/v1/sources/" + global_ref["id"], headers=team_auth).status_code == 403
    assert client.get("/api/v1/sources/invalid-reference", headers=portfolio_auth).status_code == 400


def test_sprint_snapshots_and_export(client):
    auth = headers(client, "CXO")
    sprint = client.get("/api/v1/sprints/24", headers=auth)
    assert sprint.status_code == 200, sprint.text
    assert sprint.json()["metrics"]
    assert all(metric["sources"] for metric in sprint.json()["metrics"])
    snapshots = client.get("/api/v1/snapshots", headers=auth)
    assert snapshots.status_code == 200
    assert snapshots.json()["metrics"][0]["sources"]
    assert client.get("/api/v1/sprints/999", headers=auth).status_code == 404
    exported = client.get("/api/v1/newspaper/export?as_of=2026-12-24", headers=auth)
    assert exported.status_code == 200
    assert "attachment" in exported.headers["content-disposition"]
    assert "The Executive Weekly" in exported.text
    assert "Project_data.xlsx" not in exported.text


def test_values_reconcile_with_the_reporting_database(client):
    cxo = headers(client, "CXO")
    paper = client.get("/api/v1/newspaper?as_of=2026-12-24", headers=cxo).json()
    current = {metric["id"]: metric for metric in paper["editions"][1]["metrics"]}
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as db:
        completed = db.execute("SELECT count(*) FROM report_completed_item WHERE event_date BETWEEN ? AND ?",
                               ("2026-12-18", "2026-12-24")).fetchone()[0]
        assert current["completed_count"]["value"] == completed
        assert len(current["completed_count"]["sources"]) == completed
        sprint = client.get("/api/v1/sprints/24", headers=cxo).json()
        metrics = {metric["id"]: metric for metric in sprint["metrics"]}
        points = db.execute("SELECT round(sum(committed_points),2) FROM team_sprint_metric WHERE sprint_id=24").fetchone()[0]
        assert metrics["committed_points"]["value"] == points
        assert len(metrics["committed_points"]["sources"]) == db.execute(
            "SELECT count(*) FROM team_sprint_metric WHERE sprint_id=24").fetchone()[0]
    devops = headers(client, "DEVOPS")
    devops_paper = client.get("/api/v1/newspaper?as_of=2026-12-24", headers=devops).json()
    devops_current = {metric["id"]: metric for metric in devops_paper["editions"][1]["metrics"]}
    assert devops_current["prs_merged"]["value"] == len(devops_current["prs_merged"]["sources"])


def test_sample_source_from_every_reporting_section_resolves(client):
    for role in ("CXO", "PM", "DEVOPS", "SM", "TEAM"):
        auth = headers(client, role)
        team = "?team_id=1" if role == "SM" else ""
        paper = client.get("/api/v1/newspaper" + team, headers=auth).json()
        sprint = client.get("/api/v1/sprints/24" + team, headers=auth).json()
        snapshots = client.get("/api/v1/snapshots" + team, headers=auth).json()
        metrics = [metric for edition in paper["editions"] for metric in edition["metrics"]]
        metrics += sprint["metrics"] + snapshots["metrics"]
        for metric in metrics:
            if metric["sources"]:
                ref = metric["sources"][0]
                detail = client.get("/api/v1/sources/" + ref["id"], headers=auth)
                assert detail.status_code == 200, (role, metric["id"], detail.text)
                assert detail.json()["source"] == ref


def test_week_outside_extract_reports_no_data(client):
    auth = headers(client, "DEVOPS")
    paper = client.get("/api/v1/newspaper?as_of=2030-01-01", headers=auth).json()
    assert paper["editions"][1]["headline"]["text"] == "No data for this period"
    next_edition = paper["editions"][2]
    assert next_edition["headline"]["text"] == "No matching targets for next week"
    assert next_edition["metrics"][0]["value"] == 0
    assert next_edition["stories"] == []


@pytest.mark.parametrize("role, as_of, start, end, expected", [
    ("CXO", "2026-12-16", "2026-12-17", "2026-12-23", 22),
    ("CXO", "2026-12-10", "2026-12-11", "2026-12-17", 113),
    ("DEVOPS", "2026-12-10", "2026-12-11", "2026-12-17", 113),
    ("PM", "2026-12-10", "2026-12-11", "2026-12-17", 113),
    ("SM", "2026-12-10", "2026-12-11", "2026-12-17", 5),
    ("TEAM", "2026-12-10", "2026-12-11", "2026-12-17", 5),
])
def test_historical_next_week_includes_items_completed_after_selected_date(
    client, role, as_of, start, end, expected
):
    auth = headers(client, role)
    params = {"as_of": as_of}
    if role == "SM":
        params["team_id"] = 1
    response = client.get("/api/v1/newspaper", headers=auth, params=params)
    assert response.status_code == 200, response.text
    next_edition = response.json()["editions"][2]
    assert (next_edition["start_date"], next_edition["end_date"]) == (start, end)
    metric, = next_edition["metrics"]
    assert metric["id"] == ("upcoming_assigned" if role == "TEAM" else "upcoming_targeted")
    assert metric["kind"] == "planned"
    assert metric["value"] == len(metric["sources"]) == expected
    assert next_edition["headline"]["text"].startswith(f"{expected} ")

    assert next_edition["stories"]
    sources = {ref["id"] for ref in metric["sources"]}
    for story in next_edition["stories"]:
        assert {ref["id"] for ref in story["sources"]} <= sources

    records = []
    for ref in metric["sources"]:
        detail = client.get("/api/v1/sources/" + ref["id"], headers=auth)
        assert detail.status_code == 200
        records.append(detail.json()["record"])
    for record in records:
        assert start <= record["target_date"] <= end
        assert record["created_at"][:10] <= as_of
        assert record["completed_at"] is None or record["completed_at"][:10] > as_of
        if role in {"TEAM", "SM"}:
            assert record["team_id"] == 1
        if role == "TEAM":
            assert record["assignee_id"] is not None
    assert any(record["status"] in {"Done", "Closed"} for record in records)
