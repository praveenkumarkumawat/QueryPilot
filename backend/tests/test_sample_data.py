import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sample_data import create_sample_database


class SampleDatabaseTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.db"

    def test_database_supports_monthly_sales_analysis(self):
        self.assertTrue(create_sample_database(self.path))

        with closing(sqlite3.connect(self.path)) as database:
            self.assertEqual(database.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertEqual(database.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(database.execute("SELECT COUNT(*) FROM customers").fetchone(), (120,))
            self.assertEqual(database.execute("SELECT COUNT(*) FROM products").fetchone(), (16,))
            self.assertEqual(database.execute("SELECT COUNT(*) FROM orders").fetchone(), (803,))
            monthly_sales = database.execute("""
                SELECT substr(o.order_date, 1, 7), SUM(i.quantity * i.unit_price_paise)
                FROM orders AS o
                JOIN order_items AS i ON i.order_id = o.order_id
                WHERE o.status = 'delivered'
                GROUP BY 1
                ORDER BY 1
            """).fetchall()

        self.assertEqual([month for month, _ in monthly_sales], [f"2025-{month:02}" for month in range(1, 13)])
        self.assertTrue(all(total > 0 for _, total in monthly_sales))

    def test_rerunning_preserves_existing_sample_rows(self):
        create_sample_database(self.path)
        with closing(sqlite3.connect(self.path)) as database, database:
            database.execute("UPDATE customers SET city = 'Test City' WHERE customer_id = 1")

        self.assertFalse(create_sample_database(self.path))
        with closing(sqlite3.connect(self.path)) as database:
            city = database.execute("SELECT city FROM customers WHERE customer_id = 1").fetchone()
        self.assertEqual(city, ("Test City",))

    def test_existing_database_is_preserved(self):
        with closing(sqlite3.connect(self.path)) as database, database:
            database.execute("CREATE TABLE existing (value TEXT)")
            database.execute("INSERT INTO existing VALUES ('keep me')")

        with self.assertRaisesRegex(ValueError, "Refusing to modify"):
            create_sample_database(self.path)
        with closing(sqlite3.connect(self.path)) as database:
            self.assertEqual(database.execute("SELECT value FROM existing").fetchall(), [("keep me",)])

    def test_failed_seed_can_be_retried(self):
        with patch("sample_data.insert_sample_rows", side_effect=RuntimeError("seed failed")):
            with self.assertRaisesRegex(RuntimeError, "seed failed"):
                create_sample_database(self.path)

        self.assertTrue(create_sample_database(self.path))
