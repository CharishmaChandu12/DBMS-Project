-- Airline Carrier Performance Analysis

USE carrier_performance;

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