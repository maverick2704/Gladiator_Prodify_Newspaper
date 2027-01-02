"""Small, source-grain chart and comparison contract for the shared newspaper."""

from datetime import date, timedelta
from statistics import median

from src.reporting.date_utils import previous_week
from src.reporting.weekly import weekly

from .sources import reference
from src.reporting.weekly.work_items import planned_target_filter

RATE_KEYS = {"pr_rework", "achievement", "copilot_contribution"}
ATTENTION_THRESHOLDS = {"high_rework_rate": 0.5, "slow_pr_hours": 24, "open_pr_days": 3}


def comparison(db, role, edition, as_of, extract_date, team_id):
    if edition["name"] == "next":
        return {"available": False, "reason": "Next Week contains recorded targets. Planned work is not compared with completed activity."}
    start, end = edition["start_date"], edition["end_date"]
    previous_start, previous_end = previous_week(start)
    earlier = weekly(db, role, previous_start, previous_end, as_of, extract_date, team_id)
    previous = {key: value for key, value in ((m["name"], m) for m in earlier)}
    rows = []
    for current in edition["metrics"]:
        old = previous.get(current["name"])
        if old is None or not isinstance(current["value"], (int, float)) or not isinstance(old["value"], (int, float)):
            continue
        delta = round(current["value"] - old["value"], 2)
        percent = None if old["value"] == 0 else round(100 * delta / abs(old["value"]), 1)
        rows.append({"id": current["id"], "name": current["name"], "unit": current["unit"],
                     "previous": old["value"], "current": current["value"], "delta": delta,
                     "percent_change": percent, "change_unit": "pp" if current["id"] in RATE_KEYS else None})
    return {"available": bool(rows), "reason": None if rows else "No comparable metrics are available for the preceding week.",
            "selected": {"start_date": start, "end_date": end},
            "previous": {"start_date": previous_start, "end_date": previous_end}, "metrics": rows}


def story(role, edition, compare, team_name=None):
    if edition["name"] == "next":
        return {"headline": edition["headline"]["text"], "explanation": "Recorded target dates for work still open as of the selected date. Targets and assignments use the latest extract."}
    rows = compare.get("metrics", [])
    by_id = {row["id"]: row for row in rows}
    if role == "DEVOPS" and by_id.get("prs_created", {}).get("delta", 0) < 0 and by_id.get("pr_rework", {}).get("delta", 0) > 0:
        created, rework = by_id["prs_created"], by_id["pr_rework"]
        created_change = f"{abs(created['percent_change']):g}%" if created["percent_change"] is not None else f"{abs(created['delta']):g} PRs"
        return {"headline": "PR activity slowed while rework rose this week.",
                "explanation": f"PRs created decreased by {created_change}, while average PR rework increased by {rework['delta']:g} percentage points compared with the previous seven-day period."}
    assigned = by_id.get("assigned_completed")
    if role == "TEAM" and assigned and assigned["delta"]:
        direction = "declines" if assigned["delta"] < 0 else "rises"
        percent = assigned["percent_change"]
        change = f"{abs(percent):g}%" if percent is not None else f"{abs(assigned['delta']):g} assigned items"
        explanation = (
            f"{team_name or 'The team'} completed {assigned['current']:g} assigned work items "
            f"compared with {assigned['previous']:g} in the previous week."
        )
        bugs = next((metric["value"] for metric in edition["metrics"] if metric["id"] == "bugs"), None)
        if bugs:
            explanation += " The team also resolved " + ("1 bug." if bugs == 1 else f"{bugs:g} bugs.")
        return {"headline": f"Team delivery {direction} by {change} this week.", "explanation": explanation}
    priorities = {"DEVOPS": ["prs_created", "prs_merged", "pr_rework"],
                  "CXO": ["completed_count", "completed_points", "spending"],
                  "PM": ["features", "late_features", "stories"],
                  "SM": ["completed_count", "completed_points", "bugs"],
                  "TEAM": ["assigned_completed", "bugs", "stories"]}[role]
    selected = next((r for key in priorities for r in rows if r["id"] == key and r["delta"] != 0), None)
    if selected:
        direction = "increased" if selected["delta"] > 0 else "decreased"
        change = f"{abs(selected['delta']):g} percentage points" if selected["change_unit"] == "pp" else (f"{abs(selected['percent_change']):g}%" if selected["percent_change"] is not None else f"{abs(selected['delta']):g}")
        return {"headline": f"{selected['name']} {direction} this week.",
                "explanation": f"{selected['name']} {direction} by {change} compared with the previous seven-day period. This describes the recorded change, not its cause."}
    return {"headline": edition["headline"]["text"],
            "explanation": "Recorded activity for the selected seven-day period. Open a metric to inspect its contributing records."}


