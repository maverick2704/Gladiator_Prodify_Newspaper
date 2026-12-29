"""Only apply field-specific normalizations documented in sections 3, 4 and 9."""

import re
from collections import defaultdict

from ..config import REPO_PREFIX, TEAM_ALIASES


def text(value, *placeholders):
    if not isinstance(value, str):
        return value
    value = value.strip()
    return None if not value or value in placeholders else value


def team_name(value):
    value = text(value)
    return TEAM_ALIASES.get(value, value)


def login(value):
    value = text(value)
    return value.lower() if value is not None else None


def repository(value):
    value = text(value)
    return value.removeprefix(REPO_PREFIX) if value is not None else None


def unique_slugs(people):
    """Map only unambiguous, literal name slugs. Preserve punctuation and Unicode."""
    matches = defaultdict(list)
    for name, person_id in people.items():
        matches[name.lower().replace(" ", "-")].append(person_id)
    return {slug: ids[0] for slug, ids in matches.items() if len(ids) == 1}


def integer(value):
    if value is None or type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
        return int(value)
    raise ValueError(f"Expected integer ID, got {value!r}")


def boolean(value):
    if type(value) is bool:
        return int(value)
    return {"yes": 1, "true": 1, "no": 0, "false": 0}[value.strip().lower()]
