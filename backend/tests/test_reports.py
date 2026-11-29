import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from sample_data import create_sample_database


class DashboardReportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.db"
        create_sample_database(self.path)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_reports_group_real_sample_orders(self):
        with patch("app.api.reports.SAMPLE_DATABASE_PATH", self.path):
            monthly = self.client.get("/api/reports/monthly-orders")
            status = self.client.get("/api/reports/order-status")

        self.assertEqual(monthly.status_code, 200)
        self.assertEqual(monthly.json()["columns"], ["Month", "Orders"])
        self.assertEqual(len(monthly.json()["rows"]), 12)
        self.assertEqual(sum(count for _, count in monthly.json()["rows"]), 803)
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()["columns"], ["Status", "Orders"])
        self.assertEqual(sum(count for _, count in status.json()["rows"]), 803)

    def test_only_named_reports_are_available(self):
        self.assertEqual(self.client.get("/api/reports/unknown").status_code, 422)
        self.assertEqual(self.client.post("/api/reports/monthly-orders").status_code, 405)
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_missing_sample_database_has_a_setup_message(self):
        with patch("app.api.reports.SAMPLE_DATABASE_PATH", self.path.with_name("missing.db")):
            response = self.client.get("/api/reports/monthly-orders")
        self.assertEqual(response.status_code, 503)
        self.assertIn("python sample_data.py", response.json()["detail"])
