# Role newspaper dashboard

The dashboard uses one `NewspaperPage`, `MetricCard`, `ChartCard`, comparison panel and evidence drawer. ChartCard renders grouped, vertical, horizontal, line, scatter, histogram, donut, stacked, and timeline views; backlog cards also use progress bars. `frontend/src/config/dashboard.js` selects primary metrics and charts by authenticated role and holds plain-language definitions. The backend remains authoritative for dates, values, comparisons and source references.

| Role | Weekly measures | Weekly charts | Sprint measures | Snapshot |
|---|---|---|---|---|
| DevOps | PR counts, cycle, size, rework, pickup, review, Copilot tokens and daily/model series | PR activity comparison, PR cycle distribution, size versus rework, slowest PRs, daily tokens, model interactions | Commits, added/deleted lines, Copilot contribution; repository activity | None mapped |
| CXO | Completed items/points/bugs, Copilot spending and change | Work types, daily completions, daily spending, team delivery | Commitment, completion, achievement | Backlog, delivery performance |
| Product Manager | Features, stories, bugs, late features, targets | Work types, daily completions, feature timing, upcoming targets | Planned sprint points | Backlog |
| Scrum Master | Completed items/points/bugs, delivery by type, stability, observed burndown change, targets | Work types, daily completions, merged PRs, upcoming targets | Completed points, capacity, process adherence, commitment/completion, process violations | Backlog |
| Agile Team | Assigned completions, bugs, stories, tasks, PR counts, assigned targets | Work types, daily completions, merged PRs, upcoming targets | Commitment, completion, capacity | Backlog |

All existing supported measures remain available through the expandable metric section. The weekly periods are rolling seven-day windows ending at the selected `as_of` date. Next Week uses recorded target dates and as-of completion eligibility. Sprint values and latest snapshots retain their separate periods. The default sprint is selected from recorded sprint dates; the selector lists sprints with known start and end dates. Sprints without dates remain accessible through the existing `/api/v1/sprints/{id}` endpoint but cannot be meaningfully positioned in the date selector.

## API additions

- `GET /api/v1/newspaper?include_sources=false` retains the old response shape and adds `story`, `comparison`, `charts` and `attention_groups` to each edition. The opt-out avoids sending full metric evidence lists to the dashboard; the default retains the previous API contract.
- `GET /api/v1/sprints` lists recorded, dated sprint identifiers. Existing sprint responses add a `charts` array.
- `GET /api/v1/evidence` pages metric, chart-point and attention evidence. It accepts `page_size` 10, 25 or 50 and returns a stable source order, total count, human-readable record label and calculation summary where supported.
- `GET /api/v1/newspaper/export` accepts optional `edition` and `sprint_id` and includes selected weekly, whole-sprint and latest-snapshot summaries in HTML.

All endpoints use the existing cookie session and `scoped_team` authorization. Source lookup still applies record-level scope checks. Connections remain read-only.

## Attention thresholds

`src/api/dashboard_reporting.py` centralizes DevOps indicators: merged PR rework rate at least 50%, merged PR cycle time greater than 24 hours, and an open PR created at least three days before the extract as-of date. Other roles use the existing overdue work rule: an open work item whose recorded target date is before the extract date. Product Manager restricts this to features; Agile Team restricts it to assigned work. These are investigation indicators, not confirmed delivery failures. Attention is shown only for the current extract week.

## Data limits

No deployment or incident events exist for DORA measures. Copilot token, model and spending data are dataset-wide; their source attribution is incomplete. Repository sprint commits are whole-sprint totals. Backlog and delivery-performance records are latest snapshots without historical change. The source does not supply historical target/assignment versions, so Next Week uses the latest values for those fields. Some team accounts have no metrics for a particular period; the UI shows an empty state.
