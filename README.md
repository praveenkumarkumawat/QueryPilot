# QueryPilot
AI-powered data analyst that converts natural language into SQL, execute queries, visualizes results and generate actionable insights.

## Sample database

Run these commands from the repository root with your Python environment active.
The generator uses Python's built-in SQLite module and needs no API key.

```sh
cd backend
python sample_data.py
python -m unittest discover -s tests -p test_sample_data.py
```

The script creates `backend/sample.db` with a fictional Indian retailer's 2025 orders.
It includes customers, products, orders, and order items with foreign keys for joins.
The file is local and Git ignores it. Re-running the script leaves the existing sample data intact.

Dates use `YYYY-MM-DD`. Prices are stored in paise so totals can be calculated exactly.
Use `quantity * unit_price_paise` for each order item's value and divide the sum by 100
to report rupees. For example, this query shows monthly sales from delivered orders.

```sql
SELECT substr(o.order_date, 1, 7) AS month,
       SUM(i.quantity * i.unit_price_paise) / 100.0 AS sales_inr
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
WHERE o.status = 'delivered'
GROUP BY month
ORDER BY month;
```
