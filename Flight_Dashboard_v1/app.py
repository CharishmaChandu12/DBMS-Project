from datetime import date
from decimal import Decimal
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from pymysql import MySQLError
from pymysql.err import OperationalError, ProgrammingError

import queries as sql

from db import query
from queries import (
    AIRPORT_CONGESTION_SQL,
    TIME_BLOCK_DELAY_SQL,
    AIRPORT_TRAFFIC_SQL,
    AIRLINE_OPTIONS_SQL,
    STATE_OPTIONS_SQL,
    KPI_SQL,
)

app = Flask(__name__)

DEFAULT_START = "2026-01-01"
DEFAULT_END = "2026-06-30"


def valid_date(value, fallback):
    try:
        date.fromisoformat(value)
        return value
    except (TypeError, ValueError):
        return fallback


@app.route("/")
def dashboard():
    start_date = valid_date(request.args.get("start_date"), DEFAULT_START)
    end_date = valid_date(request.args.get("end_date"), DEFAULT_END)
    if start_date > end_date:
        start_date, end_date = DEFAULT_START, DEFAULT_END
    airline = request.args.get("airline", "ALL")
    state = request.args.get("state", "ALL")

    try:
        kpi_rows = query(KPI_SQL, (start_date, end_date, start_date, end_date))
        kpis = kpi_rows[0] if kpi_rows else {
            "TOTAL_FLIGHTS": 0,
            "TOTAL_AIRPORTS": 0,
            "AVG_ARRIVAL_DELAY": None,
        }

        congestion = query(AIRPORT_CONGESTION_SQL, (start_date, end_date))
        time_blocks = query(
            TIME_BLOCK_DELAY_SQL,
            (start_date, end_date, airline, airline),
        )
        traffic = query(AIRPORT_TRAFFIC_SQL, (state, state))
        airlines = query(AIRLINE_OPTIONS_SQL)
        states = query(STATE_OPTIONS_SQL)

        error_message = None
    except Exception as exc:
        # Show a useful message in the browser during setup/debugging.
        kpis = {"TOTAL_FLIGHTS": 0, "TOTAL_AIRPORTS": 0, "AVG_ARRIVAL_DELAY": None}
        congestion, time_blocks, traffic, airlines, states = [], [], [], [], []
        error_message = str(exc)

    return render_template(
        "dashboard.html",
        kpis=kpis,
        congestion=congestion,
        time_blocks=time_blocks,
        traffic=traffic,
        airlines=airlines,
        states=states,
        start_date=start_date,
        end_date=end_date,
        selected_airline=airline,
        selected_state=state,
        error_message=error_message,
    )


def load_chart(statement, params=None, alternative=None):
    try:
        try:
            rows = query(statement, params)
        except (ProgrammingError, OperationalError) as error:
            if alternative is None or error.args[0] not in (1054, 1146):
                raise
            rows = query(alternative, params)
    except MySQLError:
        app.logger.exception("Dashboard query failed")
        return {"error": "Could not load data from MySQL.", "rows": []}

    return {
        "error": None,
        "rows": [
            {
                key: value.isoformat() if isinstance(value, date)
                else float(value) if isinstance(value, Decimal) else value
                for key, value in row.items()
            }
            for row in rows
        ],
    }


@app.after_request
def add_overview_navigation(response):
    # The original template has no extension blocks. Add shared navigation at render time.
    if request.endpoint == "dashboard" and response.mimetype == "text/html" and response.status_code == 200:
        html = response.get_data(as_text=True)
        marker = '<div class="page">'
        response.set_data(html.replace(
            marker, marker + render_template("analysis_navigation.html"), 1
        ))
    return response


# Routes & aircraft — Swathi
def daily_filters():
    carrier = request.args.get("carrier", 19805, type=int)
    if not 1 <= carrier <= 2147483647:
        carrier = 19805
    start = valid_date(request.args.get("start_date"), "2026-02-01")
    end = valid_date(request.args.get("end_date"), "2026-04-12")
    if start > end:
        start, end = "2026-02-01", "2026-04-12"
    return carrier, start, end


@app.get("/api/daily-flights")
def daily_flights():
    carrier, start, end = daily_filters()
    result = load_chart(sql.DAILY, (carrier, start, end))
    payload = {**result, "carrier": carrier, "start_date": start, "end_date": end}
    return jsonify(payload), 503 if result["error"] else 200


@app.get("/routes-and-aircraft")
def routes_and_aircraft():
    carrier, start, end = daily_filters()
    carriers = load_chart(sql.CARRIERS)["rows"]
    image = Path(app.static_folder) / "composite-index-comparison.png"
    return render_template(
        "analysis_page.html", sections={
            "routes": load_chart(sql.ROUTES),
            "fleet": load_chart(sql.FLEET_WITH_NAMES, alternative=sql.FLEET),
            "daily": load_chart(sql.DAILY, (carrier, start, end)),
        }, carrier=carrier, start=start, end=end,
        carriers=sorted({carrier, *(row["OP_CARRIER_AIRLINE_ID"] for row in carriers)}),
        has_image=image.is_file(),
    )


# Departures & monthly totals — Priyanka
@app.get("/departures-and-monthly")
def departures_and_monthly():
    return render_template(
        "analysis_page.html", sections={
            "departures": load_chart(sql.DEPARTURES, alternative=sql.DEPARTURES_IATA),
            "monthly": load_chart(sql.MONTHLY, alternative=sql.MONTHLY_NAMED),
        },
    )


if __name__ == "__main__":
    app.run(debug=True, port=5001)
