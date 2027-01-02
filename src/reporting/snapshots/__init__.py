"""Current-state reporting."""

from src.reporting.common import card, optional_team, scalar
from src.reporting.role_mapping import SNAPSHOTS, visible
from . import backlog, delivery_performance


def additional_insights(conn, role, team_id=None):
    calculated = {}
    for key, _ in SNAPSHOTS[role]:
        if key == "backlog":
            calculated[key] = backlog.latest(conn, team_id)
        elif key == "delivery_performance":
            calculated[key] = delivery_performance.latest(conn, team_id)
        elif key == "work_in_progress":
            clause, params = optional_team(team_id, "team_id")
            count = scalar(conn, "SELECT count(*) FROM work_item WHERE status='Active'" + clause, params)
            calculated[key] = card("Work in progress", count, "work_item.status", unit="items",
                                   detail="Items marked Active in the latest extract.")
    return visible(SNAPSHOTS[role], calculated)
