"""Allowlisted, role-aware content for the offline newspaper publication."""

from datetime import date
from pathlib import Path
import re

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .publication_charts import render_chart
from .publication_config import METRIC_NOTES, PUBLICATIONS

TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "newspaper"
ENV = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html", "xml"]))
EDITION_LABELS = {"past": "Past Week", "current": "Current Week", "next": "Next Week"}


def date_label(value, *, year=False):
    if not value:
        return "Date unavailable"
    try:
        day = date.fromisoformat(str(value)[:10])
    except ValueError:
        return str(value)
    return f"{day.day} {day.strftime('%b')} {day.year}" if year else f"{day.day} {day.strftime('%b')}"


def range_label(start, end):
    if not start or not end:
        return "Dates unavailable"
    first, last = date_label(start), date_label(end)
    if str(start)[:7] == str(end)[:7]:
        return f"{str(start)[8:10].lstrip('0')}–{last} {str(end)[:4]}"
    return f"{first}–{last} {str(end)[:4]}"


def number(value):
    if value is None or isinstance(value, bool):
        return "Not available"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "Not available"
    if value != value:
        return "Not available"
    if value.is_integer():
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def metric_value(value, unit=None):
    if value is None or isinstance(value, (list, dict)):
        return "Not available"
    amount = number(value)
    if amount == "Not available":
        return amount
    if unit in ("USD", "$"):
        return f"-${amount[1:]}" if amount.startswith("-") else f"${amount}"
    if unit == "%":
        return f"{amount}%"
    if unit == "hours":
        return f"{amount} h"
    if unit in ("SP", "lines"):
        return f"{amount} {unit}"
    return amount


def _change_text(row):
    delta = row.get("delta")
    if delta is None:
        return None
    direction = "up" if delta > 0 else "down" if delta < 0 else "unchanged"
    if direction == "unchanged":
        return "Unchanged from the prior period"
    if row.get("change_unit") == "pp" or row.get("unit") == "%":
        return f"{direction} {number(abs(delta))} percentage points"
    if row.get("percent_change") is not None:
        return f"{direction} {number(abs(row['percent_change']))}%"
    return f"{direction} {metric_value(abs(delta), row.get('unit'))}"


def _metric(metric, comparison=None):
    if not isinstance(metric.get("value"), (int, float)) or isinstance(metric.get("value"), bool):
        return None
    return {"name": str(metric["name"]), "value": metric_value(metric["value"], metric.get("unit")),
            "note": METRIC_NOTES.get(metric.get("id"), ""),
            "comparison": _change_text(comparison) if comparison else None}


def _story(item):
    text = str(item.get("text") or "").strip()
    if not text:
        return None
    pr = re.match(r"^Merged PR #(\d+):\s*(.+)$", text)
    if pr:
        return {"kicker": "Merged pull request", "title": f"PR #{pr.group(1)} · {pr.group(2)}", "body": "Merged during the selected reporting week."}
    planned = re.match(r"^Target (\d{4}-\d{2}-\d{2}):\s*(.+)$", text)
    if planned:
        return {"kicker": f"Recorded target · {date_label(planned.group(1))}", "title": planned.group(2), "body": "Still open as of the selected reporting date."}
    if text.startswith("Completed:"):
        return {"kicker": "Completed work", "title": text[len("Completed:"):].strip(), "body": "Completed during the selected reporting week."}
    return {"kicker": "From the week", "title": text, "body": "Recorded in the selected reporting period."}


def _charts(items, allowed, *, limit=4):
    by_id = {chart.get("id"): chart for chart in items if isinstance(chart, dict)}
    result = []
    for key in allowed:
        if key in by_id:
            rendered = render_chart(by_id[key])
            if rendered:
                result.append(rendered)
        if len(result) >= limit:
            break
    return result


def _edition(raw, config, *, show_ahead=False, next_raw=None):
    name = raw["name"]
    metrics = {metric.get("id"): metric for metric in raw.get("metrics", [])}
    comparison = raw.get("comparison") or {}
    prior = {row.get("id"): row for row in comparison.get("metrics", [])}
    lead_keys = tuple(metrics) if name == "next" else config["lead_metrics"]
    primary = [_metric(metrics[key], prior.get(key) if key != "spending_change" else None) for key in lead_keys if key in metrics]
    primary = [item for item in primary if item]
    compare_rows = []
    for key in config["lead_metrics"]:
        if key == "spending_change":
            continue  # The measure already expresses a prior-week difference.
        row = prior.get(key)
        if row and isinstance(row.get("current"), (int, float)) and isinstance(row.get("previous"), (int, float)):
            compare_rows.append({"name": str(row["name"]), "previous": metric_value(row["previous"], row.get("unit")),
                                 "current": metric_value(row["current"], row.get("unit")), "change": _change_text(row)})
    if name == "next":
        charts = _charts(raw.get("charts", []), ("targets",), limit=1)
    else:
        charts = _charts(raw.get("charts", []), config["charts"])
    articles = [article for item in raw.get("stories", []) if (article := _story(item))]
    attention = [{"title": str(item["title"]), "count": number(item["count"]), "why": str(item["why"])}
                 for item in raw.get("attention_groups", []) if item.get("count")]
    ahead = []
    if show_ahead and next_raw:
        ahead = [article for item in next_raw.get("stories", []) if (article := _story(item))]
    return {"label": EDITION_LABELS[name], "range": range_label(raw.get("start_date"), raw.get("end_date")),
            "start_date": raw.get("start_date"), "end_date": raw.get("end_date"),
            "headline": str((raw.get("story") or {}).get("headline") or "No recorded headline for this period"),
            "summary": str((raw.get("story") or {}).get("explanation") or ""),
            "is_planned": name == "next", "metrics": primary, "comparison": compare_rows,
            "comparison_note": str(comparison.get("reason") or ""), "charts": charts,
            "articles": articles[:4], "attention": attention, "ahead": ahead[:3]}


