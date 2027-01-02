"""Compose three short editions from the existing reporting calculations."""

from datetime import date, timedelta

from src.reporting.date_utils import date_range
from src.reporting.role_mapping import SNAPSHOTS, SPRINT, WEEKLY
from src.reporting.snapshots import additional_insights
from src.reporting.sprint import sprint_insights
from src.reporting.weekly import weekly
from src.reporting.weekly.work_items import planned_target_filter

from .evidence import snapshot_evidence, sprint_evidence, weekly_evidence
from .sources import reference
from .dashboard_reporting import comparison, story, charts, attention_groups


def _annotate(cards, mapping, evidence, include_sources=True):
    by_name = {name: key for key, name in mapping}
    result = []
    for card in cards:
        key = by_name[card["name"]]
        refs = evidence(key) if include_sources else []
        result.append({**card, "id": key, "sources": refs,
                       "status": "available" if refs or card["value"] is not None else "no_records"})
    return result


def weekly_cards(db, role, start, end, as_of, extract_date, team_id, include_sources=True):
    cards = weekly(db, role, start, end, as_of, extract_date, team_id)
    return _annotate(cards, WEEKLY[role], lambda key: weekly_evidence(db, key, start, end, team_id, as_of=as_of), include_sources)


def sprint_cards(db, role, sprint_id, team_id, include_sources=True):
    result = sprint_insights(db, role, sprint_id, team_id)
    return {**result, "metrics": _annotate(result["metrics"], SPRINT[role],
                                          lambda key: sprint_evidence(db, key, sprint_id, team_id), include_sources)}


def snapshot_cards(db, role, team_id, extract_date, include_sources=True):
    cards = additional_insights(db, role, team_id)
    return {"as_of": extract_date.isoformat(), "metrics": _annotate(
        cards, SNAPSHOTS[role], lambda key: snapshot_evidence(db, key, team_id), include_sources)}


def _headline(cards):
    selected = [card for card in cards if isinstance(card["value"], (int, float))
                and card["value"] is not None][:2]
    if not selected:
        return {"text": "No data for this period", "sources": []}
    text = "; ".join(f"{card['value']} {card['name'].lower()}" for card in selected)
    seen = {}
    for card in selected:
        for ref in card["sources"]:
            seen[ref["id"]] = ref
    return {"text": text, "sources": list(seen.values())}


def _next_headline(cards):
    if not cards:
        return {"text": "No data for this period", "sources": []}
    metric = cards[0]
    count = metric["value"]
    if not count:
        return {"text": "No matching targets for next week", "sources": []}
    scope = "assigned " if metric["id"] == "upcoming_assigned" else ""
    item = "work item" if count == 1 else "work items"
    text = f"{count} {scope}{item} targeted for next week"
    return {"text": text, "sources": metric["sources"]}


def _stories(db, role, start, end, team_id, future, as_of):
    if future:
        clause = " AND w.team_id=?" if team_id is not None else ""
        status_clause, status_params = planned_target_filter(as_of, "w.")
        params = (start, end) + status_params + ((team_id,) if team_id is not None else ())
        extra = " AND w.assignee_id IS NOT NULL" if role == "TEAM" else ""
        rows = db.execute(
            "SELECT w.* FROM work_item w WHERE w.target_date BETWEEN ? AND ? "
            + status_clause + clause + extra +
            " ORDER BY w.target_date,w.work_item_id LIMIT 5", params).fetchall()
        return [{"text": f"Target {row['target_date']}: {row['title']}",
                 "sources": [reference("work_item", row)]} for row in rows]
    if role == "DEVOPS":
        rows = db.execute(
            "SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) "
            "WHERE date(p.merged_at) BETWEEN ? AND ? ORDER BY p.merged_at DESC LIMIT 5",
            (start, end)).fetchall()
        return [{"text": f"Merged PR #{row['pr_number']}: {row['title']}",
                 "sources": [reference("pull_request", row)]} for row in rows]
    clause = " AND w.team_id=?" if team_id is not None else ""
    extra = " AND w.issue_type='Feature'" if role == "PM" else ""
    params = (start, end) + ((team_id,) if team_id is not None else ())
    rows = db.execute(
        "SELECT w.* FROM work_item w WHERE w.status IN ('Done','Closed') "
        "AND date(w.completed_at) BETWEEN ? AND ?" + clause + extra +
        " ORDER BY w.completed_at DESC,w.work_item_id LIMIT 5", params).fetchall()
    return [{"text": f"Completed: {row['title']}", "sources": [reference("work_item", row)]} for row in rows]


