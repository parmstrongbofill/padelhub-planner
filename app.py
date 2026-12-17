import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import json
    import os
    from datetime import date, timedelta
    from pathlib import Path

    import altair as alt
    import duckdb
    import marimo as mo
    import polars as pl
    import requests

    DB_FILE = Path(__file__).parent / "db" / "database.duckdb"
    OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
    MODEL = "deepseek/deepseek-v4.1-flash-1017"  # the only model the class key allows
    YEAR_OFFSET_DAYS = 364  # 52 weeks, so every day lines up with the same weekday last year

    DAILY_NUMBERS_SQL = """
        SELECT b.booking_date,
               COUNT(*) AS bookings,
               SUM(b.spend) AS revenue,
               SUM(CASE WHEN c.is_student THEN 1 ELSE 0 END) AS student_bookings,
               MAX(h.name) AS holiday,
               MAX(sb.name) AS school_break
        FROM bookings AS b
        JOIN customers AS c ON c.customer_id = b.customer_id
        LEFT JOIN holidays AS h ON h.holiday_date = b.booking_date
        LEFT JOIN school_breaks AS sb ON b.booking_date BETWEEN sb.start_date AND sb.end_date
        WHERE b.booking_date BETWEEN ? AND ?
        GROUP BY b.booking_date
        ORDER BY b.booking_date
    """

    def get_data_range():
        """Return the first and last day that have bookings."""
        with duckdb.connect(str(DB_FILE), read_only=True) as connection:
            first_day, last_day = connection.execute(
                "SELECT MIN(booking_date), MAX(booking_date) FROM bookings"
            ).fetchone()
        return first_day, last_day

    def get_daily_numbers(start_day, end_day):
        """Bookings, revenue and student bookings per day, plus the holiday and school break of that day."""
        with duckdb.connect(str(DB_FILE), read_only=True) as connection:
            cursor = connection.execute(DAILY_NUMBERS_SQL, [start_day, end_day])
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
        return pl.DataFrame(rows, schema=columns, orient="row")

    def ask_openrouter(system_prompt, user_text):
        """Send one question to the AI model through OpenRouter and return its text answer."""
        api_key = os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("The OPENROUTER_API_KEY environment variable is not set.")
        response = requests.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": MODEL,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_text},
                ],
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def clean_dates(start_day, end_day, first_day, last_day):
        """Put the dates in order and keep them inside the days we have data for."""
        if start_day > end_day:
            start_day, end_day = end_day, start_day
        start_day = max(start_day, first_day)
        end_day = min(end_day, last_day)
        if start_day > end_day:
            raise ValueError("That period is outside the dates we have data for.")
        return start_day, end_day

    def question_to_dates(question, first_day, last_day):
        """AI step 1: turn the owner's question into a start date and an end date."""
        system_prompt = (
            "You help the owner of a padel club. Turn the question into the date range it is about. "
            f"Booking data runs from {first_day} to {last_day}, and today is {last_day}. "
            'Reply with ONLY JSON like {"start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}. '
            "If the question names no period, use the last 14 days."
        )
        reply = ask_openrouter(system_prompt, question)
        reply = reply.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        answer = json.loads(reply)
        start_day = date.fromisoformat(answer["start_date"])
        end_day = date.fromisoformat(answer["end_date"])
        return clean_dates(start_day, end_day, first_day, last_day)

    def summarize_period(daily):
        """Add up one period: total bookings, revenue, and the share of bookings made by students."""
        bookings = int(daily["bookings"].sum())
        return {
            "days": daily.height,
            "bookings": bookings,
            "revenue": int(daily["revenue"].sum()),
            "student_share": round(100 * int(daily["student_bookings"].sum()) / bookings),
            "holidays": sorted(set(daily["holiday"].drop_nulls().to_list())),
            "school_breaks": sorted(set(daily["school_break"].drop_nulls().to_list())),
        }

    def percent_change(now, before):
        return round(100 * (now - before) / before, 1)

    def write_suggestion(question, this_year, last_year):
        """AI step 2: turn the numbers into three short suggestions for the owner."""
        facts = {"question": question, "this_period": this_year}
        if last_year is not None:
            facts["same_days_last_year"] = last_year
            facts["bookings_change_percent"] = percent_change(this_year["bookings"], last_year["bookings"])
            facts["revenue_change_percent"] = percent_change(this_year["revenue"], last_year["revenue"])
        else:
            facts["note"] = "There is no data for the same days last year, so there is no comparison."
        system_prompt = (
            "You advise the owner of a padel club. Using ONLY the facts you are given, write exactly three "
            "short suggestions, each on its own line starting with '- '. "
            "The first is a promotion or pricing idea. The second is about staffing or court scheduling. "
            "The third is something to watch or check next, such as a follow-up question the owner could ask. "
            "Mention holidays or university breaks only if they appear in the facts. "
            "If there is no comparison with last year, say the advice is based on this period alone. "
            "Never invent numbers."
        )
        return ask_openrouter(system_prompt, json.dumps(facts))

    def build_chart_data(this_period, last_year_period):
        """Stack both periods in one table. Last year is shifted forward so the weekdays line up."""
        tables = [
            this_period.with_columns(
                pl.col("booking_date").alias("plot_date"),
                pl.lit("This period").alias("period"),
            )
        ]
        if last_year_period is not None:
            tables.append(
                last_year_period.with_columns(
                    (pl.col("booking_date") + pl.duration(days=YEAR_OFFSET_DAYS)).alias("plot_date"),
                    pl.lit("Same days last year").alias("period"),
                )
            )
        return pl.concat(tables).with_columns(
            pl.col("holiday").fill_null(""),
            pl.col("school_break").fill_null(""),
        )

    def make_chart(chart_data):
        return (
            alt.Chart(chart_data)
            .mark_line(point=True)
            .encode(
                x=alt.X("plot_date:T", title="Day (last year's line is moved forward to match weekdays)"),
                y=alt.Y("bookings:Q", title="Bookings per day"),
                color=alt.Color("period:N", title=None),
                tooltip=[
                    alt.Tooltip("booking_date:T", title="Date"),
                    alt.Tooltip("bookings:Q", title="Bookings"),
                    alt.Tooltip("holiday:N", title="Holiday"),
                    alt.Tooltip("school_break:N", title="University break"),
                ],
            )
            .properties(height=320)
        )

    def build_snapshot():
        """A first look before any question: the last 4 weeks of data next to the same days last year."""
        first_day, last_day = get_data_range()
        start_day = last_day - timedelta(days=27)
        this_summary = summarize_period(get_daily_numbers(start_day, last_day))
        last_year_start = start_day - timedelta(days=YEAR_OFFSET_DAYS)
        has_comparison = last_year_start >= first_day
        last_summary = None
        if has_comparison:
            last_year_end = last_day - timedelta(days=YEAR_OFFSET_DAYS)
            last_summary = summarize_period(get_daily_numbers(last_year_start, last_year_end))

        def card(label, now, before, format_value):
            if before is None:
                return mo.stat(label=label, value=format_value(now), caption="No comparison available", bordered=True)
            change = percent_change(now, before)
            return mo.stat(
                label=label,
                value=format_value(now),
                caption=f"{change:+}% vs same days last year ({format_value(before)})",
                direction="increase" if change >= 0 else "decrease",
                bordered=True,
            )

        def average_spend(summary):
            return summary["revenue"] / summary["bookings"]

        before = last_summary
        return mo.vstack(
            [
                mo.md(f"### Snapshot: the last 4 weeks ({start_day} to {last_day})"),
                mo.hstack(
                    [
                        card("Bookings", this_summary["bookings"], before and before["bookings"], lambda v: f"{v:,.0f}"),
                        card("Revenue", this_summary["revenue"], before and before["revenue"], lambda v: f"${v:,.0f}"),
                        card(
                            "Average spend per booking",
                            average_spend(this_summary),
                            before and average_spend(before),
                            lambda v: f"${v:,.2f}",
                        ),
                        card(
                            "Bookings by students",
                            this_summary["student_share"],
                            before and before["student_share"],
                            lambda v: f"{v:.0f}%",
                        ),
                    ],
                    justify="start",
                ),
            ]
        )


