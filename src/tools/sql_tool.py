"""Tool 1: run a read-only SQL query against the database.

The query is checked first (SELECT only, known tables, row cap), then run
on a read-only connection with a timeout. Bad queries raise
SQLValidationError and never reach the database.
"""

import time
from pathlib import Path

from src.config import MAX_ROWS, SQL_TIMEOUT_SECONDS
from src.database.connection import read_only_connection
from src.safety.validator import validate_sql
from src.tools.schema_tool import list_tables


def run_sql_readonly(
    sql: str,
    db_path: str | Path | None = None,
    timeout: float = SQL_TIMEOUT_SECONDS,
    max_rows: int = MAX_ROWS,
) -> dict:
    """Checks the query, then runs it. Returns the columns, rows, row count,
    and the exact SQL that ran (after cleaning and capping)."""
    allowed_tables = {t.lower() for t in list_tables(db_path=db_path)}
    safe_sql = validate_sql(sql, allowed_tables=allowed_tables, max_rows=max_rows)

    deadline = time.monotonic() + timeout
    timed_out = False

    def check_deadline() -> int:
        nonlocal timed_out
        if time.monotonic() >= deadline:
            timed_out = True
            return 1
        return 0

    with read_only_connection(db_path=db_path, timeout=timeout) as conn:
        conn.set_progress_handler(check_deadline, 1000)
        try:
            if check_deadline():
                raise TimeoutError(
                    f"SQL query exceeded the {timeout}-second timeout."
                )
            cursor = conn.execute(safe_sql)
            columns = [d[0] for d in cursor.description] if cursor.description else []
            rows = [list(row) for row in cursor.fetchall()]
        except TimeoutError:
            raise
        except Exception as exc:
            if timed_out:
                raise TimeoutError(
                    f"SQL query exceeded the {timeout}-second timeout."
                ) from exc
            raise
        finally:
            conn.set_progress_handler(None, 0)

    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "sql": safe_sql,
    }
