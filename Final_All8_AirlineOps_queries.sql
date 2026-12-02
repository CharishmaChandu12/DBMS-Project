-- Airline Carrier Performance Analysis
-- MySQL 8.0.18 or later for EXPLAIN ANALYZE in Query 8
USE carrier_performance;

-- Query 1: Directional Differences in Average Airborne Time
-- Identify high-volume airport pairs with the largest differences in average airborne time between directions.
-- Use these differences to prioritize reviews of direction-specific schedule assumptions.

WITH directional_times AS (
    SELECT
        oa.IATA_CODE AS origin,
        da.IATA_CODE AS dest,
        AVG(fp.AIR_TIME) AS avg_air
    FROM Flights AS f
    JOIN Routes AS rt
        ON rt.ROUTE_ID = f.ROUTE_ID
    JOIN Airports AS oa
        ON oa.AIRPORT_ID = rt.ORIGIN_AIRPORT_ID
    JOIN Airports AS da
        ON da.AIRPORT_ID = rt.DEST_AIRPORT_ID
    LEFT JOIN FlightPerformance AS fp
        ON fp.FLIGHT_ID = f.FLIGHT_ID
    WHERE f.CANCELLED = 0
      AND f.DIVERTED = 0
    GROUP BY oa.IATA_CODE, da.IATA_CODE
    HAVING COUNT(*) > 2000
)
SELECT
    a.origin AS airport_a,
    a.dest AS airport_b,
    ROUND(a.avg_air) AS a_to_b_min,
    ROUND(b.avg_air) AS b_to_a_min,
    ROUND(a.avg_air - b.avg_air) AS diff_min
FROM directional_times AS a
JOIN directional_times AS b
    ON a.origin = b.dest
   AND a.dest = b.origin
WHERE a.origin < a.dest
ORDER BY ABS(a.avg_air - b.avg_air) DESC
LIMIT 20;

-- Query 2: Late-Arriving Aircraft Delays by Scheduled Departure Hour
-- Identify departure hours with the most flight records that have a reported late-aircraft delay field.
-- Use the share of delay minutes attributable to late aircraft to prioritize turnaround reviews.

WITH delay_by_flight AS (
    SELECT
        FLIGHT_ID,
        SUM(CASE WHEN DELAY_ID = 5 THEN COALESCE(MINUTES, 0) ELSE 0 END)
            AS late_aircraft_minutes,
        SUM(MINUTES) AS total_delay_minutes
    FROM FlightDelay
    WHERE DELAY_ID BETWEEN 1 AND 5
    GROUP BY FLIGHT_ID
)
SELECT
    HOUR(fp.CRS_DEP_TIME) AS dep_hour,
    COUNT(*) AS delayed_flights,
    ROUND(
        100.0 * SUM(d.late_aircraft_minutes)
        / NULLIF(SUM(d.total_delay_minutes), 0),
        1
    ) AS pct_late_aircraft
FROM FlightPerformance AS fp
JOIN delay_by_flight AS d
    ON d.FLIGHT_ID = fp.FLIGHT_ID
GROUP BY HOUR(fp.CRS_DEP_TIME)
ORDER BY delayed_flights DESC, dep_hour
LIMIT 10;

-- Query 3: Monthly Cancellation Trends and Weather Share
-- Compare monthly cancellation rates and measure the percentage attributable to weather.
-- Use month-over-month changes and the mix of reported causes to guide disruption planning.

WITH monthly AS (
    SELECT
        t.`MONTH`,
        COUNT(*) AS flights,
        ROUND(100.0 * AVG(f.CANCELLED), 2) AS cancel_pct,
        ROUND(
            100.0 * SUM(CASE WHEN fp.CANCELLATION_CODE = 'B' THEN 1 ELSE 0 END)
            / NULLIF(SUM(f.CANCELLED), 0),
            1
        ) AS weather_share_pct
    FROM Flights AS f
    JOIN TimePeriod AS t
        ON t.FL_DATE = f.FL_DATE
    LEFT JOIN FlightPerformance AS fp
        ON fp.FLIGHT_ID = f.FLIGHT_ID
    GROUP BY t.`MONTH`
)
SELECT
    m.`MONTH`,
    m.flights,
    m.cancel_pct,
    m.weather_share_pct,
    ROUND(m.cancel_pct - p.cancel_pct, 2) AS mom_change_pts
FROM monthly AS m
LEFT JOIN monthly AS p
    ON p.`MONTH` = m.`MONTH` - 1
ORDER BY m.`MONTH`;

-- Query 4: Route Recovery After Late Departures
-- Identify routes where flights leaving at least 30 minutes late often arrive less than 15 minutes late.
-- Compare route recovery rates with the network benchmark to prioritize schedule reviews.

