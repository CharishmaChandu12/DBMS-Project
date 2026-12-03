"""SQL queries used by the three flight dashboard charts."""
# Overview - Charishma
# Chart 1: Airport activity and long taxi-out percentage.
# The percentage is pooled across all eligible flights in the selected dates.
AIRPORT_CONGESTION_SQL = """
WITH AirportDailyStats AS (
    SELECT
        r.ORIGIN_AIRPORT_ID,
        ap.CITY_NAME,
        f.FL_DATE,
        COUNT(*) AS DAILY_DEPARTURES,
        SUM(CASE WHEN fp.TAXI_OUT >= 15 THEN 1 ELSE 0 END) AS DAILY_LONG_TAXI
    FROM Flights f
    JOIN FlightPerformance fp ON f.FLIGHT_ID = fp.FLIGHT_ID
    JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
    JOIN Airports ap ON r.ORIGIN_AIRPORT_ID = ap.AIRPORT_ID
    WHERE f.CANCELLED = 0
      AND f.DIVERTED = 0
      AND fp.TAXI_OUT IS NOT NULL
      AND f.FL_DATE BETWEEN %s AND %s
    GROUP BY r.ORIGIN_AIRPORT_ID, ap.CITY_NAME, f.FL_DATE
),
AirportSummary AS (
    SELECT
        ORIGIN_AIRPORT_ID,
        CITY_NAME,
        SUM(DAILY_DEPARTURES) AS TOTAL_DEPARTURES,
        ROUND(AVG(DAILY_DEPARTURES), 2) AS AVG_DAILY_DEPARTURES,
        ROUND(SUM(DAILY_LONG_TAXI) / SUM(DAILY_DEPARTURES) * 100, 2)
            AS LONG_TAXI_OUT_PCT
    FROM AirportDailyStats
    GROUP BY ORIGIN_AIRPORT_ID, CITY_NAME
    HAVING SUM(DAILY_DEPARTURES) >= 1000
)
SELECT
    ORIGIN_AIRPORT_ID,
    CITY_NAME,
    TOTAL_DEPARTURES,
    AVG_DAILY_DEPARTURES,
    LONG_TAXI_OUT_PCT
FROM AirportSummary
ORDER BY AVG_DAILY_DEPARTURES DESC;
"""

# Chart 2: Arrival delay by scheduled departure time block.
# CRS_DEP_TIME is in HHMM format (for example, 830 means 8:30 AM),
# so the hour is extracted with FLOOR(value / 100), not HOUR(value).
TIME_BLOCK_DELAY_SQL = """
WITH TimeBlockDelayStats AS (
    SELECT
        CASE
            WHEN FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 0 AND 3 THEN 'Overnight'
            WHEN FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 4 AND 7 THEN 'Early Morning'
            WHEN FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 8 AND 11 THEN 'Morning'
            WHEN FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 12 AND 15 THEN 'Afternoon'
            WHEN FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 16 AND 19 THEN 'Evening'
            WHEN FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 20 AND 23 THEN 'Night'
        END AS TIME_BLOCK,
        COUNT(*) AS TOTAL_FLIGHTS,
        ROUND(AVG(fp.ARR_DELAY), 2) AS AVG_ARRIVAL_DELAY,
        ROUND(AVG(CASE WHEN fp.ARR_DELAY >= 15 THEN 1.0 ELSE 0.0 END) * 100, 2)
            AS DELAYED_FLIGHT_PCT
    FROM Flights f
    JOIN FlightPerformance fp ON f.FLIGHT_ID = fp.FLIGHT_ID
    LEFT JOIN Airlines al ON f.OP_CARRIER_AIRLINE_ID = al.OP_CARRIER_AIRLINE_ID
    WHERE f.CANCELLED = 0
      AND f.DIVERTED = 0
      AND fp.CRS_DEP_TIME IS NOT NULL
      AND fp.ARR_DELAY IS NOT NULL
      AND f.FL_DATE BETWEEN %s AND %s
      AND (%s = 'ALL' OR al.OP_UNIQUE_CARRIER = %s)
      AND FLOOR(fp.CRS_DEP_TIME / 100) BETWEEN 0 AND 23
    GROUP BY TIME_BLOCK
),
RankedTimeBlocks AS (
    SELECT
        TIME_BLOCK,
        TOTAL_FLIGHTS,
        AVG_ARRIVAL_DELAY,
        DELAYED_FLIGHT_PCT,
        RANK() OVER (ORDER BY AVG_ARRIVAL_DELAY DESC) AS DELAY_RANK
    FROM TimeBlockDelayStats
)
SELECT
    TIME_BLOCK,
    TOTAL_FLIGHTS,
    AVG_ARRIVAL_DELAY,
    DELAYED_FLIGHT_PCT,
    DELAY_RANK
FROM RankedTimeBlocks
ORDER BY CASE TIME_BLOCK
    WHEN 'Overnight' THEN 1
    WHEN 'Early Morning' THEN 2
    WHEN 'Morning' THEN 3
    WHEN 'Afternoon' THEN 4
    WHEN 'Evening' THEN 5
    WHEN 'Night' THEN 6
END;
"""

