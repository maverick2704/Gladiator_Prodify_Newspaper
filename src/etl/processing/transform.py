"""Prepare named, traceable rows for insertion and source reconciliation."""

import re
from collections import defaultdict
from datetime import date, datetime, timezone

UTC = timezone.utc

from .anomalies import record_findings
from .clean import boolean, integer, login, repository, team_name, text, unique_slugs
from ..config import (
    CAPACITY, COMMITS, COST, EXCEL, FLOW, HOLIDAY, PRIORITIES, PRS, STATES, USAGE,
)
from ..extraction.extract_excel import extract_excel
from ..extraction.extract_json import decode, extract_json
from ..logging_utils import Issues, Record, Source, at, check
from .profile import read_files

MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
COST_COLUMNS = ("gross_usd", "discount_usd", "net_usd", "quantity")
ACTIVITY_COLUMNS = ("commits", "additions", "deletions")


def sprint_id(value):
    value = text(value)
    if value in (None, "Prodify"):
        return None
    match = re.fullmatch(r"(?:Prodify\\)?Sprint ([1-9][0-9]*)", value)
    check(match, f"Invalid sprint {value!r}")
    return int(match[1])


def timestamp(value, *, naive=False):
    if value is None:
        return None
    value = value.strip()
    check("T" in value or " " in value, f"Missing time in {value!r}")
    value = value[:-1] + "+00:00" if value.endswith("Z") else value
    # Python 3.10 accepts only 3 or 6 fractional digits; source timestamps can use 2.
    value = re.sub(r"\.(\d{1,6})(?=(?:[+-]\d\d:\d\d)?$)",
                   lambda match: "." + match[1].ljust(6, "0"), value)
    dt = datetime.fromisoformat(value)
    if naive:
        check(dt.tzinfo is None, f"Expected a naive time, got {value}")
    else:
        check(dt.tzinfo is not None, f"Missing UTC offset in {value}")
        dt = dt.astimezone(UTC)
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_date(value):
    if value is None:
        return None
    value = value.strip()
    if match := re.fullmatch(r"([0-9]{1,2})-([A-Za-z]{3})-([0-9]{4})", value):
        return date(int(match[3]), MONTHS[match[2]], int(match[1])).isoformat()
    if "T" in value:
        value = timestamp(value)[:10]
    return date.fromisoformat(value).isoformat()


def event_time(value):
    if "T" in value or " " in value:
        when = timestamp(value, naive=True)
        return when[:10], when
    return parse_date(value), None


def intervals(raw):
    """Preserve the order within each state, including repeated visits."""
    for state, spans in decode(raw, dict).items():
        state = text(state)
        check(state in STATES, f"Unexpected Flow state {state!r}")
        for seq, span in enumerate(spans, 1):
            yield dict(state=state, seq=seq, started_at=timestamp(span["start"], naive=True),
                       ended_at=timestamp(span["end"], naive=True), hours=span["hrs"])


def ids(values):
    return {value: i for i, value in enumerate(sorted(values), 1)}


def fields(row, keys):
    return {k: text(row[k]) for k in keys}


def team_sprint(row):
    return team_name(row["Team"]), sprint_id(row.get("Sprint Name", row.get("Sprint")))


def person_id(people, name):
    return None if name is None else people[name]


def json_rows(file, path, rows):
    for i, row in enumerate(rows):
        yield Record(Source(file, f"{path}[{i}]", raw=row), row)


