from datetime import date
from flask import Flask, render_template, request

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


if __name__ == "__main__":
    app.run(debug=True, port=5001)
