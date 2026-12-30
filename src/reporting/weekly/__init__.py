"""Select weekly metrics without mixing planned and actual periods."""

from datetime import date

from src.reporting.role_mapping import CURRENT_PLANNED_ROLES, PLANNED_WEEKLY, WEEKLY, visible
from . import copilot, pull_requests, sprint_activity, work_items

CALCULATORS = {**work_items.CALCULATORS, **pull_requests.CALCULATORS,
               **copilot.CALCULATORS, **sprint_activity.CALCULATORS}


def weekly(conn, role, start, end, as_of, extract_as_of, team_id=None, person_id=None):
    future = date.fromisoformat(start) > as_of
    if not future and date.fromisoformat(start) > extract_as_of:
        return []

    show_current_targets = (
        role in CURRENT_PLANNED_ROLES
        and as_of == extract_as_of
        and end >= as_of.isoformat()
    )
    available = []
    calculated = {}
    for key, name in WEEKLY[role]:
        planned = key in PLANNED_WEEKLY
        if (future and not planned) or (planned and not (future or show_current_targets)):
            continue
        available.append((key, name))
        calculate = CALCULATORS[key]
        if planned:
            calculated[key] = calculate(conn, start, end, team_id, person_id, future, as_of=as_of)
        else:
            calculated[key] = calculate(conn, start, end, team_id, person_id, future)
    return visible(available, calculated)
