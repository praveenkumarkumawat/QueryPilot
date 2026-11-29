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

## Inspect the sample database schema

From `backend`, with your Python environment active, generate the sample database if needed
and run the schema inspector. Install SQLAlchemy with `python -m pip install SQLAlchemy`
if your environment does not already include it.

```sh
python sample_data.py
python -m app.services.schema
python -m unittest discover -s tests
```

The inspector opens `sample.db` in read-only mode and prints a JSON list of tables.
Each table includes column names, SQL types, nullability as reported by the database,
an ordered list of primary key columns, and any foreign keys with their target tables
and columns. For example, `order_items` has a two-column primary key and links to both
`orders` and `products`.

Backend code can call `extract_schema(connection)` with an existing SQLAlchemy connection
to describe its default schema, or `read_sqlite_schema(path)` to inspect a local SQLite file.

## Connect to the OpenAI API

From the repository root, activate your Python environment and install the backend dependencies.

```sh
cd backend
python -m pip install -r requirements.txt
```

Create an API key for your OpenAI project. Set `OPENAI_API_KEY` in your terminal session
and set `OPENAI_MODEL` to a model your project can access. The examples use `gpt-5.4-mini`.
The key prompt hides what you type and keeps the key out of shell history.
[OpenAI API keys](https://platform.openai.com/api-keys) · [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

**PowerShell**

```powershell
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host -Prompt 'OpenAI API key' -AsSecureString)).Password
$env:OPENAI_MODEL = 'gpt-5.4-mini'
```

**Bash**

```bash
read -rsp 'OpenAI API key: ' OPENAI_API_KEY
echo
export OPENAI_API_KEY
export OPENAI_MODEL=gpt-5.4-mini
```

To check the connection, run `python -m app.services.openai_client` from `backend` in the
same terminal. It sends one short prompt to the live API, which can incur API charges.
Backend code calls `generate_text(prompt, instructions=...)` to get completed text.

Run `python -m unittest discover -s tests` from `backend` for the automated tests.
They simulate API responses and run without credentials or a network connection.

## Generate SQL from a question

Set up the OpenAI environment variables above, then run these commands from `backend`.

```sh
python sample_data.py
python -m app.services.sql_generator "How many orders were placed each month in 2025?"
```

QueryPilot sends the question and the sample database's schema to OpenAI. Table rows
stay local. The command asks for a single SQLite `SELECT` query and prints the model's
draft without validating or executing it. Backend code can call `generate_sql(question, schema)`
with the result of `read_sqlite_schema(path)`.

The automated tests use a real sample schema and simulated model responses.

## Validate and run a read-only query

From `backend`, install the updated requirements and create the sample database if needed.
The runner works locally without an OpenAI API key.

```sh
python -m pip install -r requirements.txt
python sample_data.py
python -m app.services.sql_execution "SELECT status, COUNT(*) AS orders FROM orders GROUP BY status"
```

The runner checks for a single SQLite `SELECT` statement, including queries with CTEs or
set operations. SQLite opens the database read-only and allows reads from ordinary tables
and a defined set of functions for aggregation, dates, text, and window calculations.
The command exits with an error when SQLite rejects the query or interrupts it at the
two-second execution limit.

Results are JSON with `columns`, `rows`, and `truncated`. The runner returns up to 200 rows
and sets `truncated` if more rows were available. Add `ORDER BY` when the order matters.
Queries are limited to 16 KiB and SQLite limits the size of a string, BLOB, or row to 64 KiB.
The SQL generation command still prints a draft for review. To execute it, pass the draft
to this runner explicitly.

Backend code can use `validate_sql(sql)` to check the statement shape and
`execute_read_only(sql)` to apply the execution rules and retrieve results.
Run `python -m unittest discover -s tests` to verify the runner on a temporary database.

## Run the sample dashboard

The dashboard shows monthly orders and order status from the sample SQLite database.
Both reports use fixed read-only queries and work without an OpenAI API key.

In one terminal, with your Python environment active, start the backend from the repository root.

```sh
cd backend
python -m pip install -r requirements.txt
python sample_data.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, use Node.js 22.12 or newer and start the frontend from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. Vite proxies `/api/reports` requests to the backend
on port 8000. To verify the dashboard, run `npm test` and `npm run build` from `frontend`
and `python -m pytest` from `backend`.
