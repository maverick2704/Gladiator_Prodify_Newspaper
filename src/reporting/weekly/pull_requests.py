"""Pull-request events and completed durations."""

from src.reporting.common import card, optional_team, scalar


def _pr_count(conn, start, end, team_id, view, source):
    team_clause, team_params = optional_team(team_id, "team_id")
    n = scalar(conn, f"SELECT count(*) FROM {view} WHERE event_date BETWEEN ? AND ?" + team_clause,
               (start, end) + team_params)
    return card("PRs", n, source)


def prs_created(conn, start, end, team_id, person_id=None, future=False):
    return _pr_count(conn, start, end, team_id, "report_pr_created", "pull_request.created_at")


def prs_merged(conn, start, end, team_id, person_id=None, future=False):
    return _pr_count(conn, start, end, team_id, "report_pr_merged", "pull_request.merged_at")


def _merged_average(conn, start, end, team_id, column, unit, *, percent=False):
    team_clause, team_params = optional_team(team_id, "team_id")
    value = scalar(conn, f"SELECT avg({column}) FROM report_pr_merged WHERE event_date BETWEEN ? AND ?"
                   + team_clause, (start, end) + team_params)
    if percent and value is not None:
        value *= 100
    return card("Merged PR average", round(value, 2) if value is not None else None,
                "pull_request.merged_at", unit=unit)


def pr_cycle(conn, start, end, team_id, person_id=None, future=False):
    return _merged_average(conn, start, end, team_id, "cycle_time_hrs", "hours")


def pr_size(conn, start, end, team_id, person_id=None, future=False):
    return _merged_average(conn, start, end, team_id, "size", "lines")


def pr_rework(conn, start, end, team_id, person_id=None, future=False):
    return _merged_average(conn, start, end, team_id, "rework_rate", "%", percent=True)


def _review_average(conn, start, end, team_id, time_column, value_column):
    team_clause, team_params = optional_team(team_id, "team_id")
    value = scalar(conn, f"SELECT avg({value_column}) FROM pull_request WHERE "
                   f"date({time_column}) BETWEEN ? AND ?" + team_clause,
                   (start, end) + team_params)
    return card("PR review milestone", round(value, 2) if value is not None else None,
                f"pull_request.{time_column} / {value_column}", unit="hours")


def pr_pickup(conn, start, end, team_id, person_id=None, future=False):
    return _review_average(conn, start, end, team_id, "first_review_at", "pickup_time_hrs")


def pr_review(conn, start, end, team_id, person_id=None, future=False):
    return _review_average(conn, start, end, team_id, "approval_at", "review_time_hrs")


CALCULATORS = {
    "prs_created": prs_created,
    "prs_merged": prs_merged,
    "pr_cycle": pr_cycle,
    "pr_size": pr_size,
    "pr_rework": pr_rework,
    "pr_pickup": pr_pickup,
    "pr_review": pr_review,
}