def charts(db, role, edition, team_id, as_of=None):
    start, end = edition["start_date"], edition["end_date"]
    if edition["name"] == "next":
        status_clause, status_params = planned_target_filter(as_of)
        team_clause = " AND team_id=?" if team_id is not None else ""
        assigned_clause = " AND assignee_id IS NOT NULL" if role == "TEAM" else ""
        args = (start, end) + status_params + ((team_id,) if team_id is not None else ())
        targets = db.execute("SELECT target_date,count(*) AS n FROM work_item WHERE target_date BETWEEN ? AND ?" + status_clause + team_clause + assigned_clause + " GROUP BY target_date ORDER BY target_date", args).fetchall()
        return [{"id": "targets", "title": "Recorded open targets by date", "type": "timeline", "unit": "items", "points": [{"label": r[0], "value": r[1]} for r in targets], "insight": "Targets use the latest recorded status; historical target changes are unavailable."}]
    result = []
    if role == "DEVOPS":
        prior_start, prior_end = previous_week(start)
        activity = []
        for label, first, last in (("Previous", prior_start, prior_end), ("Selected", start, end)):
            created = db.execute("SELECT count(*) FROM report_pr_created WHERE event_date BETWEEN ? AND ?", (first, last)).fetchone()[0]
            merged = db.execute("SELECT count(*) FROM report_pr_merged WHERE event_date BETWEEN ? AND ?", (first, last)).fetchone()[0]
            activity.append({"label": label, "value": created, "secondary": merged})
        result.append({"id": "pr_activity_comparison", "title": "PR activity: previous versus selected", "type": "grouped", "unit": "PRs",
                       "series": ["Created", "Merged"], "points": activity, "insight": "PR creation and merge counts use their own recorded event dates."})
        prs = db.execute("SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE date(p.merged_at) BETWEEN ? AND ? ORDER BY p.repository_id,p.pr_number", (start, end)).fetchall()
        durations = sorted(p["cycle_time_hrs"] for p in prs if p["cycle_time_hrs"] is not None)
        bins = [("<1 h", lambda x: x < 1), ("1–4 h", lambda x: 1 <= x < 4), ("4–8 h", lambda x: 4 <= x < 8), ("8–24 h", lambda x: 8 <= x < 24), (">24 h", lambda x: x >= 24)]
        result.append({"id": "cycle_distribution", "title": "PR cycle-time distribution", "type": "histogram", "unit": "PRs", "points": [{"label": label, "value": sum(test(x) for x in durations)} for label, test in bins], "insight": f"Median {median(durations):.2f} h across {len(durations)} eligible merged PRs." if durations else "No eligible merged PR cycle times."})
        result.append({"id": "size_rework", "title": "PR size versus rework", "type": "scatter", "unit": "%", "points": [{"label": f"PR #{p['pr_number']}", "x": p["size"], "value": round(p["rework_rate"] * 100, 2), "source": reference("pull_request", p)} for p in prs], "insight": "Each point is a merged PR; rework is the recorded PR rate."})
        slowest = sorted((p for p in prs if p["cycle_time_hrs"] is not None), key=lambda p: p["cycle_time_hrs"], reverse=True)[:5]
        result.append({"id": "slowest_prs", "title": "Slowest merged PRs", "type": "horizontal", "unit": "hours", "points": [{"label": f"PR #{p['pr_number']}", "value": round(p["cycle_time_hrs"], 2), "source": reference("pull_request", p)} for p in slowest], "insight": "The five longest recorded cycle times among this week's merged PRs."})
        daily = db.execute("SELECT usage_date,sum(tokens) AS n FROM copilot_token_daily WHERE usage_date BETWEEN ? AND ? GROUP BY usage_date ORDER BY usage_date", (start, end)).fetchall()
        result.append({"id": "tokens_daily", "title": "Daily Copilot tokens", "type": "bar", "unit": "tokens", "points": [{"label": r[0], "value": r[1]} for r in daily], "insight": "Dataset-wide usage; team attribution is incomplete."})
        models = db.execute("SELECT model,sum(interactions) AS n FROM copilot_model_daily WHERE usage_date BETWEEN ? AND ? GROUP BY model ORDER BY n DESC", (start, end)).fetchall()
        result.append({"id": "model_interactions", "title": "Model interactions", "type": "horizontal", "unit": "interactions", "points": [{"label": r[0], "value": r[1]} for r in models], "insight": "Dataset-wide interactions by model."})
    else:
        clause = " AND team_id=?" if team_id is not None else ""
        params = (start, end, team_id) if team_id is not None else (start, end)
        types = db.execute("SELECT issue_type,count(*) AS n FROM report_completed_item WHERE event_date BETWEEN ? AND ?" + clause + " GROUP BY issue_type ORDER BY n DESC", params).fetchall()
        result.append({"id": "work_types", "title": "Completed work by type", "type": "donut" if role == "CXO" else "horizontal", "unit": "items", "points": [{"label": r[0], "value": r[1]} for r in types], "insight": "Counts completed items in the selected week."})
        days = db.execute("SELECT event_date,count(*) AS n FROM report_completed_item WHERE event_date BETWEEN ? AND ?" + clause + " GROUP BY event_date ORDER BY event_date", params).fetchall()
        result.append({"id": "daily_delivery", "title": "Daily completions", "type": "bar", "unit": "items", "points": [{"label": r[0], "value": r[1]} for r in days], "insight": "Uses recorded completion dates."})
        if role == "CXO":
            cost = db.execute("SELECT cost_date,sum(net_usd) AS n FROM copilot_cost_daily WHERE cost_date BETWEEN ? AND ? GROUP BY cost_date ORDER BY cost_date", (start, end)).fetchall()
            result.append({"id": "daily_spend", "title": "Daily Copilot net spending", "type": "line", "unit": "USD", "points": [{"label": r[0], "value": round(r[1], 2)} for r in cost], "insight": "Dataset-wide net spending by date."})
            teams = db.execute("SELECT t.name,count(*) AS n FROM report_completed_item c JOIN team t USING(team_id) WHERE c.event_date BETWEEN ? AND ? GROUP BY t.team_id ORDER BY n DESC,t.name LIMIT 10", (start, end)).fetchall()
            result.append({"id": "team_delivery", "title": "Team delivery: top 10", "type": "horizontal", "unit": "items", "points": [{"label": r[0], "value": r[1]} for r in teams], "insight": "Completed work items by team; only the ten highest counts are shown."})
        if role == "PM":
            rows = db.execute("SELECT CASE WHEN target_date IS NULL THEN 'No target date' WHEN date(completed_at)>target_date THEN 'After target' ELSE 'On or before target' END AS timing,count(*) AS n FROM report_completed_item WHERE event_date BETWEEN ? AND ? AND issue_type='Feature' GROUP BY timing", (start, end)).fetchall()
            result.append({"id": "feature_timeliness", "title": "Feature completion timing", "type": "donut", "unit": "features", "points": [{"label": r[0], "value": r[1]} for r in rows], "insight": "Compared with recorded target dates; features without targets are shown separately."})
        if role in ("TEAM", "SM"):
            prs = db.execute("SELECT date(merged_at) AS day,count(*) AS n FROM pull_request WHERE date(merged_at) BETWEEN ? AND ?" + clause + " GROUP BY day ORDER BY day", params).fetchall()
            result.append({"id": "daily_prs", "title": "Daily merged PRs", "type": "bar", "unit": "PRs", "points": [{"label": r[0], "value": r[1]} for r in prs], "insight": "Merged PRs attributed to the authorized team."})
    return result


