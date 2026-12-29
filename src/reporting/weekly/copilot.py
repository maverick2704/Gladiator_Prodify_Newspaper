"""Daily Copilot cost, token, and model records."""

from src.reporting.common import card, rows, scalar
from src.reporting.date_utils import previous_week


def spending(conn, start, end, team_id=None, person_id=None, future=False):
    value = scalar(conn, "SELECT sum(net_usd) FROM copilot_cost_daily WHERE cost_date BETWEEN ? AND ?",
                   (start, end))
    return card("Copilot net spending", round(value, 2) if value is not None else None,
                "copilot_cost_daily.net_usd", unit="USD",
                detail="Dataset-wide; daily cost labels do not reliably map to individual teams.")


def spending_change(conn, start, end, team_id=None, person_id=None, future=False):
    value = scalar(conn, "SELECT sum(net_usd) FROM copilot_cost_daily WHERE cost_date BETWEEN ? AND ?",
                   (start, end))
    prev_start, prev_end = previous_week(start)
    previous = scalar(conn, "SELECT sum(net_usd) FROM copilot_cost_daily WHERE cost_date BETWEEN ? AND ?",
                      (prev_start, prev_end))
    return card("Spending change from prior week",
                round(value - previous, 2) if value is not None and previous is not None else None,
                "copilot_cost_daily.net_usd", unit="USD", kind="calculated",
                coverage=f"Prior window: {prev_start} to {prev_end}")


def tokens(conn, start, end, team_id=None, person_id=None, future=False):
    value = scalar(conn, "SELECT sum(tokens) FROM copilot_token_daily WHERE usage_date BETWEEN ? AND ?",
                   (start, end))
    return card("Copilot tokens", value, "copilot_token_daily.usage_date / tokens",
                detail="Dataset-wide; source token unit and team attribution are undocumented.")


def tokens_by_day(conn, start, end, team_id=None, person_id=None, future=False):
    values = rows(conn, "SELECT usage_date,sum(tokens) AS tokens "
                  "FROM copilot_token_daily WHERE usage_date BETWEEN ? AND ? "
                  "GROUP BY usage_date ORDER BY usage_date", (start, end))
    return card("Copilot tokens by day", values, "copilot_token_daily.usage_date / tokens",
                detail="Dataset-wide; team attribution is incomplete.")


def models_by_day(conn, start, end, team_id=None, person_id=None, future=False):
    values = rows(conn, "SELECT usage_date,model,sum(code_generations) AS code_generations, "
                  "sum(interactions) AS interactions FROM copilot_model_daily "
                  "WHERE usage_date BETWEEN ? AND ? GROUP BY usage_date,model "
                  "ORDER BY usage_date,model", (start, end))
    return card("Copilot model usage by day", values, "copilot_model_daily.usage_date",
                detail="Dataset-wide; source rows have no team key.")


CALCULATORS = {
    "spending": spending,
    "spending_change": spending_change,
    "tokens": tokens,
    "tokens_by_day": tokens_by_day,
    "models_by_day": models_by_day,
}
