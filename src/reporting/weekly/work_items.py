"""Dated completions and target-date plans relative to a selected as-of date."""

from src.reporting.common import card, optional_team, rows, scalar


def planned_target_filter(as_of=None, prefix=""):
    """Include targets known by as-of and not completed by that date.

    Assignment, target date, and removal status come from the latest extract;
    the source has no historical versions of those fields.
    """
    if as_of is None:
        return f" AND {prefix}status NOT IN ('Done','Closed','Removed')", ()
    selected = as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of)
    return (f" AND date({prefix}created_at)<=? AND {prefix}status!='Removed' "
            f"AND ({prefix}completed_at IS NULL OR date({prefix}completed_at)>?)",
            (selected, selected))


def _completed_count(conn, start, end, team_id, *, issue_type=None,
                     assigned_only=False, person_id=None):
    team_clause, team_params = optional_team(team_id, "team_id")
    extra = ""
    extra_params = ()
    if issue_type is not None:
        extra += " AND issue_type = ?"
        extra_params += (issue_type,)
    if assigned_only:
        if person_id is not None:
            extra += " AND assignee_id = ?"
            extra_params += (person_id,)
        else:
            extra += " AND assignee_id IS NOT NULL"
    return scalar(conn, "SELECT count(*) FROM report_completed_item WHERE event_date BETWEEN ? AND ?"
                  + team_clause + extra, (start, end) + team_params + extra_params)


def completed_count(conn, start, end, team_id, person_id=None, future=False):
    return card("Completed work items", _completed_count(conn, start, end, team_id),
                "work_item.completed_at")


def assigned_completed(conn, start, end, team_id, person_id=None, future=False):
    return card("Assigned work completed",
                _completed_count(conn, start, end, team_id, assigned_only=True,
                                 person_id=person_id), "work_item.completed_at")


def completed_points(conn, start, end, team_id, person_id=None, future=False):
    team_clause, team_params = optional_team(team_id, "team_id")
    params = (start, end) + team_params
    value = scalar(conn, "SELECT sum(story_points) FROM report_completed_item "
                   "WHERE event_date BETWEEN ? AND ?" + team_clause, params)
    coverage = scalar(conn, "SELECT count(*) FROM report_completed_item WHERE event_date BETWEEN ? AND ? "
                      "AND story_points IS NOT NULL" + team_clause, params)
    return card("Completed item story points", value, "work_item.story_points / completed_at",
                unit="SP", coverage=f"{coverage} completed items have points")


def _type_count(conn, start, end, team_id, issue_type):
    return card(issue_type + " completed",
                _completed_count(conn, start, end, team_id, issue_type=issue_type),
                "work_item.completed_at")


def bugs(conn, start, end, team_id, person_id=None, future=False):
    return _type_count(conn, start, end, team_id, "Bug")


def features(conn, start, end, team_id, person_id=None, future=False):
    return _type_count(conn, start, end, team_id, "Feature")


def stories(conn, start, end, team_id, person_id=None, future=False):
    return _type_count(conn, start, end, team_id, "User Story")


def tasks(conn, start, end, team_id, person_id=None, future=False):
    return _type_count(conn, start, end, team_id, "Task")


def delivery_by_type(conn, start, end, team_id, person_id=None, future=False):
    team_clause, team_params = optional_team(team_id, "team_id")
    by_type = rows(conn, "SELECT issue_type, count(*) AS completed FROM report_completed_item "
                   "WHERE event_date BETWEEN ? AND ?" + team_clause + " GROUP BY issue_type",
                   (start, end) + team_params)
    return card("Team delivery by type", by_type, "work_item.completed_at")


def late_features(conn, start, end, team_id, person_id=None, future=False):
    team_clause, team_params = optional_team(team_id, "team_id")
    eligible, late = conn.execute(
        "SELECT count(*),sum(date(completed_at)>target_date) FROM report_completed_item "
        "WHERE event_date BETWEEN ? AND ? AND issue_type='Feature' AND target_date IS NOT NULL"
        + team_clause, (start, end) + team_params).fetchone()
    return card("Features completed after target", late if eligible else None,
                "work_item.completed_at / target_date", coverage=f"{eligible} features have both dates")


def upcoming_targeted(conn, start, end, team_id, person_id=None, future=False, as_of=None):
    team_clause, team_params = optional_team(team_id, "team_id")
    person_clause = " AND assignee_id = ?" if future and person_id is not None else ""
    status_clause, status_params = planned_target_filter(as_of)
    params = (start, end) + status_params + team_params + ((person_id,) if person_clause else ())
    n = scalar(conn, "SELECT count(*) FROM work_item WHERE target_date BETWEEN ? AND ? "
               + status_clause + team_clause + person_clause, params)
    return card("Upcoming targeted work", n, "work_item.target_date", kind="planned",
                detail="Target dates and assignment are from the latest extract; completion is checked against the selected as-of date.")


def upcoming_assigned(conn, start, end, team_id, person_id=None, future=False, as_of=None):
    team_clause, team_params = optional_team(team_id, "team_id")
    person_clause = " AND assignee_id = ?" if person_id is not None else " AND assignee_id IS NOT NULL"
    status_clause, status_params = planned_target_filter(as_of)
    params = (start, end) + status_params + team_params + ((person_id,) if person_id is not None else ())
    n = scalar(conn, "SELECT count(*) FROM work_item WHERE target_date BETWEEN ? AND ? "
               + status_clause + team_clause + person_clause, params)
    return card("Upcoming assigned work", n, "work_item.target_date", kind="planned",
                detail="Target dates and assignment are from the latest extract; completion is checked against the selected as-of date.")


CALCULATORS = {
    "completed_count": completed_count,
    "assigned_completed": assigned_completed,
    "completed_points": completed_points,
    "bugs": bugs,
    "features": features,
    "stories": stories,
    "tasks": tasks,
    "delivery_by_type": delivery_by_type,
    "late_features": late_features,
    "upcoming_targeted": upcoming_targeted,
    "upcoming_assigned": upcoming_assigned,
}
