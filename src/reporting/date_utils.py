"""Seven-day reporting windows and date comparisons."""

from datetime import date, timedelta


def date_range(as_of, offset):
    end = as_of + timedelta(days=offset)
    return (end - timedelta(days=6)).isoformat(), end.isoformat()


def previous_week(start):
    first = date.fromisoformat(start) - timedelta(days=7)
    last = date.fromisoformat(start) - timedelta(days=1)
    return first.isoformat(), last.isoformat()
