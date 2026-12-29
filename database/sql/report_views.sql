-- Reporting facts retain their source grain. Reporting periods are applied by the reader.
CREATE VIEW IF NOT EXISTS report_completed_item AS
SELECT work_item_id, team_id, assignee_id, issue_type, story_points,
       target_date, date(completed_at) AS event_date, completed_at, source_row
FROM work_item
WHERE status IN ('Done', 'Closed') AND completed_at IS NOT NULL;

CREATE VIEW IF NOT EXISTS report_pr_created AS
SELECT repository_id, pr_number, team_id, date(created_at) AS event_date,
       created_at, source_branch, author_login
FROM pull_request;

CREATE VIEW IF NOT EXISTS report_pr_merged AS
SELECT repository_id, pr_number, team_id, date(merged_at) AS event_date,
       merged_at, cycle_time_hrs, size, rework_rate, rework_commits, total_commits
FROM pull_request WHERE merged_at IS NOT NULL;

CREATE VIEW IF NOT EXISTS report_team_sprint AS
SELECT m.team_id, m.sprint_id, s.start_date, s.end_date,
       m.committed_points, m.completed_points, m.capacity_points,
       CASE WHEN m.committed_points > 0
            THEN 100.0 * m.completed_points / m.committed_points END AS achievement_pct,
       m.committed_source_row, m.stability_source_row
FROM team_sprint_metric m JOIN sprint s USING (sprint_id);

CREATE VIEW IF NOT EXISTS report_backlog_latest AS
SELECT b.*, r.as_of_date
FROM backlog_snapshot b CROSS JOIN etl_load_run r WHERE r.status = 'success';

CREATE VIEW IF NOT EXISTS report_delivery_latest AS
SELECT d.*, r.as_of_date
FROM delivery_performance d CROSS JOIN etl_load_run r WHERE r.status = 'success';
