import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.services.schema import read_sqlite_schema
from app.services.sql_generator import SQLGenerationError, generate_sql, main
from sample_data import create_sample_database


class SQLGeneratorTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.db"
        create_sample_database(self.path)

    def test_sends_the_question_and_reflected_schema_to_openai(self):
        schema = read_sqlite_schema(self.path)
        sql = "SELECT COUNT(*) FROM orders;"

        with patch("app.services.sql_generator.generate_text", return_value=sql) as model:
            result = generate_sql("  How many orders are there?  ", schema)

        self.assertEqual(result, sql)
        request = json.loads(model.call_args.args[0])
        self.assertEqual(request, {"question": "How many orders are there?", "schema": schema})
        self.assertIn("SQLite SQL", model.call_args.kwargs["instructions"])
        self.assertIn("read-only SELECT", model.call_args.kwargs["instructions"])

    def test_invalid_inputs_skip_the_model(self):
        schema = read_sqlite_schema(self.path)
        with patch("app.services.sql_generator.generate_text") as model:
            with self.assertRaisesRegex(SQLGenerationError, "Enter a question"):
                generate_sql("  ", schema)
            with self.assertRaisesRegex(SQLGenerationError, "no tables"):
                generate_sql("How many orders?", [])
            model.assert_not_called()

    def test_reports_an_unanswerable_question(self):
        schema = read_sqlite_schema(self.path)
        with patch("app.services.sql_generator.generate_text", return_value="UNANSWERABLE"):
            with self.assertRaisesRegex(SQLGenerationError, "could not draft"):
                generate_sql("How many warehouses are there?", schema)

    def test_cli_prints_the_draft_without_running_it(self):
        # SQLite would reject this draft if the command tried to run it.
        sql = "SELECT nonexistent_function();"
        output = StringIO()
        with (
            patch.object(sys, "argv", ["sql_generator", "How many orders?"]),
            patch("app.services.sql_generator.SAMPLE_DATABASE_PATH", self.path),
            patch("app.services.sql_generator.generate_text", return_value=sql),
            redirect_stdout(output),
        ):
            main()

        self.assertEqual(output.getvalue().strip(), sql)
