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
