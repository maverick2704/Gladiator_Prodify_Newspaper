"""Dated sprint events and observed burndown changes."""

from src.reporting.common import card, optional_team, rows


def stability_events(conn, start, end, team_id, person_id=None, future=False):
    team_clause, team_params = optional_team(team_id, "team_id")
    values = rows(conn, "SELECT event_type,count(*) AS events,sum(abs_delta_sp) AS delta_sp "
                  "FROM sprint_stability_event WHERE event_date BETWEEN ? AND ?" + team_clause +
                  " GROUP BY event_type ORDER BY event_type", (start, end) + team_params)
    return card("Dated stability events", values, "sprint_stability_event.event_date",
                detail="Event point changes are separate from sprint stability totals.")


def burndown_change(conn, start, end, team_id, person_id=None, future=False):
    team_clause, team_params = optional_team(team_id, "team_id")
    observations = rows(conn, "SELECT sprint_id,burn_date,sp_remaining FROM burndown WHERE burn_date "
                        "BETWEEN ? AND ?" + team_clause + " ORDER BY sprint_id,burn_date",
                        (start, end) + team_params)
    by_sprint = {}
    for observation in observations:
        by_sprint.setdefault(observation["sprint_id"], []).append(observation)
    changes = [{"sprint_id": sprint_id, "first_date": values[0]["burn_date"],
                "last_date": values[-1]["burn_date"],
                "remaining_sp_change": round(values[-1]["sp_remaining"] - values[0]["sp_remaining"], 2)}
               for sprint_id, values in by_sprint.items() if len(values) >= 2]
    if changes:
        return card("Observed burndown change", changes, "burndown.burn_date / sp_remaining",
                    kind="calculated", detail="Each sprint is compared separately; this is not completed points.")
    return None


CALCULATORS = {"stability_events": stability_events, "burndown_change": burndown_change}