def _sprint(raw, data_as_of):
    if not raw:
        return None
    start, end = raw.get("start_date"), raw.get("end_date")
    status = "Planned" if start and start > data_as_of else "Provisional" if end and end > data_as_of else "Recorded period"
    metrics = [item for metric in raw.get("metrics", []) if (item := _metric(metric))]
    preferred = ("repository_activity", "sprint_progress", "process_adherence")
    charts = _charts(raw.get("charts", []), preferred, limit=2)
    if not metrics and not charts:
        return None
    return {"id": str(raw.get("sprint_id") or ""), "range": range_label(start, end), "status": status,
            "metrics": metrics[:4], "charts": charts,
            "summary": "These figures cover the whole selected sprint and are separate from the weekly edition."}


def _snapshot(raw):
    if not raw or not raw.get("metrics"):
        return None
    cards = []
    for metric in raw["metrics"]:
        if metric.get("id") == "backlog" and isinstance(metric.get("value"), list) and metric["value"]:
            # The snapshot view can repeat a team when more than one load run exists.
            by_team = {}
            for row in metric["value"]:
                key = row["team_id"]
                if key not in by_team or str(row.get("as_of_date") or "") >= str(by_team[key].get("as_of_date") or ""):
                    by_team[key] = row
            rows = list(by_team.values())
            total = sum(float(r["total_sp"]) for r in rows)
            completed = sum(float(r["completed_sp"]) for r in rows)
            remaining = sum(float(r["remaining_sp"]) for r in rows)
            refined = sum(float(r["refined_sp"]) for r in rows)
            pending = sum(float(r["pending_refinement_sp"]) for r in rows)
            cards.append({"title": "Backlog at a glance", "lead": f"{number(remaining)} SP remaining",
                          "body": f"Of {number(total)} SP recorded across {len(rows)} team snapshot{'s' if len(rows) != 1 else ''}, {number(completed)} SP are complete. {number(refined)} SP are refined and {number(pending)} SP await refinement."})
        elif metric.get("id") == "delivery_performance" and isinstance(metric.get("value"), list) and metric["value"]:
            by_observation = {}
            for row in metric["value"]:
                key = (row["dataset"], row["team_id"], row["project_id"])
                if key not in by_observation or str(row.get("as_of_date") or "") >= str(by_observation[key].get("as_of_date") or ""):
                    by_observation[key] = row
            rows = list(by_observation.values())
            teams = len({r["team_id"] for r in rows})
            cards.append({"title": "Delivery observations", "lead": f"{len(rows)} recorded observations",
                          "body": f"Latest delivery-performance records cover {teams} team{'s' if teams != 1 else ''}. Their differently labelled measures are kept separate in the source and are not averaged here."})
    charts = _charts(raw.get("charts", []), ("backlog_composition",), limit=1)
    return {"date": date_label(raw.get("as_of"), year=True), "cards": cards, "charts": charts} if cards or charts else None


def _freshness(notices):
    if not notices:
        return "No source freshness notices were reported for the selected date."
    result = []
    for note in notices:
        match = re.match(r"^(.+?): Data not updated since (\d{4}-\d{2}-\d{2})$", str(note))
        if match:
            result.append(f"{match.group(1).capitalize()} last updated {date_label(match.group(2), year=True)}")
    return "; ".join(result) + "." if result else "Freshness details are available in the application."


def publication_context(paper, sprint_data=None, snapshot_data=None, edition_name=None, scope="All teams"):
    """Create a strict publication-safe allowlist; no evidence or technical fields pass through."""
    config = PUBLICATIONS[paper["role_id"]]
    editions = paper["editions"]
    selected = [item for item in editions if edition_name is None or item["name"] == edition_name]
    next_raw = next((item for item in editions if item["name"] == "next"), None)
    formatted = [_edition(raw, config, show_ahead=raw["name"] == "current" and edition_name == "current", next_raw=next_raw) for raw in selected]
    return {"publication_name": config["name"], "section": config["section"], "scope": str(scope),
            "data_as_of": date_label(paper["data_as_of"], year=True), "freshness": _freshness(paper.get("freshness_notices", [])),
            "editions": formatted, "sprint": _sprint(sprint_data, paper["data_as_of"]), "snapshot": _snapshot(snapshot_data),
            "css": (TEMPLATES / "newspaper.css").read_text(encoding="utf-8")}


def render_publication(paper, sprint_data=None, snapshot_data=None, edition_name=None, scope="All teams"):
    return ENV.get_template("newspaper.html").render(**publication_context(paper, sprint_data, snapshot_data, edition_name, scope))
