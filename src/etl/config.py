"""Paths and contracts for the source version described in report.md."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "database" / "sql" / "schema.sql"
REPORT_VIEWS = ROOT / "database" / "sql" / "report_views.sql"
DATA = ROOT / "data" / "raw"
DATABASE = ROOT / "data" / "processed" / "prodify.db"
AS_OF = "2026-12-24"
EXCEL = "Project_data.xlsx"
PRS = "github_pull_requests.json"
COMMITS = "github_commits_by_sprint.json"
USAGE = "copilot_usage.json"
COST = "copilot_cost.json"
TEAM_ALIASES = {"METROLINK": "MetroLink"}
REPO_PREFIX = "Northwind-Digital-Engineering-AI/"
HOLIDAY = "_TEAM_DAYS_OFF"
CAPACITY = {f"Capacity_Prodify_Sprint {n}": n for n in range(22, 26)}
FLOW = {f"Flow_Prodify_Sprint {n}": n for n in range(22, 25)}
STATES = ("New", "Refined", "Active", "Resolved", "Reopened", "Testing", "Closed")
PRIORITIES = {
    "CXO": "CXO", "Business Leader": "BL", "Product Manager": "PM",
    "Product Owner": "PO", "DevOps": "DEVOPS", "Scrum Master": "SM",
    "Program Manager": "PGM", "Agile Team": "TEAM",
}

HASH_PREFIXES = {
    EXCEL: "b4cd0b58a0f1a8bd",
    PRS: "51f622787bd87120",
    COMMITS: "760ed8c2a5e9b05c",
    USAGE: "fb3ab70b7a706c48",
    COST: "2d83d3807cef1b45",
}

# Sections 2.3 and 10.1
SHEET_ROWS = {
    "Project Data": 1670,
    "Sprint Dates": 130,
    "Team-Org Map": 35,
    "Role_Definitions": 13,
    "Persona-Metrics": 180,
    "Process Adherence": 970,
    "Committed_Points": 101,
    "Sprint_Stability": 101,
    "Sprint_Stability_Events": 233,
    "Burndown_Data": 572,
    "Backlog Data": 38,
    "Delivery_Performance": 157,
    "Tokens_Copilot": 1239,
    "Capacity_Prodify_Sprint 22": 171,
    "Capacity_Prodify_Sprint 23": 174,
    "Capacity_Prodify_Sprint 24": 163,
    "Capacity_Prodify_Sprint 25": 85,
    "Flow_Prodify_Sprint 22": 415,
    "Flow_Prodify_Sprint 23": 331,
    "Flow_Prodify_Sprint 24": 324,
}

EXPECTED_ROWS = {
    "organization": 2,
    "project": 2,
    "team": 51,
    "sprint": 9,
    "team_sprint": 130,
    "person": 187,
    "github_account": 159,
    "role": 13,
    "metric": 180,
    "metric_role_priority": 1097,
    "work_item": 1670,
    "work_item_link": 187,
    "team_sprint_metric": 101,
    "sprint_stability_event": 233,
    "burndown": 572,
    "process_adherence": 970,
    "process_violation": 2899,
    "backlog_snapshot": 38,
    "delivery_performance": 156,
    "capacity": 460,
    "capacity_day_off": 88,
    "team_day_off": 8,
    "flow_snapshot": 1070,
    "flow_state_interval": 2611,
    "repository": 25,
    "team_repository": 7,
    "pull_request": 99,
    "pr_reviewer": 243,
    "pr_co_author": 116,
    "pr_work_item": 7,
    "commit_repo_sprint": 35,
    "commit_author_sprint": 53,
    "merged_pr_activity": 185,
    "copilot_token_daily": 1239,
    "copilot_contribution_sprint": 3,
    "copilot_model_daily": 267,
    "copilot_cost_sprint": 33,
    "copilot_cost_daily": 108,
}