WITH late_flights AS (
    SELECT
        f.ROUTE_ID,
        fp.ARR_DEL15
    FROM Flights AS f
    JOIN FlightPerformance AS fp
        ON fp.FLIGHT_ID = f.FLIGHT_ID
    WHERE fp.DEP_DELAY >= 30
      AND f.CANCELLED = 0
      AND f.DIVERTED = 0
)
SELECT
    oa.IATA_CODE AS origin,
    da.IATA_CODE AS dest,
    COUNT(*) AS late_deps,
    ROUND(100.0 * AVG(lf.ARR_DEL15 = 0), 1) AS recovery_pct
FROM late_flights AS lf
JOIN Routes AS r
    ON r.ROUTE_ID = lf.ROUTE_ID
JOIN Airports AS oa
    ON oa.AIRPORT_ID = r.ORIGIN_AIRPORT_ID
JOIN Airports AS da
    ON da.AIRPORT_ID = r.DEST_AIRPORT_ID
GROUP BY oa.IATA_CODE, da.IATA_CODE
HAVING late_deps >= 50
   AND recovery_pct > (
       SELECT 100.0 * AVG(ARR_DEL15 = 0)
       FROM late_flights
   )
ORDER BY recovery_pct DESC
LIMIT 5;

-- Query 5: Aircraft Usage Concentration by Airline
-- Rank aircraft by recorded departures and measure how much activity the most-used aircraft account for.
-- Use the rankings and cumulative shares to support fleet utilization and maintenance reviews.

