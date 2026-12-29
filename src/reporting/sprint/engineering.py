"""Repository sprint totals and dataset-wide Copilot contribution."""

from src.reporting.common import card


def metrics(conn, sprint_id):
    result = {}
    commit = conn.execute("SELECT sum(commits),sum(additions),sum(deletions) "
                          "FROM commit_repo_sprint WHERE sprint_id=?", (sprint_id,)).fetchone()
    if commit[0] is not None:
        for key, name, value, col in zip(("commits", "additions", "deletions"),
                                          ("Commits", "Lines added", "Lines deleted"),
                                          commit, ("commits", "additions", "deletions")):
            result[key] = card(name, value, "commit_repo_sprint." + col,
                               detail="Dataset-wide repository totals; not attributed to a selected team.")
    contribution = conn.execute("SELECT lines_added_total,lines_added_by_copilot,contribution_pct "
                                "FROM copilot_contribution_sprint WHERE sprint_id=?", (sprint_id,)).fetchone()
    if contribution:
        result["copilot_contribution"] = card(
            "Copilot code contribution", contribution[2],
            "copilot_contribution_sprint.contribution_pct", unit="%",
            coverage=f"{contribution[1]} of {contribution[0]} added lines",
            detail="Dataset-wide sprint figure; no team attribution.")
    return result
