# Prodify Newspaper data and reporting

This project prepares Azure DevOps, GitHub, and GitHub Copilot extracts for role-based reporting. It contains an ETL pipeline, a SQLite database, and Python reporting calculations. The reporting package separates dated weekly activity, sprint totals, and current snapshots.

## Layout

```text
Gladiator_Prodify_Newspaper/
├── data/
│   ├── raw/                  # supplied workbook and JSON extracts
│   └── processed/prodify.db
├── src/
│   ├── etl/                  # extraction, processing, loading, validation
│   └── reporting/            # weekly, sprint, and snapshot calculations
├── database/sql/             # schema.sql and report_views.sql
├── tests/                    # ETL and reporting tests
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

## Documentation

The [schema diagram](docs/database/database-schema.svg) shows the tables and foreign keys in `database/sql/schema.sql`. Regenerate it with `python docs/database/generate_schema_svg.py` (Graphviz `dot` required). The original source analysis and ETL specification are in [docs/database/report.md](docs/database/report.md).
