# Prodify Newspaper – Data Pack

Prodify data (Azure DevOps, GitHub, GitHub Copilot) as of 24-Dec-2026. Build a newspaper for one role with **Past / Current / Next** sections.

| Section | Sprint | Dates |
|---|---|---|
| Past | Sprint 22 | 18-Nov – 01-Dec |
| Current | Sprint 23 | 02-Dec – 15-Dec |
| Next | Sprint 24 | 16-Dec – 29-Dec (use its plan: open items, Target Date, committed points, capacity) |

Sprints are written `Prodify\Sprint 23` in Excel and `Sprint 23` in JSON.

## Files

| File | What's inside |
|---|---|
| `Project_data.xlsx` | **Project Data** (all work items: type, title, SP, status, team, sprint, dates), **Sprint Dates**, **Team-Org Map**, **Role_Definitions**, **Persona-Metrics** (metrics per role), **Committed_Points**, **Sprint_Stability** (+ `_Events`), **Burndown_Data**, **Process Adherence**, **Backlog Data**, **Delivery_Performance**, **Tokens_Copilot** (daily Copilot use), **Capacity_Prodify_Sprint 22–25**, **Flow_Prodify_Sprint 22–24** (time in each state) |
| `github_pull_requests.json` | 99 PRs: dates, cycle/pickup/review time (hrs), size, author, reviewers, `work_item_ids` |
| `github_commits_by_sprint.json` | Commits and lines changed per sprint, by repo and author |
| `copilot_usage.json` | Copilot share of code per sprint; AI model usage per day |
| `copilot_cost.json` | Copilot cost (USD) by sprint, team, licence type and day |

## Joining

- **Team + Sprint** → all sprint sheets.
- **Work item ID** → Project Data ↔ Flow ↔ Stability Events ↔ PR `work_item_ids`.
- **Logins** → compare case-insensitively (e.g. `Yuvan-puri` = `yuvan-puri`).

## Good to know
- GitHub data covers only teams MosaicHub and QuickLedger. In cost data, `InsightHub, QuickLedger` is one combined team.
- `Backlog Data` and `Delivery_Performance` are snapshots; `_TEAM_DAYS_OFF` capacity rows are team holidays.
