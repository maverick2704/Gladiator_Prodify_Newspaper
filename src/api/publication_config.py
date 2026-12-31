"""Editorial choices only; reporting calculations remain in src.reporting."""

PUBLICATIONS = {
    "CXO": {"name": "The Executive Weekly", "lead_metrics": ("completed_count", "completed_points", "bugs", "spending", "spending_change"), "charts": ("work_types", "team_delivery", "daily_spend"), "section": "Organization"},
    "PM": {"name": "The Product Weekly", "lead_metrics": ("features", "stories", "bugs", "late_features", "upcoming_targeted"), "charts": ("feature_timeliness", "daily_delivery", "work_types"), "section": "Product"},
    "DEVOPS": {"name": "The Engineering Weekly", "lead_metrics": ("prs_created", "prs_merged", "pr_cycle", "pr_rework", "tokens"), "charts": ("pr_activity_comparison", "cycle_distribution", "size_rework", "tokens_daily", "model_interactions"), "section": "Engineering"},
    "SM": {"name": "The Sprint Weekly", "lead_metrics": ("completed_count", "completed_points", "bugs", "stability_events"), "charts": ("work_types", "daily_delivery", "daily_prs"), "section": "Team delivery"},
    "TEAM": {"name": "The Team Weekly", "lead_metrics": ("assigned_completed", "bugs", "stories", "tasks", "prs_created"), "charts": ("work_types", "daily_delivery", "daily_prs"), "section": "Team delivery"},
}

# These brief explanations are publication copy, not calculation rules.
METRIC_NOTES = {
    "pr_cycle": "Average among merged PRs with recorded cycle time.",
    "pr_rework": "Average recorded rework rate for merged PRs.",
    "tokens": "Dataset-wide usage; team attribution is incomplete.",
    "spending": "Dataset-wide net Copilot spending.",
    "spending_change": "Change from the preceding seven-day period.",
    "completed_points": "Points on completed work with recorded estimates.",
    "late_features": "Completed features with a recorded target date.",
    "upcoming_targeted": "Recorded open targets, not a completion forecast.",
    "upcoming_assigned": "Recorded assigned targets, not a completion forecast.",
}
