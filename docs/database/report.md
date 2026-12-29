# Prodify data pack: analysis and ETL specification (SQLite)

> This records the original ETL phase. The current layout keeps the schema and reporting views in `database/sql/`, validation in `src/etl/validation/`, and errors in `logs/`. Reporting views were added after the initial phase described below.

**Audience:** Codex (implements cleaning and loading) and Aayush (reviews).
**Goal:** one SQLite database, `prodify.db`, holding cleaned, traceable data. **No SQL views, no UI, no newspaper logic in this phase.**
**Analysis basis:** every row of every sheet and every record of every JSON file was checked by script. The schema in section 6 was test-loaded in memory with a throwaway loader: all constraints passed, `foreign_key_check` returned no rows, and the row counts in section 10 are the counts produced.

> **Data handling:** the case study says not to send raw data to public LLMs and to use only an approved sandbox model. Confirm that Codex is approved before attaching the data files. If it is not, give Codex this report only and run the code it writes locally.

## 0. Instructions for Codex

1. Deliver `etl/` (Python 3.11+, `openpyxl`, `json`, `sqlite3`), `schema.sql` (section 6, verbatim), `validate.py`, pytest tests and `etl_errors.log` handling.
2. Run as `python -m etl --data <folder> --db prodify.db --as-of 2026-12-24`.
3. Never modify source files. Never invent, impute or recompute a source value. Unknown stays `NULL`.
4. Do not create views.
5. Read Excel with `openpyxl`, not default `pandas`: pandas turns `N/A` into NaN and nullable integer IDs into floats.
6. If the data contradicts this report, stop and report it. Do not patch silently.

## 1. Problem statement

The case study asks for a role-based newspaper with **Past / Current / Next** editions built only from the shared folder, with a source reference behind every number. The database is the data store for it, so it must: keep source traceability (sheet and row), support any as-of date, preserve gaps as gaps, and keep figures reconcilable with the source.

| Edition | Sprint | Dates |
|---|---|---|
| Past | 22 | 2026-11-18 to 2026-12-01 |
| Current | 23 | 2026-12-02 to 2026-12-15 |
| Next | 24 | 2026-12-16 to 2026-12-29 |

**Conflict to resolve (affects queries, not loading):** the README maps Past/Current/Next to two-week sprints 22/23/24, while the case study says one-week windows around a configurable as-of date. With the README's as-of date of 2026-12-24, Sprint 24 is the *running* sprint. Load all data and filter by date at query time; do not store an "edition" column.

**Freshness (latest record):** work items and Flow 2026-12-23; burndown 2026-12-23; Copilot cost 2026-12-23; Copilot usage and tokens 2026-12-22; latest PR created 2026-12-23. The README says the pack is as of 2026-12-24.

## 2. Data understanding

### 2.1 Files

| File | Format | Contents | Used in DB |
|---|---|---|---|
| `Project_data.xlsx` | Excel, 20 sheets | ADO work items, sprint health, capacity, flow, role metrics, Copilot tokens | Yes |
| `github_pull_requests.json` | JSON | 99 PRs | Yes |
| `github_commits_by_sprint.json` | JSON | 3 sprints of commit totals and merged-PR activity | Yes |
| `copilot_usage.json` | JSON | Copilot code share and model usage | Yes |
| `copilot_cost.json` | JSON | Copilot cost in USD | Yes |
| `README.md` | Text | Data guide and join rules | Reference only |
| `Innovative_Newspaper_Case_Study.docx` | Word | Requirements | Reference only |

So: **1 workbook with 20 sheets and 4 JSON files.**

### 2.2 Relationships

- Team + sprint links all sprint sheets.
- `Project Data.ID` links to Flow `ID`, Stability Events `Item ID`, Process Adherence item JSON `id`, and PR `work_item_ids`.
- `Parent`, `Predecessor`, `Successor`, `Related` are self-references on work items.
- GitHub repo + PR number links PRs to commit activity (strip the `org/` prefix from the activity file).
- GitHub logins compare case-insensitively.
- Cost dates map to sprints by date range.

| Relationship | Cardinality |
|---|---|
| organization → team, team → work item, sprint → work item | one-to-many |
| team ↔ sprint | many-to-many (`team_sprint`) |
| team ↔ repository | many-to-many |
| metric ↔ role | many-to-many with priority |
| PR ↔ reviewer, PR ↔ work item | many-to-many |
| work item → flow snapshot → state interval | one-to-many, one-to-many |
| person → GitHub account | one-to-zero/many |
| backlog snapshot ↔ team | one-to-one |

### 2.3 Sheets (row counts exclude the header)

| Sheet | Rows | Cols | Purpose | Target tables |
|---|---:|---:|---|---|
| `Project Data` | 1670 | 35 | All ADO work items | work_item, work_item_link |
| `Sprint Dates` | 130 | 6 | Sprint window per team | sprint, team_sprint |
| `Team-Org Map` | 35 | 3 | Team to project and organization | team, project, organization |
| `Role_Definitions` | 13 | 3 | Newspaper roles | role |
| `Persona-Metrics` | 180 | 14 | Metric catalogue with role priorities | metric, metric_role_priority |
| `Process Adherence` | 970 | 9 | Hygiene violations per team, sprint, parameter | process_adherence, process_violation |
| `Committed_Points` | 101 | 7 | Committed, completed, capacity points | team_sprint_metric |
| `Sprint_Stability` | 101 | 7 | Scope stability per sprint | team_sprint_metric |
| `Sprint_Stability_Events` | 233 | 15 | Scope add, remove, change events | sprint_stability_event |
| `Burndown_Data` | 572 | 7 | Daily remaining SP and hours | burndown |
| `Backlog Data` | 38 | 15 | Backlog snapshot per team | backlog_snapshot |
| `Delivery_Performance` | 157 | 7 | Scatter-chart snapshot datasets | delivery_performance |
| `Tokens_Copilot` | 1239 | 8 | Daily Copilot use per developer | copilot_token_daily |
| `Capacity_Prodify_Sprint 22` | 171 | 10 | Member capacity and days off, Sprint 22 | capacity, capacity_day_off, team_day_off |
| `Capacity_Prodify_Sprint 23` | 174 | 10 | Member capacity and days off, Sprint 23 | capacity, capacity_day_off, team_day_off |
| `Capacity_Prodify_Sprint 24` | 163 | 10 | Member capacity and days off, Sprint 24 | capacity, capacity_day_off, team_day_off |
| `Capacity_Prodify_Sprint 25` | 85 | 10 | Member capacity and days off, Sprint 25 | capacity, capacity_day_off, team_day_off |
| `Flow_Prodify_Sprint 22` | 415 | 16 | Time in state per item, Sprint 22 | flow_snapshot, flow_state_interval |
| `Flow_Prodify_Sprint 23` | 331 | 16 | Time in state per item, Sprint 23 | flow_snapshot, flow_state_interval |
| `Flow_Prodify_Sprint 24` | 324 | 16 | Time in state per item, Sprint 24 | flow_snapshot, flow_state_interval |

## 3. Data quality findings

Severity: **H** breaks a load or gives wrong numbers if ignored; **M** needs a rule; **L** note only.

### 3.1 Identity and naming

| # | Sev | Finding | Required handling |
|---|---|---|---|
| Q01 | H | `METROLINK` (Flow sheets) and `MetroLink` (elsewhere) are the same team. 52 team strings, 51 teams. | Canonical name `MetroLink`. |
| Q02 | H | 16 of 51 teams are missing from `Team-Org Map`: AstraLearn, BlueHarbor, BrightPath, CipherWorks, CloudNest, CodeCraft, DriftWise, EmberAnalytics, JetStream, NimbusOps, OrbitPlan, SilverLine, TerraScope, UnityHub, VertexOne, ZenFlow. | Create them with NULL project and organization. Do not guess. |
| Q03 | H | Flow sheets use the board (area leaf) team, not the item's `Team Name`: e.g. BrightPath under JetStream; ZenFlow, DriftWise, VertexOne under BlueHarbor; OrbitPlan under several teams. Differences: 75 rows (S22), 86 (S23), 71 (S24), of which METROLINK spelling is 31, 42, 30. | Store as `flow_snapshot.board_team_id`. Keep the item's team on `work_item`. |
| Q04 | M | `Area` leaf differs from `Team Name` on 209 work items (sub-teams; also `UpliftHR`, which is not a team anywhere else). | Keep `area_path` as text. Do not derive the team from it. |
| Q05 | H | Login case variants: `KiarA-sethi`/`kiara-sethi` (tokens), `ELla-barker` (commits). | Lowercase all logins. |
| Q06 | H | Lowercasing creates two token rows for the same developer, date, repo and branch (2026-12-16 and 12-17). The rows hold different values. | Keep both; key on `developer_raw`; sum at query time. Do not deduplicate. |
| Q07 | M | 187 person names (assignees and capacity), 159 logins including 3 bots. Only 61 of 156 human logins match a name by slug (`Kiara Sethi` → `kiara-sethi`). | Link only exact, unique slug matches; else `person_id` NULL. No fuzzy matching. |
| Q08 | M | PR `co_authors` are free text with mixed-case and `+N` e-mail aliases, plus AI tools (Claude, Copilot, Gitar). | Store raw in `pr_co_author`. Do not create people from them. |