def attention_groups(db, role, edition, as_of, extract_date, team_id):
    if edition["name"] != "current":
        return []
    groups = []
    if role == "DEVOPS":
        cutoff = (as_of - timedelta(days=ATTENTION_THRESHOLDS["open_pr_days"])).isoformat()
        conditions = [
            ("high_rework", "High rework PRs", "p.merged_at IS NOT NULL AND date(p.merged_at) BETWEEN ? AND ? AND p.rework_rate>=?", (edition["start_date"], edition["end_date"], ATTENTION_THRESHOLDS["high_rework_rate"]), "Rework is at least 50% on these merged PRs; review the cause.", "Review indicator"),
            ("slow_pr", "Slow PRs", "p.merged_at IS NOT NULL AND date(p.merged_at) BETWEEN ? AND ? AND p.cycle_time_hrs>?", (edition["start_date"], edition["end_date"], ATTENTION_THRESHOLDS["slow_pr_hours"]), "Cycle time exceeded 24 hours; inspect flow and review timing.", "Review indicator"),
        ]
        # Aging open PRs use the latest extract's open state, so only include them on extract_date.
        if as_of == extract_date:
            conditions.append(("aging_open", "Aging open PRs", "p.state='open' AND date(p.created_at)<=?", (cutoff,), "These PRs have been open at least three days in the latest extract.", "Review indicator"))
        for key, title, condition, params, why, severity in conditions:
            rows = db.execute("SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE " + condition + " ORDER BY p.repository_id,p.pr_number", params).fetchall()
            if rows:
                groups.append({"id": key, "title": title, "count": len(rows), "why": why, "severity": severity,
                               "rule": why.split(';')[0], "sources": []})
    else:
        team_clause = " AND w.team_id=?" if team_id is not None else ""
        feature_clause = " AND w.issue_type='Feature'" if role == "PM" else ""
        assigned_clause = " AND w.assignee_id IS NOT NULL" if role == "TEAM" else ""
        # Use created/completed dates when viewing an earlier as_of date; latest status otherwise.
        if as_of < extract_date:
            status_clause, status_params = planned_target_filter(as_of.isoformat(), "w.")
            why = "Target date passed and the item was open as of the selected date (from created/completed dates)."
            rule = "Open item with target date before the as-of date"
        else:
            status_clause, status_params = " AND w.status NOT IN ('Done','Closed','Removed')", ()
            why = "Target date passed and the item remains open in the latest extract; investigate before treating it as a confirmed delivery problem."
            rule = "Open item with target date before the extract date"
        args = (as_of.isoformat(),) + status_params + ((team_id,) if team_id is not None else ())
        rows = db.execute("SELECT w.* FROM work_item w WHERE w.target_date<?" + status_clause + team_clause + feature_clause + assigned_clause + " ORDER BY w.work_item_id", args).fetchall()
        if rows:
            groups.append({"id": "overdue", "title": "Overdue work to review", "count": len(rows),
                           "why": why, "severity": "Review indicator", "rule": rule, "sources": []})
    return groups


