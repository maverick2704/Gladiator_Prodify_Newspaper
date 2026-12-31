"""Write offline sample publications from the supplied read-only analytics extract."""

from datetime import date
from pathlib import Path

from src.api.dashboard_reporting import snapshot_charts, sprint_charts
from src.api.db import connect, extract_as_of
from src.api.newspaper import build, snapshot_cards, sprint_cards
from src.api.publication import render_publication

OUT = Path(__file__).resolve().parents[1] / "examples" / "exports"
NAMES = {"CXO": "executive-weekly", "PM": "product-weekly", "DEVOPS": "engineering-weekly",
         "SM": "sprint-weekly", "TEAM": "team-weekly"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        as_of = date.fromisoformat(extract_as_of(db))
        sprint = db.execute("SELECT sprint_id FROM sprint WHERE start_date<=? AND end_date>=? ORDER BY start_date DESC LIMIT 1", (as_of.isoformat(), as_of.isoformat())).fetchone()
        sprint_id = sprint[0] if sprint else None
        team = db.execute("SELECT team_id,name FROM team WHERE team_id IN (SELECT team_id FROM backlog_snapshot) ORDER BY team_id LIMIT 1").fetchone()
        for role, name in NAMES.items():
            team_id = team["team_id"] if role in ("SM", "TEAM") else None
            scope = team["name"] if team_id is not None else "All teams"
            paper = build(db, role, as_of, as_of, team_id, include_sources=False)
            sprint_data = ({**sprint_cards(db, role, sprint_id, team_id, False),
                            "charts": sprint_charts(db, role, sprint_id, team_id)} if sprint_id is not None else None)
            snapshots = {**snapshot_cards(db, role, team_id, as_of, False), "charts": snapshot_charts(db, role, team_id)}
            content = render_publication(paper, sprint_data, snapshots, "current", scope)
            (OUT / f"{name}.html").write_text(content, encoding="utf-8")
            print(OUT / f"{name}.html")


if __name__ == "__main__":
    main()
