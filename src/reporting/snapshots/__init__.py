"""Current-state reporting."""

from src.reporting.role_mapping import SNAPSHOTS, visible
from . import backlog, delivery_performance


def additional_insights(conn, role, team_id=None):
    calculated = {}
    for key, _ in SNAPSHOTS[role]:
        if key == "backlog":
            calculated[key] = backlog.latest(conn, team_id)
        elif key == "delivery_performance":
            calculated[key] = delivery_performance.latest(conn, team_id)
    return visible(SNAPSHOTS[role], calculated)
