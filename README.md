# Prodify Newspaper data and reporting

This project prepares Azure DevOps, GitHub, and GitHub Copilot extracts for role-based reporting. It contains an ETL pipeline, a SQLite database, and Python reporting calculations. The reporting package separates dated weekly activity, sprint totals, and current snapshots.

## Layout

```text
Gladiator_Prodify_Newspaper/
├── data/
│   ├── raw/                  # supplied workbook and JSON extracts
│   └── processed/            # prodify.db analytics, auth.db accounts
├── src/
│   ├── etl/                  # extraction, processing, loading, validation
│   └── reporting/            # weekly, sprint, and snapshot calculations
├── config/                   # local demo credentials and example
├── scripts/                  # generate and seed demo accounts
├── database/sql/             # analytics schema/views and auth_schema.sql
├── tests/                    # ETL and credential tests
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

The seed script validates all 51 team assignments and the four persona roles before writing. No API or token service is included; this setup only provides local demo account data.

## Documentation

The [schema diagram](docs/database/database-schema.svg) shows the tables and foreign keys in `database/sql/schema.sql`. Regenerate it with `python docs/database/generate_schema_svg.py` (Graphviz `dot` required). The original source analysis and ETL specification are in [docs/database/report.md](docs/database/report.md).
