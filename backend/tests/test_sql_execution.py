import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.services.sql_execution import (
    MAX_ROWS,
    MAX_SQL_BYTES,
    SQLExecutionError,
    SQLValidationError,
    execute_read_only,
    validate_sql,
)
from sample_data import create_sample_database


class SQLExecutionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample #100%.db"
        create_sample_database(self.path)

    def test_runs_aggregate_query_with_cte_and_join(self):
        result = execute_read_only("""
            WITH totals AS (
                SELECT o.order_id, SUM(i.quantity * i.unit_price_paise) AS sales_paise
                FROM orders AS o JOIN order_items AS i ON o.order_id = i.order_id
                WHERE o.status LIKE 'delivered'
                GROUP BY o.order_id
            )
            SELECT COUNT(*) AS orders, SUM(sales_paise) AS sales_paise FROM totals;
        """, self.path)
        self.assertEqual(result["columns"], ["orders", "sales_paise"])
        self.assertGreater(result["rows"][0][0], 0)
        self.assertGreater(result["rows"][0][1], 0)
        self.assertFalse(result["truncated"])

    def test_supports_set_operations_and_semicolons_in_values(self):
        result = execute_read_only("SELECT 'A;B' AS label UNION ALL SELECT 'C'; -- done", self.path)
        self.assertEqual(result, {"columns": ["label"], "rows": [["A;B"], ["C"]], "truncated": False})

    def test_rejects_writes_multiple_statements_and_invalid_input(self):
        cases = (
            "UPDATE customers SET city = 'Test City'",
            "WITH selected AS (SELECT 1) DELETE FROM customers",
            "CREATE TABLE example (id INTEGER)",
            "PRAGMA user_version",
            "SELECT 1; SELECT 2",
            "SELECT (",
            "   ",
            "SELECT '" + "é" * MAX_SQL_BYTES + "'",
        )
        for sql in cases:
            with self.subTest(query=sql[:80]), self.assertRaises(SQLValidationError):
                validate_sql(sql)

        before = self.path.read_bytes()
        with self.assertRaises(SQLValidationError):
            execute_read_only("DELETE FROM customers", self.path)
        with patch("app.services.sql_execution.validate_sql"):
            with self.assertRaises(SQLExecutionError):
                execute_read_only("DELETE FROM customers", self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_sqlite_blocks_reads_outside_the_execution_policy(self):
        with closing(sqlite3.connect(self.path)) as database, database:
            database.execute("CREATE VIEW customer_view AS SELECT city FROM customers")

        for sql in ("SELECT * FROM customer_view", "SELECT * FROM sqlite_schema", "SELECT random()"):
            with self.subTest(query=sql), self.assertRaises(SQLExecutionError):
                execute_read_only(sql, self.path)

    def test_truncation_is_reported_only_when_more_rows_exist(self):
        sql = "SELECT order_id FROM orders ORDER BY order_id"
        limited = execute_read_only(sql + f" LIMIT {MAX_ROWS}", self.path)
        self.assertFalse(limited["truncated"])

        result = execute_read_only(sql, self.path)
        self.assertEqual(result["rows"], [[number] for number in range(1, MAX_ROWS + 1)])
        self.assertTrue(result["truncated"])

    def test_interrupts_query_when_time_budget_is_exhausted(self):
        with patch("app.services.sql_execution.QUERY_TIMEOUT_SECONDS", 0):
            with self.assertRaisesRegex(SQLExecutionError, "time limit"):
                execute_read_only("SELECT COUNT(*) FROM orders a CROSS JOIN orders b", self.path)

    def test_missing_database_is_preserved_and_results_are_json_serializable(self):
        missing = self.path.with_name("missing.db")
        with self.assertRaises(FileNotFoundError):
            execute_read_only("SELECT 1", missing)
        self.assertFalse(missing.exists())

        result = execute_read_only("SELECT X'FE', 1e999, NULL", self.path)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False))["rows"], [
            [{"blob_hex": "fe"}, "inf", None],
        ])
