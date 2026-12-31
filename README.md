# Prodify Newspaper data and reporting

This project prepares Azure DevOps, GitHub, and GitHub Copilot extracts for role-based reporting. It contains an ETL pipeline, SQLite databases, Python reporting calculations, and a FastAPI backend. The reporting package separates dated weekly activity, sprint totals, and current snapshots.

## Layout

```text
Gladiator_Prodify_Newspaper/
├── data/
│   ├── raw/                  # supplied workbook and JSON extracts
│   └── processed/            # prodify.db analytics, auth.db accounts
├── src/
│   ├── etl/                  # extraction, processing, loading, validation
│   ├── reporting/            # weekly, sprint, and snapshot calculations
│   └── api/                  # authentication and HTTP newspaper routes
├── frontend/                 # React, Tailwind CSS, and Vite UI
├── config/                   # local demo credentials and example
├── scripts/                  # generate and seed demo accounts
├── database/sql/             # analytics schema/views and auth_schema.sql
├── tests/                    # ETL, reporting, credential, and API tests
├── docs/                     # case study and database documentation
├── logs/etl_errors.log
├── requirements.txt
└── README.md
```

## Setup and ETL

Use Python 3.11 or newer. From the project root:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.etl --data data/raw --db data/processed/prodify.db --as-of 2026-12-24
python -m src.etl.validation.validate --data data/raw --db data/processed/prodify.db
python -m pytest -q tests
```

The ETL installs the source-grain views in `database/sql/report_views.sql` whenever it rebuilds the database. Failed builds leave the previous database in place and write diagnostics to `logs/etl_errors.log`.

## Reporting calculations

`src/reporting/role_mapping.py` defines which metrics are available to CXO, Product Manager, DevOps, Scrum Master, and Agile Team. The modules under `weekly/`, `sprint/`, and `snapshots/` calculate their respective measures from the database. Weekly ranges must use actual event dates; sprint totals and latest snapshots stay in their own reporting periods.

For example, call the reporting functions with a database connection whose row factory is `sqlite3.Row`:

```python
import sqlite3
from datetime import date
from src.etl.config import DATABASE
from src.reporting.weekly import weekly
from src.reporting.sprint import sprint_insights
from src.reporting.snapshots import additional_insights

with sqlite3.connect(DATABASE) as conn:
    conn.row_factory = sqlite3.Row
    as_of = date(2026, 12, 24)
    current = weekly(conn, "CXO", "2026-12-18", "2026-12-24", as_of, as_of)
    sprint = sprint_insights(conn, "CXO", 24)
    snapshots = additional_insights(conn, "CXO")
