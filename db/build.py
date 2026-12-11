"""Builds db/database.duckdb from the CSV files in db/data/.

Run it with:  uv run python db/build.py
The database file is rebuilt from scratch every time, so it is never committed to git.
"""

from pathlib import Path

import duckdb

DB_DIR = Path(__file__).parent
DB_FILE = DB_DIR / "database.duckdb"
DATA_DIR = DB_DIR / "data"

CREATE_TABLES = """
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name        VARCHAR NOT NULL,
    is_student  BOOLEAN NOT NULL
);

CREATE TABLE bookings (
    booking_id   INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers (customer_id),
    booking_date DATE NOT NULL,
    start_hour   INTEGER NOT NULL,
    spend        INTEGER NOT NULL
);

CREATE TABLE holidays (
    holiday_date DATE PRIMARY KEY,
    name         VARCHAR NOT NULL
);

CREATE TABLE school_breaks (
    break_id   INTEGER PRIMARY KEY,
    school     VARCHAR NOT NULL,
    name       VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    end_date   DATE NOT NULL
);
"""

# Load order matters: customers must exist before the bookings that point to them.
TABLES = ["customers", "bookings", "holidays", "school_breaks"]


def load_table(connection, table):
    """Copy one CSV file from db/data/ into the table with the same name."""
    csv_path = str(DATA_DIR / f"{table}.csv")
    connection.execute(f"INSERT INTO {table} SELECT * FROM read_csv(?, header = true)", [csv_path])


def build_database():
    if DB_FILE.exists():
        DB_FILE.unlink()
    connection = duckdb.connect(str(DB_FILE))
    connection.execute(CREATE_TABLES)
    for table in TABLES:
        load_table(connection, table)
    for table in TABLES:
        count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count} rows")
    connection.close()


if __name__ == "__main__":
    build_database()
    