"""SQL queries used by the three flight dashboard charts."""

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
