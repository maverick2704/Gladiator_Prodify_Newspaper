"""Record-level evidence using the same source grains as reporting calculators."""

from src.reporting.date_utils import previous_week
from src.reporting.weekly.work_items import planned_target_filter

from .sources import reference


WORK_COMPLETED = {"completed_count", "completed_points", "assigned_completed", "bugs",
                  "features", "stories", "tasks", "delivery_by_type", "late_features"}
PR_MERGED = {"prs_merged", "pr_cycle", "pr_size", "pr_rework"}


def _team(column, team_id):
    return (f" AND {column}=?", (team_id,)) if team_id is not None else ("", ())


def _refs(kind, records):
    return [reference(kind, record) for record in records]


def weekly_evidence(db, key, start, end, team_id=None, person_id=None, as_of=None):
    if key in WORK_COMPLETED:
        clause, params = _team("w.team_id", team_id)
        extra = ""
        more = ()
        issue_type = {"bugs": "Bug", "features": "Feature", "stories": "User Story", "tasks": "Task"}.get(key)
        if issue_type is not None:
            extra += " AND w.issue_type=?"
            more += (issue_type,)
        if key == "completed_points":
            extra += " AND w.story_points IS NOT NULL"
        if key == "late_features":
            extra += " AND w.issue_type='Feature' AND w.target_date IS NOT NULL AND date(w.completed_at)>w.target_date"
        if key == "assigned_completed":
            extra += " AND w.assignee_id IS NOT NULL"
            if person_id is not None:
                extra += " AND w.assignee_id=?"
                more += (person_id,)
        records = db.execute(
            "SELECT w.* FROM work_item w WHERE w.status IN ('Done','Closed') "
            "AND w.completed_at IS NOT NULL AND date(w.completed_at) BETWEEN ? AND ?"
            + clause + extra + " ORDER BY w.work_item_id", (start, end) + params + more,
        ).fetchall()
        return _refs("work_item", records)
    if key in ("upcoming_targeted", "upcoming_assigned"):
        clause, params = _team("w.team_id", team_id)
        status_clause, status_params = planned_target_filter(as_of, "w.")
        extra = ""
        more = ()
        if key == "upcoming_assigned":
            extra = " AND w.assignee_id IS NOT NULL" if person_id is None else " AND w.assignee_id=?"
            if person_id is not None:
                more = (person_id,)
        records = db.execute(
            "SELECT w.* FROM work_item w WHERE w.target_date BETWEEN ? AND ? "
            + status_clause + clause + extra +
            " ORDER BY w.work_item_id", (start, end) + status_params + params + more,
        ).fetchall()
        return _refs("work_item", records)
    if key in PR_MERGED | {"prs_created", "pr_pickup", "pr_review"}:
        clause, params = _team("p.team_id", team_id)
        event = {"prs_created": "created_at", "pr_pickup": "first_review_at", "pr_review": "approval_at"}.get(key, "merged_at")
        extra = ""
        if key == "pr_pickup":
            extra = " AND p.pickup_time_hrs IS NOT NULL"
        elif key == "pr_review":
            extra = " AND p.review_time_hrs IS NOT NULL"
        elif key == "pr_cycle":
            extra = " AND p.cycle_time_hrs IS NOT NULL"
        records = db.execute(
            f"SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE date(p.{event}) BETWEEN ? AND ?"
            + clause + extra + " ORDER BY p.repository_id,p.pr_number", (start, end) + params,
        ).fetchall()
        return _refs("pull_request", records)
    if key in ("spending", "spending_change"):
        windows = [(start, end)]
        if key == "spending_change":
            windows.append(previous_week(start))
        records = []
        for first, last in windows:
            records.extend(db.execute("SELECT * FROM copilot_cost_daily WHERE cost_date BETWEEN ? AND ? ORDER BY cost_date,team_label", (first, last)).fetchall())
        return _refs("copilot_cost_daily", records)
    if key in ("tokens", "tokens_by_day"):
        return _refs("copilot_token_daily", db.execute(
            "SELECT * FROM copilot_token_daily WHERE usage_date BETWEEN ? AND ? ORDER BY usage_date,source_row", (start, end)).fetchall())
    if key == "models_by_day":
        return _refs("copilot_model_daily", db.execute(
            "SELECT * FROM copilot_model_daily WHERE usage_date BETWEEN ? AND ? ORDER BY usage_date,model", (start, end)).fetchall())
    if key == "stability_events":
        clause, params = _team("team_id", team_id)
        return _refs("sprint_stability_event", db.execute(
            "SELECT * FROM sprint_stability_event WHERE event_date BETWEEN ? AND ?" + clause + " ORDER BY event_id",
            (start, end) + params).fetchall())
    if key == "burndown_change":
        clause, params = _team("team_id", team_id)
        records = db.execute("SELECT * FROM burndown WHERE burn_date BETWEEN ? AND ?" + clause +
                             " ORDER BY sprint_id,burn_date", (start, end) + params).fetchall()
        counts = {}
        for record in records:
            counts[record["sprint_id"]] = counts.get(record["sprint_id"], 0) + 1
        return _refs("burndown", [record for record in records if counts[record["sprint_id"]] >= 2])
    raise ValueError(f"No weekly evidence rule for {key}")


def sprint_evidence(db, key, sprint_id, team_id=None):
    if key in ("committed_points", "completed_points", "achievement", "capacity"):
        clause, params = _team("team_id", team_id)
        return _refs("team_sprint_metric", db.execute(
            "SELECT * FROM team_sprint_metric WHERE sprint_id=?" + clause + " ORDER BY team_id",
            (sprint_id,) + params).fetchall())
    if key == "process_adherence":
        if team_id is None:
            return []
        return _refs("process_adherence", db.execute(
            "SELECT * FROM process_adherence WHERE sprint_id=? AND team_id=? ORDER BY adherence_id",
            (sprint_id, team_id)).fetchall())
    if key in ("commits", "additions", "deletions"):
        return _refs("commit_repo_sprint", db.execute(
            "SELECT c.*,r.name AS repo_name FROM commit_repo_sprint c JOIN repository r USING(repository_id) "
            "WHERE c.sprint_id=? ORDER BY c.repository_id", (sprint_id,)).fetchall())
    if key == "copilot_contribution":
        return _refs("copilot_contribution_sprint", db.execute(
            "SELECT * FROM copilot_contribution_sprint WHERE sprint_id=?", (sprint_id,)).fetchall())
    raise ValueError(f"No sprint evidence rule for {key}")


def snapshot_evidence(db, key, team_id=None):
    clause, params = _team("team_id", team_id)
    if key == "backlog":
        return _refs("backlog_snapshot", db.execute(
            "SELECT * FROM backlog_snapshot WHERE 1=1" + clause + " ORDER BY team_id", params).fetchall())
    if key == "delivery_performance":
        return _refs("delivery_performance", db.execute(
            "SELECT * FROM delivery_performance WHERE 1=1" + clause + " ORDER BY dataset,team_id", params).fetchall())
    if key == "work_in_progress":
        return _refs("work_item", db.execute(
            "SELECT * FROM work_item WHERE status='Active'" + clause + " ORDER BY work_item_id", params).fetchall())
    raise ValueError(f"No snapshot evidence rule for {key}")
