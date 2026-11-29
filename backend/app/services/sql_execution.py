"""Validate and run bounded, read-only queries against the sample SQLite database."""

import argparse
import json
import sqlite3
from contextlib import closing
from math import isfinite
from pathlib import Path
from time import monotonic
from typing import TypedDict

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

from sample_data import SAMPLE_DATABASE_PATH


MAX_SQL_BYTES = 16_384
MAX_ROWS = 200
MAX_ROW_BYTES = 65_536
QUERY_TIMEOUT_SECONDS = 2.0
ALLOWED_FUNCTIONS = frozenset({
    "abs", "avg", "coalesce", "concat", "count", "date", "datetime", "dense_rank",
    "first_value", "glob", "group_concat", "ifnull", "instr", "julianday", "lag",
    "last_value", "lead", "length", "like", "lower", "ltrim", "max", "min", "nullif",
    "rank", "replace", "round", "row_number", "rtrim", "strftime", "substr",
    "substring", "sum", "time", "total", "trim", "unixepoch", "upper",
})


class SQLValidationError(ValueError):
    """The input cannot be accepted as a single read-only query."""


class SQLExecutionError(RuntimeError):
    """SQLite could not return the results within the execution rules."""


class BlobValue(TypedDict):
    blob_hex: str


JSONValue = str | int | float | None | BlobValue


class QueryResult(TypedDict):
    columns: list[str]
    rows: list[list[JSONValue]]
    truncated: bool


def validate_sql(sql: str) -> None:
    """Require one SQLite SELECT, optionally with CTEs or set operations."""
    if not sql.strip():
        raise SQLValidationError("Enter a SQLite SELECT query.")
    if len(sql.encode("utf-8")) > MAX_SQL_BYTES:
        raise SQLValidationError("The query exceeds the SQL size limit.")

    try:
        statements = [
            statement for statement in parse(sql, read="sqlite")
            if statement is not None and not isinstance(statement, exp.Semicolon)
        ]
    except (SqlglotError, RecursionError):
        raise SQLValidationError("Could not parse the input as SQLite SQL.") from None

    if len(statements) != 1:
        raise SQLValidationError("Provide exactly one SQL statement.")
    statement = statements[0]
    if not isinstance(statement, (exp.Select, exp.SetOperation)) or statement.find(
        exp.DDL, exp.DML, exp.Command, exp.Into
    ):
        raise SQLValidationError("Only read-only SELECT queries are allowed.")


def json_value(value: str | int | float | bytes | None) -> JSONValue:
    if isinstance(value, bytes):
        return {"blob_hex": value.hex()}
    if isinstance(value, float) and not isfinite(value):
        return str(value)
    return value


def execute_read_only(sql: str, path: Path = SAMPLE_DATABASE_PATH) -> QueryResult:
    """Return columns and up to MAX_ROWS results from an existing SQLite file."""
    validate_sql(sql)
    if not path.is_file():
        raise FileNotFoundError(path)

    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True, timeout=0.25)) as database:
            database.execute("PRAGMA query_only = ON")
            database.execute("PRAGMA trusted_schema = OFF")
            database.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_ROW_BYTES)
            tables = {
                name
                for _, name, kind, *_ in database.execute("PRAGMA main.table_list")
                if kind == "table" and not name.casefold().startswith("sqlite_")
            }

            def authorize(action, name, argument, schema, _source):
                if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
                    return sqlite3.SQLITE_OK
                if action == sqlite3.SQLITE_READ and name in tables:
                    # SQLite can omit the schema for an empty-column table read, such as COUNT(*).
                    if schema == "main" or (schema is None and argument == ""):
                        return sqlite3.SQLITE_OK
                if action == sqlite3.SQLITE_FUNCTION and (argument or "").casefold() in ALLOWED_FUNCTIONS:
                    return sqlite3.SQLITE_OK
                return sqlite3.SQLITE_DENY

            database.set_authorizer(authorize)
            deadline = monotonic() + QUERY_TIMEOUT_SECONDS
            database.set_progress_handler(lambda: monotonic() >= deadline, 1000)
            cursor = database.execute(sql)
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS + 1)
    except sqlite3.Error as error:
        if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
            raise SQLExecutionError("The query exceeded the execution time limit.") from None
        raise SQLExecutionError("SQLite could not run the query. Check table, column, and function names.") from None

    return {
        "columns": columns,
        "rows": [[json_value(value) for value in row] for row in rows[:MAX_ROWS]],
        "truncated": len(rows) > MAX_ROWS,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a read-only SQLite query on the sample database.")
    parser.add_argument("sql", help="A single SQLite SELECT statement")
    arguments = parser.parse_args()
    try:
        print(json.dumps(execute_read_only(arguments.sql), indent=2, allow_nan=False))
    except FileNotFoundError:
        raise SystemExit("Sample database missing. Run python sample_data.py first.") from None
    except (SQLValidationError, SQLExecutionError) as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
