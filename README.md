
## The Plan

# PadelHub Planner
**Who will use it.** The owner or manager of a padel club, who wants to plan promotions and staffing without reading spreadsheets. The person outside this course who will try it is Matias Leighton, owner of PADELHUB.

**What they choose or type, and what they see.** The owner types a question in plain English, such as "How are bookings this week compared with the same week last year?" or picks a date range. They see a table and a chart of bookings for the chosen dates this year and last year, the holiday or university break on those days if there is one, and one sentence that says what changed and what to try, for example "Bookings are 10% lower than the same day last year, during university winter break; consider a promo code for students."

**Which table holds real data.** A table of US public holidays, loaded by my own Python script from the Nager.Date public API (https://date.nager.at/api/v3/PublicHolidays/2025/US). I opened it myself: it returns a list of the US holidays of 2025, each with its date and name, for example Thanksgiving Day on 2025-11-27. The club's customers and bookings are generated data that mirrors the real club's data, because the real bookings are private and I do not want to put them in a public repository. The university break dates are a second table that I fill in from the public academic calendars of local universities.

**Which tables the answer comes from.** Four tables: `customers`, `bookings`, `holidays` and `school_breaks`. Each booking belongs to one customer (`bookings.customer_id = customers.customer_id`). A booking date can match a holiday (`bookings.booking_date = holidays.holiday_date`) or fall inside a university break (`bookings.booking_date BETWEEN school_breaks.start_date AND school_breaks.end_date`). The main queries join `bookings` with `holidays` and with `school_breaks` to compare days with and without them, and `bookings` with `customers` to see who booked.

**What the AI step does.** The model turns the owner's typed question into the values the query needs (the dates and what to compare), which go into the SQL as parameters, and then writes the one-sentence suggestion from the result. The product needs it because the owner does not know SQL and should not have to fill in a form to ask a question.

## How to use it

Open the live app: https://padelhub-planner.onrender.com/

The free plan goes to sleep when nobody uses it, so the first load can take about a minute. Type a question about the club's bookings, for example "How was Thanksgiving week?", and press Ask. The planner finds the dates, shows bookings, revenue and the student share next to the same days last year, and gives one suggestion.

Walkthrough video: (link goes here after I record it)

To run it on your own computer:

```
uv sync
uv run python db/build.py
uv run --env-file .env marimo run app.py
```

It needs a `.env` file with an `OPENROUTER_API_KEY` line. That file is not committed.

## Where the data comes from

- **US public holidays (real data).** `db/load_holidays.py` downloads them from the Nager.Date API (https://date.nager.at/api/v3/PublicHolidays/2025/US, and the same for 2026) and keeps only nationwide holidays.
- **Customers and bookings (made up).** `db/make_data.py` generates them with a fixed random seed, shaped like a padel club: busier on weekends and evenings, quieter on holidays and during university breaks. The real PadelHub bookings are private, so they are not in this repository.
- **University breaks.** `db/data/school_breaks.csv` was typed by hand. The dates are approximate, not taken from an official calendar.

## How I know these numbers are right

`check_numbers.py` counts the bookings from 2026-11-23 to 2026-11-29 in two independent ways. The first is the same SQL query the app uses, a join of bookings, customers, holidays and school breaks in DuckDB. The second reads `db/data/bookings.csv` with polars and counts the rows in that period, with no SQL at all. Both give 198, which is the number the app shows for that week.

Run it with `uv run python check_numbers.py`.
