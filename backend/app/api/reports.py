"""Read-only reports for the sample dashboard."""

from typing import Literal

from fastapi import APIRouter, HTTPException

from app.services.sql_execution import QueryResult, SQLExecutionError, execute_read_only
from sample_data import SAMPLE_DATABASE_PATH


router = APIRouter(prefix="/api/reports", tags=["Reports"])
ReportName = Literal["monthly-orders", "order-status"]
REPORT_QUERIES: dict[ReportName, str] = {
    "monthly-orders": """
        SELECT substr(order_date, 1, 7) AS Month, COUNT(*) AS Orders
        FROM orders
        GROUP BY Month ORDER BY Month
    """,
    "order-status": """
        SELECT status AS Status, COUNT(*) AS Orders
        FROM orders
        GROUP BY Status ORDER BY Orders DESC, Status
    """,
}


@router.get("/{report}")
def get_report(report: ReportName) -> QueryResult:
    try:
        return execute_read_only(REPORT_QUERIES[report], SAMPLE_DATABASE_PATH)
    except FileNotFoundError:
        raise HTTPException(503, "Create the sample database by running python sample_data.py from backend.") from None
    except SQLExecutionError:
        raise HTTPException(503, "The sample report is temporarily unavailable.") from None