@app.cell
def _():
    mo.md(
        """
        # PadelHub Planner
        Ask a question about your bookings in plain English. The planner finds the dates,
        compares them with the same days last year, and suggests what to do.

        *Example: "How were bookings over Thanksgiving week?" or "How did the last two weeks go?"*
        """
    )
    return


@app.cell
def _():
    build_snapshot()
    return


@app.cell
def _():
    question_form = mo.ui.text_area(
        placeholder="Type your question here...",
        full_width=True,
        rows=2,
    ).form(submit_button_label="Ask")
    question_form
    return (question_form,)


@app.cell
def _(question_form):
    mo.stop(question_form.value is None, mo.md("_Ask a question above to see the numbers._"))
    question = question_form.value
    first_day, last_day = get_data_range()
    try:
        start_day, end_day = question_to_dates(question, first_day, last_day)
    except Exception as problem:
        mo.stop(
            True,
            mo.callout(mo.md(f"I could not work out the dates for that question. Details: `{problem}`"), kind="danger"),
        )
    last_year_start = start_day - timedelta(days=YEAR_OFFSET_DAYS)
    last_year_end = end_day - timedelta(days=YEAR_OFFSET_DAYS)
    has_comparison = last_year_start >= first_day
    return end_day, first_day, has_comparison, last_year_end, last_year_start, question, start_day


