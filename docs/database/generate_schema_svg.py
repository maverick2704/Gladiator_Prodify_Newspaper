"""Render the SQLite table and foreign-key schema as an SVG diagram."""

from __future__ import annotations

import argparse
import html
import sqlite3
import subprocess
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "database" / "sql" / "schema.sql"
OUTPUT = ROOT / "docs" / "database" / "database-schema.svg"

GROUPS = {
    "Core": (
        "organization", "project", "team", "sprint", "team_sprint", "person",
        "github_account", "role", "metric", "metric_role_priority",
    ),
    "Work tracking": (
        "work_item", "work_item_link", "team_sprint_metric", "sprint_stability_event",
        "burndown", "process_adherence", "process_violation", "backlog_snapshot",
        "delivery_performance", "capacity", "capacity_day_off", "team_day_off",
    ),
    "Flow": ("flow_snapshot", "flow_state_interval"),
    "GitHub": (
        "repository", "team_repository", "pull_request", "pr_reviewer", "pr_co_author",
        "pr_work_item", "commit_repo_sprint", "commit_author_sprint", "merged_pr_activity",
    ),
    "Copilot": (
        "copilot_token_daily", "copilot_contribution_sprint", "copilot_model_daily",
        "copilot_cost_sprint", "copilot_cost_daily",
    ),
    "Load audit": ("etl_load_run", "etl_source_file", "etl_issue"),
}

COLORS = {
    "Core": ("#22577a", "#4a7c9b"),
    "Work tracking": ("#7857a6", "#9879bb"),
    "Flow": ("#aa663b", "#c38a67"),
    "GitHub": ("#246f62", "#4f9589"),
    "Copilot": ("#9a4e70", "#ba7796"),
    "Load audit": ("#536275", "#7c8b9a"),
    "Other": ("#56606b", "#8793a0"),
}


