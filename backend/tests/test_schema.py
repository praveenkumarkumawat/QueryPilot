import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine

from app.services.schema import extract_schema, read_sqlite_schema
from sample_data import create_sample_database


class SchemaExtractionTests(unittest.TestCase):
    def test_reflects_sample_tables_columns_and_keys(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample #100%.db"
            create_sample_database(path)
            tables = read_sqlite_schema(path)

        self.assertEqual(
            [table["name"] for table in tables],
            ["customers", "order_items", "orders", "products"],
        )
        customers, items, orders, products = tables
        self.assertEqual(customers["primary_key"], ["customer_id"])
        self.assertEqual(items["primary_key"], ["order_id", "product_id"])
        self.assertEqual(orders["primary_key"], ["order_id"])
        self.assertEqual(products["primary_key"], ["product_id"])
        self.assertEqual(items["columns"][2:], [
            {"name": "quantity", "type": "INTEGER", "nullable": False},
            {"name": "unit_price_paise", "type": "INTEGER", "nullable": False},
        ])
        self.assertEqual(customers["foreign_keys"], [])
        self.assertEqual(products["foreign_keys"], [])
        self.assertCountEqual(items["foreign_keys"], [
            {
                "columns": ["order_id"],
                "referred_schema": None,
                "referred_table": "orders",
                "referred_columns": ["order_id"],
            },
            {
                "columns": ["product_id"],
                "referred_schema": None,
                "referred_table": "products",
                "referred_columns": ["product_id"],
            },
        ])
        self.assertEqual(orders["foreign_keys"], [
            {
                "columns": ["customer_id"],
                "referred_schema": None,
                "referred_table": "customers",
                "referred_columns": ["customer_id"],
            },
        ])

    def test_preserves_composite_key_order_and_discovers_keyless_tables(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        with engine.connect() as connection:
            connection.exec_driver_sql("CREATE TABLE parent (a INTEGER, b INTEGER, PRIMARY KEY (b, a))")
            connection.exec_driver_sql("""
                CREATE TABLE child (
                    first INTEGER,
                    second INTEGER,
                    FOREIGN KEY (second, first) REFERENCES parent (b, a)
                )
            """)
            connection.exec_driver_sql("CREATE VIEW child_view AS SELECT first FROM child")
            child, parent = extract_schema(connection)

        self.assertEqual(child["name"], "child")
        self.assertEqual(child["primary_key"], [])
        self.assertEqual(child["foreign_keys"], [
            {
                "columns": ["second", "first"],
                "referred_schema": None,
                "referred_table": "parent",
                "referred_columns": ["b", "a"],
            },
        ])
        self.assertEqual(parent["primary_key"], ["b", "a"])

    def test_missing_sqlite_file_is_not_created(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.db"
            with self.assertRaises(FileNotFoundError):
                read_sqlite_schema(path)
            self.assertFalse(path.exists())