class Pack:
    def __init__(self, folder):
        raw, self.hashes = read_files(folder)
        self.sheets = extract_excel(raw[EXCEL])
        self.docs = extract_json(raw)
        self.tables = defaultdict(list)
        self.issues = Issues()
        self.prs = list(json_rows(PRS, "prs", self.docs[PRS]["prs"]))
        self.commits = list(json_rows(COMMITS, "sprints", self.docs[COMMITS]["sprints"]))
        self.team_repos = self.docs[COMMITS]["team_repos"]
        self.usage = self.docs[USAGE]
        self.cost = self.docs[COST]
        self.windows = {}

    def add(self, table, source, **values):
        self.tables[table].append(Record(source, values))

    def prepare(self):
        self.references()
        self.sprints()
        self.metrics()
        self.work_items()
        self.sprint_health()
        self.snapshots()
        self.capacity()
        self.flow()
        self.github()
        self.copilot()
        record_findings(self)
        self.tables["etl_issue"] = self.issues.rows()
        return self

    def references(self):
        teams, names, accounts, repos, repo_org = {}, {}, {}, {}, {}
        mapped, orgs, projects = {}, {}, {}
        for sheet, rows in self.sheets.items():
            for r in rows:
                src = r.source
                with at(src):
                    if r.get("Dataset") == "_meta":
                        continue  # handled in snapshots()
                    team = r.get("Team Name", r.get("Team"))
                    if team:
                        teams.setdefault(team_name(team), src)
                    if sheet == "Team-Org Map":
                        check(team_name(team) not in mapped, f"Duplicate team mapping for {team}")
                        mapped[team_name(team)] = r
                        orgs[r["Organization"]] = projects[r["Project"]] = src
                    for key in ("Assignee", "Changed By", "Name"):
                        if r.get(key) and r[key] != HOLIDAY:
                            names.setdefault(r[key], src)
                    if sheet == "Tokens_Copilot":
                        accounts.setdefault(login(r["Developer"]), src)
                        if r["Repo"]:
                            repos.setdefault(repository(r["Repo"]), src)

        for team in self.docs[PRS]["teams"]:
            teams.setdefault(team_name(team), Source(PRS, "teams", raw=team))
        for team, values in self.team_repos.items():
            src = Source(COMMITS, f"team_repos.{team}", raw=values)
            teams.setdefault(team_name(team), src)
            for repo in values:
                repos.setdefault(repository(repo), src)
        for p in self.prs:
            with at(p.source):
                teams.setdefault(team_name(p["team"]), p.source)
                repos.setdefault(repository(p["repo"]), p.source)
                for user in [p["author"], p["merged_by"], *p["reviewers"]]:
                    if login(user):
                        accounts.setdefault(login(user), p.source)
        for group in self.commits:
            with at(group.source):
                for r in group["by_repo"]:
                    repo = repository(r["repo"])
                    org = text(r["org"])
                    check(repo_org.setdefault(repo, org) == org, f"Conflicting orgs for {repo}")
                    repos[repo] = group.source
                for r in group["by_author"] + group["merged_pr_activity"]:
                    accounts.setdefault(login(r["author"]), group.source)
                    if "repo" in r:
                        repos.setdefault(repository(r["repo"]), group.source)

        self.teams, self.people, self.repos = ids(teams), ids(names), ids(repos)
        self.projects, organizations = ids(projects), ids(orgs)
        for org, i in organizations.items():
            self.add("organization", orgs[org], organization_id=i, name=org)
        for name, i in self.projects.items():
            self.add("project", projects[name], project_id=i, name=name)
        for name, i in self.teams.items():
            r = mapped.get(name)
            self.add("team", r.source if r else teams[name], team_id=i, name=name,
                     project_id=self.projects[r["Project"]] if r else None,
                     organization_id=organizations[r["Organization"]] if r else None)
        for name, i in self.people.items():
            self.add("person", names[name], person_id=i, full_name=name)
        for repo, i in self.repos.items():
            with at(repos[repo]):
                org = repo_org.get(repo)
                self.add("repository", repos[repo], repository_id=i, name=repo,
                         organization_id=organizations[org] if org else None)
        slugs = unique_slugs(self.people)
        for user in sorted(accounts):
            bot = "[bot]" in user
            self.add("github_account", accounts[user], login=user, is_bot=int(bot),
                     person_id=None if bot else slugs.get(user))

    def sprints(self):
        sources = {}
        for r in self.sheets["Sprint Dates"]:
            with at(r.source):
                team, sid = team_sprint(r)
                dates = parse_date(r["Sprint Start"]), parse_date(r["Sprint End"])
                check(self.windows.setdefault(sid, dates) == dates, f"Inconsistent sprint {sid} dates")
                sources.setdefault(sid, r.source)
                self.add("team_sprint", r.source, team_id=self.teams[team], sprint_id=sid,
                         source_row=r.source.row)
        for r in self.sheets["Project Data"]:
            with at(r.source):
                for col in ("Original Sprint", "Current Sprint"):
                    if (sid := sprint_id(r[col])) is not None:
                        sources.setdefault(sid, r.source)
        check(set(self.windows) == {22, 23, 24, 25}, "Unexpected dated sprints")
        check(set(sources) == {15, *range(18, 26)}, "Unexpected sprint IDs")
        for sid in sorted(sources):
            start, end = self.windows.get(sid, (None, None))
            self.add("sprint", sources[sid], sprint_id=sid, name=f"Sprint {sid}",
                     start_date=start, end_date=end)

    def metrics(self):
        for r in self.sheets["Role_Definitions"]:
            self.add("role", r.source, role_id=r["Role_ID"], display_name=r["Display_Name"],
                     description=r["Description"])
        rows = sorted(self.sheets["Persona-Metrics"], key=lambda r: r["Metric"])
        for i, r in enumerate(rows, 1):
            self.add("metric", r.source, metric_id=i, name=r["Metric"], section=r["Section"],
                     definition=r["Definition"], data_source=r["Source"], status=r["Status"],
                     rationale=r["Rationale / Decision it drives"], source_row=r.source.row)
            for col, role in PRIORITIES.items():
                if r[col] is not None:
                    self.add("metric_role_priority", r.source, metric_id=i,
                             role_id=role, priority=r[col])

    def work_items(self):
        for r in self.sheets["Project Data"]:
            with at(r.source):
                item = integer(r["ID"])
                check((r["Completed Date"] is not None) == (r["Status"] in ("Closed", "Done")),
                      "Completion date and status disagree")
                check(r["Milestone"] is None, "Unexpected milestone")
                self.add(
                    "work_item", r.source, work_item_id=item, alm=r["ALM"],
                    team_id=self.teams[team_name(r["Team Name"])],
                    original_sprint_id=sprint_id(r["Original Sprint"]),
                    current_sprint_id=sprint_id(r["Current Sprint"]), issue_type=r["Issue Type"],
                    assignee_id=person_id(self.people, r["Assignee"]), title=r["Title"],
                    story_points=r["SP"], original_estimate_hrs=r["Original Estimate(Hrs)"],
                    remaining_work_hrs=r["Remaining work(Hrs)"], completed_work_hrs=r["Completed Work(Hrs)"],
                    effort=r["Effort"], status=r["Status"], parent_source_id=integer(r["Parent"]),
                    area_path=r["Area"], milestone=r["Milestone"], value_area=r["Value Area"],
                    release_label=r["Release"], severity=r["Severity"], sdlc_phase=r["SDLC Phase"],
                    tested_by=text(r["Tested By"], "none"), has_description=boolean(r["Description Present"]),
                    has_acceptance_criteria=boolean(r["acceptance criteria present"]),
                    has_child_items=boolean(r["child work items present"]),
                    start_date=parse_date(r["Start Date"]), target_date=parse_date(r["Target Date"]),
                    created_at=timestamp(r["Created Date"]), activated_at=timestamp(r["Activated Date"]),
                    completed_at=timestamp(r["Completed Date"]), state_changed_at=timestamp(r["State Changed"]),
                    source_row=r.source.row,
                )
                for column in ("Predecessor", "Successor", "Related"):
                    if r[column] is not None:
                        for linked in r[column].split(","):
                            self.add("work_item_link", r.source, work_item_id=item,
                                     link_type=column.lower(), linked_source_id=integer(linked))

    def sprint_health(self):
        stability = {}
        for r in self.sheets["Sprint_Stability"]:
            with at(r.source):
                key = team_sprint(r)
                check(key not in stability, f"Duplicate stability row for {key}")
                stability[key] = r
        for r in self.sheets["Committed_Points"]:
            with at(r.source):
                team, sid = team_sprint(r)
                other = stability.pop((team, sid))
                check(r["Committed Points"] == other["Day1 Committed SP"],
                      f"Day 1 differs from commitment at {other.source.ref}")
                self.add("team_sprint_metric", r.source, team_id=self.teams[team], sprint_id=sid,
                         committed_points=r["Committed Points"], completed_points=r["Completed Points"],
                         capacity_points=r["Capacity Points"], abs_delta_sp=other["Abs Delta SP"],
                         stability_pct=other["Stability %"], committed_source_row=r.source.row,
                         stability_source_row=other.source.row)
        check(not stability, f"Unmatched stability rows: {list(stability)}")

        def event_key(r):
            return (team_sprint(r), r["Event Date"], integer(r["Item ID"]), r["Event Type"], r.source.row)

        events = sorted(self.sheets["Sprint_Stability_Events"], key=event_key)
        for i, r in enumerate(events, 1):
            with at(r.source):
                team, sid = team_sprint(r)
                day, when = event_time(r["Event Date"])
                self.add("sprint_stability_event", r.source, event_id=i, team_id=self.teams[team],
                         sprint_id=sid, work_item_source_id=integer(r["Item ID"]), day_index=r["Day Index"],
                         event_date=day, event_at=when, event_type=r["Event Type"], item_type=r["Item Type"],
                         title=r["Title"], old_sp=r["Old SP"], new_sp=r["New SP"],
                         abs_delta_sp=r["Abs Delta SP"], change_pct=r["Change %"],
                         changed_by_id=person_id(self.people, r["Changed By"]), source_row=r.source.row)
        for r in self.sheets["Burndown_Data"]:
            with at(r.source):
                team, sid = team_sprint(r)
                self.add("burndown", r.source, team_id=self.teams[team], sprint_id=sid,
                         burn_date=parse_date(r["Day"]), sp_remaining=r["SP Remaining"],
                         hours_remaining=r["Hours Remaining"], source_row=r.source.row)

        audits = sorted(self.sheets["Process Adherence"], key=lambda r: (team_sprint(r), r["Parameter"]))
        for i, r in enumerate(audits, 1):
            with at(r.source):
                team, sid = team_sprint(r)
                self.add("process_adherence", r.source, adherence_id=i, team_id=self.teams[team],
                         sprint_id=sid, parameter=r["Parameter"], violation_count=r["Violation Count"],
                         total_applicable=r["Total Applicable"], violation_pct=r["Violation %"],
                         source_row=r.source.row)
                for item in decode(r["Violating Items JSON"], list):
                    self.add("process_violation", r.source, adherence_id=i, work_item_id=integer(item["id"]))

    def snapshots(self):
        for r in self.sheets["Backlog Data"]:
            with at(r.source):
                self.add("backlog_snapshot", r.source, team_id=self.teams[team_name(r["Team"])],
                         business_sp=r["Business SP"], business_pct=r["Business %"],
                         technical_sp=r["Technical SP"], technical_pct=r["Technical %"],
                         total_sp=r["Total SP"], completed_sp=r["Completed SP"],
                         remaining_sp=r["Remain SP"], refined_sp=r["Refined SP"],
                         pending_refinement_sp=r["Pending Refinement SP"], avg_velocity=r["Avg Velocity"],
                         avg_size=r["Avg Size"], tech_debt_sp=r["Tech Debt SP"],
                         sprints_required=text(r["Sprints Required"], "N/A"), source_row=r.source.row)
        rows = self.sheets["Delivery_Performance"]
        with at(Source(EXCEL, "Delivery_Performance")):
            meta, = [r for r in rows if r["Dataset"] == "_meta"]
            check(meta["Team"] == "sprints_used", "Unexpected delivery metadata")
        for r in rows:
            if r is meta:
                continue
            with at(r.source):
                self.add("delivery_performance", r.source, dataset=r["Dataset"],
                         team_id=self.teams[team_name(r["Team"])], project_id=self.projects[r["Project"]],
                         metric_x=r["Metric X"], metric_y=r["Metric Y"], label_x=r["Label X"],
                         label_y=r["Label Y"], sprints_used=meta["Project"], source_row=r.source.row)

    def capacity(self):
        rows = [r for sheet in CAPACITY for r in self.sheets[sheet]]

        def key(r):
            return team_name(r["Team"]), CAPACITY[r.source.sheet], r["Name"], r["Activity"] or ""

        member_id = 0
        for r in sorted(rows, key=key):
            with at(r.source):
                team, sid, name, _ = key(r)
                tid = self.teams[team]
                check(r["Team"] == r["Board/Team Path"], "Unexpected board path")
                check(r["Team Days Off"] is None, "Unexpected Team Days Off value")
                if name != HOLIDAY:
                    member_id += 1
                    self.add("capacity", r.source, capacity_id=member_id, team_id=tid, sprint_id=sid,
                             person_id=self.people[name], activity=r["Activity"],
                             capacity_per_day_hrs=r["Capacity/Day"], allocation_pct=r["Allocation %"],
                             is_mgmt=boolean(r["Mgmt"]), source_sheet=r.source.sheet, source_row=r.source.row)
                if r["Days Off"] is not None:
                    for span in decode(r["Days Off"], list):
                        dates = dict(start_date=parse_date(span["start"]), end_date=parse_date(span["end"]))
                        if name == HOLIDAY:
                            self.add("team_day_off", r.source, team_id=tid, sprint_id=sid, **dates)
                        else:
                            self.add("capacity_day_off", r.source, capacity_id=member_id, **dates)

    def flow(self):
        for sheet, sid in FLOW.items():
            for r in self.sheets[sheet]:
                with at(r.source):
                    check(sprint_id(r["Sprint"]) == sid, "Flow sprint differs from sheet")
                    key = dict(sprint_id=sid, work_item_id=integer(r["ID"]))
                    hours = {f"{s.lower()}_hrs": r[f"{s}_hrs"] for s in STATES}
                    self.add("flow_snapshot", r.source, **key, board_team_id=self.teams[team_name(r["Team"])],
                             title=r["Title"], item_type=r["Type"], assignee_id=person_id(self.people, r["Assignee"]),
                             state=r["Current State"], **hours, total_cycle_time_hrs=r["Total_Cycle_Time_hrs"],
                             source_row=r.source.row)
                    for span in intervals(r["State_Dates_JSON"]):
                        self.add("flow_state_interval", r.source, **key, **span)

    def github(self):
        for team, repos in self.team_repos.items():
            for repo in repos:
                src = Source(COMMITS, f"team_repos.{team}", raw=repo)
                with at(src):
                    self.add("team_repository", src, team_id=self.teams[team_name(team)],
                             repository_id=self.repos[repository(repo)])

        pr_fields = ("title state base_branch source_branch cycle_time_hrs pickup_time_hrs "
                     "human_pickup_time_hrs review_time_hrs additions deletions size review_comments "
                     "reviewer_count total_commits rework_commits rework_rate author_type").split()
        times = ("created_at", "review_requested_at", "first_review_at", "approval_at", "merged_at")
        for p in self.prs:
            with at(p.source):
                key = dict(repository_id=self.repos[repository(p["repo"])], pr_number=integer(p["number"]))
                self.add("pull_request", p.source, **key, team_id=self.teams[team_name(p["team"])],
                         **fields(p, pr_fields), **{c: timestamp(p[c]) for c in times},
                         is_merged=boolean(p["is_merged"]), author_login=login(p["author"]),
                         merged_by_login=login(p["merged_by"]))
                for user in p["reviewers"]:
                    self.add("pr_reviewer", p.source, **key, login=login(user))
                for i, value in enumerate(p["co_authors"], 1):
                    self.add("pr_co_author", p.source, **key, seq=i, raw_value=text(value))
                for item in p["work_item_ids"]:
                    self.add("pr_work_item", p.source, **key, work_item_id=integer(item))

        for group in self.commits:
            with at(group.source):
                sid = sprint_id(group["sprint"])
                for part in ("by_repo", "by_author", "merged_pr_activity"):
                    path = f"{group.source.ref}.{part}"
                    for r in json_rows(COMMITS, path, group[part]):
                        with at(r.source):
                            if part == "by_repo":
                                self.add("commit_repo_sprint", r.source, sprint_id=sid,
                                         repository_id=self.repos[repository(r["repo"])],
                                         **fields(r, ACTIVITY_COLUMNS))
                            elif part == "by_author":
                                self.add("commit_author_sprint", r.source, sprint_id=sid,
                                         login=login(r["author"]), **fields(r, ACTIVITY_COLUMNS))
                            else:
                                self.add("merged_pr_activity", r.source, sprint_id=sid,
                                         repository_id=self.repos[repository(r["repo"])],
                                         pr_number=integer(r["pr_number"]), merged_day=parse_date(r["day"]),
                                         title=text(r["title"]), author_login=login(r["author"]),
                                         additions=r["additions"], deletions=r["deletions"])

    def copilot(self):
        for r in self.sheets["Tokens_Copilot"]:
            with at(r.source):
                repo = repository(r["Repo"])
                self.add("copilot_token_daily", r.source, usage_date=parse_date(r["Date"]),
                         login=login(r["Developer"]), developer_raw=r["Developer"],
                         repository_id=self.repos[repo] if repo else None, branch=r["Branch"],
                         tokens=r["Tokens"], interactions=r["Interactions"], lines_added=r["Lines added"],
                         lines_deleted=r["Lines deleted"], source_row=r.source.row)
        path = "copilot_code_contribution_by_sprint"
        for r in json_rows(USAGE, path, self.usage[path]):
            with at(r.source):
                self.add("copilot_contribution_sprint", r.source, sprint_id=sprint_id(r["sprint"]),
                         lines_added_total=r["lines_added_total"], lines_added_by_copilot=r["lines_added_by_copilot"],
                         contribution_pct=r["copilot_contribution_pct"])
        for r in json_rows(USAGE, "models_by_day", self.usage["models_by_day"]):
            with at(r.source):
                self.add("copilot_model_daily", r.source, usage_date=parse_date(r["date"]),
                         model=text(r["model"]), sprint_id=sprint_id(r["sprint"]),
                         code_generations=r["code_generations"], interactions=r["interactions"])
        with at(Source(COST)):
            for dimension, label, sprint, path, amounts in sprint_costs(self.cost):
                src = Source(COST, path, raw=amounts)
                with at(src):
                    self.add("copilot_cost_sprint", src, sprint_id=sprint_id(sprint), dimension=dimension,
                             dimension_value=text(label), **fields(amounts, COST_COLUMNS))
            for team, days in self.cost["by_team_by_date"].items():
                for day, amounts in days.items():
                    src = Source(COST, f"by_team_by_date.{team}.{day}", raw=amounts)
                    with at(src):
                        self.add("copilot_cost_daily", src, cost_date=parse_date(day),
                                 team_label=text(team), **fields(amounts, COST_COLUMNS))


def sprint_costs(cost):
    # The total has no sub-label in the source. Use its dimension as its key.
    for sprint, amounts in cost["by_sprint"].items():
        yield "total", "total", sprint, f"by_sprint.{sprint}", amounts
    for sprint, skus in cost["by_sprint_by_sku"].items():
        for sku, amounts in skus.items():
            yield "sku", sku, sprint, f"by_sprint_by_sku.{sprint}.{sku}", amounts
    for dimension in ("team", "org"):
        path = f"by_{dimension}_by_sprint"
        for label, sprints in cost[path].items():
            for sprint, amounts in sprints.items():
                yield dimension, label, sprint, f"{path}.{label}.{sprint}", amounts