# Chart 3: Compare incoming and outgoing flights using the AirportTrafficBalance view.
# The IN subquery keeps airports where the incoming and outgoing totals differ.
AIRPORT_TRAFFIC_SQL = """
SELECT
    AIRPORT_ID,
    IATA_CODE,
    CITY_NAME,
    STATE_ABR,
    OUTGOING_FLIGHTS,
    INCOMING_FLIGHTS,
    INCOMING_FLIGHTS - OUTGOING_FLIGHTS AS FLIGHT_DIFFERENCE,
    CASE
        WHEN INCOMING_FLIGHTS > OUTGOING_FLIGHTS THEN 'More Incoming Flights'
        WHEN OUTGOING_FLIGHTS > INCOMING_FLIGHTS THEN 'More Outgoing Flights'
        ELSE 'Balanced Traffic'
    END AS TRAFFIC_STATUS
FROM AirportTrafficBalance
WHERE AIRPORT_ID IN (
    SELECT AIRPORT_ID
    FROM AirportTrafficBalance
    WHERE INCOMING_FLIGHTS <> OUTGOING_FLIGHTS
)
AND (%s = 'ALL' OR STATE_ABR = %s)
ORDER BY ABS(INCOMING_FLIGHTS - OUTGOING_FLIGHTS) DESC
LIMIT 10;
"""

AIRLINE_OPTIONS_SQL = """
SELECT DISTINCT OP_UNIQUE_CARRIER
FROM Airlines
ORDER BY OP_UNIQUE_CARRIER;
"""

STATE_OPTIONS_SQL = """
SELECT DISTINCT STATE_ABR
FROM Airports
WHERE STATE_ABR IS NOT NULL AND STATE_ABR <> ''
ORDER BY STATE_ABR;
"""

KPI_SQL = """
SELECT
    COUNT(*) AS TOTAL_FLIGHTS,
    (SELECT COUNT(*) FROM Airports) AS TOTAL_AIRPORTS,
    (SELECT ROUND(AVG(fp.ARR_DELAY), 2)
     FROM Flights f2
     JOIN FlightPerformance fp ON f2.FLIGHT_ID = fp.FLIGHT_ID
     WHERE f2.CANCELLED = 0
       AND f2.DIVERTED = 0
       AND fp.ARR_DELAY IS NOT NULL
       AND f2.FL_DATE BETWEEN %s AND %s) AS AVG_ARRIVAL_DELAY
FROM Flights f
WHERE f.FL_DATE BETWEEN %s AND %s
  AND f.CANCELLED = 0
  AND f.DIVERTED = 0;;
"""


# Routes & aircraft — Swathi
# Chart 1: Airport pairs by difference in average airborne time
ROUTES = """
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
"""

# Chart 2: Aircraft usage by airline
FLEET = """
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
"""

FLEET_WITH_NAMES = FLEET.replace(
    "a.OP_UNIQUE_CARRIER AS carrier_code,",
    "a.OP_UNIQUE_CARRIER AS carrier_code, an.NAME AS carrier_name,",
).replace(
    "ORDER BY carrier_code, aircraft_position;",
    """LEFT JOIN AirlineNames AS an ON an.OP_CARRIER_AIRLINE_ID = ad.OP_CARRIER_AIRLINE_ID
ORDER BY carrier_code, aircraft_position;""",
)

# Chart 3: Total flights by airline and date
DAILY = """
SELECT f.FL_DATE, COUNT(*) AS flights, SUM(f.CANCELLED) AS cancelled
FROM Flights AS f
WHERE f.OP_CARRIER_AIRLINE_ID = %s AND f.FL_DATE BETWEEN %s AND %s
GROUP BY f.FL_DATE
ORDER BY f.FL_DATE;
"""

CARRIERS = """
SELECT DISTINCT OP_CARRIER_AIRLINE_ID
FROM Airlines
WHERE OP_CARRIER_AIRLINE_ID IS NOT NULL
ORDER BY OP_CARRIER_AIRLINE_ID;
"""


# Departures & monthly totals — Priyanka
# Chart 1: Top 10 airports by departures
DEPARTURES = """
SELECT a.AIRPORT_CODE AS airport_code,
       SUBSTRING_INDEX(an.CITY_NAME, ', ', 1) AS city_name,
       s.STATE_CODE AS state_code, COUNT(*) AS total_departures
FROM Flights f
JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
JOIN Airports a ON r.ORIGIN_AIRPORT_ID = a.AIRPORT_ID
LEFT JOIN AirportNames an ON a.AIRPORT_ID = an.AIRPORT_ID
LEFT JOIN `State` s ON an.STATE_NAME = s.STATE_NAME
GROUP BY a.AIRPORT_CODE, SUBSTRING_INDEX(an.CITY_NAME, ', ', 1), s.STATE_CODE
ORDER BY total_departures DESC
LIMIT 10;
"""

DEPARTURES_IATA = """
SELECT a.IATA_CODE AS airport_code,
       SUBSTRING_INDEX(a.CITY_NAME, ', ', 1) AS city_name,
       a.STATE_ABR AS state_code, COUNT(*) AS total_departures
FROM Flights f
JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
JOIN Airports a ON r.ORIGIN_AIRPORT_ID = a.AIRPORT_ID
GROUP BY a.IATA_CODE, SUBSTRING_INDEX(a.CITY_NAME, ', ', 1), a.STATE_ABR
ORDER BY total_departures DESC
LIMIT 10;
"""

# Chart 2: Monthly flights, cancellations, and diversions
MONTHLY = """
SELECT CASE WHEN tp.`MONTH` IS NULL THEN 'All Months' ELSE MAX(tp.MONTH_NAME) END AS month_name,
       MIN(MONTH(tp.FL_DATE)) AS month_order, COUNT(*) AS total_flights,
       SUM(f.CANCELLED) AS cancelled_flights, SUM(f.DIVERTED) AS diverted_flights
FROM Flights f
JOIN TimePeriod tp ON f.FL_DATE = tp.FL_DATE
GROUP BY tp.`MONTH` WITH ROLLUP;
"""

MONTHLY_NAMED = MONTHLY.replace('MAX(tp.MONTH_NAME)', 'MAX(tp.`MONTH`)')
