"""Strict JSON decoding for files and embedded Excel cells."""

import json

from ..config import COMMITS, COST, PRS, USAGE
from ..logging_utils import Source, at, check

FIELDS = {
    PRS: "description window time_units teams pr_count prs",
    COMMITS: "description team_repos sprints",
    USAGE: "description copilot_code_contribution_by_sprint models_by_sprint models_by_day data_last_day",
    COST: ("description currency as_of_date current_sprint by_sprint by_sprint_by_sku "
           "by_team_by_sprint by_org_by_sprint by_date by_team_by_date"),
}


def _object(pairs):
    obj = {}
    for key, value in pairs:
        check(key not in obj, f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def _invalid(number):
    raise ValueError(f"Invalid JSON number {number}")


def decode(raw, kind):
    value = json.loads(raw, object_pairs_hook=_object, parse_constant=_invalid)
    check(isinstance(value, kind), f"Expected JSON {kind.__name__}")
    return value


def extract_json(contents):
    docs = {}
    for name, fields in FIELDS.items():
        with at(Source(name)):
            raw = contents[name].decode("utf-8")
            try:
                doc = decode(raw, dict)
            except json.JSONDecodeError as exc:
                with at(Source(name, row=exc.lineno, raw=raw.split("\n")[exc.lineno - 1])):
                    raise
            check(set(doc) == set(fields.split()), f"Unexpected JSON fields {list(doc)}")
            docs[name] = doc
    with at(Source(PRS, "pr_count", raw=docs[PRS]["pr_count"])):
        check(len(docs[PRS]["prs"]) == docs[PRS]["pr_count"], "PR count mismatch")
    with at(Source(COST, "currency", raw=docs[COST]["currency"])):
        check(docs[COST]["currency"] == "USD", "Expected USD")
    return docs
