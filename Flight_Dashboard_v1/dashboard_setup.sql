-- Run this in MySQL Workbench while connected as an account with privileges
-- to create views/users and grant permissions.
USE carrier_performance;

-- Optimized view: count completed, non-diverted flights by origin and destination.
-- This view summarizes the full Jan-June 2026 dataset; it is not affected by
-- the dashboard date filters.
CREATE OR REPLACE VIEW AirportTrafficBalance AS
SELECT
    a.AIRPORT_ID,
    a.IATA_CODE,
    a.CITY_NAME,
    a.STATE_ABR,
    COALESCE(outgoing.OUTGOING_FLIGHTS, 0) AS OUTGOING_FLIGHTS,
    COALESCE(incoming.INCOMING_FLIGHTS, 0) AS INCOMING_FLIGHTS
FROM Airports a
LEFT JOIN (
    SELECT r.ORIGIN_AIRPORT_ID AS AIRPORT_ID, COUNT(*) AS OUTGOING_FLIGHTS
    FROM Flights f
    JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
    WHERE f.CANCELLED = 0 AND f.DIVERTED = 0
    GROUP BY r.ORIGIN_AIRPORT_ID
) outgoing ON a.AIRPORT_ID = outgoing.AIRPORT_ID
LEFT JOIN (
    SELECT r.DEST_AIRPORT_ID AS AIRPORT_ID, COUNT(*) AS INCOMING_FLIGHTS
    FROM Flights f
    JOIN Routes r ON f.ROUTE_ID = r.ROUTE_ID
    WHERE f.CANCELLED = 0 AND f.DIVERTED = 0
    GROUP BY r.DEST_AIRPORT_ID
) incoming ON a.AIRPORT_ID = incoming.AIRPORT_ID;

-- Create a separate account for the Flask dashboard.
-- Replace the password below with your own password before running this section.
CREATE USER IF NOT EXISTS 'flight_dashboard'@'localhost'
IDENTIFIED BY 'FlightPassword2026!';
GRANT SELECT ON carrier_performance.* TO 'flight_dashboard'@'localhost';
FLUSH PRIVILEGES;

-- Optional: check that the view works.
SELECT * FROM AirportTrafficBalance LIMIT 10;

