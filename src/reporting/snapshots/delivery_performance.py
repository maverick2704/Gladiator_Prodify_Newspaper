"""Latest delivery-performance chart values."""

from src.reporting.common import card, optional_team, rows


def latest(conn, team_id=None):
    team_clause, team_params = optional_team(team_id, "team_id")
    values = rows(conn, "SELECT dataset,team_id,project_id,metric_x,metric_y,label_x,label_y,"
                  "sprints_used,source_row,as_of_date FROM report_delivery_latest WHERE 1=1" + team_clause +
                  " ORDER BY dataset,team_id", team_params)
    if values:
        return card("Current delivery performance", values, "delivery_performance",
                    kind="snapshot", detail="Latest available chart values; no historical trend.")
    return None
