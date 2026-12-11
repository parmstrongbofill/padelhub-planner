"""Downloads US public holidays from the Nager.Date API into db/data/holidays.csv.

Run it with:  uv run python db/load_holidays.py
Source: https://date.nager.at/api/v3/PublicHolidays/{year}/US
"""

import csv
from pathlib import Path

import requests

API_URL = "https://date.nager.at/api/v3/PublicHolidays/{year}/US"
YEARS = [2025, 2026]
OUTPUT_FILE = Path(__file__).parent / "data" / "holidays.csv"


def fetch_holidays(year):
    """Ask the API for one year of US public holidays and return them as a list of dicts."""
    response = requests.get(API_URL.format(year=year), timeout=30)
    response.raise_for_status()
    return response.json()


def collect_rows(years):
    """Build one (holiday_date, name) row per nationwide holiday. If two share a date, keep the first."""
    rows = {}
    for year in years:
        for holiday in fetch_holidays(year):
            if holiday["global"]:
                rows.setdefault(holiday["date"], holiday["name"])
    return sorted(rows.items())


def save_rows(rows):
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["holiday_date", "name"])
        writer.writerows(rows)


if __name__ == "__main__":
    rows = collect_rows(YEARS)
    save_rows(rows)
    print(f"holidays.csv: {len(rows)} rows")
    for holiday_date, name in rows:
        print(holiday_date, name)
        