export const roleDashboardConfig = {
  DEVOPS: { label: 'DevOps', primary: ['prs_created', 'prs_merged', 'pr_cycle', 'pr_rework', 'tokens'], weeklyCharts: ['pr_activity_comparison', 'cycle_distribution', 'size_rework', 'slowest_prs', 'tokens_daily', 'model_interactions'], sprintCharts: ['repository_activity'], icon: '◈' },
  CXO: { label: 'CXO', primary: ['completed_count', 'completed_points', 'bugs', 'spending', 'spending_change'], weeklyCharts: ['work_types', 'daily_delivery', 'daily_spend', 'team_delivery'], sprintCharts: ['sprint_progress'], icon: '▥' },
  PM: { label: 'Product Manager', primary: ['features', 'stories', 'bugs', 'late_features', 'upcoming_targeted'], weeklyCharts: ['work_types', 'daily_delivery', 'feature_timeliness'], sprintCharts: [], icon: '▤' },
  SM: { label: 'Scrum Master', primary: ['completed_count', 'completed_points', 'bugs', 'delivery_by_type', 'stability_events'], weeklyCharts: ['work_types', 'daily_delivery', 'daily_prs'], sprintCharts: ['sprint_progress', 'process_adherence'], icon: '◇' },
  TEAM: { label: 'Agile Team', primary: ['assigned_completed', 'bugs', 'stories', 'tasks', 'prs_created'], weeklyCharts: ['work_types', 'daily_delivery', 'daily_prs'], sprintCharts: ['sprint_progress'], icon: '⌘' },
}

