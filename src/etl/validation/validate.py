"""Read-only validation of a Prodify database against the pinned source pack."""

import argparse
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from ..processing.clean import team_name, text
from ..config import (
    CAPACITY, COST, DATA, DATABASE, EXPECTED_ROWS, HOLIDAY, REPORT_VIEWS, SCHEMA, STATES,
)
from ..logging_utils import Source, at, check, log_failure, log_path
from ..processing.transform import ACTIVITY_COLUMNS, COST_COLUMNS, Pack, parse_date, sprint_id

NET = {22: 30529.61, 23: 11633.99, 24: 16941.00}
COMMITS_BY_SPRINT = {22: (66, 211888, 30877), 23: (71, 2613891, 32899), 24: (48, 60151, 9376)}


def equal(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected!r}, got {actual!r}")


def close(actual, expected, label, tolerance=0.01):
    if actual is None or not math.isclose(actual, expected, abs_tol=tolerance, rel_tol=0):
        raise ValueError(f"{label}: expected {expected!r} ± {tolerance}, got {actual!r}")


def schema_check(db):
    equal(db.execute("PRAGMA foreign_keys").fetchone(), (1,), "Foreign key enforcement")
    equal(db.execute("PRAGMA foreign_key_check").fetchall(), [], "foreign_key_check")
    equal(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)], "integrity_check")
    catalog = "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
    with closing(sqlite3.connect(":memory:")) as reference:
        reference.execute("PRAGMA foreign_keys = ON")
        reference.executescript(SCHEMA.read_text(encoding="utf-8"))
        reference.executescript(REPORT_VIEWS.read_text(encoding="utf-8"))
        expected = reference.execute(catalog).fetchall()
    actual = db.execute(catalog).fetchall()
    check(actual == expected, "Database tables, constraints or indexes differ from schema.sql")


def audit_check(db, pack, as_of):
    runs = db.execute("SELECT run_id, started_at, finished_at, as_of_date, status FROM etl_load_run").fetchall()
    equal(len(runs), 1, "etl_load_run count")
    run, start, end, recorded, status = runs[0]
    equal((run, status), (1, "success"), "Run status")
    equal(date.fromisoformat(recorded).isoformat(), recorded, "As-of format")
    if as_of is not None:
        equal(recorded, as_of, "As-of date")
    check(start.endswith("Z") and end.endswith("Z") and
          datetime.fromisoformat(start.replace("Z", "+00:00")) <=
          datetime.fromisoformat(end.replace("Z", "+00:00")), "Invalid audit timestamps")
    hashes = db.execute("SELECT run_id, file_name, sha256 FROM etl_source_file ORDER BY file_name")
    equal(hashes.fetchall(), [(1, k, v) for k, v in sorted(pack.hashes.items())], "Full source SHA-256")


def compare_table(db, table, records):
    """Reconcile every field, including nulls, against source by key, independent of row order."""
    columns = db.execute(f'PRAGMA table_info("{table}")').fetchall()
    names = [c[1] for c in columns]
    key = [c[1] for c in sorted(columns, key=lambda c: c[5]) if c[5]]
    if table == "copilot_token_daily":
        key = ["usage_date", "developer_raw", "repository_id", "branch"]
    check(key, f"No comparison key for {table}")
    positions = [names.index(k) for k in key]
    actual = {}
    for values in db.execute(f'SELECT * FROM "{table}"'):
        identity = tuple(values[i] for i in positions)
        check(identity not in actual, f"Duplicate database key {table} {identity}")
        actual[identity] = values
    for r in records:
        with at(r.source):
            identity = tuple(r[k] for k in key)
            check(identity in actual, f"Missing or repeated source key {table} {identity}")
            values = actual.pop(identity)
            check(r.keys() == set(names), f"Incomplete column mapping for {table}")
            for col, value in zip(names, values):
                if r[col] != value:
                    equal(value, r[col], f"{table} {identity} column {col}")
    if actual:
        raise ValueError(f"Extra key {table} {next(iter(actual))}")


