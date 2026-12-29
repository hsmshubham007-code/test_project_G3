"""Tool 3: inspect the database schema."""

from pathlib import Path

from src.database.connection import read_only_connection


def list_tables(db_path: str | Path | None = None) -> list[str]:
    """Return all user tables in the database, ordered by name."""
    with read_only_connection(db_path=db_path) as conn:
        rows = conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        ).fetchall()
    return [row[0] for row in rows]


def _describe_table(conn, table_name: str) -> dict:
    columns = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    foreign_keys = conn.execute(
        f'PRAGMA foreign_key_list("{table_name}")'
    ).fetchall()
    row_count = conn.execute(
        f'SELECT COUNT(*) FROM "{table_name}"'
    ).fetchone()[0]
    return {
        "table": table_name,
        "row_count": row_count,
        "columns": [
            {
                "name": col["name"],
                "type": col["type"],
                "not_null": bool(col["notnull"]),
                "primary_key": bool(col["pk"]),
            }
            for col in columns
        ],
        "foreign_keys": [
            {
                "column": fk["from"],
                "references_table": fk["table"],
                "references_column": fk["to"],
            }
            for fk in foreign_keys
        ],
    }


def inspect_schema(
    table_name: str | None = None,
    db_path: str | Path | None = None,
) -> dict:
    """Shows what is in the database. Leave ``table_name`` empty for every
    table, or pass one name to see just that table. Unknown names raise
    ValueError listing what does exist."""
    tables = list_tables(db_path=db_path)
    if table_name is not None and table_name not in tables:
        raise ValueError(
            f"Unknown table: {table_name!r}. Available tables: {', '.join(tables)}."
        )

    wanted = [table_name] if table_name else tables
    with read_only_connection(db_path=db_path) as conn:
        described = [_describe_table(conn, t) for t in wanted]

    if table_name:
        return described[0]
    return {"tables": described}