def attention_refs(db, role, key, start, end, team_id, as_of):
    if role == "DEVOPS":
        rules = {
            "high_rework": ("p.merged_at IS NOT NULL AND date(p.merged_at) BETWEEN ? AND ? AND p.rework_rate>=?", (start, end, ATTENTION_THRESHOLDS["high_rework_rate"])),
            "slow_pr": ("p.merged_at IS NOT NULL AND date(p.merged_at) BETWEEN ? AND ? AND p.cycle_time_hrs>?", (start, end, ATTENTION_THRESHOLDS["slow_pr_hours"])),
            "aging_open": ("p.state='open' AND date(p.created_at)<=?", ((as_of - timedelta(days=ATTENTION_THRESHOLDS["open_pr_days"])).isoformat(),)),
        }
        if key not in rules:
            return None
        condition, params = rules[key]
        rows = db.execute("SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE " + condition + " ORDER BY p.repository_id,p.pr_number", params).fetchall()
        return [reference("pull_request", r) for r in rows]
    if key != "overdue":
        return None
    clause = (" AND w.team_id=?" if team_id is not None else "") + (" AND w.issue_type='Feature'" if role == "PM" else "") + (" AND w.assignee_id IS NOT NULL" if role == "TEAM" else "")
    rows = db.execute("SELECT w.* FROM work_item w WHERE w.target_date<? AND w.status NOT IN ('Done','Closed','Removed')" + clause + " ORDER BY w.work_item_id", (as_of.isoformat(),) + ((team_id,) if team_id is not None else ())).fetchall()
    return [reference("work_item", r) for r in rows]


