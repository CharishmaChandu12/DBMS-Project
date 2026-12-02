USE BTS_Flight_Project;

-- Query 1. List the top 10 airlines that have the best on-time arrival performance.
SELECT
    OP_UNIQUE_CARRIER AS Airline,
    ROUND(AVG(CAST(ARR_DELAY AS DECIMAL(10,2))), 2) AS AvgArrivalDelay
FROM staging_flights
WHERE
    ARR_DELAY IS NOT NULL
    AND ARR_DELAY <> ''
    AND CANCELLED = '0.00'
GROUP BY OP_UNIQUE_CARRIER
ORDER BY AvgArrivalDelay ASC
LIMIT 10;

-- Query 2: List the top 10 origin airports that experience the most departure delays. 
SELECT
    ORIGIN AS AirportCode,
    ORIGIN_CITY_NAME AS City,
    COUNT(*) AS TotalFlights,
    ROUND(AVG(CAST(DEP_DELAY AS DECIMAL(10,2))), 2) AS AvgDepartureDelay
FROM staging_flights
WHERE
    DEP_DELAY IS NOT NULL
    AND DEP_DELAY <> ''
    AND CANCELLED = '0.00'
GROUP BY 
	ORIGIN,
    ORIGIN_CITY_NAME
HAVING COUNT(*) > 1000
ORDER BY AvgDepartureDelay DESC
LIMIT 10;

-- Query 3: Which airlines perform worse than the overall average arrival delay?
SELECT
    OP_UNIQUE_CARRIER AS Airline,
    ROUND(AVG(CAST(ARR_DELAY AS DECIMAL(10,2))), 2) AS AvgDelay
FROM staging_flights
WHERE
    ARR_DELAY <> ''
    AND CANCELLED = '0.00'
GROUP BY OP_UNIQUE_CARRIER
HAVING AVG(CAST(ARR_DELAY AS DECIMAL(10,2))) 
>
(
	SELECT AVG(CAST(ARR_DELAY AS DECIMAL(10,2)))
	FROM staging_flights
	WHERE
		ARR_DELAY <> ''
		AND CANCELLED = '0.00'
)
ORDER BY AvgDelay DESC;

-- Query 4: Which origin airports are served by the greatest number of different airlines, and how many flights and destinations did they have?
SELECT
    ORIGIN AS Airport,
    COUNT(DISTINCT OP_UNIQUE_CARRIER) AS NumberOfAirlines,
    COUNT(*) AS TotalFlights,
    COUNT(DISTINCT DEST) AS NumberOfDestinations
FROM staging_flights
WHERE CANCELLED = '0.00'
GROUP BY ORIGIN
HAVING COUNT(DISTINCT OP_UNIQUE_CARRIER) = (
    SELECT MAX(AirlineCount)
    FROM (
        SELECT
            ORIGIN,
            COUNT(DISTINCT OP_UNIQUE_CARRIER) AS AirlineCount
        FROM staging_flights
        WHERE CANCELLED = '0.00'
        GROUP BY ORIGIN
    ) AS AirportAirlines
);

-- Query 5: Are flights departing from busier airports more likely to experience long taxi-out times (>= 15 minutes)?
WITH AirportDailyStats AS (
	SELECT
		r.ORIGIN_AIRPORT_ID,
        ap.CITY_NAME,
        f.FL_DATE,
        COUNT(*) AS DAILY_DEPARTURES,
        AVG(
			CASE WHEN fp.TAXI_OUT >= 15 THEN 1.0 ELSE 0.0 END
        ) * 100 AS LONG_TAXI_OUT_PCT
	FROM Flights f
    JOIN FlightPerformance fp ON f.FLIGHT_ID = fp.FLIGHT_ID
	JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
	JOIN Airports ap ON r.ORIGIN_AIRPORT_ID = ap.AIRPORT_ID
	WHERE f.CANCELLED = 0
		AND f.DIVERTED = 0
        AND fp.TAXI_OUT IS NOT NULL
	GROUP BY r.ORIGIN_AIRPORT_ID, ap.CITY_NAME, f.FL_DATE
),
AirportSummary AS (
	SELECT
		ORIGIN_AIRPORT_ID,
        CITY_NAME,
        SUM(DAILY_DEPARTURES) AS TOTAL_DEPARTURES,
        ROUND(AVG(DAILY_DEPARTURES), 2) AS AVG_DAILY_DEPARTURES,
        ROUND(AVG(LONG_TAXI_OUT_PCT), 2) AS AVG_LONG_TAXI_OUT_PCT
	FROM AirportDailyStats
    GROUP BY ORIGIN_AIRPORT_ID, CITY_NAME
	HAVING SUM(DAILY_DEPARTURES) >= 1000
)
SELECT
	ORIGIN_AIRPORT_ID,
	CITY_NAME,
    TOTAL_DEPARTURES,
    AVG_DAILY_DEPARTURES,
    AVG_LONG_TAXI_OUT_PCT
