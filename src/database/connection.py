"""Read-only SQLite connections.

Two locks on the door: the connection is opened with SQLite's ``mode=ro``
URI flag, and we check afterwards that ``PRAGMA query_only`` really is on.
If it isn't, opening the connection fails instead of quietly carrying on.
"""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from src.config import SQL_TIMEOUT_SECONDS, get_db_path


def get_read_only_connection(
    db_path: str | Path | None = None,
    timeout: float = SQL_TIMEOUT_SECONDS,
) -> sqlite3.Connection:
    """Opens the database read-only, and checks that SQLite agrees it is read-only."""
    target = get_db_path(db_path)
    if not target.exists():
        raise FileNotFoundError(f"Database file not found at: {target}")

    conn = sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True, timeout=timeout)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        status = conn.execute("PRAGMA query_only;").fetchone()[0]
        if status != 1:
            raise RuntimeError("Failed to enable PRAGMA query_only.")
        return conn
    except Exception:
        conn.close()
        raise


@contextmanager
def read_only_connection(
    db_path: str | Path | None = None,
    timeout: float = SQL_TIMEOUT_SECONDS,
) -> Iterator[sqlite3.Connection]:
    """Yield a read-only connection and always close it afterwards."""
    conn = get_read_only_connection(db_path=db_path, timeout=timeout)
    try:
        yield conn
    finally:
        conn.close()
