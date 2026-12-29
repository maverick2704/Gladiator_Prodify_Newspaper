"""Selected-sprint reporting."""

from src.reporting.role_mapping import SPRINT, visible
from . import engineering, planning


def sprint_insights(conn, role, sprint_id, team_id=None):
    sprint = conn.execute("SELECT sprint_id,start_date,end_date FROM sprint WHERE sprint_id=?", (sprint_id,)).fetchone()
    if sprint is None:
        raise ValueError("Sprint not found")
    selected = SPRINT[role]
    calculated = {}
    if role in ("CXO", "PM", "SM", "TEAM"):
        calculated.update(planning.metrics(conn, sprint_id, team_id))
    if role == "DEVOPS":
        calculated.update(engineering.metrics(conn, sprint_id))
    if role == "SM":
        calculated["process_adherence"] = planning.process_adherence(conn, sprint_id, team_id)
    return {"sprint_id": sprint_id, "start_date": sprint[1], "end_date": sprint[2],
            "metrics": visible(selected, calculated)}