### 3.2 Missing values

| # | Sev | Finding | Required handling |
|---|---|---|---|
| Q09 | M | Work items: SP null 725 (all 415 Tasks, 148 Features, 31 Epics; also 75 Stories, 53 Bugs, 3 Issues); Assignee null 104; Original Sprint null 597; Target Date null 1171; Start Date null 1592; Parent null 638. | NULL. Never 0 for missing SP. |
| Q10 | L | `Milestone` is empty on every row; `Team Days Off` is empty on all capacity sheets; `Tested By` is always the string `none`. | Keep `milestone` NULL; `none` → NULL. |
| Q11 | M | Literal placeholders: `N/A` in `Sprints Required` (15 rows, exactly where velocity is 0); `""` in PR `merged_by` (14, the unmerged PRs). | → NULL. |
| Q12 | L | PR nulls: review_requested/first_review/pickup 3; approval/review_time/human_pickup 17; merged_at/cycle_time 14. | Legitimate. NULL. |
| Q13 | M | Capacity rows: many have NULL `Activity`, `Capacity/Day`, `Allocation %`. NULL differs from a capacity of 0. | Preserve. |
| Q14 | M | `CURATOR` role has no description; roles ADMIN, TL, CURATOR, HR, PMO have no metric columns. | NULL; no priority rows. |
| Q15 | M | Token rows: `Repo` and `Branch` empty on 1170 of 1239. | NULL. |

### 3.3 References and duplicates

| # | Sev | Finding | Required handling |
|---|---|---|---|
| Q16 | H | 207 work items point to a parent that is not in the extract (60 distinct parent IDs). | No FK on parent; store `parent_source_id`; log a warning. |
| Q17 | M | 35 `Related` references are missing from the extract. All `Predecessor` and `Successor` references resolve. | No FK on `linked_source_id`. |
| Q18 | M | Stability events for items 17029, 17030, 17031 have no work item. | No FK on `work_item_source_id`. |
| Q19 | H | 9 events appear twice under two teams (DataForge/JetStream, BeaconIQ/AstraLearn). | Keep both; each counts for its own team. A portfolio total must de-duplicate. |
| Q20 | M | BeaconIQ and DataForge have S22 and S23 rows in Committed_Points and Stability but no Sprint Dates and no Process Adherence. | Do not require `team_sprint` for metrics. |
| Q21 | L | 24 groups of work items share team, type and title (29 extra rows) with different IDs. | Not duplicates. Keep. |
| Q22 | L | No exact duplicate rows in any sheet; no duplicate work item ID, PR (repo, number), Flow (sprint, ID), model-day or cost key. | Enforce with keys. |
| Q23 | M | 237 distinct PRs across the two GitHub files; 47 appear in both (additions, title, author all agree). 38 of 85 merged PRs in the PR file are absent from activity; 5 team-repo activity PRs are absent from the PR file (customer-portal 58; mobile-app 483, 484, 532, 540). | Keep two tables. Do not union or infer. |

### 3.4 Consistency and business rules

| # | Sev | Finding | Required handling |
|---|---|---|---|
| Q24 | M | README says GitHub data covers only MosaicHub and QuickLedger. That holds for PRs; the commits file covers 20 repositories and also maps InsightHub. | Load all repos; only mapped ones get a team. |
| Q25 | M | `Abs Delta SP` in Stability differs from the sum of events in 13 team-sprints. | Keep both. Sheet value is the reported figure. |
| Q26 | M | `Completed Points` equals closed Story+Bug SP from work items in 96 of 101 rows. Exceptions: DataForge S22/S23, BeaconIQ S22/S23, WaveCrest S24. | Use the sheet value; never recompute. |
| Q27 | L | Completed > committed in 15 rows; 41 rows have committed and completed both 0; several teams commit points with 0 capacity. | Valid source data. No CHECK against it. Guard divisions by zero. |
| Q28 | M | Flow `Current State` differs from work item status: 38 rows (S22), 27 (S23), 0 (S24). Assignee differs on 5 and 2 rows. | Expected for historical snapshots. Keep per sprint. |
| Q29 | M | Flow and work item sprint membership differ: S22 has 19 Flow items not among current-sprint Stories/Bugs and S23 has 26. | Do not force equality. |
| Q30 | M | Stability events: 32 are dated after their sprint ended (up to 2026-12-21), all with `Day Index` 10. Otherwise Day Index is the working-day number. | Keep; do not reassign sprint. |
| Q31 | M | Work item sprint can be `Prodify` (backlog; current 15, original 171), Sprint 25 (current 7), or 15, 18–21 (no dates supplied). | `Prodify` → NULL sprint; create sprints 15, 18–21 with NULL dates. |
| Q32 | L | 10 items flag child items = Yes with no child in the extract. | Keep the flag. |
| Q33 | M | `human_pickup_time_hrs` does not equal approval minus review request on 13 PRs (it matches approval minus created). The definition is not documented. | Store as given. |
| Q34 | L | GitHub `_hrs` values are rounded to 1 decimal; Copilot cost has float noise (e.g. 11633.994488400002). | Store as REAL; round only on display; compare with tolerance 0.01. |

### 3.5 Outliers (flag, never delete)

