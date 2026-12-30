"""Source references for reporting cards and authorized source lookup."""

import base64
import binascii
import json

from fastapi import HTTPException

from .auth import authorize_source


def _id(kind, keys):
    raw = json.dumps([kind, *keys], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def reference(kind, row):
    if kind == "work_item":
        keys, file, record = (row["work_item_id"],), "Project_data.xlsx", f"Project Data!{row['source_row']}"
    elif kind == "pull_request":
        keys, file = (row["repository_id"], row["pr_number"]), "github_pull_requests.json"
        record = f"prs[repo={row['repo_name']}, number={row['pr_number']}]"
    elif kind == "copilot_token_daily":
        keys, file, record = (row["source_row"],), "Project_data.xlsx", f"Tokens_Copilot!{row['source_row']}"
    elif kind == "copilot_model_daily":
        keys, file = (row["usage_date"], row["model"]), "copilot_usage.json"
        record = f"models_by_day[date={row['usage_date']}, model={row['model']}]"
    elif kind == "copilot_cost_daily":
        keys, file = (row["cost_date"], row["team_label"]), "copilot_cost.json"
        record = f"by_team_by_date[date={row['cost_date']}, team={row['team_label']}]"
    elif kind == "sprint_stability_event":
        keys, file, record = (row["event_id"],), "Project_data.xlsx", f"Sprint_Stability_Events!{row['source_row']}"
    elif kind == "burndown":
        keys, file, record = (row["team_id"], row["sprint_id"], row["burn_date"]), "Project_data.xlsx", f"Burndown_Data!{row['source_row']}"
    elif kind == "team_sprint_metric":
        keys, file, record = (row["team_id"], row["sprint_id"]), "Project_data.xlsx", f"Committed_Points!{row['committed_source_row']}"
    elif kind == "process_adherence":
        keys, file, record = (row["adherence_id"],), "Project_data.xlsx", f"Process Adherence!{row['source_row']}"
    elif kind == "commit_repo_sprint":
        keys, file = (row["sprint_id"], row["repository_id"]), "github_commits_by_sprint.json"
        record = f"sprints[sprint={row['sprint_id']}].by_repo[repo={row['repo_name']}]"
    elif kind == "copilot_contribution_sprint":
        keys, file = (row["sprint_id"],), "copilot_usage.json"
        record = f"copilot_code_contribution_by_sprint[sprint={row['sprint_id']}]"
    elif kind == "backlog_snapshot":
        keys, file, record = (row["team_id"],), "Project_data.xlsx", f"Backlog Data!{row['source_row']}"
    elif kind == "delivery_performance":
        keys, file = (row["dataset"], row["team_id"], row["project_id"]), "Project_data.xlsx"
        record = f"Delivery_Performance!{row['source_row']}"
    else:
        raise ValueError(f"Unsupported source: {kind}")
    return {"id": _id(kind, keys), "file": file, "record": record}


LOOKUP = {
    "work_item": ("SELECT * FROM work_item WHERE work_item_id=?", 1),
    "pull_request": ("SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE p.repository_id=? AND p.pr_number=?", 2),
    "copilot_token_daily": ("SELECT * FROM copilot_token_daily WHERE source_row=?", 1),
    "copilot_model_daily": ("SELECT * FROM copilot_model_daily WHERE usage_date=? AND model=?", 2),
    "copilot_cost_daily": ("SELECT * FROM copilot_cost_daily WHERE cost_date=? AND team_label=?", 2),
    "sprint_stability_event": ("SELECT * FROM sprint_stability_event WHERE event_id=?", 1),
    "burndown": ("SELECT * FROM burndown WHERE team_id=? AND sprint_id=? AND burn_date=?", 3),
    "team_sprint_metric": ("SELECT * FROM team_sprint_metric WHERE team_id=? AND sprint_id=?", 2),
    "process_adherence": ("SELECT * FROM process_adherence WHERE adherence_id=?", 1),
    "commit_repo_sprint": ("SELECT c.*,r.name AS repo_name FROM commit_repo_sprint c JOIN repository r USING(repository_id) WHERE c.sprint_id=? AND c.repository_id=?", 2),
    "copilot_contribution_sprint": ("SELECT * FROM copilot_contribution_sprint WHERE sprint_id=?", 1),
    "backlog_snapshot": ("SELECT * FROM backlog_snapshot WHERE team_id=?", 1),
    "delivery_performance": ("SELECT * FROM delivery_performance WHERE dataset=? AND team_id=? AND project_id=?", 3),
}


TEAM_SOURCES = {"work_item", "pull_request", "sprint_stability_event", "burndown",
                "team_sprint_metric", "process_adherence", "backlog_snapshot", "delivery_performance"}


def source_detail(db, ref_id, user):
    try:
        if len(ref_id) > 300:
            raise ValueError()
        raw = base64.urlsafe_b64decode(ref_id + "=" * (-len(ref_id) % 4))
        kind, *keys = json.loads(raw)
        sql, count = LOOKUP[kind]
        if len(keys) != count or any(type(key) not in (str, int) for key in keys):
            raise ValueError()
    except (ValueError, KeyError, TypeError, UnicodeDecodeError, binascii.Error, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid source reference") from None
    row = db.execute(sql, keys).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Source record not found")
    authorize_source(user, row["team_id"] if kind in TEAM_SOURCES else None)
    return {"source": reference(kind, row), "record": dict(row)}