def sum_checks(db, tables):
    """Compare each measure independently. Never add different cost dimensions together."""
    extra = {"story_points", "sp_remaining", "hours_remaining", "hours", "additions", "deletions",
             "lines_added", "lines_deleted", "lines_added_total", "lines_added_by_copilot", "effort"}
    for table in EXPECTED_ROWS:
        records = tables[table]
        cols = [k for k in records[0] if k.endswith(("_hrs", "_sp", "_points", "_usd")) or k in extra]
        if not cols:
            continue
        dimensions = ("total", "sku", "team", "org") if table == "copilot_cost_sprint" else (None,)
        for dimension in dimensions:
            expr = ", ".join(f'sum("{c}")' for c in cols)
            sql = f'SELECT {expr} FROM "{table}"'
            if dimension:
                values = db.execute(sql + " WHERE dimension=?", (dimension,)).fetchone()
                rows = [r for r in records if r["dimension"] == dimension]
            else:
                values = db.execute(sql).fetchone()
                rows = records
            for col, value in zip(cols, values):
                numbers = [r[col] for r in rows if r[col] is not None]
                label = f"{table}.{col} {dimension or ''} sum"
                if numbers:
                    close(value, math.fsum(numbers), label)
                else:
                    equal(value, None, label)


def totals(db, query):
    return {row[0]: row[1:] for row in db.execute(query)}


def cost_checks(db, pack):
    net = totals(db, """
        SELECT s.sprint_id, round(sum(d.net_usd),2),
          (SELECT round(t.net_usd,2) FROM copilot_cost_sprint t
           WHERE t.sprint_id=s.sprint_id AND t.dimension='total')
        FROM copilot_cost_daily d JOIN sprint s ON d.cost_date BETWEEN s.start_date AND s.end_date
        GROUP BY s.sprint_id""")
    equal(net, {sid: (usd, usd) for sid, usd in NET.items()}, "Daily vs stated net by sprint")
    sums = ", ".join(f"sum({c})" for c in COST_COLUMNS)
    daily = totals(db, f"SELECT cost_date, {sums} FROM copilot_cost_daily GROUP BY 1")
    equal(set(daily), set(pack.cost["by_date"]), "Dates in by_date")
    for day, raw in pack.cost["by_date"].items():
        with at(Source(COST, f"by_date.{day}", raw=raw)):
            for col, value in zip(COST_COLUMNS, daily[day]):
                close(value, raw[col], f"Daily team sum {col}")
    stated = {sprint_id(k): v for k, v in pack.cost["by_sprint"].items()}
    for dim in ("sku", "team", "org", "total", "daily"):
        if dim == "daily":
            rows = db.execute(f"""SELECT sprint_id, {sums} FROM copilot_cost_daily
                JOIN sprint ON cost_date BETWEEN start_date AND end_date GROUP BY 1""")
        else:
            rows = db.execute(f"""SELECT sprint_id, {sums} FROM copilot_cost_sprint
                WHERE dimension=? GROUP BY 1""", (dim,))
        results = {sid: amounts for sid, *amounts in rows}
        equal(results.keys(), stated.keys(), f"{dim} cost sprints")
        for sid, amounts in results.items():
            for col, value in zip(COST_COLUMNS, amounts):
                close(value, stated[sid][col], f"Sprint {sid} {dim} {col}")