@app.cell
def _(end_day, has_comparison, last_year_end, last_year_start, start_day):
    this_period = get_daily_numbers(start_day, end_day)
    mo.stop(this_period.is_empty(), mo.md("_No bookings found for that period._"))
    this_summary = summarize_period(this_period)
    if has_comparison:
        last_year_period = get_daily_numbers(last_year_start, last_year_end)
        last_summary = summarize_period(last_year_period)
    else:
        last_year_period = None
        last_summary = None
    return last_summary, last_year_period, this_period, this_summary


@app.cell
def _(end_day, first_day, last_summary, start_day, this_summary):
    if last_summary is None:
        comparison_note = mo.callout(
            mo.md(
                f"There is no data for the same days last year (data starts {first_day}), "
                "so these numbers are shown without a comparison."
            ),
            kind="warn",
        )
        bookings_caption = "No comparison available"
        revenue_caption = "No comparison available"
        student_caption = "No comparison available"
        bookings_direction = None
        revenue_direction = None
    else:
        bookings_change = percent_change(this_summary["bookings"], last_summary["bookings"])
        revenue_change = percent_change(this_summary["revenue"], last_summary["revenue"])
        comparison_note = mo.md("")
        bookings_caption = f"{bookings_change:+}% vs same days last year ({last_summary['bookings']:,})"
        revenue_caption = f"{revenue_change:+}% vs same days last year (${last_summary['revenue']:,})"
        student_caption = f"{last_summary['student_share']}% last year"
        bookings_direction = "increase" if bookings_change >= 0 else "decrease"
        revenue_direction = "increase" if revenue_change >= 0 else "decrease"
    mo.vstack(
        [
            mo.md(f"## {start_day} to {end_day}"),
            comparison_note,
            mo.hstack(
                [
                    mo.stat(
                        label="Bookings",
                        value=f"{this_summary['bookings']:,}",
                        caption=bookings_caption,
                        direction=bookings_direction,
                        bordered=True,
                    ),
                    mo.stat(
                        label="Revenue",
                        value=f"${this_summary['revenue']:,}",
                        caption=revenue_caption,
                        direction=revenue_direction,
                        bordered=True,
                    ),
                    mo.stat(
                        label="Bookings by students",
                        value=f"{this_summary['student_share']}%",
                        caption=student_caption,
                        bordered=True,
                    ),
                ],
                justify="start",
            ),
        ]
    )
    return


@app.cell
def _(last_year_period, this_period):
    chart_data = build_chart_data(this_period, last_year_period)
    mo.ui.altair_chart(make_chart(chart_data))
    return


@app.cell
def _(last_summary, question, this_summary):
    try:
        suggestion = write_suggestion(question, this_summary, last_summary)
        suggestion_box = mo.callout(mo.md(f"**Suggestions**\n\n{suggestion}"), kind="success")
    except Exception as problem:
        suggestion_box = mo.callout(mo.md(f"I could not write a suggestion. Details: `{problem}`"), kind="warn")
    suggestion_box
    return


if __name__ == "__main__":
    app.run()