```

The supplied extract is as of 24 December 2026. Sprint 24 results are provisional. Historical backlog or delivery-performance trends, actual capacity utilization, sprint spillover, Copilot acceptance, and complete team Copilot attribution are not derived from this data.

## Local demo accounts

`data/processed/auth.db` is a small SQLite database for demo usernames, passwords, reporting roles, and team assignments. Passwords are stored as **plaintext** because these are predictable local demo accounts. Do not reuse them for real accounts or expose this database. The analytics data remains in `data/processed/prodify.db`; rebuilding that database leaves `auth.db` alone.

`config/credentials.txt` is the pipe-separated seed file with the header `user_id|username|password|role|team_id`. For example, the CXO row is `1|cxo|cxo@123|CXO|`. Every password follows `username@123`. Team usernames are lowercase versions of the registered team names. The generator reads all 51 teams directly from the `team` table, including teams with no work items, then adds the four personas. Roles use the IDs from `src/reporting/role_mapping.py`: `CXO`, `PM`, `DEVOPS`, `SM`, and `TEAM`.

From the project root:

```sh
python -m scripts.generate_credentials
python -m scripts.seed_users
python -m pytest tests -q
```

Use `python3` if `python` is unavailable. Generation refuses to overwrite an existing file. To intentionally regenerate credentials, run `python -m scripts.generate_credentials --reset`. To replace an older database schema or changed accounts, run `python -m scripts.seed_users --reset`. Seeding the same file again leaves all 55 rows unchanged. `config/credentials.example.txt` shows the format; the actual credentials file and `auth.db` are ignored by Git.

The seed script validates all 51 team assignments and the four persona roles before writing. The API uses the seeded account database for local demo login.

## FastAPI backend

From the project root, install `requirements.txt`, build the databases as described above, then start the server:

```sh
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for the interactive API documentation. Log in with `POST /api/v1/auth/login` using a seeded demo username and password. Login returns the account and sets an HttpOnly session cookie; subsequent requests send that cookie automatically. Use `POST /api/v1/auth/logout` to end the session. Sessions expire after one hour and are held in server memory, so restarting the server signs everyone out. A frontend on port 5173 should send requests with `credentials: "include"`. The API reads both databases without writing to them. For testing with other database files, set `PRODIFY_ANALYTICS_DB` and `PRODIFY_AUTH_DB`. A Vite frontend on port 5173 is allowed by default; change `PRODIFY_CORS_ORIGINS` for a different local origin.

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/health` | Check the reporting database |
| `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `POST /api/v1/auth/logout` | Login, current account, and logout |
| `GET /api/v1/data-status` | ETL load, source hashes, issue counts, and latest dates |
| `GET /api/v1/roles`, `GET /api/v1/roles/{role_id}/metrics` | Five supported roles and their reporting mapping |
| `GET /api/v1/teams` | Teams visible to the current account |
| `GET /api/v1/newspaper?as_of=2026-12-24` | Past, Current, and Next editions |
| `GET /api/v1/sprints/24` | Whole-sprint figures for the account's role |
| `GET /api/v1/snapshots` | Latest applicable backlog and delivery figures |
| `GET /api/v1/sources/{reference_id}` | Source record for a newspaper or reporting reference |
| `GET /api/v1/newspaper/export?as_of=2026-12-24` | Downloadable HTML newspaper |

The API uses rolling seven-day date rules. With `as_of=2026-12-24`, Past is Dec 11–17, Current is Dec 18–24, and Next is Dec 25–31. If `as_of` is omitted, the successful ETL load date is used. Each reported card and headline carries source references to workbook rows or JSON record keys. A date with no matching records is labeled accordingly, and the newspaper includes source freshness notices. Next-week targets include records created by the selected as-of date that were not completed by then, even if the latest extract now marks them Done or Closed. Target dates, assignments, and removal status come from the latest extract because historical versions are not available. Attention items use the latest extract's open status and appear only when `as_of` matches the extract date.

Agile Team accounts are restricted to their seeded team. Scrum Master must pass a `team_id` query parameter and can select a registered team. CXO, Product Manager, and DevOps use portfolio reports. Sprint totals and current snapshots have separate endpoints because they are not weekly figures. Copilot team attribution remains incomplete in the supplied data, so those figures keep their dataset-wide labels.

## Frontend

The React and Tailwind CSS UI lives in [`frontend/`](frontend/README.md). Start the API as above, then run `npm install` and `npm run dev` from `frontend/` using Node.js 20 or newer. Open `http://localhost:5173` and sign in with a seeded demo account. The UI provides the role-scoped newspaper, source evidence, data status, and an HTML export preview.

Run the API tests with `python -m pytest -q tests/api` from the project root. The complete test command remains `python -m pytest -q tests` on Python 3.11 or newer.

## Documentation

The [schema diagram](docs/database/database-schema.svg) shows the tables and foreign keys in `database/sql/schema.sql`. Regenerate it with `python docs/database/generate_schema_svg.py` (Graphviz `dot` required). The original source analysis and ETL specification are in [docs/database/report.md](docs/database/report.md).

## Role dashboard

The shared storytelling dashboard and its API contract are described in [docs/dashboard.md](docs/dashboard.md). It supports all five roles with the existing cookie authentication, a real sprint selector, weekly comparisons, source-linked charts, and paged evidence. Start the API and frontend using the commands above. The export remains an HTML file and follows the selected edition and sprint.

## Newspaper publication export

The HTML download uses a separate offline editorial template. See [docs/publication.md](docs/publication.md) for the template architecture, export parameters, print behavior, and sample publications. The Export Preview uses the same server-rendered HTML as the download, with Past, Current, Next, and All editions, an authorized Scrum Master team selector, and a Print / Save as PDF action.