def activity_checks(db, pack):
    models = {(s, m): (g, i) for s, m, g, i in db.execute("""
        SELECT sprint_id, model, sum(code_generations), sum(interactions)
        FROM copilot_model_daily GROUP BY 1,2""")}
    expected = {(sprint_id(s), text(m)): (r["code_generations"], r["interactions"])
                for s, entries in pack.usage["models_by_sprint"].items() for m, r in entries.items()}
    equal(models, expected, "models_by_sprint")
    for group in pack.commits:
        with at(group.source):
            sid = sprint_id(group["sprint"])
            equal((group["start_date"], group["end_date"]), pack.windows[sid], "Commit sprint dates")
            equal((group["total_commits"], group["lines_added"], group["lines_deleted"]),
                  COMMITS_BY_SPRINT[sid], "Stated commit totals")
    expr = ", ".join(f"sum({c})" for c in ACTIVITY_COLUMNS)
    for table in ("commit_repo_sprint", "commit_author_sprint"):
        equal(totals(db, f"SELECT sprint_id, {expr} FROM {table} GROUP BY 1"),
              COMMITS_BY_SPRINT, f"{table} totals")
    equal(db.execute("""SELECT count(*) FROM merged_pr_activity JOIN sprint USING(sprint_id)
          WHERE merged_day NOT BETWEEN start_date AND end_date""").fetchone(), (0,), "Activity dates")
    for p in pack.prs:
        with at(p.source):
            equal(len(p["reviewers"]), p["reviewer_count"], "Reviewer count")
            if p["total_commits"]:
                close(p["rework_rate"], p["rework_commits"] / p["total_commits"], "Rework rate", 0.0050001)
    overlap = db.execute("""SELECT count(*), sum(p.title != a.title OR p.author_login != a.author_login
            OR p.additions != a.additions) FROM pull_request p JOIN merged_pr_activity a
            USING(repository_id,pr_number)""").fetchone()
    equal(overlap, (47, 0), "PR overlap")


def sheet_checks(db, pack):
    equal(db.execute("""SELECT count(*) FROM flow_snapshot WHERE abs(
        new_hrs+refined_hrs+active_hrs+resolved_hrs+reopened_hrs+testing_hrs+closed_hrs
        -total_cycle_time_hrs) > 0.1""").fetchone(), (0,), "Flow bucket total")
    equal(db.execute("""SELECT a.adherence_id FROM process_adherence a
        LEFT JOIN process_violation v USING(adherence_id)
        GROUP BY a.adherence_id HAVING count(v.work_item_id) <> a.violation_count""").fetchall(),
          [], "Violation detail counts")
    equal(db.execute("""SELECT count(*) FROM work_item w WHERE parent_source_id IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM work_item p WHERE p.work_item_id=w.parent_source_id)""").fetchone(),
          (207,), "Unresolved parents")
    equal(db.execute("""SELECT count(*) FROM sprint_stability_event e
        WHERE NOT EXISTS (SELECT 1 FROM work_item w WHERE w.work_item_id=e.work_item_source_id)""").fetchone(),
          (3,), "Unresolved event work items")
    equal(dict(db.execute("SELECT sprint_id, count(*) FROM capacity GROUP BY 1")),
          {22: 140, 23: 140, 24: 128, 25: 52}, "Member counts")
    equal(sum(r["Name"] == HOLIDAY for s in CAPACITY for r in pack.sheets[s]), 133, "Team holiday markers")
    equal(dict(db.execute("SELECT sprint_id, count(*) FROM flow_state_interval GROUP BY 1")),
          {22: 1119, 23: 900, 24: 592}, "Flow intervals")
    equal(dict(db.execute("SELECT link_type, count(*) FROM work_item_link GROUP BY 1")),
          {"predecessor": 20, "successor": 20, "related": 147}, "Link counts")
    equal(db.execute("SELECT sum(is_bot), count(person_id) FROM github_account").fetchone(),
          (3, 61), "Bot and person matches")
    buckets = {(s, w, state): hrs for s, w, state, hrs in db.execute("""
         SELECT sprint_id, work_item_id, state, sum(hours) FROM flow_state_interval GROUP BY 1,2,3""")}
    for r in pack.tables["flow_snapshot"]:
        with at(r.source):
            for state in STATES:
                hrs = buckets.get((r["sprint_id"], r["work_item_id"], state), 0)
                close(hrs, r[state.lower() + "_hrs"], f"Flow {state} intervals", 0.1000001)
    for r in pack.tables["process_adherence"]:
        with at(r.source):
            total = r["total_applicable"]
            pct = 100 * r["violation_count"] / total if total else 0
            close(r["violation_pct"], pct, "Violation percentage", 0.0050001)
    for r in pack.tables["team_sprint_metric"]:
        with at(r.source):
            day1 = r["committed_points"]
            pct = 100 * max(0, 1 - r["abs_delta_sp"] / day1) if day1 else 0
            close(r["stability_pct"], pct, "Stability percentage", 0.0500001)
    mapped = {team_name(r["Team Name"]): r["Project"] for r in pack.sheets["Team-Org Map"]}
    for r in pack.sheets["Backlog Data"]:
        with at(r.source):
            name = team_name(r["Team"])
            if name in mapped:
                equal(r["Project"], mapped[name], "Backlog team project")
            close(r["Business SP"] + r["Technical SP"], r["Total SP"], "Backlog mix")
            close(r["Completed SP"] + r["Remain SP"], r["Total SP"], "Backlog completion")
            close(r["Refined SP"] + r["Pending Refinement SP"], r["Remain SP"], "Backlog refinement")
            equal(r["Sprints Required"] == "N/A", r["Avg Velocity"] == 0, "Backlog velocity")