// Descriptions follow the reporting functions in src/reporting. Rates are percentage-point comparisons.
export const metricDefinitions = {
  prs_created: { definition: 'Pull requests created during the selected week.', method: 'Count PR creation dates in the seven-day window.', why: 'Shows incoming engineering work.', direction: 'neutral' },
  prs_merged: { definition: 'Pull requests merged during the selected week.', method: 'Count PR merge dates in the seven-day window.', why: 'Shows completed PR flow.', direction: 'neutral' },
  pr_cycle: { definition: 'Average cycle time for merged pull requests with a recorded duration.', method: 'Add eligible PR cycle hours and divide by the number of eligible merged PRs.', why: 'Longer durations can indicate a flow bottleneck.', direction: 'lower' },
  pr_rework: { definition: 'Average recorded rework rate among merged pull requests.', method: 'Average the PR rework fractions, then multiply by 100.', why: 'Higher rework may merit investigation.', direction: 'lower', rate: true },
  pr_size: { definition: 'Average changed lines in merged pull requests.', method: 'Average additions plus deletions for merged PRs.', why: 'Large PRs can be harder to review.', direction: 'neutral' },
  pr_pickup: { definition: 'Average time to first review for PRs reaching first review this week.', method: 'Average recorded pickup hours for eligible PRs.', why: 'Shows review responsiveness.', direction: 'lower' },
  pr_review: { definition: 'Average review time for PRs approved this week.', method: 'Average recorded review hours for eligible PRs.', why: 'Shows time spent in review.', direction: 'lower' },
  tokens: { definition: 'Copilot tokens recorded in the selected week across the dataset.', method: 'Sum daily token records by usage date.', why: 'Shows usage volume; team attribution is incomplete.', direction: 'neutral' },
  spending: { definition: 'Dataset-wide net Copilot spending in the selected week.', method: 'Sum daily net spending records.', why: 'Shows recorded spend.', direction: 'lower' },
  spending_change: { definition: 'Change in net Copilot spending from the preceding week.', method: 'Subtract the preceding week total from the selected week total.', why: 'Highlights changes in spend.', direction: 'neutral' },
  completed_count: { definition: 'Work items completed during the selected week.', method: 'Count Done or Closed items by completion date.', why: 'Shows recorded delivery.', direction: 'neutral' },
  assigned_completed: { definition: 'Assigned work items completed by this team during the selected week.', method: 'Count completed items with an assignee.', why: 'Shows recorded team delivery.', direction: 'neutral' },
  completed_points: { definition: 'Story points on completed work items.', method: 'Sum points on eligible completed items with recorded points.', why: 'Shows size of recorded delivery.', direction: 'neutral' },
  bugs: { definition: 'Bugs completed in the selected week.', method: 'Count completed Bug items by completion date.', why: 'Shows bug resolution.', direction: 'neutral' },
  stories: { definition: 'User stories completed in the selected week.', method: 'Count completed User Story items by completion date.', why: 'Shows story delivery.', direction: 'neutral' },
  tasks: { definition: 'Tasks completed in the selected week.', method: 'Count completed Task items by completion date.', why: 'Shows task delivery.', direction: 'neutral' },
  features: { definition: 'Features completed in the selected week.', method: 'Count completed Feature items by completion date.', why: 'Shows feature delivery.', direction: 'neutral' },
  late_features: { definition: 'Completed features with a completion date after their target date.', method: 'Count eligible features with both dates where completion was later than target.', why: 'Indicates schedule risk.', direction: 'lower' },
  upcoming_targeted: { definition: 'Recorded work targeted for this period and not complete as of the selected date.', method: 'Count eligible target dates using the latest target and assignment fields.', why: 'Shows upcoming commitments.', direction: 'neutral', planned: true },
  upcoming_assigned: { definition: 'Assigned work targeted for this period and not complete as of the selected date.', method: 'Count eligible assigned items using latest target fields.', why: 'Shows upcoming assigned commitments.', direction: 'neutral', planned: true },
  committed_points: { definition: 'Story points committed for the selected sprint.', method: 'Sum team sprint commitments.', why: 'Shows the sprint plan.', direction: 'neutral' },
  capacity: { definition: 'Recorded sprint capacity in story points.', method: 'Sum team sprint capacity points.', why: 'Adds context for the sprint plan.', direction: 'neutral' },
  achievement: { definition: 'Sprint completed points as a percentage of committed points.', method: 'Divide completed by committed points and multiply by 100.', why: 'Shows progress against commitment.', direction: 'neutral', rate: true },
  commits: { definition: 'Repository commits in the selected sprint.', method: 'Sum recorded repository sprint commits.', why: 'Shows engineering activity.', direction: 'neutral' },
  additions: { definition: 'Lines added across repositories in the selected sprint.', method: 'Sum repository sprint additions.', why: 'Shows code change volume.', direction: 'neutral' },
  deletions: { definition: 'Lines deleted across repositories in the selected sprint.', method: 'Sum repository sprint deletions.', why: 'Shows code change volume.', direction: 'neutral' },
  copilot_contribution: { definition: 'Recorded percentage of sprint added lines attributed to Copilot.', method: 'Use the source contribution percentage for this sprint.', why: 'Shows code contribution context.', direction: 'neutral', rate: true },
  backlog: { definition: 'Latest recorded backlog snapshot.', method: 'Read the latest snapshot by team; this is not a weekly total.', why: 'Shows remaining and refinement status.', direction: 'neutral' },
  delivery_by_type: { definition: 'Completed work items grouped by issue type during the selected week.', method: 'Count completed items in each recorded issue type.', why: 'Shows the mix of team delivery.', direction: 'neutral' },
  stability_events: { definition: 'Recorded sprint stability events dated in the selected week.', method: 'Group dated stability events by event type and sum their absolute point changes.', why: 'Shows changes to sprint scope.', direction: 'neutral' },
  burndown_change: { definition: 'Observed change in remaining story points between recorded burndown observations.', method: 'For each sprint with at least two observations, subtract the first remaining points from the last.', why: 'Shows recorded movement, not a complete burndown trend.', direction: 'neutral' },
  tokens_by_day: { definition: 'Dataset-wide Copilot tokens grouped by usage date.', method: 'Sum recorded token rows for each day in the selected week.', why: 'Shows the timing of usage.', direction: 'neutral' },
  models_by_day: { definition: 'Dataset-wide model interactions and code generations by usage date and model.', method: 'Sum recorded model rows by date and model.', why: 'Shows usage mix.', direction: 'neutral' },
  process_adherence: { definition: 'Recorded process-adherence parameters for the selected team and sprint.', method: 'Display source violation counts, applicable counts and recorded percentages by parameter.', why: 'Highlights process checks for review.', direction: 'neutral' },
  delivery_performance: { definition: 'Latest recorded delivery-performance observations by dataset and team.', method: 'Display the latest snapshot rows without combining differently labeled axes.', why: 'Provides delivery context where source labels are available.', direction: 'neutral' },
}

const sprintDefinitions = {
  completed_points: { definition: 'Sprint-reported completed points across the authorized teams.', method: 'Sum completed points in the selected sprint records.', why: 'Shows whole-sprint delivery.', direction: 'neutral' },
  committed_points: { definition: 'Sprint-reported committed points across the authorized teams.', method: 'Sum committed points in the selected sprint records.', why: 'Shows the whole-sprint plan.', direction: 'neutral' },
  capacity: { definition: 'Sprint-reported capacity points across the authorized teams.', method: 'Sum capacity points in the selected sprint records.', why: 'Provides planning context.', direction: 'neutral' },
  achievement: { definition: 'Completed sprint points as a percentage of committed sprint points.', method: 'Divide the sum of completed points by the sum of committed points and multiply by 100.', why: 'Shows achievement against commitment.', direction: 'neutral', rate: true },
}

export function metricInfo(id, section = 'weekly') { return (section === 'sprint' ? sprintDefinitions[id] : null) || metricDefinitions[id] || { definition: 'Recorded metric for the selected reporting period.', method: 'See source evidence for the reporting rule.', why: 'Adds reporting context.', direction: 'neutral' } }
