-- Airline Carrier Performance Analysis
-- MySQL 8.0.18 or later for EXPLAIN ANALYZE in Query 8
USE carrier_performance;

-- One-time index setup. Uncomment and run only if the index does not already exist.
CREATE INDEX idx_airline_date ON Flights (OP_CARRIER_AIRLINE_ID, FL_DATE);