def sample_checks(db, pack):
    # The report gives queries 8-10 without result constants. Derive independent
    # expectations directly from the source sheets and PR array.
    due = Counter()
    for r in pack.sheets["Project Data"]:
        target = parse_date(r["Target Date"])
        if (target and "2026-12-16" <= target <= "2026-12-29"
                and r["Status"] not in ("Closed", "Done", "Removed")):
            due[team_name(r["Team Name"])] += 1
    open_items = dict(db.execute("""
        SELECT t.name, count(*) FROM work_item w JOIN team t USING (team_id)
        WHERE w.status NOT IN ('Closed','Done','Removed')
        AND w.target_date BETWEEN '2026-12-16' AND '2026-12-29'
        GROUP BY t.name ORDER BY 2 DESC"""))
    equal(open_items, dict(due), "Sprint 24 open items due")
    points = db.execute("""
        SELECT t.name, m.sprint_id, m.committed_points, m.completed_points
        FROM team_sprint_metric m JOIN team t USING (team_id)
        ORDER BY m.sprint_id, t.name""").fetchall()
    expected = [(team_name(r["Team"]), sprint_id(r["Sprint Name"]),
                 r["Committed Points"], r["Completed Points"]) for r in pack.sheets["Committed_Points"]]
    equal(points, sorted(expected, key=lambda x: (x[1], x[0].lower())), "Committed vs completed")
    teams = defaultdict(list)
    for pr in pack.prs:
        teams[team_name(pr["team"])].append(pr)
    summary = {}
    for name, prs in teams.items():
        cycles = [r["cycle_time_hrs"] for r in prs if r["cycle_time_hrs"] is not None]
        avg = round(math.fsum(cycles) / len(cycles), 1) if cycles else None
        summary[name] = len(prs), sum(r["is_merged"] for r in prs), avg
    equal(totals(db, """SELECT t.name, count(*), sum(is_merged), round(avg(cycle_time_hrs),1)
          FROM pull_request p JOIN team t USING (team_id) GROUP BY t.name"""), summary, "PR throughput")


def validate_connection(db, data, as_of=None):
    # Re-read the source independently of the loader's insert batches.
    pack = Pack(data).prepare()
    schema_check(db)
    audit_check(db, pack, as_of)
    counts = {}
    for table, count in {**EXPECTED_ROWS, "etl_issue": len(pack.tables["etl_issue"])}.items():
        counts[table] = db.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
        equal(counts[table], count, f"{table} row count")
        compare_table(db, table, pack.tables[table])
    sum_checks(db, pack.tables)
    cost_checks(db, pack)
    activity_checks(db, pack)
    sheet_checks(db, pack)
    sample_checks(db, pack)
    return counts


def validate(data: Path, db: Path):
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        return validate_connection(conn, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--db", type=Path, default=DATABASE)
    args = parser.parse_args()
    try:
        counts = validate(args.data, args.db)
    except Exception as exc:
        log = log_path(args.db)
        if not log.resolve().is_relative_to(args.data.resolve()) and log.resolve() != args.db.resolve():
            log_failure(log, exc, args.db)
        print(f"Validation failed: {exc}", file=sys.stderr)
        return 1
    print(f"All section 10 checks passed. {len(EXPECTED_ROWS)} table counts match.")
    print("foreign_key_check: 0 rows. integrity_check: ok.")
    for name, n in counts.items():
        print(f"{name}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