FROM AirportSummary
ORDER BY AVG_DAILY_DEPARTURES DESC
LIMIT 10;

-- Query 6: Do flights scheduled earlier in the day have fewer arrival delays than flights scheduled later?
WITH TimeBlockDelayStats AS (
    SELECT
        CASE
            WHEN HOUR(fp.CRS_DEP_TIME) BETWEEN 0 AND 3 THEN 'Overnight'
            WHEN HOUR(fp.CRS_DEP_TIME) BETWEEN 4 AND 7 THEN 'Early Morning'
            WHEN HOUR(fp.CRS_DEP_TIME) BETWEEN 8 AND 11 THEN 'Morning'
            WHEN HOUR(fp.CRS_DEP_TIME) BETWEEN 12 AND 15 THEN 'Afternoon'
            WHEN HOUR(fp.CRS_DEP_TIME) BETWEEN 16 AND 19 THEN 'Evening'
            WHEN HOUR(fp.CRS_DEP_TIME) BETWEEN 20 AND 23 THEN 'Night'
        END AS TIME_BLOCK,

        COUNT(*) AS TOTAL_FLIGHTS,
        ROUND(AVG(fp.ARR_DELAY), 2) AS AVG_ARRIVAL_DELAY,
        ROUND(AVG(CASE WHEN fp.ARR_DELAY >= 15 THEN 1.0 ELSE 0.0 END) * 100, 2)
			AS DELAYED_FLIGHT_PCT
    FROM Flights f
    JOIN FlightPerformance fp ON f.FLIGHT_ID = fp.FLIGHT_ID
    WHERE f.CANCELLED = 0
        AND f.DIVERTED = 0
        AND fp.CRS_DEP_TIME IS NOT NULL
        AND fp.ARR_DELAY IS NOT NULL
    GROUP BY TIME_BLOCK
),
RankedTimeBlocks AS (
    SELECT
        TIME_BLOCK,
        TOTAL_FLIGHTS,
        AVG_ARRIVAL_DELAY,
        DELAYED_FLIGHT_PCT,
        RANK() OVER (
            ORDER BY AVG_ARRIVAL_DELAY DESC
        ) AS DELAY_RANK
    FROM TimeBlockDelayStats
)
SELECT
    TIME_BLOCK,
    TOTAL_FLIGHTS,
    AVG_ARRIVAL_DELAY,
    DELAYED_FLIGHT_PCT,
    DELAY_RANK
FROM RankedTimeBlocks
ORDER BY
    CASE TIME_BLOCK
        WHEN 'Overnight' THEN 1
        WHEN 'Early Morning' THEN 2
        WHEN 'Morning' THEN 3
        WHEN 'Afternoon' THEN 4
        WHEN 'Evening' THEN 5
        WHEN 'Night' THEN 6
    END;

-- Query 7: Which airports receive more flights than they send out, and which send out more flights than they receive?
CREATE VIEW AirportTrafficBalance AS
SELECT
    a.AIRPORT_ID,
    a.IATA_CODE,
    a.CITY_NAME,
    a.STATE_ABR,
    (
        SELECT COUNT(*)
        FROM Flights f
        JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
        WHERE r.ORIGIN_AIRPORT_ID = a.AIRPORT_ID
			AND f.CANCELLED = 0
            AND f.DIVERTED = 0
    ) AS OUTGOING_FLIGHTS,

    (
        SELECT COUNT(*)
        FROM Flights f
        JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
        WHERE r.DEST_AIRPORT_ID = a.AIRPORT_ID
			AND f.CANCELLED = 0
            AND f.DIVERTED = 0
    ) AS INCOMING_FLIGHTS
FROM Airports a;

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
ORDER BY ABS(FLIGHT_DIFFERENCE) DESC
LIMIT 10;
