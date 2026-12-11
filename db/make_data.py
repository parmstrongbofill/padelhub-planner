"""Writes the generated tables for the PadelHub database into db/data/.

Run it with:  uv run python db/make_data.py
The customers and bookings are made up, but shaped like a real padel club: more
bookings on weekends and evenings, fewer on holidays and during university breaks.
It uses a fixed random seed, so it writes the same files every time.
"""

import csv
import random
from datetime import date, timedelta
from math import sqrt
from pathlib import Path

random.seed(7)

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

START = date(2025, 1, 1)
AS_OF = date(2026, 12, 10)  # the last day with data

# Only used to shape the made-up bookings. The real holidays come from the API.
HOLIDAYS = {
    date(2025, 1, 1): 0.6, date(2025, 5, 26): 0.7, date(2025, 7, 4): 0.6,
    date(2025, 9, 1): 0.7, date(2025, 11, 27): 0.5, date(2025, 12, 25): 0.4,
    date(2026, 1, 1): 0.6, date(2026, 5, 25): 0.7, date(2026, 7, 4): 0.6,
    date(2026, 9, 7): 0.7, date(2026, 11, 26): 0.5, date(2026, 12, 25): 0.4,
}

WEEKDAY_EFFECT = [0.85, 0.9, 0.9, 1.0, 1.1, 1.3, 1.25]  # Monday to Sunday
MONTH_EFFECT = [1.05, 1.05, 1.0, 0.95, 0.9, 0.85, 0.8, 0.8, 0.95, 1.05, 1.05, 1.0]

FIRST_NAMES = ["Sofia", "Lucas", "Emma", "Mateo", "Olivia", "Daniel", "Isabella", "Noah", "Camila",
               "Ethan", "Valentina", "Liam", "Mia", "Diego", "Ava", "Santiago", "Chloe", "Jack",
               "Lucia", "Ben", "Hannah", "Tomas", "Grace", "Nico", "Zoe", "Andres", "Lily", "Max"]
LAST_NAMES = ["Garcia", "Smith", "Rodriguez", "Johnson", "Martinez", "Brown", "Lopez", "Davis",
              "Silva", "Wilson", "Torres", "Miller", "Rojas", "Moore", "Diaz", "Taylor", "Perez",
              "Anderson", "Soto", "Thomas", "Vargas", "Clark", "Reyes", "Lewis", "Fuentes", "Walker"]


def write_csv(name, header, rows):
    with open(DATA_DIR / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"{name}.csv: {len(rows)} rows")


# ---------------------------------------------------------------- school breaks (read, not written)
breaks = []
with open(DATA_DIR / "school_breaks.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        breaks.append((date.fromisoformat(row["start_date"]), date.fromisoformat(row["end_date"])))


def in_break(day):
    return any(start <= day <= end for start, end in breaks)


# ---------------------------------------------------------------- customers
names = set()
while len(names) < 150:
    names.add(f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}")
customers = []
for i, name in enumerate(sorted(names), start=1):
    customers.append([i, name, random.random() < 0.45])
write_csv("customers", ["customer_id", "name", "is_student"],
          [[c[0], c[1], str(c[2]).lower()] for c in customers])

# Some customers play a lot, most play a little.
activity = [random.lognormvariate(0, 0.7) for _ in customers]

# ---------------------------------------------------------------- bookings
bookings = []
day = START
total_days = (AS_OF - START).days
while day <= AS_OF:
    growth = 1 + 0.4 * (day - START).days / total_days  # the club grows over time
    mean = 22 * growth * WEEKDAY_EFFECT[day.weekday()] * MONTH_EFFECT[day.month - 1]
    mean *= HOLIDAYS.get(day, 1.0)
    on_break = in_break(day)
    if on_break:
        mean *= 0.85
    n = max(0, round(random.gauss(mean, sqrt(mean))))
    weights = [activity[i] * (0.5 if on_break and customers[i][2] else 1.0) for i in range(len(customers))]
    chosen = random.choices(range(len(customers)), weights=weights, k=n)
    weekend = day.weekday() >= 5
    for index in chosen:
        hour = random.choices(range(6, 23), weights=(
            [4, 5, 6, 4, 3, 3, 3, 3, 3, 4, 5, 6, 7, 6, 4, 2, 1] if weekend
            else [4, 3, 2, 2, 2, 2, 2, 2, 3, 5, 8, 9, 8, 6, 4, 2, 1]))[0]
        spend = (48 if hour >= 17 else 36) + random.choice([0, 0, 0, 8, 12])
        bookings.append([customers[index][0], day.isoformat(), hour, spend])
    day += timedelta(days=1)

rows = [[i, *b] for i, b in enumerate(bookings, start=1)]
write_csv("bookings", ["booking_id", "customer_id", "booking_date", "start_hour", "spend"], rows)

print()
for year in (2025, 2026):
    print(year, "bookings:", sum(1 for b in bookings if b[1].startswith(str(year))))