"""FastAPI backend for the Prodify role newspaper."""

import html
import json
import os
from datetime import date, timedelta

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.reporting.role_mapping import ROLES, SNAPSHOTS, SPRINT, WEEKLY

from .auth import COOKIE_NAME, SESSION_SECONDS, current_user, end_session, login_user, scoped_team, start_session
from .db import connect, extract_as_of
from .newspaper import build, snapshot_cards, sprint_cards
from .dashboard_reporting import sprint_charts, snapshot_charts, chart_refs, attention_refs
from .evidence import weekly_evidence, sprint_evidence, snapshot_evidence
from .sources import source_detail


class LoginRequest(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    user_id: int
    username: str
    role: str
    team_id: int | None
    team_name: str | None


app = FastAPI(title="Prodify Newspaper API", version="1.0.0")
origins = os.environ.get("PRODIFY_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in origins.split(",") if x.strip()],
                   allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


def _paper(user, as_of, team_id, include_sources=True):
    with connect() as db:
        extract_date = date.fromisoformat(extract_as_of(db))
        selected_team = scoped_team(db, user, team_id)
        try:
            return build(db, user["role"], as_of or extract_date, extract_date, selected_team, include_sources)
        except OverflowError as exc:
            raise HTTPException(status_code=422, detail="as_of is outside the supported date range") from exc


def _evidence_row(db, ref, user, metric_id):
    record = source_detail(db, ref["id"], user)["record"]
    if "pr_number" in record:
        label = f"PR #{record['pr_number']} · {record['title']}"
    elif "title" in record:
        label = record["title"]
    elif "repo_name" in record:
        label = record["repo_name"]
    elif "model" in record:
        label = f"{record['model']} · {record['usage_date']}"
    elif "team_id" in record:
        label = f"Team {record['team_id']}"
    else:
        label = record.get("usage_date") or record.get("cost_date") or ref["record"]
    field = {"pr_cycle": "cycle_time_hrs", "pr_rework": "rework_rate", "pr_size": "size",
             "pr_pickup": "pickup_time_hrs", "pr_review": "review_time_hrs", "completed_points": "story_points",
             "tokens": "tokens", "spending": "net_usd", "commits": "commits", "additions": "additions",
             "deletions": "deletions"}.get(metric_id)
    contribution = record.get(field) if field else None
    if metric_id == "pr_rework" and contribution is not None:
        contribution = round(contribution * 100, 2)
    return {**ref, "label": label, "contribution": contribution}


@app.get("/api/v1/health")
async def health():
    with connect() as db:
        return {"status": "ok", "data_as_of": extract_as_of(db)}


@app.post("/api/v1/auth/login", response_model=UserResponse)
async def login(body: LoginRequest, request: Request, response: Response):
    user = login_user(body.username, body.password)
    end_session(request.cookies.get(COOKIE_NAME))
    response.set_cookie(COOKIE_NAME, start_session(user), max_age=SESSION_SECONDS,
                        httponly=True, secure=request.url.scheme == "https", samesite="lax", path="/")
    return user


@app.post("/api/v1/auth/logout", status_code=204)
async def logout(request: Request, response: Response):
    end_session(request.cookies.get(COOKIE_NAME))
    response.delete_cookie(COOKIE_NAME, path="/", samesite="lax")


@app.get("/api/v1/auth/me", response_model=UserResponse)
async def me(user=Depends(current_user)):
    return user


@app.get("/api/v1/data-status")
async def data_status(user=Depends(current_user)):
    with connect() as db:
        run = db.execute("SELECT run_id,started_at,finished_at,as_of_date,status FROM etl_load_run WHERE status='success' ORDER BY run_id DESC LIMIT 1").fetchone()
        if run is None:
            raise HTTPException(status_code=503, detail="No successful data load")
        files = db.execute("SELECT file_name,sha256 FROM etl_source_file WHERE run_id=? ORDER BY file_name", (run["run_id"],)).fetchall()
        issues = db.execute("SELECT severity,count(*) AS total FROM etl_issue WHERE run_id=? GROUP BY severity", (run["run_id"],)).fetchall()
        freshness = {
            "work_items": db.execute("SELECT max(date(state_changed_at)) FROM work_item").fetchone()[0],
            "pull_requests": db.execute("SELECT max(date(created_at)) FROM pull_request").fetchone()[0],
            "copilot_tokens": db.execute("SELECT max(usage_date) FROM copilot_token_daily").fetchone()[0],
            "copilot_model_usage": db.execute("SELECT max(usage_date) FROM copilot_model_daily").fetchone()[0],
            "copilot_cost": db.execute("SELECT max(cost_date) FROM copilot_cost_daily").fetchone()[0],
        }
        return {"load": dict(run), "sources": [dict(row) for row in files],
                "issue_counts": {row["severity"]: row["total"] for row in issues},
                "latest_record_dates": freshness}


@app.get("/api/v1/roles")
async def roles(user=Depends(current_user)):
    return [{"role_id": key, "display_name": name, "current_user_role": key == user["role"]}
            for key, name in ROLES.items()]


@app.get("/api/v1/roles/{role_id}/metrics")
async def role_metrics(role_id: str, user=Depends(current_user)):
    if role_id not in ROLES:
        raise HTTPException(status_code=404, detail="Unknown reporting role")
    return {"role_id": role_id,
            "weekly": [{"id": key, "name": name} for key, name in WEEKLY[role_id]],
            "sprint": [{"id": key, "name": name} for key, name in SPRINT[role_id]],
            "snapshots": [{"id": key, "name": name} for key, name in SNAPSHOTS[role_id]]}


@app.get("/api/v1/teams")
async def teams(user=Depends(current_user)):
    with connect() as db:
        if user["role"] == "TEAM":
            rows = db.execute("SELECT team_id,name FROM team WHERE team_id=?", (user["team_id"],)).fetchall()
        else:
            rows = db.execute("SELECT team_id,name FROM team ORDER BY name").fetchall()
        return [dict(row) for row in rows]


@app.get("/api/v1/newspaper")
async def newspaper(as_of: date | None = Query(None), team_id: int | None = Query(None),
                    include_sources: bool = Query(True), user=Depends(current_user)):
    return _paper(user, as_of, team_id, include_sources)


@app.get("/api/v1/sprints")
async def available_sprints(team_id: int | None = Query(None), user=Depends(current_user)):
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        rows = db.execute("SELECT sprint_id,name,start_date,end_date FROM sprint WHERE start_date IS NOT NULL AND end_date IS NOT NULL ORDER BY start_date DESC,sprint_id DESC").fetchall()
        return {"sprints": [dict(row) for row in rows], "team_id": selected_team}


@app.get("/api/v1/sprints/{sprint_id}")
async def sprint(sprint_id: int, team_id: int | None = Query(None), include_sources: bool = Query(True), user=Depends(current_user)):
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        try:
            return {"role_id": user["role"], "team_id": selected_team,
                    **sprint_cards(db, user["role"], sprint_id, selected_team, include_sources),
                    "charts": sprint_charts(db, user["role"], sprint_id, selected_team)}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/snapshots")
async def snapshots(team_id: int | None = Query(None), include_sources: bool = Query(True), user=Depends(current_user)):
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        return {"role_id": user["role"], "team_id": selected_team,
                **snapshot_cards(db, user["role"], selected_team, date.fromisoformat(extract_as_of(db)), include_sources),
                "charts": snapshot_charts(db, user["role"], selected_team)}


@app.get("/api/v1/evidence")
async def evidence(section: str, metric_id: str, start_date: date | None = None, end_date: date | None = None,
                   sprint_id: int | None = None, team_id: int | None = None, point_label: str | None = None,
                   page: int = Query(1, ge=1), page_size: int = Query(10), user=Depends(current_user)):
    if page_size not in (10, 25, 50):
        raise HTTPException(status_code=422, detail="page_size must be 10, 25 or 50")
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        role = user["role"]
        mapping = {"weekly": WEEKLY, "sprint": SPRINT, "snapshot": SNAPSHOTS}.get(section)
        if section not in ("chart", "attention") and (mapping is None or metric_id not in dict(mapping[role])):
            raise HTTPException(status_code=404, detail="Metric unavailable for this role")
        if section == "attention":
            extract_date = date.fromisoformat(extract_as_of(db))
            if start_date is None or end_date is None or end_date != extract_date or (end_date - start_date).days != 6:
                raise HTTPException(status_code=422, detail="Attention is available for the current extract week")
            refs = attention_refs(db, role, metric_id, start_date.isoformat(), end_date.isoformat(), selected_team, extract_date)
            if refs is None:
                raise HTTPException(status_code=404, detail="Attention rule unavailable for this role")
        elif section == "chart":
            if point_label is None or len(point_label) > 120:
                raise HTTPException(status_code=422, detail="Chart point is required")
            refs = chart_refs(db, role, metric_id, point_label,
                              start_date.isoformat() if start_date else None,
                              end_date.isoformat() if end_date else None,
                              sprint_id, selected_team, date.fromisoformat(extract_as_of(db)))
            if refs is None:
                raise HTTPException(status_code=404, detail="Chart point unavailable for this role")
        elif section == "weekly":
            if start_date is None or end_date is None or (end_date - start_date).days != 6:
                raise HTTPException(status_code=422, detail="A seven-day weekly period is required")
            as_of = date.fromisoformat(extract_as_of(db))
            refs = weekly_evidence(db, metric_id, start_date.isoformat(), end_date.isoformat(), selected_team, as_of=as_of)
        elif section == "sprint":
            if sprint_id is None or db.execute("SELECT 1 FROM sprint WHERE sprint_id=?", (sprint_id,)).fetchone() is None:
                raise HTTPException(status_code=404, detail="Sprint not found")
            refs = sprint_evidence(db, metric_id, sprint_id, selected_team)
        else:
            refs = snapshot_evidence(db, metric_id, selected_team)
        total = len(refs)
        first = (page - 1) * page_size
        calculation = {"eligible_count": total, "sum": None, "excluded_count": None}
        if section == "weekly" and metric_id in ("pr_cycle", "pr_rework", "pr_size", "pr_pickup", "pr_review"):
            column = {"pr_cycle": "cycle_time_hrs", "pr_rework": "rework_rate", "pr_size": "size", "pr_pickup": "pickup_time_hrs", "pr_review": "review_time_hrs"}[metric_id]
            event = {"pr_pickup": "first_review_at", "pr_review": "approval_at"}.get(metric_id, "merged_at")
            clause = " AND team_id=?" if selected_team is not None else ""
            args = (start_date.isoformat(), end_date.isoformat(), selected_team) if selected_team is not None else (start_date.isoformat(), end_date.isoformat())
            count, summed, excluded = db.execute(f"SELECT count({column}),sum({column}),sum({column} IS NULL) FROM pull_request WHERE date({event}) BETWEEN ? AND ?" + clause, args).fetchone()
            calculation = {"eligible_count": count, "sum": round(summed * (100 if metric_id == "pr_rework" else 1), 4) if summed is not None else None, "excluded_count": excluded or 0}
        elif section == "weekly" and metric_id == "completed_points":
            clause = " AND team_id=?" if selected_team is not None else ""
            args = (start_date.isoformat(), end_date.isoformat(), selected_team) if selected_team is not None else (start_date.isoformat(), end_date.isoformat())
            summed, count, excluded = db.execute("SELECT sum(story_points),count(story_points),sum(story_points IS NULL) FROM report_completed_item WHERE event_date BETWEEN ? AND ?" + clause, args).fetchone()
            calculation = {"eligible_count": count, "sum": summed, "excluded_count": excluded or 0}
        elif section == "sprint" and metric_id == "achievement":
            clause = " AND team_id=?" if selected_team is not None else ""
            args = (sprint_id, selected_team) if selected_team is not None else (sprint_id,)
            numerator, denominator = db.execute("SELECT sum(completed_points),sum(committed_points) FROM team_sprint_metric WHERE sprint_id=?" + clause, args).fetchone()
            calculation = {"eligible_count": total, "numerator": numerator, "denominator": denominator, "excluded_count": 0}
        elif section == "sprint" and metric_id == "copilot_contribution":
            row = db.execute("SELECT lines_added_by_copilot,lines_added_total FROM copilot_contribution_sprint WHERE sprint_id=?", (sprint_id,)).fetchone()
            if row:
                calculation = {"eligible_count": total, "numerator": row[0], "denominator": row[1], "excluded_count": 0}
        return {"total": total, "page": page, "page_size": page_size,
                "records": [_evidence_row(db, ref, user, metric_id) for ref in refs[first:first + page_size]], "metric_id": metric_id,
                "section": section, "calculation": calculation}


@app.get("/api/v1/sources/{reference_id}")
async def source(reference_id: str, user=Depends(current_user)):
    with connect() as db:
        return source_detail(db, reference_id, user)


def _html(paper, sprint_data=None, snapshot_data=None, edition_name=None, scope="All teams"):
    esc = lambda value: html.escape(str(value))
    result = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Prodify Newspaper</title>",
              "<style>body{font:15px Arial,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#1E1B4B;background:#F5F5FA}h1,h2{color:#1E1B4B}section{margin:1rem 0;padding:1rem;background:white;border:1px solid #DFE2ED;border-radius:10px}.meta,small{color:#626982}details{margin:.5rem 0}pre{white-space:pre-wrap}</style></head><body>",
              f"<h1>Prodify {esc(ROLES[paper['role_id']])} Newspaper</h1>",
              f"<p class='meta'>{esc(scope)} · As of {esc(paper['as_of'])} · Data as of {esc(paper['data_as_of'])} · {esc(paper['week_rule'])}</p>"]
    result.extend(f"<p class='meta'>{esc(note)}</p>" for note in paper["freshness_notices"])
    for edition in (e for e in paper["editions"] if edition_name is None or e["name"] == edition_name):
        result.append(f"<section><h2>{esc(edition['name'].title())}: {esc(edition['start_date'])} to {esc(edition['end_date'])}</h2>")
        result.append(f"<h3>{esc(edition['story']['headline'])}</h3><p>{esc(edition['story']['explanation'])}</p>")
        if edition["headline"]["sources"]:
            result.append("<details><summary>Headline sources</summary><ul>")
            result.extend(f"<li>{esc(ref['file'])}: {esc(ref['record'])}</li>" for ref in edition["headline"]["sources"])
            result.append("</ul></details>")
        for metric in edition["metrics"]:
            value = metric["value"]
            display = json.dumps(value, indent=2) if isinstance(value, (list, dict)) else (str(value) if value is not None else "No data for this period")
            result.append(f"<p><strong>{esc(metric['name'])}:</strong> {esc(display)} {esc(metric['unit'] or '')}</p>")
            if metric["sources"]:
                result.append("<details><summary>Sources</summary><ul>")
                result.extend(f"<li>{esc(ref['file'])}: {esc(ref['record'])}</li>" for ref in metric["sources"])
                result.append("</ul></details>")
        if edition["charts"]:
            result.append("<h4>Chart summaries</h4>")
            for chart in edition["charts"]:
                values = "; ".join(f"{point['label']}: {point['value']}" + (f" / {point['secondary']}" if "secondary" in point else "") for point in chart["points"])
                result.append(f"<p><strong>{esc(chart['title'])}:</strong> {esc(values or 'No records')} {esc(chart['unit'])}. <small>{esc(chart['insight'])}</small></p>")
        for heading, field in (("Stories", "stories"), ("Attention", "attention")):
            if edition[field]:
                result.append(f"<h4>{heading}</h4>")
                for item in edition[field]:
                    refs = "; ".join(f"{ref['file']}: {ref['record']}" for ref in item["sources"])
                    result.append(f"<p>{esc(item['text'])}<br><small>{esc(refs)}</small></p>")
        result.extend(f"<p class='meta'>{esc(note)}</p>" for note in edition["notes"])
        result.append("</section>")
    if sprint_data is not None:
        result.append(f"<section><h2>Sprint {esc(sprint_data['sprint_id'])}: {esc(sprint_data['start_date'])} to {esc(sprint_data['end_date'])}</h2><p class='meta'>Whole-sprint recorded figures</p>")
        for metric in sprint_data["metrics"]:
            result.append(f"<p><strong>{esc(metric['name'])}:</strong> {esc(metric['value'] if metric['value'] is not None else 'No data')} {esc(metric['unit'] or '')}</p>")
        for chart in sprint_data.get("charts", []):
            values = "; ".join(f"{point['label']}: {point['value']}" for point in chart["points"])
            result.append(f"<p><strong>{esc(chart['title'])}:</strong> {esc(values or 'No records')} {esc(chart['unit'])}. <small>{esc(chart['insight'])}</small></p>")
        result.append("</section>")
    if snapshot_data is not None and snapshot_data["metrics"]:
        result.append(f"<section><h2>Additional insights</h2><p class='meta'>Latest snapshot {esc(snapshot_data['as_of'])}</p>")
        for metric in snapshot_data["metrics"]:
            if metric["id"] == "backlog" and isinstance(metric["value"], list):
                total = sum(r["total_sp"] for r in metric["value"])
                done = sum(r["completed_sp"] for r in metric["value"])
                result.append(f"<p><strong>Backlog:</strong> {esc(round(total - done, 2))} SP remaining of {esc(round(total, 2))} SP across {len(metric['value'])} team records.</p>")
            else:
                result.append(f"<p><strong>{esc(metric['name'])}:</strong> {len(metric['value']) if isinstance(metric['value'], list) else esc(metric['value'])} recorded values.</p>")
        result.append("</section>")
    result.append("</body></html>")
    return "".join(result)


@app.get("/api/v1/newspaper/export", response_class=HTMLResponse)
async def export(as_of: date | None = Query(None), team_id: int | None = Query(None),
                 edition: str | None = Query(None), sprint_id: int | None = Query(None), user=Depends(current_user)):
    if edition is not None and edition not in ("past", "current", "next"):
        raise HTTPException(status_code=422, detail="Unknown edition")
    paper = _paper(user, as_of, team_id)
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        scope = db.execute("SELECT name FROM team WHERE team_id=?", (selected_team,)).fetchone()[0] if selected_team is not None else "All teams"
        if sprint_id is None:
            anchor = paper["as_of"]
            row = db.execute("SELECT sprint_id FROM sprint WHERE start_date<=? ORDER BY CASE WHEN end_date>=? THEN 0 ELSE 1 END,start_date DESC LIMIT 1", (anchor, anchor)).fetchone()
            sprint_id = row[0] if row else None
        try:
            sprint_data = {**sprint_cards(db, user["role"], sprint_id, selected_team, False), "charts": sprint_charts(db, user["role"], sprint_id, selected_team)} if sprint_id is not None else None
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        snapshot_data = snapshot_cards(db, user["role"], selected_team, date.fromisoformat(extract_as_of(db)), False)
    return HTMLResponse(_html(paper, sprint_data, snapshot_data, edition, scope),
                        headers={"Content-Disposition": "attachment; filename=prodify-newspaper.html"})
