"""Latest backlog values, without historical inference."""

from src.reporting.common import card, optional_team, rows


def latest(conn, team_id=None):
    team_clause, team_params = optional_team(team_id, "team_id")
    values = rows(conn, "SELECT team_id,business_sp,technical_sp,total_sp,completed_sp,"
                  "remaining_sp,refined_sp,pending_refinement_sp,source_row,as_of_date "
                  "FROM report_backlog_latest WHERE 1=1" + team_clause + " ORDER BY team_id", team_params)
    if values:
        return card("Current backlog", values, "backlog_snapshot", kind="snapshot",
                    detail="Latest available snapshot; no historical trend.")
    return None
