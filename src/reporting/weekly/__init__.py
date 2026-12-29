"""Select weekly metrics without mixing planned and actual periods."""

from datetime import date

from src.reporting.role_mapping import PLANNED_WEEKLY, WEEKLY, visible
from . import copilot, pull_requests, sprint_activity, work_items

CALCULATORS = {**work_items.CALCULATORS, **pull_requests.CALCULATORS,
               **copilot.CALCULATORS, **sprint_activity.CALCULATORS}


def weekly(conn, role, start, end, as_of, extract_as_of, team_id=None, person_id=None):
    future = date.fromisoformat(start) > as_of
    if future and as_of != extract_as_of:
        return []
    if not future and date.fromisoformat(start) > extract_as_of:
        return []

    available = []
    for key, name in WEEKLY[role]:
        planned = key in PLANNED_WEEKLY
        if future:
            if planned:
                available.append((key, name))
        elif not planned or (as_of == extract_as_of and end >= as_of.isoformat()):
            available.append((key, name))

    calculated = {key: CALCULATORS[key](conn, start, end, team_id, person_id, future)
                  for key, _ in available}
    return visible(available, calculated)
