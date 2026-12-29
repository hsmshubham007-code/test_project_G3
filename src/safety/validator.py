"""Checks a query before it runs.

Only a single SELECT is allowed through: no writes anywhere in the query,
no dangerous functions, only tables we know about, and the result is
capped at ``max_rows`` rows. Anything else is stopped here.
"""

import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from src.config import MAX_ROWS

ECOMMERCE_TABLES = {
    "customers",
    "order_items",
    "orders",
    "payments",
    "products",
    "refunds",
}

FORBIDDEN_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Command,
    exp.Pragma,
    exp.Attach,
    exp.Detach,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.Merge,
)

FORBIDDEN_FUNCTIONS = {"load_extension", "eval", "exec"}

ALLOWED_STATEMENT_TYPES = (exp.Select, exp.Union, exp.Intersect, exp.Except)


class SQLValidationError(ValueError):
    """The query is not safe to run. The message says why."""


def clean_sql(raw_output: str) -> str:
    """Strip markdown code fences if the model ignores formatting rules."""
    if not raw_output:
        return ""
    match = re.search(r"```(?:sql)?\s*([\s\S]*?)\s*```", raw_output, flags=re.IGNORECASE)
    text = match.group(1) if match else raw_output
    cleaned = re.sub(r"```(?:sql)?|```", "", text, flags=re.IGNORECASE).strip()
    return cleaned


def validate_sql(
    sql: str,
    allowed_tables: set[str] | None = None,
    max_rows: int = MAX_ROWS,
) -> str:
    """Checks the SQL and hands back the version that is safe to run, with the row cap applied."""
    sql = clean_sql(sql or "")
    if not sql.strip():
        raise SQLValidationError("SQL query cannot be empty.")

    try:
        parsed = sqlglot.parse(sql, read="sqlite")
    except ParseError as exc:
        raise SQLValidationError(f"Invalid SQL syntax: {exc}") from exc

    statements = [
        s for s in parsed if s is not None and not isinstance(s, exp.Semicolon)
    ]
    if not statements:
        raise SQLValidationError("Query contains no executable statements.")
    if len(statements) > 1:
        raise SQLValidationError(
            f"Multiple SQL statements are not permitted ({len(statements)} detected)."
        )

    query = statements[0]

    if isinstance(query, FORBIDDEN_NODES) or not isinstance(query, ALLOWED_STATEMENT_TYPES):
        raise SQLValidationError(
            "Only a single read-only SELECT query is allowed; "
            f"statement type '{type(query).__name__}' is rejected."
        )

    if query.args.get("into") or query.find(exp.Into):
        raise SQLValidationError("SELECT INTO is not allowed.")

    for node in query.walk(bfs=False):
        expr = node[0] if isinstance(node, tuple) else node
        if isinstance(expr, FORBIDDEN_NODES):
            raise SQLValidationError(
                f"Forbidden construct '{type(expr).__name__}' detected inside query."
            )
        if isinstance(expr, (exp.Anonymous, exp.Func)):
            func_name = (getattr(expr, "name", "") or "").lower()
            if func_name in FORBIDDEN_FUNCTIONS:
                raise SQLValidationError(
                    f"Function call '{func_name}' is prohibited."
                )

    allowed = {t.lower() for t in (allowed_tables or ECOMMERCE_TABLES)}
    cte_names = {
        cte.alias_or_name.lower()
        for cte in query.find_all(exp.CTE)
        if cte.alias_or_name
    }
    for table in query.find_all(exp.Table):
        name = table.name
        if not name:
            continue
        lower = name.lower()
        if lower in cte_names:
            continue
        if lower.startswith(("sqlite_", "pragma_")):
            raise SQLValidationError(
                f"Access to system object '{name}' is not permitted."
            )
        if lower not in allowed:
            permitted = ", ".join(sorted(allowed))
            raise SQLValidationError(
                f"Unknown or unpermitted table '{name}'. Permitted tables are: {permitted}."
            )

    limit = query.args.get("limit")
    if limit is None:
        query.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
    else:
        limit_expr = limit.expression
        try:
            value = int(limit_expr.this)
            if value < 0 or value > max_rows:
                query.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
        except (TypeError, ValueError, AttributeError):
            query.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))

    return query.sql(dialect="sqlite")
