"""Section 3 diagnostics. Comparisons here never change the values to be loaded."""

from collections import defaultdict
from datetime import datetime

from .clean import login, team_name
from ..config import EXCEL, PRS, USAGE
from ..logging_utils import Source, check


def key(r):
    return r["team_id"], r["sprint_id"]


def record_findings(pack):
    tables, issues = pack.tables, pack.issues
    for r in tables["team"]:
        if r["project_id"] is None:
            issues.add("Q02", r.source, r["name"], "Team absent from Team-Org Map. Both references are NULL.")
    for r in tables["sprint"]:
        if r["start_date"] is None:
            issues.info("Q31", r.source, r["name"], "No dates supplied for this sprint.")
    for r in tables["github_account"]:
        if not r["is_bot"] and r["person_id"] is None:
            issues.info("Q07", r.source, r["login"], "No exact, unique person slug.")
    for r in tables["role"]:
        if r["description"] is None:
            issues.info("Q14", r.source, r["role_id"], "Role description is missing.")
    for r in tables["backlog_snapshot"]:
        if r["sprints_required"] is None:
            issues.info("Q11", r.source, r.source.raw["Sprints Required"], "Sprints required is unknown.")
    for r in tables["capacity"]:
        hours = r["capacity_per_day_hrs"]
        if hours is not None and hours >= 10:
            issues.add("Q38", r.source, hours, "Capacity of at least 10 hours per day.")
    items = {r["work_item_id"]: r for r in tables["work_item"]}
    work_findings(pack, items)
    sprint_findings(pack, items)
    github_findings(pack)
    copilot_findings(pack)


def work_findings(pack, items):
    tables, issues = pack.tables, pack.issues
    parent_ids = {r["parent_source_id"] for r in items.values()}
    titles = defaultdict(list)
    area_count = 0
    for r in tables["work_item"]:
        src = r.source
        team = team_name(src.raw["Team Name"])
        leaf = r["area_path"].rsplit("\\", 1)[-1]
        if team_name(leaf) != team:
            area_count += 1
            issues.info("Q04", src, r["area_path"], f"Area leaf differs from owning team {team}.")
        parent = r["parent_source_id"]
        if parent is not None and parent not in items:
            issues.add("Q16", src, parent, "Parent is outside the work item extract.")
        if r["has_child_items"] and r["work_item_id"] not in parent_ids:
            issues.info("Q32", src, r["work_item_id"], "Child flag is set but no child is in the extract.")
        if r["story_points"] is not None and r["story_points"] >= 10:
            issues.add("Q37", src, r["story_points"], "Work item has at least 10 story points.")
        if r["effort"] is not None and r["effort"] >= 100:
            issues.add("Q37", src, r["effort"], "Work item effort reaches 100.")
        titles[team, r["issue_type"], r["title"]].append(r)
    if area_count != 209:
        issues.add("Q04", Source(EXCEL, "Project Data", "Area"), area_count,
                   f"Report states 209 area mismatches. Found {area_count} after applying the team alias. "
                   "Preserved all area paths and owning teams.")
    for group in titles.values():
        if len(group) > 1:
            issues.info("Q21", group[0].source, [r["work_item_id"] for r in group],
                        "Separate work items share team, type and title.")
    for r in tables["work_item_link"]:
        if r["linked_source_id"] not in items:
            check(r["link_type"] == "related", f"Unresolved dependency at {r.source.ref}")
            issues.add("Q17", r.source, r["linked_source_id"], "Related item is outside the extract.")
    for r in tables["flow_snapshot"]:
        src = r.source
        item = items[r["work_item_id"]]
        if src.raw["Team"] != team_name(src.raw["Team"]):
            issues.info("Q01", src, src.raw["Team"], "Canonical board team is MetroLink.")
        if r["board_team_id"] != item["team_id"]:
            issues.info("Q03", src, src.raw["Team"], "Board team differs from the owning team.")
        if (r["state"], r["assignee_id"]) != (item["status"], item["assignee_id"]):
            issues.info("Q28", src, [r["state"], src.raw["Assignee"]],
                        "Flow state or owner differs from the current item.")
        if item["current_sprint_id"] != r["sprint_id"] or item["issue_type"] not in ("User Story", "Bug"):
            issues.info("Q29", src, r["work_item_id"], "Historical Flow membership differs from current scope.")


def sprint_findings(pack, items):
    tables, issues = pack.tables, pack.issues
    deltas, completed = defaultdict(float), defaultdict(float)
    events = defaultdict(list)
    for r in tables["sprint_stability_event"]:
        if r["work_item_source_id"] not in items:
            issues.add("Q18", r.source, r["work_item_source_id"], "Stability item outside extract.")
        identity = tuple(v for k, v in r.source.raw.items() if k != "Team")
        events[identity].append(r)
        if r["event_date"] > pack.windows[r["sprint_id"]][1]:
            issues.add("Q30", r.source, r.source.raw["Event Date"], "Event after sprint end. Kept source sprint.")
        deltas[key(r)] += r["abs_delta_sp"]
    for group in events.values():
        if len(group) > 1:
            issues.add("Q19", group[0].source, [r["source_row"] for r in group],
                       "One event is reported for multiple teams. Retained each team's record.")
    for item in items.values():
        if item["issue_type"] in ("User Story", "Bug") and item["status"] == "Closed":
            if item["story_points"] is not None:
                completed[item["team_id"], item["current_sprint_id"]] += item["story_points"]
    dated = {key(r) for r in tables["team_sprint"]}
    for r in tables["team_sprint_metric"]:
        k, src = key(r), r.source
        if k not in dated:
            issues.add("Q20", src, [src.raw["Team"], k[1]], "Metric has no team sprint in Sprint Dates.")
        if abs(deltas[k] - r["abs_delta_sp"]) > 0.01:
            stability = pack.sheets["Sprint_Stability"][r["stability_source_row"] - 2]
            issues.add("Q25", stability.source, r["abs_delta_sp"],
                       "Reported absolute delta differs from the event sum.")
        # Committed_Points reports to tenths, while items include quarter points.
        if abs(completed[k] - r["completed_points"]) > 0.05 + 1e-9:
            issues.add("Q26", src, r["completed_points"],
                       "Reported completion differs from closed Story and Bug points.")
        committed, done, capacity = r["committed_points"], r["completed_points"], r["capacity_points"]
        if done > committed or done == committed == 0 or (committed and capacity == 0):
            issues.info("Q27", src, [committed, done, capacity],
                        "Over-completion, zero commitment and completion, or commitment with zero capacity.")


