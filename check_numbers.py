"""Checks one number from the app in two independent ways.

Run it with:  uv run python check_numbers.py
1. SQL: the same query the app uses (a join with DuckDB, in app.py).
2. Polars: reads db/data/bookings.csv directly and counts the rows, with no SQL.
"""

from datetime import date

import polars as pl

from app import get_daily_numbers

START_DAY = date(2026, 11, 23)
END_DAY = date(2026, 11, 29)


def bookings_from_sql(start_day, end_day):
    daily = get_daily_numbers(start_day, end_day)
    return int(daily["bookings"].sum())


def bookings_from_polars(start_day, end_day):
    bookings = pl.read_csv("db/data/bookings.csv", try_parse_dates=True)
    in_period = bookings.filter(pl.col("booking_date").is_between(start_day, end_day))
    return in_period.height


if __name__ == "__main__":
    sql_number = bookings_from_sql(START_DAY, END_DAY)
    polars_number = bookings_from_polars(START_DAY, END_DAY)
    print(f"Bookings {START_DAY} to {END_DAY}")
    print("SQL:   ", sql_number)
    print("Polars:", polars_number)
    print("Match: ", sql_number == polars_number)