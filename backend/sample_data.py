"""Create a synthetic retail database for QueryPilot demos and tests."""

import random
import sqlite3
from calendar import monthrange
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path


SAMPLE_DATABASE_PATH = Path(__file__).resolve().with_name("sample.db")
APPLICATION_ID = 0x51505344
SCHEMA_VERSION = 1
SCHEMA = (
    """
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        city TEXT NOT NULL,
        region TEXT NOT NULL,
        segment TEXT NOT NULL,
        signup_date TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY,
        product_name TEXT NOT NULL UNIQUE,
        category TEXT NOT NULL,
        list_price_paise INTEGER NOT NULL CHECK (list_price_paise > 0)
    )
    """,
    """
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
        order_date TEXT NOT NULL,
        channel TEXT NOT NULL,
        status TEXT NOT NULL CHECK (
            status IN ('delivered', 'shipped', 'pending', 'cancelled')
        )
    )
    """,
    """
    CREATE TABLE order_items (
        order_id INTEGER NOT NULL REFERENCES orders(order_id),
        product_id INTEGER NOT NULL REFERENCES products(product_id),
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise > 0),
        PRIMARY KEY (order_id, product_id)
    )
    """,
    "CREATE INDEX orders_customer_id_idx ON orders(customer_id)",
    "CREATE INDEX orders_order_date_idx ON orders(order_date)",
    "CREATE INDEX order_items_product_id_idx ON order_items(product_id)",
)

LOCATIONS = (
    ("Ahmedabad", "West"),
    ("Bengaluru", "South"),
    ("Chennai", "South"),
    ("Delhi", "North"),
    ("Hyderabad", "South"),
    ("Jaipur", "North"),
    ("Kolkata", "East"),
    ("Mumbai", "West"),
    ("Pune", "West"),
)
PRODUCTS = (
    ("USB-C Hub", "Electronics", 249900),
    ("Wireless Mouse", "Electronics", 129900),
    ("Desk Lamp", "Electronics", 189900),
    ("Laptop Stand", "Electronics", 219900),
    ("Notebook Set", "Stationery", 39900),
    ("Gel Pen Pack", "Stationery", 24900),
    ("Weekly Planner", "Stationery", 54900),
    ("Document Folder", "Stationery", 29900),
    ("Insulated Bottle", "Kitchen", 89900),
    ("Ceramic Mug", "Kitchen", 49900),
    ("Glass Lunch Box", "Kitchen", 74900),
    ("Kitchen Scale", "Kitchen", 119900),
    ("Canvas Tote", "Accessories", 59900),
    ("Travel Pouch", "Accessories", 64900),
    ("Everyday Backpack", "Accessories", 199900),
    ("Cable Organizer", "Accessories", 34900),
)
# More orders arrive during the year-end shopping season.
MONTHLY_ORDER_COUNTS = (48, 45, 54, 55, 58, 62, 60, 63, 66, 88, 100, 104)


def create_sample_database(path: Path = SAMPLE_DATABASE_PATH) -> bool:
    """Seed a blank SQLite database. Return False if already initialized."""
    with closing(sqlite3.connect(path)) as database, database:
        database.execute("PRAGMA foreign_keys = ON")
        database.execute("BEGIN IMMEDIATE")
        application_id = database.execute("PRAGMA application_id").fetchone()[0]
        version = database.execute("PRAGMA user_version").fetchone()[0]
        if (application_id, version) == (APPLICATION_ID, SCHEMA_VERSION):
            return False

        has_schema = database.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone()
        if application_id or version or has_schema:
            raise ValueError(f"Refusing to modify an existing database at {path}")

        for statement in SCHEMA:
            database.execute(statement)
        insert_sample_rows(database)
        database.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        database.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    return True


def insert_sample_rows(database: sqlite3.Connection) -> None:
    randomizer = random.Random(42)
    customer_count = 120
    customers = []
    for customer_id in range(1, customer_count + 1):
        city, region = randomizer.choice(LOCATIONS)
        segment = randomizer.choices(("Consumer", "Small Business"), weights=(4, 1))[0]
        signup_date = date(2024, 1, 1) + timedelta(days=randomizer.randrange(366))
        customers.append((customer_id, city, region, segment, signup_date.isoformat()))

    database.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers)
    database.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?)",
        ((product_id, *product) for product_id, product in enumerate(PRODUCTS, start=1)),
    )

    orders = []
    items = []
    order_id = 0
    product_ids = range(1, len(PRODUCTS) + 1)
    for month, order_count in enumerate(MONTHLY_ORDER_COUNTS, start=1):
        days = sorted(randomizer.choices(range(1, monthrange(2025, month)[1] + 1), k=order_count))
        for day in days:
            order_id += 1
            customer_id = randomizer.randint(1, customer_count)
            channel = randomizer.choices(("Web", "Mobile App", "Store"), weights=(5, 3, 2))[0]
            statuses = ("delivered", "cancelled")
            weights = (94, 6)
            if month == 12 and day >= 24 and channel != "Store":
                statuses = ("delivered", "shipped", "pending", "cancelled")
                weights = (55, 25, 14, 6)
            status = randomizer.choices(statuses, weights=weights)[0]
            orders.append((order_id, customer_id, date(2025, month, day).isoformat(), channel, status))

            basket_size = randomizer.choices((1, 2, 3, 4), weights=(45, 35, 15, 5))[0]
            for product_id in sorted(randomizer.sample(product_ids, basket_size)):
                quantity = randomizer.choices((1, 2, 3), weights=(75, 20, 5))[0]
                discount = randomizer.choices((0, 10, 20), weights=(75, 20, 5))[0]
                list_price = PRODUCTS[product_id - 1][2]
                unit_price = list_price * (100 - discount) // 100
                items.append((order_id, product_id, quantity, unit_price))

    database.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)
    database.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?)", items)


if __name__ == "__main__":
    try:
        created = create_sample_database()
    except (sqlite3.Error, ValueError) as error:
        raise SystemExit(f"Could not create the sample database. {error}") from None

    message = "Created sample database" if created else "Sample database already initialized"
    print(f"{message} at {SAMPLE_DATABASE_PATH}")
