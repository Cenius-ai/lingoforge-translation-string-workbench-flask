"""Seed entrypoint: ``python3 -m seed`` from the project root.

Idempotent, non-interactive, and it never starts the HTTP server — the seed phase must
exit so the boot phase can bind the port.
"""

from __future__ import annotations

import sys

from config import resolve_database_path
from lingoforge.seed_data import seed_database


def main() -> int:
    db_path = resolve_database_path()
    accounts = seed_database(db_path)
    print(f"Lingoforge seed complete: {accounts} accounts in {db_path}")
    print("Demo account is documented in README.md and on the sign-in page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