def _attention(db, role, as_of, team_id, extract_date=None):
    if role == "DEVOPS":
        if extract_date is not None and as_of != extract_date:
            return []
        cutoff = (as_of - timedelta(days=3)).isoformat()
        rows = db.execute(
            "SELECT p.*,r.name AS repo_name FROM pull_request p JOIN repository r USING(repository_id) "
            "WHERE p.state='open' AND date(p.created_at)<=? ORDER BY p.created_at LIMIT 10",
            (cutoff,)).fetchall()
        return [{"text": f"Open PR #{row['pr_number']} since {row['created_at'][:10]}: {row['title']}",
                 "rule": "Open PR at least three days old in the latest extract",
                 "sources": [reference("pull_request", row)]} for row in rows]
    clause = " AND w.team_id=?" if team_id is not None else ""
    extra = " AND w.issue_type='Feature'" if role == "PM" else ""
    # Use created/completed dates when viewing an earlier as_of date; latest status otherwise.
    if extract_date is not None and as_of < extract_date:
        status_clause, status_params = planned_target_filter(as_of.isoformat(), "w.")
        rule = "Open work item with target date before as-of date (from created/completed dates)"
    else:
        status_clause, status_params = " AND w.status NOT IN ('Done','Closed','Removed')", ()
        rule = "Open work item with target date before as-of date in the latest extract"
    params = (as_of.isoformat(),) + status_params + ((team_id,) if team_id is not None else ())
    rows = db.execute(
        "SELECT w.* FROM work_item w WHERE w.target_date<?"
        + status_clause + clause + extra +
        " ORDER BY w.target_date,w.work_item_id LIMIT 10", params).fetchall()
    return [{"text": f"Open item past target {row['target_date']}: {row['title']}",
             "rule": rule,
             "sources": [reference("work_item", row)]} for row in rows]


def build(db, role, as_of: date, extract_date: date, team_id=None, include_sources=True):
    latest_dates = {
        "work items": db.execute("SELECT max(date(state_changed_at)) FROM work_item").fetchone()[0],
        "pull requests": db.execute("SELECT max(date(created_at)) FROM pull_request").fetchone()[0],
        "Copilot usage": db.execute("SELECT max(usage_date) FROM copilot_model_daily").fetchone()[0],
        "Copilot cost": db.execute("SELECT max(cost_date) FROM copilot_cost_daily").fetchone()[0],
    }
    notices = [f"{name}: Data not updated since {last}" for name, last in latest_dates.items()
               if last is not None and last < as_of.isoformat()]
    team_name = None
    latest_team_update = None
    if role == "TEAM" and team_id is not None:
        team = db.execute("SELECT name FROM team WHERE team_id=?", (team_id,)).fetchone()
        team_name = team[0] if team else None
        latest_team_update = db.execute(
            "SELECT max(date(state_changed_at)) FROM work_item WHERE team_id=?", (team_id,)
        ).fetchone()[0]
    editions = []
    for name, offset in (("past", -7), ("current", 0), ("next", 7)):
        start, end = date_range(as_of, offset)
        cards = weekly_cards(db, role, start, end, as_of, extract_date, team_id, include_sources)
        future = name == "next"
        edition = {
            "name": name, "start_date": start, "end_date": end,
            "headline": _next_headline(cards) if future else _headline(cards), "metrics": cards,
            "stories": _stories(db, role, start, end, team_id, future, as_of) if cards else [],
            "attention": _attention(db, role, as_of, team_id, extract_date) if name == "current" else [],
            "notes": (["Next-week targets use the latest recorded target dates and assignment; completion is evaluated as of the selected date"] if future and cards else [])
                + (["Attention rules require the extract's as-of date"] if name == "current" and as_of != extract_date and role == "DEVOPS" else []),
        }
        edition["comparison"] = comparison(db, role, edition, as_of, extract_date, team_id)
        edition["story"] = story(role, edition, edition["comparison"], team_name)
        if not future and latest_team_update and latest_team_update < end:
            latest_day = date.fromisoformat(latest_team_update)
            end_day = date.fromisoformat(end)
            edition["notes"].append(
                f"Latest recorded team work-item update: {latest_day.day} {latest_day:%B %Y}. "
                f"The reporting period ends {end_day.day} {end_day:%B %Y}."
            )
        edition["charts"] = charts(db, role, edition, team_id, as_of)
        edition["attention_groups"] = attention_groups(db, role, edition, as_of, extract_date, team_id)
        editions.append(edition)
    return {"role_id": role, "team_id": team_id, "as_of": as_of.isoformat(),
            "data_as_of": extract_date.isoformat(), "week_rule": "Rolling seven-day windows ending on as-of date",
            "freshness_notices": notices, "editions": editions}
