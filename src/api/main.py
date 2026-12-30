"""FastAPI backend for the Prodify role newspaper."""

import html
import json
import os
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.reporting.role_mapping import ROLES, SNAPSHOTS, SPRINT, WEEKLY

from .auth import COOKIE_NAME, SESSION_SECONDS, current_user, end_session, login_user, scoped_team, start_session
from .db import connect, extract_as_of
from .newspaper import build, snapshot_cards, sprint_cards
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


def _paper(user, as_of, team_id):
    with connect() as db:
        extract_date = date.fromisoformat(extract_as_of(db))
        selected_team = scoped_team(db, user, team_id)
        try:
            return build(db, user["role"], as_of or extract_date, extract_date, selected_team)
        except OverflowError as exc:
            raise HTTPException(status_code=422, detail="as_of is outside the supported date range") from exc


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
async def newspaper(as_of: date | None = Query(None), team_id: int | None = Query(None), user=Depends(current_user)):
    return _paper(user, as_of, team_id)


@app.get("/api/v1/sprints/{sprint_id}")
async def sprint(sprint_id: int, team_id: int | None = Query(None), user=Depends(current_user)):
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        try:
            return {"role_id": user["role"], "team_id": selected_team,
                    **sprint_cards(db, user["role"], sprint_id, selected_team)}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/snapshots")
async def snapshots(team_id: int | None = Query(None), user=Depends(current_user)):
    with connect() as db:
        selected_team = scoped_team(db, user, team_id)
        return {"role_id": user["role"], "team_id": selected_team,
                **snapshot_cards(db, user["role"], selected_team, date.fromisoformat(extract_as_of(db)))}


@app.get("/api/v1/sources/{reference_id}")
async def source(reference_id: str, user=Depends(current_user)):
    with connect() as db:
        return source_detail(db, reference_id, user)


def _html(paper):
    esc = lambda value: html.escape(str(value))
    result = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Prodify Newspaper</title>",
              "<style>body{font:16px Georgia,serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#222}h1,h2{border-bottom:2px solid #222}section{margin:2rem 0}.meta,small{color:#555}pre{white-space:pre-wrap}</style></head><body>",
              f"<h1>Prodify {esc(ROLES[paper['role_id']])} Newspaper</h1>",
              f"<p class='meta'>As of {esc(paper['as_of'])} · Data as of {esc(paper['data_as_of'])} · {esc(paper['week_rule'])}</p>"]
    result.extend(f"<p class='meta'>{esc(note)}</p>" for note in paper["freshness_notices"])
    for edition in paper["editions"]:
        result.append(f"<section><h2>{esc(edition['name'].title())}: {esc(edition['start_date'])} to {esc(edition['end_date'])}</h2>")
        result.append(f"<h3>{esc(edition['headline']['text'])}</h3>")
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
        for heading, field in (("Stories", "stories"), ("Attention", "attention")):
            if edition[field]:
                result.append(f"<h4>{heading}</h4>")
                for item in edition[field]:
                    refs = "; ".join(f"{ref['file']}: {ref['record']}" for ref in item["sources"])
                    result.append(f"<p>{esc(item['text'])}<br><small>{esc(refs)}</small></p>")
        result.extend(f"<p class='meta'>{esc(note)}</p>" for note in edition["notes"])
        result.append("</section>")
    result.append("</body></html>")
    return "".join(result)


@app.get("/api/v1/newspaper/export", response_class=HTMLResponse)
async def export(as_of: date | None = Query(None), team_id: int | None = Query(None), user=Depends(current_user)):
    return HTMLResponse(_html(_paper(user, as_of, team_id)),
                        headers={"Content-Disposition": "attachment; filename=prodify-newspaper.html"})
