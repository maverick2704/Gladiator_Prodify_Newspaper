"""Verify the pinned inputs before using any version-specific expectations."""

from hashlib import sha256
from pathlib import Path

from ..config import CAPACITY, FLOW, HASH_PREFIXES, SHEET_ROWS
from ..logging_utils import Source, at, check

# Section 7, in source column order
HEADERS = {
    "Project Data": (
        "ALM", "Project", "Team Name", "Original Sprint", "Current Sprint", "ID", "Issue Type",
        "Assignee", "Title", "SP", "Original Estimate(Hrs)", "Remaining work(Hrs)", "Status",
        "Predecessor", "Successor", "Completed Date", "Parent", "Area", "Milestone",
        "Value Area", "Start Date", "Target Date", "Effort", "Description Present",
        "acceptance criteria present", "child work items present", "Created Date",
        "Activated Date", "Release", "Severity", "Tested By", "State Changed",
        "Completed Work(Hrs)", "SDLC Phase", "Related",
    ),
    "Sprint Dates": (
        "ALM", "Project", "Team", "Sprint Name", "Sprint Start", "Sprint End",
    ),
    "Team-Org Map": (
        "Project", "Team Name", "Organization",
    ),
    "Role_Definitions": (
        "Role_ID", "Display_Name", "Description",
    ),
    "Persona-Metrics": (
        "Section", "Metric", "Definition", "Source", "Status", "CXO", "Business Leader",
        "Product Manager", "Product Owner", "DevOps", "Scrum Master", "Program Manager",
        "Agile Team", "Rationale / Decision it drives",
    ),
    "Process Adherence": (
        "ALM", "Project", "Team", "Sprint", "Parameter", "Violation Count", "Total Applicable",
        "Violation %", "Violating Items JSON",
    ),
    "Committed_Points": (
        "ALM", "Project", "Team", "Sprint Name", "Committed Points", "Completed Points",
        "Capacity Points",
    ),
    "Sprint_Stability": (
        "ALM", "Project", "Team", "Sprint Name", "Day1 Committed SP", "Abs Delta SP",
        "Stability %",
    ),
    "Sprint_Stability_Events": (
        "ALM", "Project", "Team", "Sprint Name", "Day Index", "Event Date", "Event Type",
        "Item ID", "Item Type", "Title", "Old SP", "New SP", "Abs Delta SP", "Change %",
        "Changed By",
    ),
    "Burndown_Data": (
        "ALM", "Project", "Team", "Sprint", "Day", "SP Remaining", "Hours Remaining",
    ),
    "Backlog Data": (
        "Project", "Team", "Business SP", "Business %", "Technical SP", "Technical %",
        "Total SP", "Completed SP", "Remain SP", "Refined SP", "Pending Refinement SP",
        "Avg Velocity", "Avg Size", "Tech Debt SP", "Sprints Required",
    ),
    "Delivery_Performance": (
        "Dataset", "Team", "Project", "Metric X", "Metric Y", "Label X", "Label Y",
    ),
    "Tokens_Copilot": (
        "Date", "Developer", "Tokens", "Interactions", "Lines added", "Lines deleted", "Repo",
        "Branch",
    ),
    "Capacity_Prodify_Sprint": (
        "Project", "Board/Team Path", "Team", "Name", "Days Off", "Activity", "Capacity/Day",
        "Team Days Off", "Allocation %", "Mgmt",
    ),
    "Flow_Prodify_Sprint": (
        "ID", "Title", "Type", "Team", "Assignee", "Current State", "New_hrs", "Refined_hrs",
        "Active_hrs", "Resolved_hrs", "Reopened_hrs", "Testing_hrs", "Closed_hrs",
        "Total_Cycle_Time_hrs", "Sprint", "State_Dates_JSON",
    ),
}


def read_files(folder: Path):
    # Parse the very bytes we hashed, even if a file changes during the build.
    contents, hashes = {}, {}
    for name, prefix in HASH_PREFIXES.items():
        with at(Source(name)):
            raw = (folder / name).read_bytes()
        digest = sha256(raw).hexdigest()
        with at(Source(name, raw={"sha256": digest, "bytes": len(raw)})):
            check(digest.startswith(prefix),
                  f"SHA-256 mismatch: expected prefix {prefix}, got {digest}")
        contents[name] = raw
        hashes[name] = digest
    return contents, hashes


def check_sheets(names):
    check(names == list(SHEET_ROWS), f"Expected sheets {list(SHEET_ROWS)}, got {names}")


def check_header(sheet, header):
    key = sheet.rsplit(" ", 1)[0] if sheet in CAPACITY or sheet in FLOW else sheet
    expected = HEADERS[key]
    check(header == expected, f"Expected columns {expected}, got {header}")