def github_findings(pack):
    tables, issues = pack.tables, pack.issues
    mapped = {r["repository_id"] for r in tables["team_repository"]}
    for r in tables["repository"]:
        if r["repository_id"] not in mapped:
            issues.info("Q24", r.source, r["name"], "No explicit team mapping for this repository.")
    activity = {(r["repository_id"], r["pr_number"]) for r in tables["merged_pr_activity"]}
    prs = {(r["repository_id"], r["pr_number"]) for r in tables["pull_request"]}
    pickup_differences = 0
    creation_differences = 0
    for r in tables["pull_request"]:
        src = r.source
        ident = (r["repository_id"], r["pr_number"])
        if r["is_merged"] and ident not in activity:
            issues.info("Q23", src, r["pr_number"], "Merged PR absent from the activity file.")
        if src.raw["merged_by"] == "":
            issues.info("Q11", src, "", "Empty merged_by stored as NULL.")
        if r["size"] > 10000 or r["total_commits"] >= 157 or r["review_comments"] >= 98:
            issues.add("Q36", src, [r["size"], r["total_commits"], r["review_comments"]],
                       "Large PR size, commit count or review comment count.")
        pickup = r["human_pickup_time_hrs"]
        if pickup is not None:
            # Compare at source precision, without replacing any reported duration.
            approval = datetime.fromisoformat(src.raw["approval_at"].replace("Z", "+00:00"))
            gaps = [(approval - datetime.fromisoformat(src.raw[k].replace("Z", "+00:00"))).total_seconds() / 3600
                    for k in ("review_requested_at", "created_at")]
            request_diff, creation_diff = (abs(gap - pickup) > 0.05 + 1e-9 for gap in gaps)
            pickup_differences += request_diff
            creation_differences += creation_diff
            if request_diff or creation_diff:
                issues.add("Q33", src, pickup,
                           f"{src.raw['repo']} #{r['pr_number']} reports {pickup} h. Approval was "
                           f"{gaps[0]:.2f} h after request and {gaps[1]:.2f} h after creation. Kept reported value.")
    if pickup_differences != 13 or creation_differences:
        issues.add("Q33", Source(PRS, "prs", "human_pickup_time_hrs"),
                   {"request": pickup_differences, "creation": creation_differences},
                   "Report states 13 request differences and a match to time from creation. "
                   "Source comparison uses half the 0.1 h reporting unit. No pickup times changed.")
    for r in tables["merged_pr_activity"]:
        ident = (r["repository_id"], r["pr_number"])
        if ident not in prs and r["repository_id"] in mapped:
            issues.info("Q23", r.source, r["pr_number"], "Mapped activity PR absent from PR file.")
        if r["additions"] >= 2396926:
            issues.add("Q35", r.source, r["additions"], "Unusually large merged PR additions.")
    for table in ("commit_author_sprint", "merged_pr_activity", "pull_request"):
        for r in tables[table]:
            raw = r.source.raw
            for user in [raw["author"], raw.get("merged_by"), *raw.get("reviewers", [])]:
                if user and login(user) != user.strip():
                    issues.info("Q05", r.source, user, "Login normalized to lowercase.")


def copilot_findings(pack):
    issues = pack.issues
    normalized = defaultdict(list)
    for r in pack.tables["copilot_token_daily"]:
        if r["developer_raw"] != r["login"]:
            issues.info("Q05", r.source, r["developer_raw"], "Login normalized to lowercase.")
        normalized[r["usage_date"], r["login"], r["repository_id"], r["branch"]].append(r)
        values = [r[c] for c in ("tokens", "interactions", "lines_added", "lines_deleted")]
        if not any(values):
            issues.add("Q39", r.source, values, "All four token-sheet measures are zero.")
        elif not r["tokens"] and r["interactions"]:
            issues.add("Q39", r.source, values, "Interactions with zero tokens.")
        elif not r["interactions"] and r["lines_added"]:
            issues.add("Q39", r.source, values, "Added lines with zero interactions.")
    for group in normalized.values():
        if len(group) > 1:
            issues.add("Q06", group[0].source, [r["source_row"] for r in group],
                       "Login case collision. Preserved all rows under developer_raw.")
    for r in pack.tables["copilot_contribution_sprint"]:
        if r["lines_added_total"] >= 2613891:
            issues.add("Q35", r.source, r["lines_added_total"], "Sprint additions include an unusually large PR.")
    issues.add("Q40", Source(EXCEL, "Tokens_Copilot", "Lines added"), "Lines added",
               f"Different measure from lines_added_by_copilot in {USAGE}. Kept separate.")
