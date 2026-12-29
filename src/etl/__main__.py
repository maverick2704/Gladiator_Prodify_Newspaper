"""Build and validate a full refresh of the Prodify database."""

import argparse
import sys
from pathlib import Path

from .config import AS_OF, DATA, DATABASE
from .loading.load import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--db", type=Path, default=DATABASE)
    parser.add_argument("--as-of", default=AS_OF, help="Audit date in YYYY-MM-DD format")
    args = parser.parse_args()
    try:
        counts = run(args.data, args.db, args.as_of)
    except Exception as exc:
        print(f"ETL failed: {exc}", file=sys.stderr)
        return 1
    print(f"Validated and published {args.db} for {args.as_of}. "
          f"Recorded {counts['etl_issue']} findings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