WITH aircraft_departures AS (
    SELECT
        f.OP_CARRIER_AIRLINE_ID,
        TRIM(f.TAIL_NUM) AS tail_number,
        COUNT(*) AS departures
    FROM Flights AS f
    JOIN FlightPerformance AS fp ON fp.FLIGHT_ID = f.FLIGHT_ID
    WHERE f.OP_CARRIER_AIRLINE_ID IS NOT NULL
      AND NULLIF(TRIM(f.TAIL_NUM), '') IS NOT NULL
      AND fp.DEP_TIME IS NOT NULL
    GROUP BY f.OP_CARRIER_AIRLINE_ID, TRIM(f.TAIL_NUM)
)
SELECT
    a.OP_UNIQUE_CARRIER AS carrier_code,
    ad.tail_number,
    ad.departures,
    ROW_NUMBER() OVER (
        PARTITION BY ad.OP_CARRIER_AIRLINE_ID
        ORDER BY ad.departures DESC, ad.tail_number
    ) AS aircraft_position,
    ROUND(
        100.0 * SUM(ad.departures) OVER (
            PARTITION BY ad.OP_CARRIER_AIRLINE_ID
            ORDER BY ad.departures DESC, ad.tail_number
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / SUM(ad.departures) OVER (
            PARTITION BY ad.OP_CARRIER_AIRLINE_ID
        ),
        2
    ) AS cumulative_departure_pct
FROM aircraft_departures AS ad
JOIN Airlines AS a ON a.OP_CARRIER_AIRLINE_ID = ad.OP_CARRIER_AIRLINE_ID
ORDER BY carrier_code, aircraft_position;

-- Query 6: Top Five Airport Hours for Taxi-Out Congestion
-- Flag scheduled departure hours when taxi-out time is unusually high for the airport.
-- Use each airport's own benchmark to identify departure windows for operational review.

-- View setup. Run this statement if the view needs to be created or updated.
CREATE OR REPLACE VIEW vw_flight_detail AS
SELECT
    f.FLIGHT_ID,
    f.FL_DATE,
    t.`YEAR`,
    t.`QUARTER`,
    t.`MONTH`,
    t.DAY_OF_WEEK,
    an.NAME AS airline,
    f.OP_CARRIER_FL_NUM,
    f.TAIL_NUM,
    oa.IATA_CODE AS origin,
    oan.NAME AS origin_airport_name,
    os.STATE_NM AS origin_state,
    da.IATA_CODE AS dest,
    dan.NAME AS dest_airport_name,
    ds.STATE_NM AS dest_state,
    r.DISTANCE,
    f.CANCELLED,
    f.DIVERTED,
    cr.DESCRIPTION AS cancel_reason,
    p.CRS_DEP_TIME,
    p.DEP_TIME,
    p.DEP_DELAY,
    p.TAXI_OUT,
    p.TAXI_IN,
    p.CRS_ARR_TIME,
    p.ARR_TIME,
    p.ARR_DELAY,
    p.ARR_DEL15,
    p.AIR_TIME
FROM Flights AS f
JOIN TimePeriod AS t ON t.FL_DATE = f.FL_DATE
JOIN AirlineNames AS an ON an.OP_CARRIER_AIRLINE_ID = f.OP_CARRIER_AIRLINE_ID
JOIN Routes AS r ON r.ROUTE_ID = f.ROUTE_ID
JOIN Airports AS oa ON oa.AIRPORT_ID = r.ORIGIN_AIRPORT_ID
LEFT JOIN AirportNames AS oan ON oan.AIRPORT_ID = oa.AIRPORT_ID
JOIN States AS os ON os.STATE_ABR = oa.STATE_ABR
JOIN Airports AS da ON da.AIRPORT_ID = r.DEST_AIRPORT_ID
LEFT JOIN AirportNames AS dan ON dan.AIRPORT_ID = da.AIRPORT_ID
JOIN States AS ds ON ds.STATE_ABR = da.STATE_ABR
LEFT JOIN FlightPerformance AS p ON p.FLIGHT_ID = f.FLIGHT_ID
LEFT JOIN CancellationReasons AS cr ON cr.CANCELLATION_CODE = p.CANCELLATION_CODE;

SELECT origin, dep_hour, deps, avg_taxi, airport_norm, congestion_index
FROM (
    SELECT
        origin,
        dep_hour,
        deps,
        avg_taxi,
        ROUND(AVG(avg_taxi) OVER (PARTITION BY origin), 1) AS airport_norm,
        ROUND(avg_taxi / AVG(avg_taxi) OVER (PARTITION BY origin), 2) AS congestion_index
    FROM (
        SELECT
            origin,
            HOUR(CRS_DEP_TIME) AS dep_hour,
            COUNT(*) AS deps,
            ROUND(AVG(TAXI_OUT), 1) AS avg_taxi
        FROM vw_flight_detail
        WHERE CANCELLED = 0
        GROUP BY origin, HOUR(CRS_DEP_TIME)
        HAVING COUNT(*) >= 150
    ) AS hourly
) AS scored
WHERE congestion_index >= 1.4
ORDER BY congestion_index DESC
LIMIT 5;

-- Query 7: Daily Cancellation Spikes Relative to Recent History
-- Identify days with unusually high cancellation rates compared with recent operations.
-- Prioritize reviews of disruptions that affected at least 200 flights and exceeded three times the baseline.

WITH daily AS (
    SELECT
        FL_DATE,
        COUNT(*) AS flights,
        SUM(CANCELLED) AS cancelled,
        100 * AVG(CANCELLED) AS cancel_pct
    FROM Flights
    GROUP BY FL_DATE
),
rated AS (
    SELECT
        FL_DATE,
        flights,
        cancelled,
        cancel_pct,
        AVG(cancel_pct) OVER (
            ORDER BY FL_DATE ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
        ) AS base_28d,
        COUNT(*) OVER (
            ORDER BY FL_DATE ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
        ) AS hist_days,
        AVG(cancel_pct) OVER (
            ORDER BY FL_DATE ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS ma_7d
    FROM daily
)
SELECT
    FL_DATE,
    flights,
    cancelled,
    ROUND(cancel_pct, 2) AS cancel_pct,
    ROUND(base_28d, 2) AS baseline,
    ROUND(ma_7d, 2) AS ma_7d,
    ROUND(cancel_pct / NULLIF(base_28d, 0), 1) AS x_baseline
FROM rated
WHERE hist_days >= 14
  AND cancelled >= 200
  AND cancel_pct > 3 * base_28d
ORDER BY x_baseline DESC;

-- Query 8: Composite Index for Airline Lookups by Date Range
-- Retrieve daily flight and cancellation metrics for a selected airline and date range.
-- Evaluate whether an index on airline ID and flight date improves the live Tableau cancellation query.

-- Workbench example.
SELECT
    f.FL_DATE,
    COUNT(*) AS flights,
    SUM(f.CANCELLED) AS cancelled
FROM Flights AS f
WHERE f.OP_CARRIER_AIRLINE_ID = 19805
  AND f.FL_DATE BETWEEN '2026-02-01' AND '2026-04-12'
GROUP BY f.FL_DATE
ORDER BY f.FL_DATE;

-- Run before and after creating index for comparison
EXPLAIN ANALYZE
SELECT f.FL_DATE, SUM(f.CANCELLED) AS cancelled
FROM Flights AS f
WHERE f.OP_CARRIER_AIRLINE_ID = 19930
  AND f.FL_DATE BETWEEN '2026-02-01' AND '2026-04-12'
GROUP BY f.FL_DATE;

-- One-time index setup. Uncomment and run only if the index does not already exist.
-- CREATE INDEX idx_airline_date ON Flights (OP_CARRIER_AIRLINE_ID, FL_DATE);


