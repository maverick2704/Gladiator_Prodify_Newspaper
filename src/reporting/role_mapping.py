"""Metric visibility and display labels, separate from calculations."""

ROLES = {"CXO": "CXO", "PM": "Product Manager", "DEVOPS": "DevOps",
         "SM": "Scrum Master", "TEAM": "Agile Team"}

# Ordered pairs preserve the API's existing metric order and role-specific names.
WEEKLY = {
    "CXO": (("completed_count", "Completed work items"),
            ("completed_points", "Completed item story points"),
            ("bugs", "Bugs completed"),
            ("spending", "Copilot net spending"),
            ("spending_change", "Spending change from prior week"),
            ("upcoming_targeted", "Upcoming targeted work")),
    "PM": (("features", "Features completed"),
           ("stories", "User stories completed"),
           ("bugs", "Bugs completed"),
           ("late_features", "Features completed after target"),
           ("upcoming_targeted", "Upcoming targeted work")),
    "DEVOPS": (("prs_created", "PRs created"),
               ("prs_merged", "PRs merged"),
               ("pr_cycle", "PR cycle time"),
               ("pr_size", "Merged PR size"),
               ("pr_rework", "PR rework rate"),
               ("pr_pickup", "PR pickup time"),
               ("pr_review", "PR review time"),
               ("tokens", "Copilot tokens"),
               ("tokens_by_day", "Copilot tokens by day"),
               ("models_by_day", "Copilot model usage by day"),
               ("upcoming_targeted", "Upcoming targeted work")),
    "SM": (("completed_count", "Team work items completed"),
           ("completed_points", "Completed item story points"),
           ("bugs", "Bugs completed"),
           ("delivery_by_type", "Team delivery by type"),
           ("stability_events", "Dated stability events"),
           ("burndown_change", "Observed burndown change"),
           ("upcoming_targeted", "Upcoming targeted work")),
    "TEAM": (("assigned_completed", "Assigned work completed"),
             ("bugs", "Bugs completed"),
             ("stories", "User stories completed"),
             ("tasks", "Tasks completed"),
             ("prs_created", "PRs created"),
             ("prs_merged", "PRs merged"),
             ("upcoming_assigned", "Upcoming assigned work")),
}

PLANNED_WEEKLY = frozenset({"upcoming_targeted", "upcoming_assigned"})
CURRENT_PLANNED_ROLES = frozenset({"PM", "TEAM"})

SPRINT = {
    "CXO": (("committed_points", "Committed story points"),
            ("completed_points", "Sprint-reported completed points"),
            ("achievement", "Commitment achievement")),
    "PM": (("committed_points", "Planned sprint points"),
       ("completed_points", "Sprint-reported completed points"),
       ("achievement", "Commitment achievement")),
    "DEVOPS": (("commits", "Commits"), ("additions", "Lines added"),
               ("deletions", "Lines deleted"),
               ("copilot_contribution", "Copilot code contribution")),
    "SM": (("completed_points", "Sprint velocity"),
           ("capacity", "Sprint capacity"),
           ("process_adherence", "Process adherence violations")),
    "TEAM": (("committed_points", "Committed story points"),
             ("completed_points", "Sprint velocity"),
             ("capacity", "Sprint capacity")),
}

SNAPSHOTS = {
    "CXO": (("backlog", "Current backlog"),
            ("delivery_performance", "Current delivery performance")),
    "PM": (("backlog", "Current backlog"),),
    "DEVOPS": (),
    "SM": (("backlog", "Current backlog"),),
    "TEAM": (("backlog", "Current backlog"),
             ("work_in_progress", "Work in progress")),
}


def visible(metrics, calculated):
    """Return available cards in role order with their role-specific display names."""
    result = []
    for key, name in metrics:
        metric = calculated.get(key)
        if metric is not None:
            result.append({**metric, "name": name})
    return result
