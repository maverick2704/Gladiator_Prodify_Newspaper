"""Team sprint points, capacity, and process records."""

from src.reporting.common import card, optional_team, rows


def metrics(conn, sprint_id, team_id):
    team_clause, team_params = optional_team(team_id, "team_id")
    planned, done, capacity, count = conn.execute(
        "SELECT sum(committed_points),sum(completed_points),sum(capacity_points),count(*) "
        "FROM report_team_sprint WHERE sprint_id=?" + team_clause,
        (sprint_id,) + team_params).fetchone()
    if not count:
        return {}
    return {
        "committed_points": card("Committed story points", round(planned, 2),
                                 "team_sprint_metric.committed_points", unit="SP", kind="planned"),
        "completed_points": card("Sprint-reported completed points", round(done, 2),
                                 "team_sprint_metric.completed_points", unit="SP"),
        "achievement": card("Commitment achievement", round(100 * done / planned, 2) if planned else None,
                            "team_sprint_metric.completed_points / committed_points",
                            unit="%", kind="calculated"),
        "capacity": card("Sprint capacity", round(capacity, 2),
                         "team_sprint_metric.capacity_points", unit="SP", kind="planned"),
    }


def process_adherence(conn, sprint_id, team_id):
    if team_id is None:
        return None
    values = rows(conn, "SELECT parameter,violation_count,total_applicable,violation_pct,source_row "
                  "FROM process_adherence WHERE sprint_id=? AND team_id=? ORDER BY parameter",
                  (sprint_id, team_id))
    if values:
        return card("Process adherence violations", values, "process_adherence",
                    detail="Recorded parameter results for the selected team and whole sprint.")
    return None
