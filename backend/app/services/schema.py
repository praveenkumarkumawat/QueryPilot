"""Extract database structure for QueryPilot without reading table rows."""

import json
from pathlib import Path
from typing import TypedDict

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Connection, URL
from sqlalchemy.exc import SQLAlchemyError


class ColumnSchema(TypedDict):
    name: str
    type: str
    nullable: bool


class ForeignKeySchema(TypedDict):
    columns: list[str]
    referred_schema: str | None
    referred_table: str
    referred_columns: list[str]


class TableSchema(TypedDict):
    name: str
    columns: list[ColumnSchema]
    primary_key: list[str]
    foreign_keys: list[ForeignKeySchema]


def extract_schema(connection: Connection) -> list[TableSchema]:
    """Describe tables in the connection's default schema."""
    inspector = inspect(connection)
    tables: list[TableSchema] = []
    for name in sorted(inspector.get_table_names()):
        tables.append({
            "name": name,
            "columns": [
                {"name": column["name"], "type": str(column["type"]), "nullable": column["nullable"]}
                for column in inspector.get_columns(name)
            ],
            "primary_key": inspector.get_pk_constraint(name)["constrained_columns"] or [],
            "foreign_keys": [
                {
                    "columns": key["constrained_columns"],
                    "referred_schema": key["referred_schema"],
                    "referred_table": key["referred_table"],
                    "referred_columns": key["referred_columns"],
                }
                for key in inspector.get_foreign_keys(name)
            ],
        })
    return tables


def read_sqlite_schema(path: Path) -> list[TableSchema]:
    """Open an existing SQLite file in read-only mode and describe its tables."""
    if not path.is_file():
        raise FileNotFoundError(path)

    url = URL.create(
        "sqlite",
        database=path.resolve().as_uri(),
        query={"mode": "ro", "uri": "true"},
    )
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return extract_schema(connection)
    finally:
        engine.dispose()


if __name__ == "__main__":
    from sample_data import SAMPLE_DATABASE_PATH

    try:
        print(json.dumps(read_sqlite_schema(SAMPLE_DATABASE_PATH), indent=2))
    except FileNotFoundError:
        raise SystemExit("Sample database missing. Run python sample_data.py first.") from None
    except SQLAlchemyError as error:
        raise SystemExit(f"Could not inspect the sample database. {error}") from None