def sprint_charts(db, role, sprint_id, team_id):
    if role == "DEVOPS":
        rows = db.execute("SELECT c.*,r.name AS repo_name FROM commit_repo_sprint c JOIN repository r USING(repository_id) WHERE sprint_id=? ORDER BY commits DESC,repo_name", (sprint_id,)).fetchall()
        return [{"id": "repository_activity", "title": "Repository commits", "type": "horizontal", "unit": "commits", "points": [{"label": r["repo_name"], "value": r["commits"], "source": reference("commit_repo_sprint", r)} for r in rows], "insight": "Whole-sprint repository totals; not weekly activity."}]
    if role in ("CXO", "SM", "TEAM"):
        clause = " AND team_id=?" if team_id is not None else ""
        params = (sprint_id, team_id) if team_id is not None else (sprint_id,)
        row = db.execute("SELECT sum(committed_points),sum(completed_points) FROM team_sprint_metric WHERE sprint_id=?" + clause, params).fetchone()
        if row[0] is not None:
            points = [{"label": "Committed", "value": row[0]}, {"label": "Completed", "value": row[1]}]
            if role in ("SM", "TEAM"):
                capacity = db.execute("SELECT sum(capacity_points) FROM team_sprint_metric WHERE sprint_id=?" + clause, params).fetchone()[0]
                points.append({"label": "Capacity", "value": capacity})
            result = [{"id": "sprint_progress", "title": "Sprint plan and progress", "type": "bar", "unit": "SP", "points": points, "insight": "Whole-sprint reported totals."}]
            if role == "SM" and team_id is not None:
                adherence = db.execute("SELECT * FROM process_adherence WHERE sprint_id=? AND team_id=? ORDER BY parameter", (sprint_id, team_id)).fetchall()
                result.append({"id": "process_adherence", "title": "Process adherence violations", "type": "horizontal", "unit": "violations", "points": [{"label": r["parameter"], "value": r["violation_count"], "source": reference("process_adherence", r)} for r in adherence], "insight": "Recorded violation counts by parameter for the selected sprint."})
            return result
    return []


def snapshot_charts(db, role, team_id):
    if role == "DEVOPS":
        return []
    clause = " WHERE team_id=?" if team_id is not None else ""
    rows = db.execute("SELECT completed_sp,remaining_sp FROM backlog_snapshot" + clause, (team_id,) if team_id is not None else ()).fetchall()
    if not rows:
        return []
    return [{"id": "backlog_composition", "title": "Latest backlog composition", "type": "stacked", "unit": "SP",
             "series": ["Completed", "Remaining"], "points": [{"label": "Backlog", "value": round(sum(r[0] for r in rows), 2), "secondary": round(sum(r[1] for r in rows), 2)}],
             "insight": "Latest snapshot totals; these are not weekly completions."}]


