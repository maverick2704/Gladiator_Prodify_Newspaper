"""Maintain provenance outside SQLite so errors survive a rollback."""

import json
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone

UTC = timezone.utc


def now():
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class Source:
    file: str
    sheet: str = ""
    row: int | str | None = None
    raw: object = None

    @property
    def ref(self):
        if self.row is None:
            return self.sheet
        return f"{self.sheet}!{self.row}" if self.sheet else str(self.row)


class DataError(ValueError):
    def __init__(self, source, error):
        self.source = source
        super().__init__(f"{source.file} {source.ref} {type(error).__name__}: {error}")


@contextmanager
def at(source):
    try:
        yield
    except DataError:
        raise
    except Exception as exc:
        raise DataError(source, exc) from exc


def check(condition, message):
    if not condition:
        raise ValueError(message)


class Record(dict):
    """Source or target values, with the original record for diagnostics."""

    def __init__(self, source, values):
        super().__init__(values)
        self.source = source


def log_failure(path: Path, error, fallback):
    src = getattr(error, "source", Source(str(fallback)))
    entry = {
        "time": now(), "file": src.file, "sheet": src.sheet, "row": src.row,
        "raw_record": src.raw, "exception": f"{type(error).__name__}: {error}",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        print(json.dumps(entry, ensure_ascii=False, default=str), file=stream)


def log_path(db: Path) -> Path:
    from .config import DATABASE, ROOT

    if db.resolve() == DATABASE.resolve():
        return ROOT / "logs" / "etl_errors.log"
    return db.parent / "logs" / "etl_errors.log"


class Issues:
    def __init__(self):
        self.entries = []

    def add(self, rule, source, value, message, severity="warning"):
        raw = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        self.entries.append(Record(source, dict(
            run_id=1, severity=severity, rule_code=rule, source_file=source.file,
            source_ref=source.ref, raw_value=raw, message=message,
        )))

    def info(self, rule, source, value, message):
        self.add(rule, source, value, message, "info")

    def rows(self):
        def key(r):
            return (r["rule_code"], r["source_file"], r["source_ref"], r["raw_value"], r["message"])

        return [Record(r.source, dict(issue_id=i, **r))
                for i, r in enumerate(sorted(self.entries, key=key), 1)]
