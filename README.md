# PadelHub Planner

## The Plan

**Who will use it.** The owner or manager of a padel club, who wants to plan promotions and staffing without reading spreadsheets. The person outside this course who will try it is Matias Leighton, owner of PADELHUB.

**What they choose or type, and what they see.** The owner types a question in plain English, such as "How are bookings this week compared with the same week last year?" or picks a date range. They see a table and a chart of bookings for the chosen dates this year and last year, the holiday or university break on those days if there is one, and one sentence that says what changed and what to try, for example "Bookings are 10% lower than the same day last year, during university winter break; consider a promo code for students."

**Which table holds real data.** A table of US public holidays, loaded by my own Python script from the Nager.Date public API (https://date.nager.at/api/v3/PublicHolidays/2025/US). I opened it myself: it returns a list of the US holidays of 2025, each with its date and name, for example Thanksgiving Day on 2025-11-27. The club's customers and bookings are generated data that mirrors the real club's data, because the real bookings are private and I do not want to put them in a public repository. The university break dates are a second table that I fill in from the public academic calendars of local universities.

**Which tables the answer comes from.** Four tables: `customers`, `bookings`, `holidays` and `school_breaks`. Each booking belongs to one customer (`bookings.customer_id = customers.customer_id`). A booking date can match a holiday (`bookings.booking_date = holidays.holiday_date`) or fall inside a university break (`bookings.booking_date BETWEEN school_breaks.start_date AND school_breaks.end_date`). The main queries join `bookings` with `holidays` and with `school_breaks` to compare days with and without them, and `bookings` with `customers` to see who booked.

**What the AI step does.** The model turns the owner's typed question into the values the query needs (the dates and what to compare), which go into the SQL as parameters, and then writes the one-sentence suggestion from the result. The product needs it because the owner does not know SQL and should not have to fill in a form to ask a question.

## How to use it

Open the live app: https://padelhub-planner.onrender.com/

The free plan goes to sleep when nobody uses it, so the first load can take about a minute. Type a question about the club's bookings, for example "How was Thanksgiving week?", and press Ask. The planner finds the dates, shows bookings, revenue and the student share next to the same days last year, and gives one suggestion.

Walkthrough video: [WebEx recording](https://babson.webex.com/webappng/sites/babson/recording/bfada2da7b114e3ab9cf8a57df0c9688/playback) and [the same video on OneDrive](https://babson-my.sharepoint.com/:v:/r/personal/parmstrong1_babson_edu/Documents/Paula%20Armstrong%20-%20Padelhub%20Planner.mp4?d=wfbc342f674cf49f1b7f6c675ab06e5ef&csf=1&web=1&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJPbmVEcml2ZUZvckJ1c2luZXNzIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXciLCJyZWZlcnJhbFZpZXciOiJNeUZpbGVzTGlua0NvcHkifX0&e=asK1gg)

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

## The person who tried it

Matias Leighton, the owner of PADELHUB, tried the app. He told me it was useful and that he would use it. What he liked most was the one-sentence suggestion at the end.

When he asked "What was the best day of the year?", the app did not find the best day. It treated "the year" as a period and showed the whole year. His idea for going further was to be able to ask questions that are not tied to a period of dates, like this one, where the answer is a single day or a ranking. The app today only answers by period, compared with the same days last year. I leave it as the next step.

## How I know these numbers are right

`check_numbers.py` counts the bookings from 2026-11-23 to 2026-11-29 in two independent ways. The first is the same SQL query the app uses, a join of bookings, customers, holidays and school breaks in DuckDB. The second reads `db/data/bookings.csv` with polars and counts the rows in that period, with no SQL at all. Both give 198, which is the number the app shows for that week.

Run it with `uv run python check_numbers.py`.

## Your SQL join and your AI step

**The SQL join.** The query is in [`app.py`, lines 23-37](https://github.com/parmstrongbofill/padelhub-planner/blob/main/app.py#L23-L37). It joins the `bookings` table with `customers` on `b.customer_id = c.customer_id`, so that I know whether each booking was made by a student. It also joins `bookings` with `holidays` where the booking date equals the holiday date, and with `school_breaks` where the booking date is between the start and the end of a break. I used a LEFT JOIN for holidays and school breaks because most days are not holidays, and a normal join would drop those days. The dates the owner asks about go into the query as `?` parameters instead of being pasted into the text, so nobody can type commands that change the query.

**The AI step.** The AI is used twice, in [`question_to_dates`](https://github.com/parmstrongbofill/padelhub-planner/blob/main/app.py#L86-L99) and in [`write_suggestion`](https://github.com/parmstrongbofill/padelhub-planner/blob/main/app.py#L116-L134). First, it reads the owner's question and returns a start date and an end date. Second, it takes the totals for the period and for the same days last year, the percent change, and the holidays and school breaks in those days, and it writes one sentence of advice. The AI never writes SQL. Its answer is only a pair of dates, and `clean_dates` checks them before they go into the query. If the AI gets it wrong, it still cannot change or damage the database, which the app opens as read-only. I need AI here because without it the owner would have to pick the dates, find the same days last year and spot the holidays by hand.

## The verification question

I asked the app "How was Christmas week?" to see what the AI would do with a holiday that has not happened yet. The AI chose 2025-12-22 to 2025-12-28, which is last year's Christmas week and not this year's. I did not accept it just because the app showed it. I checked on a calendar that those dates are a Monday-to-Sunday week that includes December 25.

The choice makes sense. The app tells the AI that today is 2026-12-10, so Christmas 2026 has not happened yet, and the most recent Christmas in the data is 2025. After that, the app warned me that there is no data for the same days a year earlier, so it could not make the comparison and did not show wrong numbers.

(This was the first version of the app. See "Going further" for what I changed.)

I also checked the other two questions I tried. "How did the last two weeks go?" gave 2026-11-27 to 2026-12-10, which is 14 days ending on the last day with data. "How was Black Friday?" gave 2026-11-27, the day after Thanksgiving. What I learned is that the AI only chooses dates, so I check those dates against a calendar, and the code stops a bad period from turning into wrong numbers.

## Going further

While testing the verification question, I asked the app about "Christmas week". The AI chose 2025-12-22 to 2025-12-28, but the first version of the app refused to show those days because the data has nothing from a year earlier to compare them with. I did not like that, because the owner can still learn a lot from seeing those days.

So I changed the app. When there is no data for the same days last year, it now still shows this period's bookings, revenue and student share, draws the chart with one line, and shows a message that explains why there is no comparison. The AI suggestion is also written from this period alone, and it says so. The change is in the `has_comparison` check in `app.py`, and in the functions that build the chart and the suggestion, which now accept "no last year".

## What I changed after the feedback

My group gave me feedback (see `feedback.md`), and I applied two of their ideas:

- **A snapshot before any question.** The app now opens with a snapshot of the last four weeks: bookings, revenue, average spend per booking and the share of bookings by students. Each number is compared with the same days a year earlier. This answers the request for an introductory dashboard with a snapshot of the key variables of the business.
- **Richer suggestions.** The AI step now writes three short suggestions instead of one: a promotion or pricing idea, an idea about staffing or court scheduling, and something to watch or a follow-up question to ask.

I did not apply the request to see who made each booking and what type of client was in the club (member, gender, age). My data only says whether a customer is a student, so I would need to collect more information about the customers first. I left it as a next step.