def chart_refs(db, role, chart_id, label, start, end, sprint_id, team_id, as_of):
    """Resolve a plotted point to exactly the source rows behind it."""
    clause = " AND team_id=?" if team_id is not None else ""
    team_params = (team_id,) if team_id is not None else ()
    if chart_id == "backlog_composition" and role != "DEVOPS" and label in ("Completed", "Remaining"):
        rows = db.execute("SELECT * FROM backlog_snapshot WHERE 1=1" + clause + " ORDER BY team_id", team_params).fetchall()
        return [reference("backlog_snapshot", r) for r in rows]
    if chart_id == "repository_activity" and role == "DEVOPS" and sprint_id is not None:
        rows = db.execute("SELECT c.*,r.name AS repo_name FROM commit_repo_sprint c JOIN repository r USING(repository_id) WHERE c.sprint_id=? AND r.name=?", (sprint_id, label)).fetchall()
        return [reference("commit_repo_sprint", r) for r in rows]
    if chart_id == "sprint_progress" and role in ("CXO", "SM", "TEAM") and sprint_id is not None and label in ("Committed", "Completed", "Capacity"):
        rows = db.execute("SELECT * FROM team_sprint_metric WHERE sprint_id=?" + clause + " ORDER BY team_id", (sprint_id,) + team_params).fetchall()
        return [reference("team_sprint_metric", r) for r in rows]
    if chart_id == "pr_activity_comparison" and role == "DEVOPS" and start is not None and end is not None:
        parts = label.split(" ")
        if len(parts) != 2 or parts[0] not in ("Previous", "Selected") or parts[1] not in ("Created", "Merged"):
            return []
        first, last = previous_week(start) if parts[0] == "Previous" else (start, end)
        event = "created_at" if parts[1] == "Created" else "merged_at"
        rows = db.execute(f"SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE date(p.{event}) BETWEEN ? AND ? ORDER BY p.repository_id,p.pr_number", (first, last)).fetchall()
        return [reference("pull_request", r) for r in rows]
    if start is None or end is None or (date.fromisoformat(end) - date.fromisoformat(start)).days != 6:
        return None
    if chart_id == "targets":
        if label < start or label > end:
            return []
        status_clause, status_params = planned_target_filter(as_of, "w.")
        extra = " AND w.assignee_id IS NOT NULL" if role == "TEAM" else ""
        rows = db.execute("SELECT w.* FROM work_item w WHERE w.target_date=?" + status_clause + (" AND w.team_id=?" if team_id is not None else "") + extra + " ORDER BY w.work_item_id", (label,) + status_params + team_params).fetchall()
        return [reference("work_item", r) for r in rows]
    if chart_id in ("work_types", "daily_delivery") and role != "DEVOPS":
        condition = "issue_type=?" if chart_id == "work_types" else "event_date=?"
        if chart_id == "daily_delivery" and not (start <= label <= end):
            return []
        rows = db.execute("SELECT w.* FROM work_item w JOIN report_completed_item c USING(work_item_id) WHERE c.event_date BETWEEN ? AND ? AND c." + condition + (" AND c.team_id=?" if team_id is not None else "") + " ORDER BY w.work_item_id", (start, end, label) + team_params).fetchall()
        return [reference("work_item", r) for r in rows]
    if chart_id == "team_delivery" and role == "CXO":
        rows = db.execute("SELECT w.* FROM work_item w JOIN report_completed_item c USING(work_item_id) JOIN team t ON t.team_id=c.team_id WHERE c.event_date BETWEEN ? AND ? AND t.name=? ORDER BY w.work_item_id", (start, end, label)).fetchall()
        return [reference("work_item", r) for r in rows]
    if chart_id == "feature_timeliness" and role == "PM":
        rows = db.execute("SELECT w.* FROM work_item w JOIN report_completed_item c USING(work_item_id) WHERE c.event_date BETWEEN ? AND ? AND c.issue_type='Feature' ORDER BY w.work_item_id", (start, end)).fetchall()
        if label == "No target date":
            rows = [r for r in rows if r["target_date"] is None]
        elif label == "After target":
            rows = [r for r in rows if r["target_date"] is not None and r["completed_at"][:10] > r["target_date"]]
        elif label == "On or before target":
            rows = [r for r in rows if r["target_date"] is not None and r["completed_at"][:10] <= r["target_date"]]
        else:
            return []
        return [reference("work_item", r) for r in rows]
    if chart_id == "daily_prs" and role in ("SM", "TEAM") and start <= label <= end:
        rows = db.execute("SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE date(p.merged_at)=?" + (" AND p.team_id=?" if team_id is not None else "") + " ORDER BY p.repository_id,p.pr_number", (label,) + team_params).fetchall()
        return [reference("pull_request", r) for r in rows]
    if chart_id in ("cycle_distribution", "size_rework") and role == "DEVOPS":
        rows = db.execute("SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) WHERE date(p.merged_at) BETWEEN ? AND ? ORDER BY p.repository_id,p.pr_number", (start, end)).fetchall()
        if chart_id == "size_rework":
            rows = [r for r in rows if label == f"PR #{r['pr_number']}"]
        else:
            tests = {"<1 h": lambda x: x < 1, "1–4 h": lambda x: 1 <= x < 4, "4–8 h": lambda x: 4 <= x < 8, "8–24 h": lambda x: 8 <= x < 24, ">24 h": lambda x: x >= 24}
            rows = [r for r in rows if r["cycle_time_hrs"] is not None and label in tests and tests[label](r["cycle_time_hrs"])]
        return [reference("pull_request", r) for r in rows]
    if chart_id == "tokens_daily" and role == "DEVOPS" and start <= label <= end:
        rows = db.execute("SELECT * FROM copilot_token_daily WHERE usage_date=? ORDER BY source_row", (label,)).fetchall()
        return [reference("copilot_token_daily", r) for r in rows]
    if chart_id == "model_interactions" and role == "DEVOPS":
        rows = db.execute("SELECT * FROM copilot_model_daily WHERE usage_date BETWEEN ? AND ? AND model=? ORDER BY usage_date", (start, end, label)).fetchall()
        return [reference("copilot_model_daily", r) for r in rows]
    if chart_id == "daily_spend" and role == "CXO" and start <= label <= end:
        rows = db.execute("SELECT * FROM copilot_cost_daily WHERE cost_date=? ORDER BY team_label", (label,)).fetchall()
        return [reference("copilot_cost_daily", r) for r in rows]
    return None