| # | Finding |
|---|---|
| Q35 | Sprint 23 `lines_added_total` is 2,613,891; one PR (`onboarding-web` #2) adds 2,396,926. This drives Copilot share down to 2.2% (S22 49.4%, S24 24.9%). |
| Q36 | 10 PRs exceed 10,000 changed lines (max 81,864); one has 157 commits; one has 98 review comments. |
| Q37 | 11 work items have SP of 10 or more (max 18); Effort reaches 100. |
| Q38 | Two people have 10 h capacity per day in Sprint 24 (Arjun Pillai, Advait Sood). |
| Q39 | 922 token rows have 0 tokens but more than 0 interactions; 44 rows are all zero; 49 have added lines with 0 interactions. The unit and completeness of `Tokens` are unclear, so do not use it for cost. |
| Q40 | Token-sheet `Lines added` (S22 26,588) is far below `lines_added_by_copilot` (104,607). They are different measures. Do not reconcile or mix them. |

### 3.6 Text, whitespace and encoding

- Work item titles: 42 have leading/trailing spaces, 22 have double spaces, 52 contain non-ASCII punctuation (– — “ ” ’ →). Flow titles have the same pattern; one PR title has a trailing space.
- No tabs, line breaks, non-breaking spaces or mojibake in work item titles. JSON files decode as UTF-8 without BOM.
- One title pair differs only in case (`...Corrected Data`). They are separate items.
- **Rule:** trim ends on all text; keep inner spacing, case and Unicode. Never ASCII-fold.

### 3.7 Checks that passed

PR `size = additions + deletions`; merged flag agrees with `merged_at`; reviewer count equals list length; rework rate matches; no merge before creation; commit totals equal the sum by repo and by author; activity days fall inside their sprint; cost `gross − discount = net`; cost totals agree across SKU, team, org and date; model daily sums equal sprint totals; Process Adherence percentages, counts and item lists all agree; stability % equals `max(0, 1 − delta/day1) × 100` (0 when day1 = 0); Day1 Committed equals Committed Points on all 101 rows; Backlog arithmetic holds on all 38 rows; Flow buckets sum to total and match state JSON; no date-order violations or negative numbers on work items.

## 4. Standardization rules

| Topic | Rule |
|---|---|
| Names | `snake_case`, singular table names, units in names (`_hrs`, `_usd`, `_pct`, `_sp`). |
| Dates | `YYYY-MM-DD`. `16-Dec-2026` → `2026-12-16` (parse with a fixed English month map, not the system locale). |
| Timestamps | `YYYY-MM-DDTHH:MM:SSZ` in UTC. Source mixes `Z` and `+00:00` and 0–3 decimals; truncate fractions. |
| Naive timestamps | 42 event dates and all Flow state times have no zone. Store unchanged (no `Z`); UTC is likely but unconfirmed. |
| Event Date | Always fill `event_date`; fill `event_at` only when a time exists. |
| Sprint | `Prodify\Sprint 23` and `Sprint 23` → `sprint_id` 23. |
| Boolean | `Yes/No`, `true/false` → 1/0. |
| Percent | Stored 0–100, as in source. `rework_rate` stays 0–1. `delivery_performance` metrics may exceed 100 (32 rows); no upper bound. |
| Currency | USD only; plain REAL, no symbols. |
| Units | Hours for `_hrs`; story points for SP. Capacity/Day is assumed to be hours. `Capacity Points` is a different measure; do not convert. |
| Encoding | UTF-8 throughout. |

**Types:** INTEGER for IDs, counts, booleans; REAL for points, hours, money, percentages; TEXT for strings, dates and timestamps; NULL for unknown. SP and hours must be REAL (SP includes 0.2, 0.25, 0.4, 0.5). `Item ID` and `Parent` are text in Excel and must be cast to INTEGER (all are numeric).

## 5. Excel-specific and JSON-specific checks

### 5.1 Excel

| Check | Result |
|---|---|
| Merged cells, hidden rows/columns, hidden sheets | None |
| Formulas | None; all values are literals |
| Header rows | One per sheet, row 1; data starts row 2 (frozen at A2) |
| Summary or total rows | None found |
| Empty rows/columns | No empty rows; empty columns: `Milestone`, `Team Days Off` |
| Non-record rows | `Delivery_Performance` row with `Dataset = _meta` is metadata (`sprints_used` value sits in the `Project` column). `_TEAM_DAYS_OFF` rows in capacity are team holidays, not people. |
| Wide layouts | Persona-Metrics role columns must be unpivoted |
| JSON inside cells | `Violating Items JSON` (longest 19,548 chars, under Excel's 32,767 limit), `State_Dates_JSON`, `Days Off`. All parse. |

### 5.2 JSON

All four files are valid, with no duplicate keys inside objects and consistent types (only nullable differences).

| File | Structure | Flattening |
|---|---|---|
| `github_pull_requests.json` | Header (`description`, `window`, `time_units`, `teams`, `pr_count`=99) + `prs[]` with arrays `reviewers`, `co_authors`, `work_item_ids` | `pull_request` + three child tables. Check `len(prs) == pr_count`. |
| `github_commits_by_sprint.json` | `team_repos{team: [repo]}`; `sprints[]` with `by_repo[]`, `by_author[]`, `merged_pr_activity[]` | `team_repository`, `commit_repo_sprint`, `commit_author_sprint`, `merged_pr_activity` |
| `copilot_usage.json` | `copilot_code_contribution_by_sprint[]`; `models_by_sprint{sprint:{model:{}}}`; `models_by_day[]` (267); `data_last_day` | Load contribution and daily. `models_by_sprint` is derivable: validate, do not store. |
| `copilot_cost.json` | Dynamic keys: `by_sprint`, `by_sprint_by_sku`, `by_team_by_sprint`, `by_org_by_sprint`, `by_date`, `by_team_by_date`; plus `currency`, `as_of_date`, `current_sprint` | `copilot_cost_sprint` (dimension total/sku/team/org, 33 rows) and `copilot_cost_daily` (108 rows). `by_date` equals the team sum: validate, do not store. |

Cost caveats: **never sum across `dimension` values** (4× overcount). `InsightHub, QuickLedger` is one combined label and must not be split; `(unmapped)` and `(other orgs)` are kept as labels, not teams.

## 6. Database design

### 6.1 Design decisions

- `Committed_Points` and `Sprint_Stability` share the grain (team, sprint), so they merge into `team_sprint_metric`; Day1 Committed is redundant.
- Violation item title, type and assignee repeat `work_item` data, so only the ID is stored.
- Flow rows are per-sprint snapshots, so title, state and assignee are kept there as history. Event and activity titles are also kept as historical text.
- Reported metrics (`size`, cycle times, percentages, backlog totals) are stored as given for traceability, although some are derivable.
- Traceability: `source_row` is the Excel row number. JSON records are located by their natural keys.

### 6.2 ER diagram

```mermaid
erDiagram
  organization ||--o{ team : owns
  project ||--o{ team : contains
  team ||--o{ team_sprint : runs
  sprint ||--o{ team_sprint : has
  team ||--o{ work_item : owns
  sprint |o--o{ work_item : scheduled_in
  person |o--o{ work_item : assigned
  work_item ||--o{ work_item_link : links
  team ||--o{ team_sprint_metric : measured
  sprint ||--o{ team_sprint_metric : measured_in
  team ||--o{ sprint_stability_event : scope_change
  team ||--o{ burndown : burns
  team ||--o{ process_adherence : audited
  process_adherence ||--o{ process_violation : lists
  work_item ||--o{ process_violation : violates
  team ||--o| backlog_snapshot : has
  team ||--o{ delivery_performance : plotted
  team ||--o{ capacity : staffed
  person ||--o{ capacity : provides
  capacity ||--o{ capacity_day_off : off
  team ||--o{ team_day_off : holiday
  work_item ||--o{ flow_snapshot : tracked
  flow_snapshot ||--o{ flow_state_interval : has
  team ||--o{ team_repository : maps
  repository ||--o{ team_repository : maps
  team ||--o{ pull_request : raises
  repository ||--o{ pull_request : hosts
  github_account ||--o{ pull_request : authors
  pull_request ||--o{ pr_reviewer : reviewed
  pull_request ||--o{ pr_co_author : coauthored
  pull_request ||--o{ pr_work_item : delivers
  work_item ||--o{ pr_work_item : delivered_by
  repository ||--o{ commit_repo_sprint : totals
  github_account ||--o{ commit_author_sprint : totals
  repository ||--o{ merged_pr_activity : merged
  person |o--o{ github_account : uses
  github_account ||--o{ copilot_token_daily : uses
  sprint ||--o| copilot_contribution_sprint : has
  sprint ||--o{ copilot_model_daily : has
  sprint ||--o{ copilot_cost_sprint : has
  metric ||--o{ metric_role_priority : ranked
  role ||--o{ metric_role_priority : ranks
```

`copilot_cost_daily` has no FK: it joins to `sprint` by date range and its `team_label` is not a team key.

### 6.3 Schema (`schema.sql`)

Primary keys, foreign keys, NOT NULL, UNIQUE, CHECK constraints and indexes are all below. These passed the trial load.

```sql
PRAGMA foreign_keys = ON;

-- audit
CREATE TABLE etl_load_run (run_id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT,
  as_of_date TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('running','success','failed')));
CREATE TABLE etl_source_file (run_id INTEGER NOT NULL REFERENCES etl_load_run, file_name TEXT NOT NULL,
  sha256 TEXT NOT NULL, PRIMARY KEY (run_id, file_name));
CREATE TABLE etl_issue (issue_id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES etl_load_run,
  severity TEXT NOT NULL CHECK (severity IN ('info','warning','error')), rule_code TEXT NOT NULL,
  source_file TEXT NOT NULL, source_ref TEXT, raw_value TEXT, message TEXT NOT NULL);

-- reference
CREATE TABLE organization (organization_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE project (project_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE team (team_id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
  project_id INTEGER REFERENCES project, organization_id INTEGER REFERENCES organization);
CREATE TABLE sprint (sprint_id INTEGER PRIMARY KEY CHECK (sprint_id > 0), name TEXT NOT NULL UNIQUE,
  start_date TEXT CHECK (start_date IS NULL OR date(start_date) IS start_date),
  end_date TEXT CHECK (end_date IS NULL OR date(end_date) IS end_date),
  CHECK (start_date <= end_date));
CREATE TABLE team_sprint (team_id INTEGER NOT NULL REFERENCES team, sprint_id INTEGER NOT NULL REFERENCES sprint,
  source_row INTEGER NOT NULL, PRIMARY KEY (team_id, sprint_id));
CREATE TABLE person (person_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL COLLATE NOCASE UNIQUE);
CREATE TABLE github_account (login TEXT PRIMARY KEY CHECK (login = lower(login)),
  person_id INTEGER REFERENCES person, is_bot INTEGER NOT NULL DEFAULT 0 CHECK (is_bot IN (0,1)));
CREATE TABLE role (role_id TEXT PRIMARY KEY, display_name TEXT NOT NULL UNIQUE, description TEXT);
CREATE TABLE metric (metric_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, section TEXT NOT NULL,
  definition TEXT NOT NULL, data_source TEXT NOT NULL, status TEXT NOT NULL, rationale TEXT NOT NULL,
  source_row INTEGER NOT NULL);
CREATE TABLE metric_role_priority (metric_id INTEGER NOT NULL REFERENCES metric, role_id TEXT NOT NULL REFERENCES role,
  priority TEXT NOT NULL CHECK (priority IN ('P','S','P1','P2','P3','P4','P5')), PRIMARY KEY (metric_id, role_id));

-- work items
CREATE TABLE work_item (
  work_item_id INTEGER PRIMARY KEY, alm TEXT NOT NULL, team_id INTEGER NOT NULL REFERENCES team,
  original_sprint_id INTEGER REFERENCES sprint, current_sprint_id INTEGER REFERENCES sprint,
  issue_type TEXT NOT NULL CHECK (issue_type IN ('Epic','Feature','User Story','Task','Bug','Issue')),
  assignee_id INTEGER REFERENCES person, title TEXT NOT NULL CHECK (length(title) > 0),
  story_points REAL CHECK (story_points >= 0), original_estimate_hrs REAL CHECK (original_estimate_hrs >= 0),
  remaining_work_hrs REAL CHECK (remaining_work_hrs >= 0), completed_work_hrs REAL CHECK (completed_work_hrs >= 0),
  effort REAL CHECK (effort >= 0),
  status TEXT NOT NULL CHECK (status IN ('New','Refined','Active','Resolved','Testing','Done','Closed','Removed')),
  parent_source_id INTEGER, area_path TEXT NOT NULL, milestone TEXT, value_area TEXT CHECK (value_area IN ('Business','Technical')),
  release_label TEXT, severity TEXT, sdlc_phase TEXT, tested_by TEXT,
  has_description INTEGER NOT NULL CHECK (has_description IN (0,1)),
  has_acceptance_criteria INTEGER NOT NULL CHECK (has_acceptance_criteria IN (0,1)),
  has_child_items INTEGER NOT NULL CHECK (has_child_items IN (0,1)),
  start_date TEXT, target_date TEXT, created_at TEXT NOT NULL, activated_at TEXT, completed_at TEXT, state_changed_at TEXT NOT NULL,
  source_row INTEGER NOT NULL,
  CHECK (start_date IS NULL OR target_date IS NULL OR start_date <= target_date),
  CHECK (completed_at IS NULL OR completed_at >= created_at));
CREATE TABLE work_item_link (work_item_id INTEGER NOT NULL REFERENCES work_item,
  link_type TEXT NOT NULL CHECK (link_type IN ('predecessor','successor','related')),
  linked_source_id INTEGER NOT NULL, PRIMARY KEY (work_item_id, link_type, linked_source_id));

-- sprint metrics
CREATE TABLE team_sprint_metric (team_id INTEGER NOT NULL REFERENCES team, sprint_id INTEGER NOT NULL REFERENCES sprint,
  committed_points REAL NOT NULL CHECK (committed_points >= 0), completed_points REAL NOT NULL CHECK (completed_points >= 0),
  capacity_points REAL NOT NULL CHECK (capacity_points >= 0), abs_delta_sp REAL NOT NULL CHECK (abs_delta_sp >= 0),
  stability_pct REAL NOT NULL CHECK (stability_pct BETWEEN 0 AND 100),
  committed_source_row INTEGER NOT NULL, stability_source_row INTEGER NOT NULL, PRIMARY KEY (team_id, sprint_id));
CREATE TABLE sprint_stability_event (event_id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES team,
  sprint_id INTEGER NOT NULL REFERENCES sprint, work_item_source_id INTEGER NOT NULL,
  day_index INTEGER NOT NULL CHECK (day_index BETWEEN 1 AND 10), event_date TEXT NOT NULL, event_at TEXT,
  event_type TEXT NOT NULL CHECK (event_type IN ('added','modified','removed')), item_type TEXT NOT NULL, title TEXT NOT NULL,
  old_sp REAL NOT NULL CHECK (old_sp >= 0), new_sp REAL NOT NULL CHECK (new_sp >= 0),
  abs_delta_sp REAL NOT NULL CHECK (abs_delta_sp >= 0), change_pct REAL NOT NULL CHECK (change_pct >= 0),
  changed_by_id INTEGER REFERENCES person, source_row INTEGER NOT NULL UNIQUE);
CREATE TABLE burndown (team_id INTEGER NOT NULL REFERENCES team, sprint_id INTEGER NOT NULL REFERENCES sprint,
  burn_date TEXT NOT NULL, sp_remaining REAL NOT NULL CHECK (sp_remaining >= 0),
  hours_remaining REAL NOT NULL CHECK (hours_remaining >= 0), source_row INTEGER NOT NULL,
  PRIMARY KEY (team_id, sprint_id, burn_date));
CREATE TABLE process_adherence (adherence_id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES team,
  sprint_id INTEGER NOT NULL REFERENCES sprint, parameter TEXT NOT NULL,
  violation_count INTEGER NOT NULL CHECK (violation_count >= 0), total_applicable INTEGER NOT NULL CHECK (total_applicable >= 0),
  violation_pct REAL NOT NULL CHECK (violation_pct BETWEEN 0 AND 100), source_row INTEGER NOT NULL,
  UNIQUE (team_id, sprint_id, parameter), CHECK (violation_count <= total_applicable));
CREATE TABLE process_violation (adherence_id INTEGER NOT NULL REFERENCES process_adherence,
  work_item_id INTEGER NOT NULL REFERENCES work_item, PRIMARY KEY (adherence_id, work_item_id));
CREATE TABLE backlog_snapshot (team_id INTEGER PRIMARY KEY REFERENCES team,
  business_sp REAL NOT NULL, business_pct REAL NOT NULL CHECK (business_pct BETWEEN 0 AND 100),
  technical_sp REAL NOT NULL, technical_pct REAL NOT NULL CHECK (technical_pct BETWEEN 0 AND 100),
  total_sp REAL NOT NULL, completed_sp REAL NOT NULL, remaining_sp REAL NOT NULL, refined_sp REAL NOT NULL,
  pending_refinement_sp REAL NOT NULL, avg_velocity REAL NOT NULL, avg_size REAL NOT NULL, tech_debt_sp REAL NOT NULL,
  sprints_required REAL, source_row INTEGER NOT NULL);
CREATE TABLE delivery_performance (dataset TEXT NOT NULL, team_id INTEGER NOT NULL REFERENCES team,
  project_id INTEGER NOT NULL REFERENCES project, metric_x REAL NOT NULL CHECK (metric_x >= 0),
  metric_y REAL NOT NULL CHECK (metric_y >= 0), label_x TEXT NOT NULL, label_y TEXT NOT NULL,
  sprints_used TEXT NOT NULL, source_row INTEGER NOT NULL, PRIMARY KEY (dataset, team_id, project_id));

-- capacity
CREATE TABLE capacity (capacity_id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES team,
  sprint_id INTEGER NOT NULL REFERENCES sprint, person_id INTEGER NOT NULL REFERENCES person, activity TEXT,
  capacity_per_day_hrs REAL CHECK (capacity_per_day_hrs BETWEEN 0 AND 24),
  allocation_pct REAL CHECK (allocation_pct BETWEEN 0 AND 100), is_mgmt INTEGER NOT NULL CHECK (is_mgmt IN (0,1)),
  source_sheet TEXT NOT NULL, source_row INTEGER NOT NULL);
CREATE UNIQUE INDEX ux_capacity ON capacity (team_id, sprint_id, person_id, ifnull(activity,''));
CREATE TABLE capacity_day_off (capacity_id INTEGER NOT NULL REFERENCES capacity, start_date TEXT NOT NULL,
  end_date TEXT NOT NULL, PRIMARY KEY (capacity_id, start_date), CHECK (start_date <= end_date));
CREATE TABLE team_day_off (team_id INTEGER NOT NULL REFERENCES team, sprint_id INTEGER NOT NULL REFERENCES sprint,
  start_date TEXT NOT NULL, end_date TEXT NOT NULL, PRIMARY KEY (team_id, sprint_id, start_date), CHECK (start_date <= end_date));

-- flow
CREATE TABLE flow_snapshot (sprint_id INTEGER NOT NULL REFERENCES sprint, work_item_id INTEGER NOT NULL REFERENCES work_item,
  board_team_id INTEGER NOT NULL REFERENCES team, title TEXT NOT NULL, item_type TEXT NOT NULL,
  assignee_id INTEGER REFERENCES person, state TEXT NOT NULL,
  new_hrs REAL NOT NULL CHECK (new_hrs >= 0), refined_hrs REAL NOT NULL CHECK (refined_hrs >= 0),
  active_hrs REAL NOT NULL CHECK (active_hrs >= 0), resolved_hrs REAL NOT NULL CHECK (resolved_hrs >= 0),
  reopened_hrs REAL NOT NULL CHECK (reopened_hrs >= 0), testing_hrs REAL NOT NULL CHECK (testing_hrs >= 0),
  closed_hrs REAL NOT NULL CHECK (closed_hrs >= 0), total_cycle_time_hrs REAL NOT NULL CHECK (total_cycle_time_hrs >= 0),
  source_row INTEGER NOT NULL, PRIMARY KEY (sprint_id, work_item_id));
CREATE TABLE flow_state_interval (sprint_id INTEGER NOT NULL, work_item_id INTEGER NOT NULL, state TEXT NOT NULL,
  seq INTEGER NOT NULL, started_at TEXT NOT NULL, ended_at TEXT NOT NULL, hours REAL NOT NULL CHECK (hours >= 0),
  PRIMARY KEY (sprint_id, work_item_id, state, seq),
  FOREIGN KEY (sprint_id, work_item_id) REFERENCES flow_snapshot, CHECK (started_at <= ended_at));

-- GitHub
CREATE TABLE repository (repository_id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE, organization_id INTEGER REFERENCES organization);
CREATE TABLE team_repository (team_id INTEGER NOT NULL REFERENCES team, repository_id INTEGER NOT NULL REFERENCES repository, PRIMARY KEY (team_id, repository_id));
CREATE TABLE pull_request (repository_id INTEGER NOT NULL REFERENCES repository, pr_number INTEGER NOT NULL CHECK (pr_number > 0),
  team_id INTEGER NOT NULL REFERENCES team, title TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('open','closed')),
  base_branch TEXT NOT NULL, source_branch TEXT NOT NULL, created_at TEXT NOT NULL, review_requested_at TEXT,
  first_review_at TEXT, approval_at TEXT, merged_at TEXT, cycle_time_hrs REAL, pickup_time_hrs REAL,
  human_pickup_time_hrs REAL, review_time_hrs REAL, additions INTEGER NOT NULL CHECK (additions >= 0),
  deletions INTEGER NOT NULL CHECK (deletions >= 0), size INTEGER NOT NULL, review_comments INTEGER NOT NULL,
  reviewer_count INTEGER NOT NULL, total_commits INTEGER NOT NULL, rework_commits INTEGER NOT NULL,
  rework_rate REAL NOT NULL CHECK (rework_rate BETWEEN 0 AND 1), author_type TEXT NOT NULL,
  is_merged INTEGER NOT NULL CHECK (is_merged IN (0,1)), author_login TEXT NOT NULL REFERENCES github_account,
  merged_by_login TEXT REFERENCES github_account,
  PRIMARY KEY (repository_id, pr_number), CHECK (size = additions + deletions),
  CHECK (is_merged = (merged_at IS NOT NULL)), CHECK (merged_at IS NULL OR merged_at >= created_at));
CREATE TABLE pr_reviewer (repository_id INTEGER NOT NULL, pr_number INTEGER NOT NULL, login TEXT NOT NULL REFERENCES github_account,
  PRIMARY KEY (repository_id, pr_number, login), FOREIGN KEY (repository_id, pr_number) REFERENCES pull_request);
CREATE TABLE pr_co_author (repository_id INTEGER NOT NULL, pr_number INTEGER NOT NULL, seq INTEGER NOT NULL, raw_value TEXT NOT NULL,
  PRIMARY KEY (repository_id, pr_number, seq), FOREIGN KEY (repository_id, pr_number) REFERENCES pull_request);
CREATE TABLE pr_work_item (repository_id INTEGER NOT NULL, pr_number INTEGER NOT NULL, work_item_id INTEGER NOT NULL REFERENCES work_item,
  PRIMARY KEY (repository_id, pr_number, work_item_id), FOREIGN KEY (repository_id, pr_number) REFERENCES pull_request);
CREATE TABLE commit_repo_sprint (sprint_id INTEGER NOT NULL REFERENCES sprint, repository_id INTEGER NOT NULL REFERENCES repository,
  commits INTEGER NOT NULL CHECK (commits >= 0), additions INTEGER NOT NULL CHECK (additions >= 0),
  deletions INTEGER NOT NULL CHECK (deletions >= 0), PRIMARY KEY (sprint_id, repository_id));
CREATE TABLE commit_author_sprint (sprint_id INTEGER NOT NULL REFERENCES sprint, login TEXT NOT NULL REFERENCES github_account,
  commits INTEGER NOT NULL CHECK (commits >= 0), additions INTEGER NOT NULL CHECK (additions >= 0),
  deletions INTEGER NOT NULL CHECK (deletions >= 0), PRIMARY KEY (sprint_id, login));
CREATE TABLE merged_pr_activity (sprint_id INTEGER NOT NULL REFERENCES sprint, repository_id INTEGER NOT NULL REFERENCES repository,
  pr_number INTEGER NOT NULL, merged_day TEXT NOT NULL, title TEXT NOT NULL, author_login TEXT NOT NULL REFERENCES github_account,
  additions INTEGER NOT NULL, deletions INTEGER NOT NULL, PRIMARY KEY (repository_id, pr_number));

-- Copilot
CREATE TABLE copilot_token_daily (usage_date TEXT NOT NULL, login TEXT NOT NULL REFERENCES github_account, developer_raw TEXT NOT NULL,
  repository_id INTEGER REFERENCES repository, branch TEXT, tokens INTEGER NOT NULL CHECK (tokens >= 0),
  interactions INTEGER NOT NULL CHECK (interactions >= 0), lines_added INTEGER NOT NULL CHECK (lines_added >= 0),
  lines_deleted INTEGER NOT NULL CHECK (lines_deleted >= 0), source_row INTEGER NOT NULL);
CREATE UNIQUE INDEX ux_token ON copilot_token_daily (usage_date, developer_raw, ifnull(repository_id,0), ifnull(branch,''));
CREATE TABLE copilot_contribution_sprint (sprint_id INTEGER PRIMARY KEY REFERENCES sprint,
  lines_added_total INTEGER NOT NULL, lines_added_by_copilot INTEGER NOT NULL,
  contribution_pct REAL NOT NULL CHECK (contribution_pct BETWEEN 0 AND 100),
  CHECK (lines_added_by_copilot <= lines_added_total));
CREATE TABLE copilot_model_daily (usage_date TEXT NOT NULL, model TEXT NOT NULL, sprint_id INTEGER NOT NULL REFERENCES sprint,
  code_generations INTEGER NOT NULL CHECK (code_generations >= 0), interactions INTEGER NOT NULL CHECK (interactions >= 0),
  PRIMARY KEY (usage_date, model));
CREATE TABLE copilot_cost_sprint (sprint_id INTEGER NOT NULL REFERENCES sprint,
  dimension TEXT NOT NULL CHECK (dimension IN ('total','sku','team','org')), dimension_value TEXT NOT NULL,
  gross_usd REAL NOT NULL CHECK (gross_usd >= 0), discount_usd REAL NOT NULL CHECK (discount_usd >= 0),
  net_usd REAL NOT NULL CHECK (net_usd >= 0), quantity REAL NOT NULL CHECK (quantity >= 0),
  PRIMARY KEY (sprint_id, dimension, dimension_value), CHECK (abs(gross_usd - discount_usd - net_usd) < 0.01));
CREATE TABLE copilot_cost_daily (cost_date TEXT NOT NULL, team_label TEXT NOT NULL,
  gross_usd REAL NOT NULL CHECK (gross_usd >= 0), discount_usd REAL NOT NULL CHECK (discount_usd >= 0),
  net_usd REAL NOT NULL CHECK (net_usd >= 0), quantity REAL NOT NULL CHECK (quantity >= 0),
  PRIMARY KEY (cost_date, team_label), CHECK (abs(gross_usd - discount_usd - net_usd) < 0.01));

-- indexes
CREATE INDEX ix_wi_team_sprint ON work_item (team_id, current_sprint_id);
CREATE INDEX ix_wi_status ON work_item (status);
CREATE INDEX ix_wi_target ON work_item (target_date);
CREATE INDEX ix_wi_assignee ON work_item (assignee_id);
CREATE INDEX ix_wi_parent ON work_item (parent_source_id);
CREATE INDEX ix_event_team ON sprint_stability_event (team_id, sprint_id);
CREATE INDEX ix_flow_item ON flow_snapshot (work_item_id);
CREATE INDEX ix_pr_team_merged ON pull_request (team_id, merged_at);
CREATE INDEX ix_pr_author ON pull_request (author_login);
CREATE INDEX ix_activity_day ON merged_pr_activity (merged_day);
CREATE INDEX ix_token_login ON copilot_token_daily (login, usage_date);
```

## 7. Source-to-database column mapping

Profile is from the full data. `ALM` and `Project` are constant in most sheets; they are stored only where listed (`work_item.alm`, team-level project).

### Project Data — 1670 rows, 35 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | work_item.alm | text | 0 | 1 |
| `Project` | Project | team.project_id (via Team-Org Map) | text | 0 | 1 |
| `Team Name` | Owning team | work_item.team_id | text | 0 | 23 |
| `Original Sprint` | Sprint first planned | work_item.original_sprint_id | text | 597 | 9 |
| `Current Sprint` | Sprint now assigned | work_item.current_sprint_id | text | 0 | 6 |
| `ID` | Unique work item ID | work_item.work_item_id | int | 0 | 1670 |
| `Issue Type` | Work item type | work_item.issue_type | text | 0 | 6 |
| `Assignee` | Owner | work_item.assignee_id | text | 104 | 115 |
| `Title` | Summary | work_item.title | text | 0 | 1626 |
| `SP` | Story points | work_item.story_points | int/real | 725 | 20 |
| `Original Estimate(Hrs)` | Estimate | work_item.original_estimate_hrs | int/real | 1568 | 16 |
| `Remaining work(Hrs)` | Hours left | work_item.remaining_work_hrs | int | 1651 | 8 |
| `Status` | Workflow state | work_item.status | text | 0 | 8 |
| `Predecessor` | Items before | work_item_link | text | 1657 | 10 |
| `Successor` | Items after | work_item_link | text | 1659 | 11 |
| `Completed Date` | Completion time | work_item.completed_at | text | 637 | 1033 |
| `Parent` | Parent item | work_item.parent_source_id | text | 638 | 365 |
| `Area` | ADO area path | work_item.area_path | text | 0 | 30 |
| `Milestone` | Milestone (empty) | work_item.milestone | empty | 1670 | 0 |
| `Value Area` | Business or Technical | work_item.value_area | text | 418 | 2 |
| `Start Date` | Planned start | work_item.start_date | text | 1592 | 27 |
| `Target Date` | Due date | work_item.target_date | text | 1171 | 120 |
| `Effort` | Size of Epic/Feature | work_item.effort | int | 1545 | 23 |
| `Description Present` | Has description | work_item.has_description | text | 0 | 2 |
| `acceptance criteria present` | Has acceptance criteria | work_item.has_acceptance_criteria | text | 0 | 2 |
| `child work items present` | Has children | work_item.has_child_items | text | 0 | 2 |
| `Created Date` | Created | work_item.created_at | text | 0 | 1306 |
| `Activated Date` | Activated | work_item.activated_at | text | 451 | 1219 |
| `Release` | Release label | work_item.release_label | text | 1661 | 5 |
| `Severity` | Bug severity | work_item.severity | text | 1591 | 3 |
| `Tested By` | Tester | work_item.tested_by | text | 0 | 1 |
| `State Changed` | Last state change | work_item.state_changed_at | text | 0 | 1566 |
| `Completed Work(Hrs)` | Hours done | work_item.completed_work_hrs | int/real | 1601 | 17 |
| `SDLC Phase` | Lifecycle phase | work_item.sdlc_phase | text | 1628 | 5 |
| `Related` | Related items | work_item_link | text | 1594 | 70 |

### Sprint Dates — 130 rows, 6 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | (constant) | text | 0 | 1 |
| `Project` | Project | (constant) | text | 0 | 1 |
| `Team` | Team | team_id | text | 0 | 33 |
| `Sprint Name` | Sprint | sprint_id | text | 0 | 4 |
| `Sprint Start` | First day | sprint.start_date | text | 0 | 4 |
| `Sprint End` | Last day | sprint.end_date | text | 0 | 4 |

### Team-Org Map — 35 rows, 3 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Project` | Project | project.name | text | 0 | 2 |
| `Team Name` | Team | team.name | text | 0 | 35 |
| `Organization` | GitHub organization | organization.name | text | 0 | 2 |

### Role_Definitions — 13 rows, 3 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Role_ID` | Role key | role.role_id | text | 0 | 13 |
| `Display_Name` | Label | role.display_name | text | 0 | 13 |
| `Description` | Focus | role.description | text | 1 | 12 |

### Persona-Metrics — 180 rows, 14 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Section` | Dashboard section | metric.section | text | 0 | 56 |
| `Metric` | Metric name | metric.name | text | 0 | 180 |
| `Definition` | Meaning | metric.definition | text | 0 | 180 |
| `Source` | Data source | metric.data_source | text | 0 | 52 |
| `Status` | Existing, Live or New | metric.status | text | 0 | 4 |
| `CXO` | Priority for this role | metric_role_priority.priority | text | 32 | 5 |
| `Business Leader` | Priority for this role | metric_role_priority.priority | text | 47 | 7 |
| `Product Manager` | Priority for this role | metric_role_priority.priority | text | 53 | 7 |
| `Product Owner` | Priority for this role | metric_role_priority.priority | text | 51 | 7 |
| `DevOps` | Priority for this role | metric_role_priority.priority | text | 66 | 7 |
| `Scrum Master` | Priority for this role | metric_role_priority.priority | text | 41 | 7 |
| `Program Manager` | Priority for this role | metric_role_priority.priority | text | 22 | 7 |
| `Agile Team` | Priority for this role | metric_role_priority.priority | text | 31 | 7 |
| `Rationale / Decision it drives` | Why it matters | metric.rationale | text | 0 | 180 |

### Process Adherence — 970 rows, 9 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | (constant) | text | 0 | 1 |
| `Project` | Project | (constant) | text | 0 | 1 |
| `Team` | Team | team_id | text | 0 | 33 |
| `Sprint` | Sprint | sprint_id | text | 0 | 3 |
| `Parameter` | Rule checked | parameter | text | 0 | 10 |
| `Violation Count` | Items failing | violation_count | int | 0 | 42 |
| `Total Applicable` | Items checked | total_applicable | int | 0 | 47 |
| `Violation %` | Failure rate | violation_pct | int/real | 0 | 103 |
| `Violating Items JSON` | Failing items | process_violation.work_item_id | text | 0 | 218 |

### Committed_Points — 101 rows, 7 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | (constant) | text | 0 | 1 |
| `Project` | Project | (constant) | text | 0 | 1 |
| `Team` | Team | team_id | text | 0 | 35 |
| `Sprint Name` | Sprint | sprint_id | text | 0 | 3 |
| `Committed Points` | Committed SP | committed_points | int/real | 0 | 40 |
| `Completed Points` | Completed SP | completed_points | int/real | 0 | 35 |
| `Capacity Points` | Capacity | capacity_points | int/real | 0 | 28 |

### Sprint_Stability — 101 rows, 7 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | (constant) | text | 0 | 1 |
| `Project` | Project | (constant) | text | 0 | 1 |
| `Team` | Team | team_id | text | 0 | 35 |
| `Sprint Name` | Sprint | sprint_id | text | 0 | 3 |
| `Day1 Committed SP` | Day-one commitment | (validate = committed_points) | int/real | 0 | 40 |
| `Abs Delta SP` | Total scope change | abs_delta_sp | int/real | 0 | 22 |
| `Stability %` | Scope stability | stability_pct | int/real | 0 | 26 |

### Sprint_Stability_Events — 233 rows, 15 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | (constant) | text | 0 | 1 |
| `Project` | Project | (constant) | text | 0 | 1 |
| `Team` | Team | team_id | text | 0 | 22 |
| `Sprint Name` | Sprint | sprint_id | text | 0 | 3 |
| `Day Index` | Working day of sprint | day_index | int | 0 | 9 |
| `Event Date` | When | event_date, event_at | text | 0 | 61 |
| `Event Type` | added, modified, removed | event_type | text | 0 | 3 |
| `Item ID` | Work item | work_item_source_id | text | 0 | 209 |
| `Item Type` | Type | item_type | text | 0 | 2 |
| `Title` | Title then | title | text | 0 | 209 |
| `Old SP` | Before | old_sp | int/real | 0 | 8 |
| `New SP` | After | new_sp | int/real | 0 | 15 |
| `Abs Delta SP` | Size of change | abs_delta_sp | int/real | 0 | 13 |
| `Change %` | Relative change | change_pct | int/real | 0 | 9 |
| `Changed By` | Who | changed_by_id | text | 0 | 39 |

### Burndown_Data — 572 rows, 7 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ALM` | Source system | (constant) | text | 0 | 1 |
| `Project` | Project | (constant) | text | 0 | 1 |
| `Team` | Team | team_id | text | 0 | 25 |
| `Sprint` | Sprint | sprint_id | text | 0 | 3 |
| `Day` | Date | burn_date | text | 0 | 26 |
| `SP Remaining` | Points left | sp_remaining | int/real | 0 | 79 |
| `Hours Remaining` | Hours left | hours_remaining | int | 0 | 15 |

### Backlog Data — 38 rows, 15 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Project` | Project | (validate with team) | text | 0 | 2 |
| `Team` | Team | team_id | text | 0 | 38 |
| `Business SP` | Business SP | business_sp | int/real | 0 | 36 |
| `Business %` | Business % | business_pct | int | 0 | 21 |
| `Technical SP` | Technical SP | technical_sp | int/real | 0 | 22 |
| `Technical %` | Technical % | technical_pct | int | 0 | 20 |
| `Total SP` | Total SP | total_sp | int/real | 0 | 36 |
| `Completed SP` | Completed SP | completed_sp | int/real | 0 | 33 |
| `Remain SP` | Remain SP | remaining_sp | int/real | 0 | 25 |
| `Refined SP` | Refined SP | refined_sp | int/real | 0 | 7 |
| `Pending Refinement SP` | Pending Refinement SP | pending_refinement_sp | int/real | 0 | 27 |
| `Avg Velocity` | Avg Velocity | avg_velocity | int/real | 0 | 23 |
| `Avg Size` | Avg Size | avg_size | int/real | 0 | 23 |
| `Tech Debt SP` | Tech Debt SP | tech_debt_sp | int/real | 0 | 7 |
| `Sprints Required` | Sprints Required | sprints_required | int/real/text | 0 | 20 |

### Delivery_Performance — 157 rows, 7 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Dataset` | Chart dataset | dataset | text | 0 | 5 |
| `Team` | Team | team_id | text | 0 | 45 |
| `Project` | Project | project_id | text | 0 | 3 |
| `Metric X` | X value | metric_x | int/real | 1 | 60 |
| `Metric Y` | Y value | metric_y | int/real | 1 | 50 |
| `Label X` | X meaning | label_x | text | 1 | 3 |
| `Label Y` | Y meaning | label_y | text | 1 | 4 |

### Tokens_Copilot — 1239 rows, 8 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Date` | Day | usage_date | text | 0 | 35 |
| `Developer` | GitHub login | developer_raw, login | text | 0 | 153 |
| `Tokens` | Token count (unit unclear) | tokens | int | 0 | 149 |
| `Interactions` | Interactions | interactions | int | 0 | 145 |
| `Lines added` | Lines added | lines_added | int | 0 | 66 |
| `Lines deleted` | Lines deleted | lines_deleted | int | 0 | 61 |
| `Repo` | Repository | repository_id | text | 1170 | 2 |
| `Branch` | Branch | branch | text | 1170 | 2 |

### Capacity_Prodify_Sprint 22–25 (same columns) — 593 rows, 10 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `Project` | Project | (constant) | text | 0 | 1 |
| `Board/Team Path` | Board path | (equals Team on all rows) | text | 0 | 35 |
| `Team` | Team | team_id | text | 0 | 35 |
| `Name` | Member or _TEAM_DAYS_OFF | person_id | text | 0 | 163 |
| `Days Off` | JSON date ranges | capacity_day_off, team_day_off | text | 507 | 43 |
| `Activity` | Discipline | activity | text | 221 | 6 |
| `Capacity/Day` | Hours per day (assumed) | capacity_per_day_hrs | int/real | 133 | 17 |
| `Team Days Off` | Unused | (empty, not stored) | empty | 593 | 0 |
| `Allocation %` | Allocation | allocation_pct | int | 129 | 1 |
| `Mgmt` | Management flag | is_mgmt | text | 0 | 1 |

### Flow_Prodify_Sprint 22–24 (same columns) — 1070 rows, 16 columns

| Source column | Description | Target | Source type | Nulls | Distinct |
|---|---|---|---|---:|---:|
| `ID` | Work item | work_item_id | int | 0 | 1030 |
| `Title` | Title then | title | text | 0 | 1005 |
| `Type` | Type | item_type | text | 0 | 2 |
| `Team` | Board team | board_team_id | text | 0 | 27 |
| `Assignee` | Owner then | assignee_id | text | 42 | 110 |
| `Current State` | State at snapshot | state | text | 0 | 7 |
| `New_hrs` | Hours in New | new_hrs | int/real | 0 | 575 |
| `Refined_hrs` | Hours in Refined | refined_hrs | int/real | 0 | 34 |
| `Active_hrs` | Hours in Active | active_hrs | int/real | 0 | 410 |
| `Resolved_hrs` | Hours in Resolved | resolved_hrs | int/real | 0 | 46 |
| `Reopened_hrs` | Hours in Reopened | reopened_hrs | int/real | 0 | 3 |
| `Testing_hrs` | Hours in Testing | testing_hrs | int/real | 0 | 95 |
| `Closed_hrs` | Hours in Closed | closed_hrs | int/real | 0 | 318 |
| `Total_Cycle_Time_hrs` | Sum of state hours | total_cycle_time_hrs | int/real | 0 | 544 |
| `Sprint` | Sprint | sprint_id | text | 0 | 3 |
| `State_Dates_JSON` | State history | flow_state_interval | text | 0 | 880 |

### JSON field mapping

| Source path | Target |
|---|---|
| `prs[].team` / `repo` / `number` | `pull_request.team_id` / `repository_id` / `pr_number` |
| `prs[].author`, `merged_by` | `author_login`, `merged_by_login` |
| `prs[].reviewers[]` / `co_authors[]` / `work_item_ids[]` | `pr_reviewer.login` / `pr_co_author.raw_value` / `pr_work_item.work_item_id` |
| `prs[]` all other fields | column of the same name in `pull_request` |
| `sprints[].by_repo[]` `repo, commits, additions, deletions, org` | `commit_repo_sprint`, `repository.organization_id` |
| `sprints[].by_author[]` | `commit_author_sprint` (`author` → `login`) |
| `sprints[].merged_pr_activity[]` | `merged_pr_activity` (`day` → `merged_day`) |
| `copilot_code_contribution_by_sprint[]` | `copilot_contribution_sprint` (`copilot_contribution_pct` → `contribution_pct`) |
| `models_by_day[]` | `copilot_model_daily` (`date` → `usage_date`) |
| `by_sprint*` cost objects | `copilot_cost_sprint` |
| `by_team_by_date.{team}.{date}` | `copilot_cost_daily` |

## 8. Insertion procedure

### 8.1 Safety and idempotency

- **Duplicate imports:** full refresh. Build `prodify.db.tmp` from empty, validate, then atomically replace `prodify.db`. Re-running the same inputs gives the same data; nothing is appended or upserted. Do not use `INSERT OR IGNORE` or `OR REPLACE`, which hide conflicts.
- Set `PRAGMA foreign_keys = ON` on every connection, before `BEGIN` (it is ignored inside a transaction).
- Load everything in **one transaction**. On any exception `ROLLBACK`, delete the temp file, keep the old database, exit non-zero.
- Use parameterised `executemany` per table. When using `executescript` for the schema, run it before `BEGIN`.
- Assign surrogate IDs deterministically (sorted natural values).

### 8.2 Error logging

- Fatal errors (missing file, sheet or column; parse failure; constraint violation; failed validation) go to `etl_errors.log` with file, sheet, row, raw record and exception. A log file is needed because rollback also removes database rows.
- Accepted anomalies go to `etl_issue` with severity `warning` or `info`. Suggested `rule_code` values are the Q-numbers in section 3.
- Fill `etl_load_run` and `etl_source_file` (SHA-256) for each successful build.

### 8.3 Insertion order

1. `etl_load_run`, `etl_source_file`
2. `organization`, `project`, `team` (collect every team string from all sheets and JSON first)
3. `sprint` (15, 18–25), `team_sprint`
4. `person`, `repository`, `github_account` (collect from all sources first)
5. `role`, `metric`, `metric_role_priority`
6. `work_item`, `work_item_link`
7. `team_sprint_metric`, `sprint_stability_event`, `burndown`
8. `process_adherence`, `process_violation`
9. `backlog_snapshot`, `delivery_performance`
10. `capacity`, `capacity_day_off`, `team_day_off`
11. `flow_snapshot`, `flow_state_interval`
12. `team_repository`, `pull_request` and its three child tables
13. `commit_repo_sprint`, `commit_author_sprint`, `merged_pr_activity`
14. Copilot tables
15. `etl_issue`, set run status, commit

## 9. Special transformation rules

| Target | Rule |
|---|---|
| `team` | `METROLINK` → `MetroLink`. Project and organization come only from `Team-Org Map`. |
| `sprint` | Dates from `Sprint Dates` (identical across teams; assert this). 15 and 18–21 have NULL dates. |
| `person` | From Assignee, capacity Name (except `_TEAM_DAYS_OFF`), flow Assignee, event Changed By. |
| `github_account` | Lowercased logins from PR author, merged_by, reviewers, commit authors, activity authors, token Developer. `is_bot` = login contains `[bot]`. |
| `repository` | Strip `Northwind-Digital-Engineering-AI/`. Organization from `by_repo.org`, else NULL. |
| `work_item_link` | Split Predecessor, Successor, Related on commas; one row per ID. |
| `work_item.completed_at` | NULL unless supplied (present exactly for Closed/Done). |
| `capacity` | One row per team, sprint, person, activity. A person may have several activities. |
| `capacity_day_off` / `team_day_off` | Expand `Days Off` JSON; `_TEAM_DAYS_OFF` rows go to `team_day_off`; those with no value add nothing. |
| `flow_state_interval` | One row per element; `seq` = 1-based order within the state. |
| `delivery_performance.sprints_used` | The `_meta` value, copied to every row. |
| `metric_role_priority` | Columns CXO, Business Leader, Product Manager, Product Owner, DevOps, Scrum Master, Program Manager, Agile Team → role IDs CXO, BL, PM, PO, DEVOPS, SM, PGM, TEAM. Skip blanks. |

## 10. Post-insertion validation

### 10.1 Expected row counts

| Table | Rows | Source |
|---|---:|---|
| `organization` | 2 | Team-Org Map |
| `project` | 2 | Team-Org Map |
| `team` | 51 | all sources |
| `sprint` | 9 | 15, 18–25 |
| `team_sprint` | 130 | Sprint Dates |
| `person` | 187 | names |
| `github_account` | 159 | 156 human + 3 bots |
| `role` | 13 | Role_Definitions |
| `metric` | 180 | Persona-Metrics |
| `metric_role_priority` | 1097 | non-blank role cells |
| `work_item` | 1670 | Project Data |
| `work_item_link` | 187 | 20 + 20 + 147 |
| `team_sprint_metric` | 101 | Committed_Points + Stability |
| `sprint_stability_event` | 233 | Events |
| `burndown` | 572 | Burndown_Data |
| `process_adherence` | 970 | Process Adherence |
| `process_violation` | 2899 | item JSON |
| `backlog_snapshot` | 38 | Backlog Data |
| `delivery_performance` | 156 | 157 rows minus _meta |
| `capacity` | 460 | 140 + 140 + 128 + 52 members |
| `capacity_day_off` | 88 | member intervals |
| `team_day_off` | 8 | team intervals |
| `flow_snapshot` | 1070 | 415 + 331 + 324 |
| `flow_state_interval` | 2611 | 1119 + 900 + 592 |
| `repository` | 25 | all sources |
| `team_repository` | 7 | team_repos |
| `pull_request` | 99 | PR file |
| `pr_reviewer` | 243 | arrays |
| `pr_co_author` | 116 | arrays |
| `pr_work_item` | 7 | arrays |
| `commit_repo_sprint` | 35 | by_repo |
| `commit_author_sprint` | 53 | by_author |
| `merged_pr_activity` | 185 | activity |
| `copilot_token_daily` | 1239 | Tokens_Copilot |
| `copilot_contribution_sprint` | 3 | usage |
| `copilot_model_daily` | 267 | usage |
| `copilot_cost_sprint` | 33 | 3 + 12 + 9 + 9 |
| `copilot_cost_daily` | 108 | 36 days x 3 labels |

Capacity reconciliation: 593 source rows = 460 member rows + 133 `_TEAM_DAYS_OFF` rows.

### 10.2 Required checks in `validate.py`

1. Every table count equals the table above (only for this data version; compare file hashes first).
2. Every source key exists in the database and no extra keys exist.
3. Field-by-field comparison of all rows against source after applying the section 4 rules.
4. Column sums match for SP, hours, additions, deletions and USD (tolerance 0.01).
5. The SQL below gives the stated results.

```sql
-- 1. Integrity (first must return no rows, second must return 'ok')
PRAGMA foreign_key_check;
PRAGMA integrity_check;

-- 2. Net cost by sprint: expect 22=30529.61, 23=11633.99, 24=16941.00 from both sources
SELECT s.sprint_id, round(sum(d.net_usd),2) AS daily_sum,
  (SELECT round(net_usd,2) FROM copilot_cost_sprint t WHERE t.sprint_id=s.sprint_id AND t.dimension='total') AS stated
FROM copilot_cost_daily d JOIN sprint s ON d.cost_date BETWEEN s.start_date AND s.end_date GROUP BY s.sprint_id;

-- 3. Model usage per sprint (compare with models_by_sprint)
SELECT sprint_id, model, sum(code_generations), sum(interactions) FROM copilot_model_daily GROUP BY 1,2;

-- 4. Commit totals: expect 66/211888/30877, 71/2613891/32899, 48/60151/9376
SELECT sprint_id, sum(commits), sum(additions), sum(deletions) FROM commit_repo_sprint GROUP BY 1;

-- 5. Flow buckets must add up (expect 0)
SELECT count(*) FROM flow_snapshot WHERE abs(new_hrs+refined_hrs+active_hrs+resolved_hrs+reopened_hrs+testing_hrs+closed_hrs-total_cycle_time_hrs) > 0.1;

-- 6. Violation detail must match the stated count (expect 0 rows)
SELECT a.adherence_id FROM process_adherence a LEFT JOIN process_violation v USING (adherence_id)
GROUP BY a.adherence_id HAVING count(v.work_item_id) <> a.violation_count;

-- 7. References that point outside the extract: expect 207 and 3
SELECT count(*) FROM work_item w WHERE parent_source_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM work_item p WHERE p.work_item_id = w.parent_source_id);
SELECT count(*) FROM sprint_stability_event e
  WHERE NOT EXISTS (SELECT 1 FROM work_item w WHERE w.work_item_id = e.work_item_source_id);

-- 8. Sample: open items due in Sprint 24 window, by team
SELECT t.name, count(*) FROM work_item w JOIN team t USING (team_id)
WHERE w.status NOT IN ('Closed','Done','Removed') AND w.target_date BETWEEN '2026-12-16' AND '2026-12-29'
GROUP BY t.name ORDER BY 2 DESC;

-- 9. Sample: committed vs completed
SELECT t.name, m.sprint_id, m.committed_points, m.completed_points FROM team_sprint_metric m JOIN team t USING (team_id)
ORDER BY m.sprint_id, t.name;

-- 10. Sample: PR throughput and cycle time
SELECT t.name, count(*) AS prs, sum(is_merged) AS merged, round(avg(cycle_time_hrs),1) AS avg_cycle_hrs
FROM pull_request p JOIN team t USING (team_id) GROUP BY t.name;
```

### 10.3 Tests

Cover: team alias, sprint and date parsing, login lowercasing, `N/A`/`none`/empty → NULL, JSON flattening, rollback leaves the old database untouched, a second run gives identical counts, and a corrupted input fails with a clear log entry.

## 11. Open questions

These do not block loading. The defaults above apply until answered.

1. Should editions follow sprints (README) or one-week windows (case study)?
2. Should the 16 unmapped teams be assigned a project and organization? Is there a newer Team-Org Map?
3. Should board teams such as BrightPath or ZenFlow roll up to their parent team in reports?
4. Are Flow and naive event times in UTC?
5. What is the unit of `Tokens`, and the definition of `human_pickup_time_hrs`?
6. Which role is the newspaper for? (Not needed for the database.)

## 12. Definition of done

- One command builds `prodify.db` from the raw folder.
- `foreign_key_check` is empty, `integrity_check` is `ok`, all section 10 checks pass.
- Anomalies are recorded in `etl_issue`; nothing is silently dropped or altered.
- No views in the database.

## Source file fingerprints (SHA-256, first 16 characters)

| File | Hash |
|---|---|
| `Project_data.xlsx` | `b4cd0b58a0f1a8bd` |
| `github_pull_requests.json` | `51f622787bd87120` |
| `github_commits_by_sprint.json` | `760ed8c2a5e9b05c` |
| `copilot_usage.json` | `fb3ab70b7a706c48` |
| `copilot_cost.json` | `2d83d3807cef1b45` |