def quote(value: str) -> str:
    """Escape a Graphviz quoted string."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def schema_details(schema: Path):
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(schema.read_text(encoding="utf-8"))
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        details = {}
        for table in tables:
            identifier = '"' + table.replace('"', '""') + '"'
            columns = connection.execute(f"PRAGMA table_info({identifier})").fetchall()
            foreign_keys = connection.execute(f"PRAGMA foreign_key_list({identifier})").fetchall()
            unique = set()
            for index in connection.execute(f"PRAGMA index_list({identifier})"):
                if index[2] and index[3] == "u":
                    index_id = '"' + index[1].replace('"', '""') + '"'
                    fields = connection.execute(f"PRAGMA index_info({index_id})").fetchall()
                    if len(fields) == 1 and fields[0][2] is not None:
                        unique.add(fields[0][2])
            details[table] = (columns, foreign_keys, unique)
        return details
    finally:
        connection.close()


def node_label(table: str, columns: list, foreign_keys: list, unique: set, color: str) -> str:
    foreign_columns = {item[3] for item in foreign_keys}
    rows = [
        '<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4" '
        'COLOR="#c7d2df" BGCOLOR="#ffffff">',
        f'<TR><TD PORT="head" COLSPAN="3" BGCOLOR="{color}" ALIGN="LEFT" '
        f'CELLPADDING="7"><FONT COLOR="white" POINT-SIZE="13"><B>{html.escape(table)}</B></FONT></TD></TR>',
    ]
    for position, column in enumerate(columns):
        _, name, kind, required, _, primary = column
        marks = " ".join(mark for mark, enabled in (
            ("PK", primary), ("FK", name in foreign_columns), ("UQ", name in unique)
        ) if enabled)
        background = "#f1f6fa" if position % 2 else "#ffffff"
        if name in foreign_columns:
            background = "#e9f4f7" if position % 2 else "#f1f9fb"
        kind_label = kind.upper() or "ANY"
        if required:
            kind_label += " · NN"
        rows.append(
            f'<TR><TD PORT="c{position}" BGCOLOR="{background}" ALIGN="LEFT">'
            f'<FONT COLOR="#9b6838" POINT-SIZE="9"><B>{marks or " "}</B></FONT></TD>'
            f'<TD BGCOLOR="{background}" ALIGN="LEFT"><FONT COLOR="#243548">'
            f'{html.escape(name)}</FONT></TD>'
            f'<TD BGCOLOR="{background}" ALIGN="LEFT"><FONT COLOR="#66788b" POINT-SIZE="9">'
            f'{html.escape(kind_label)}</FONT></TD></TR>'
        )
    rows.append("</TABLE>")
    return "<" + "".join(rows) + ">"


def make_dot(details: dict) -> str:
    groups = {
        group: tuple(table for table in names if table in details)
        for group, names in GROUPS.items()
    }
    groups = {group: names for group, names in groups.items() if names}
    assigned = {table for names in groups.values() for table in names}
    additional = tuple(sorted(set(details) - assigned))
    if additional:
        groups["Other"] = additional
    grouped = {table: group for group, names in groups.items() for table in names}
    lines = [
        "digraph schema {",
        '  graph [rankdir=TB, bgcolor="#f7f9fc", pad="0.4", nodesep="0.42", '
        'ranksep="1.0", splines=polyline, outputorder=edgesfirst, '
        'fontname="DejaVu Sans", fontcolor="#243548", '
        f'label="PRODIFY DATABASE SCHEMA\\n{len(details)} tables · PK primary key · FK foreign key · '
        'UQ unique · NN not null\\nSource: database/sql/schema.sql", labelloc=t, fontsize=18];',
        '  node [shape=plain, fontname="DejaVu Sans", fontsize=10];',
        '  edge [color="#9aaabd", penwidth=1.2, arrowsize=0.6, arrowhead=vee];',
    ]
    for number, (group, names) in enumerate(groups.items()):
        color, edge_color = COLORS[group]
        lines.append(f"  subgraph cluster_{number} {{")
        lines.append(
            f'    label={quote(group.upper())}; labelloc=t; fontname="DejaVu Sans"; '
            f'fontsize=15; fontcolor={quote(color)}; color="#d9e2ec"; '
            'style="rounded,filled"; fillcolor="#f0f4f8"; margin=18;'
        )
        for table in names:
            columns, foreign_keys, unique = details[table]
            label = node_label(table, columns, foreign_keys, unique, color)
            lines.append(f"    {quote(table)} [label={label}, tooltip={quote(table)}];")
        lines.append("  }")
    for child, (columns, foreign_keys, _) in details.items():
        column_ports = {column[1]: column[0] for column in columns}
        by_id = defaultdict(list)
        for foreign_key in foreign_keys:
            by_id[foreign_key[0]].append(foreign_key)
        edge_color = COLORS[grouped[child]][1]
        for items in by_id.values():
            items.sort(key=lambda item: item[1])
            parent = items[0][2]
            source = ", ".join(item[3] for item in items)
            target = ", ".join(item[4] or "primary key" for item in items)
            tooltip = f"{child}({source}) → {parent}({target})"
            port = column_ports[items[0][3]]
            lines.append(
                f'  {quote(parent)}:head:s -> {quote(child)}:c{port}:n '
                f'[color={quote(edge_color)}, tooltip={quote(tooltip)}];'
            )
    lines.append("}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, default=SCHEMA)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    arguments = parser.parse_args()
    details = schema_details(arguments.schema)
    dot_source = make_dot(details)
    try:
        rendered = subprocess.run(
            ["dot", "-Tsvg"], input=dot_source, text=True,
            capture_output=True, check=True,
        )
    except FileNotFoundError as error:
        raise SystemExit("Graphviz 'dot' is required to generate the SVG") from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.stderr) from error
    arguments.output.write_text(rendered.stdout, encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(details)} tables)")


if __name__ == "__main__":
    main()
