# Airline On-Time Performance Analysis

DATA 201 — Database Technologies for Data Intelligence Applications

This project uses MySQL to import monthly airline on-time performance data, normalize the data into relational tables, and analyze flight operations, delays, cancellations, aircraft utilization, airport congestion, and query performance. The instructions below reproduce the SQL workflow from database creation through the eight analysis queries.

## 1. Prerequisites

- MySQL Server 8.0.18 or later (`EXPLAIN ANALYZE` requires this version or later).
- MySQL Workbench and/or the MySQL command-line client.
- A MySQL account with permission to create schemas, tables, views and indexes, insert and delete data, and select data.
- Monthly CSV files and reference lookup files from the [Bureau of Transportation Statistics (BTS) TranStats](https://www.transtats.bts.gov/), On-Time Performance (Reporting Carrier On-Time Performance) dataset. Lookup files are included in the GitHub.
- Sufficient storage and time for loading and querying approximately 3.49 million flight records and their related tables.

The project dataset covers **January 1–June 30, 2026** (six months, 181 calendar days). Use the same 61 selected fields for every monthly download to reproduce the project results. Each CSV must have a header row and the exact column order specified in `Swathi_2LoadStagingTable.sql`. The supplied normalization scripts expect `FL_DATE` strings in the format `M/D/YYYY h:mm:ss AM/PM`; check the downloaded date format before loading the normalized tables.

## 2. SQL files and execution order

Run the scripts in the order below. Download the six monthly CSV files first (Step 0). The mapping-file import between Steps 3 and 4 is mandatory, even though there is no separate SQL script for it.

| Step | File / action | Purpose |
| --- | --- | --- |
| 0 | Download six monthly BTS CSV files | Select the 61 required fields for January–June 2026. |
| 1 | `Swathi_1Database setup.sql` | Create `carrier_performance` and `staging_flights`. |
| 2 | `Swathi_2LoadStagingTable.sql` | Load each monthly CSV into staging. |
| 3 | `Swathi_3SchemaCreation.sql` | Create the 13 normalized and lookup tables. |
| 3a | Import five BTS lookup files | Populate `States`, `AirportNames`, `AirlineNames`, `DelayTypes` and `CancellationReasons`. |
| 4 | `Swathi_4LoadingSchemaTables.sql` | Populate normalized tables, check diversions and remove zero-minute delay rows. |
| 5 | `Swathi_MySql_Views.sql` | Create `vw_flight_detail`, required by Query 6. |
| 6 | `Swathi_All 8 Analysis Queries.sql` | Run Queries 1–7, then the Query 8 SELECT and baseline `EXPLAIN ANALYZE`. |
| 7 | `Swathi_MySql_Index.sql` | Create `idx_airline_date` after capturing the baseline execution plan. |
| 8 | `Swathi_All 8 Analysis Queries.sql` (Query 8 only) | Rerun the identical `EXPLAIN ANALYZE` and compare execution plans. |


## 3. Database setup and data loading

### Step 0 — Download the BTS dataset (January–June 2026)

**Source:** [BTS TranStats — Reporting Carrier On-Time Performance (1987–present)](https://transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr), U.S. Department of Transportation, Bureau of Transportation Statistics.

1. Open the source link above in a web browser. Confirm the page title is **On-Time: Reporting Carrier On-Time Performance (1987-present)**, not Marketing Carrier On-Time Performance.
2. Set **Filter Geography** to **All**, **Filter Year** to **2026**, and **Filter Period** to **January**.
3. Leave **Prezipped File**, **Select all fields** and **Select all groups** unchecked (where displayed). Select only the 61 individual field checkboxes listed below. Leave optional documentation, term and missing-value options unchecked for the data extract.
4. Click **Download**. Save the downloaded file and extract the CSV if it is delivered in a ZIP archive.
5. Repeat for **February, March, April, May and June 2026**, keeping Geography, Year and the 61 field selections identical. Recheck the fields if the website resets them when changing the month.
6. Keep the six CSVs in a local data folder. For clarity, they may be renamed `flights_2026_01.csv` through `flights_2026_06.csv`; these are suggested local filenames, not official BTS download filenames.
7. Verify each CSV contains the same 61 columns in the order below. The staging script maps by **position**, not by header name; an extra, missing or reordered field can corrupt the import. Do not add an ID column or load a full pre-zipped extract without first selecting and ordering the required fields.

#### Required BTS fields and staging-table mapping

The **BTS field name** column below gives the labels to select on the download page. The staging column names are from `Swathi_2LoadStagingTable.sql`; they do not have to match the source headers because `LOAD DATA` uses positional mapping. The field list is presented in the required CSV order. The automatically generated `staging_id` is not a downloaded field.

| Position | BTS webpage section | BTS field name | `staging_flights` column |
| ---: | --- | --- | --- |
| 1 | Time Period | `Year` | `YEAR` |
| 2 | Time Period | `Quarter` | `QUARTER` |
| 3 | Time Period | `Month` | `MONTH` |
| 4 | Time Period | `DayofMonth` | `DAY_OF_MONTH` |
| 5 | Time Period | `DayOfWeek` | `DAY_OF_WEEK` |
| 6 | Time Period | `FlightDate` | `FL_DATE` |
| 7 | Airline | `Reporting_Airline` | `OP_UNIQUE_CARRIER` |
| 8 | Airline | `DOT_ID_Reporting_Airline` | `OP_CARRIER_AIRLINE_ID` |
| 9 | Airline | `Tail_Number` | `TAIL_NUM` |
| 10 | Airline | `Flight_Number_Reporting_Airline` | `OP_CARRIER_FL_NUM` |
| 11 | Origin | `OriginAirportID` | `ORIGIN_AIRPORT_ID` |
| 12 | Origin | `Origin` | `ORIGIN` |
| 13 | Origin | `OriginCityName` | `ORIGIN_CITY_NAME` |
| 14 | Origin | `OriginState` | `ORIGIN_STATE_ABR` |
| 15 | Origin | `OriginStateName` | `ORIGIN_STATE_NM` |
| 16 | Destination | `DestAirportID` | `DEST_AIRPORT_ID` |
| 17 | Destination | `Dest` | `DEST` |
| 18 | Destination | `DestCityName` | `DEST_CITY_NAME` |
| 19 | Destination | `DestState` | `DEST_STATE_ABR` |
| 20 | Destination | `DestStateName` | `DEST_STATE_NM` |
| 21 | Departure Performance | `CRSDepTime` | `CRS_DEP_TIME` |
| 22 | Departure Performance | `DepTime` | `DEP_TIME` |
| 23 | Departure Performance | `DepDelay` | `DEP_DELAY` |
| 24 | Departure Performance | `DepDelayMinutes` | `DEP_DELAY_NEW` |
| 25 | Departure Performance | `DepDel15` | `DEP_DEL15` |
| 26 | Departure Performance | `TaxiOut` | `TAXI_OUT` |
| 27 | Departure Performance | `WheelsOff` | `WHEELS_OFF` |
| 28 | Arrival Performance | `WheelsOn` | `WHEELS_ON` |
| 29 | Arrival Performance | `TaxiIn` | `TAXI_IN` |
| 30 | Arrival Performance | `CRSArrTime` | `CRS_ARR_TIME` |
| 31 | Arrival Performance | `ArrTime` | `ARR_TIME` |
| 32 | Arrival Performance | `ArrDelay` | `ARR_DELAY` |
| 33 | Arrival Performance | `ArrDelayMinutes` | `ARR_DELAY_NEW` |
| 34 | Arrival Performance | `ArrDel15` | `ARR_DEL15` |
| 35 | Cancellations and Diversions | `Cancelled` | `CANCELLED` |
| 36 | Cancellations and Diversions | `CancellationCode` | `CANCELLATION_CODE` |
| 37 | Cancellations and Diversions | `Diverted` | `DIVERTED` |
| 38 | Flight Summaries | `CRSElapsedTime` | `CRS_ELAPSED_TIME` |
| 39 | Flight Summaries | `ActualElapsedTime` | `ACTUAL_ELAPSED_TIME` |
| 40 | Flight Summaries | `AirTime` | `AIR_TIME` |
| 41 | Flight Summaries | `Distance` | `DISTANCE` |
| 42 | Cause of Delay | `CarrierDelay` | `CARRIER_DELAY` |
| 43 | Cause of Delay | `WeatherDelay` | `WEATHER_DELAY` |
| 44 | Cause of Delay | `NASDelay` | `NAS_DELAY` |
| 45 | Cause of Delay | `SecurityDelay` | `SECURITY_DELAY` |
| 46 | Cause of Delay | `LateAircraftDelay` | `LATE_AIRCRAFT_DELAY` |
| 47 | Diverted Airport Information | `DivAirportLandings` | `DIV_AIRPORT_LANDINGS` |
| 48 | Diverted Airport Information | `DivReachedDest` | `DIV_REACHED_DEST` |
| 49 | Diverted Airport Information | `DivActualElapsedTime` | `DIV_ACTUAL_ELAPSED_TIME` |
| 50 | Diverted Airport Information | `DivArrDelay` | `DIV_ARR_DELAY` |
| 51 | Diverted Airport Information | `DivDistance` | `DIV_DISTANCE` |
| 52 | Diverted Airport Information | `Div1AirportID` | `DIV1_AIRPORT_ID` |
| 53 | Diverted Airport Information | `Div1TotalGTime` | `DIV1_TOTAL_GTIME` |
| 54 | Diverted Airport Information | `Div2AirportID` | `DIV2_AIRPORT_ID` |
| 55 | Diverted Airport Information | `Div2TotalGTime` | `DIV2_TOTAL_GTIME` |
| 56 | Diverted Airport Information | `Div3AirportID` | `DIV3_AIRPORT_ID` |
| 57 | Diverted Airport Information | `Div3TotalGTime` | `DIV3_TOTAL_GTIME` |
| 58 | Diverted Airport Information | `Div4AirportID` | `DIV4_AIRPORT_ID` |
| 59 | Diverted Airport Information | `Div4TotalGTime` | `DIV4_TOTAL_GTIME` |
| 60 | Diverted Airport Information | `Div5AirportID` | `DIV5_AIRPORT_ID` |
| 61 | Diverted Airport Information | `Div5TotalGTime` | `DIV5_TOTAL_GTIME` |

**Date format check:** BTS identifies `FlightDate` as the flight date. Inspect the actual CSV values rather than relying on how Excel or another spreadsheet application displays them. If the downloaded dates are ISO (`YYYY-MM-DD`), update the date conversions in the `TimePeriod` and `Flights` inserts to match, as described in Step 2. Do not change the column order when editing or exporting CSV files.

After downloading all six files, proceed to Step 1, then import each file separately in Step 2. The original project's final count is documented below; the downloaded records have not been independently counted here and BTS may revise historical records.

### Step 1 — Create the database and staging table

Open `Swathi_1Database setup.sql` in MySQL Workbench and execute it. This creates the `carrier_performance` database and `staging_flights`, with an auto-incrementing `staging_id` and 61 source columns stored as `VARCHAR` for initial ingestion.

```sql
USE carrier_performance;
SHOW TABLES;
DESCRIBE staging_flights;
```

The scripts are intended for a fresh database. Do not rerun creation or insertion scripts over an already populated database without a deliberate reset or migration plan. Duplicate primary keys or duplicate staged flight records can result. Keep existing data backed up.

### Step 2 — Import the monthly CSV files

Open `Swathi_2LoadStagingTable.sql` and replace the placeholder in the first statement with the absolute path to the CSV file being imported:

```sql
LOAD DATA LOCAL INFILE '/absolute/path/to/flights.csv'
```

The rest of the statement maps fields positionally, skips the header and converts empty values to SQL `NULL`. It also strips a trailing carriage return from the final field. Check the CSV delimiter, header and line endings before importing.

To use the command-line client on macOS with the default Oracle MySQL installation, open Terminal and run:

```bash
cd /usr/local/mysql/bin
./mysql --local-infile=1 -u root -p
```

If `mysql` is already on your PATH, use `mysql --local-infile=1 -u root -p` instead. Enter your own password when prompted. On Windows, use the equivalent `mysql.exe` client command from the MySQL installation directory.

In the MySQL session:

```sql
USE carrier_performance;
SHOW GLOBAL VARIABLES LIKE 'local_infile';
```

If `local_infile` is OFF, an authorized administrator can enable it on the trusted local server:

```sql
SET GLOBAL local_infile = ON;
```

Reconnect with `--local-infile=1` if necessary. Only enable local file loading against a trusted server; restore the previous setting after the import if you changed it.

Run the **entire** load statement from `Swathi_2LoadStagingTable.sql`, not just the first line. You can paste the updated statement into the client or use its `SOURCE` command with the full path to the saved SQL file. Repeat once per monthly CSV, changing only the file path each time. Do not recreate or truncate `staging_flights` between months.

After each import, immediately inspect warnings and check the staging count:

```sql
SHOW WARNINGS LIMIT 20;
SELECT COUNT(*) AS staged_rows FROM staging_flights;
SELECT * FROM staging_flights LIMIT 5;
```

After all files are loaded, inspect the date format and monthly totals:

```sql
SELECT `YEAR`, `MONTH`, COUNT(*) AS flights
FROM staging_flights
GROUP BY `YEAR`, `MONTH`
ORDER BY CAST(`YEAR` AS UNSIGNED), CAST(`MONTH` AS UNSIGNED);

SELECT FL_DATE,
       STR_TO_DATE(TRIM(FL_DATE), '%c/%e/%Y %h:%i:%s %p') AS parsed_date
FROM staging_flights
WHERE FL_DATE IS NOT NULL
LIMIT 10;
```

The date parsing must succeed before proceeding. If the source files instead use ISO dates (`YYYY-MM-DD`), adjust the date conversions in both the `TimePeriod` and `Flights` inserts consistently after verifying the actual data format.

### Step 3 — Create the relational schema

Execute `Swathi_3SchemaCreation.sql` in Workbench. It creates the following tables in foreign-key-compatible order:

| Table | Purpose |
| --- | --- |
| `States` | State abbreviation and name lookup. |
| `AirportNames` | Airport ID and full airport name lookup. |
| `AirlineNames` | Airline ID and full airline name lookup. |
| `DelayTypes` | Delay category lookup. |
| `CancellationReasons` | Cancellation code and description lookup. |
| `TimePeriod` | Flight date and calendar attributes. |
| `Airlines` | Operating airline identifiers and carrier codes. |
| `Airports` | Airport identifiers, IATA codes, city and state. |
| `Routes` | Origin–destination airport pairs and distance. |
| `Flights` | Core flight records with airline, route, date and status. |
| `FlightPerformance` | Flight-level times, delays, cancellation and diversion metrics. |
| `FlightDiversion` | Individual diversion airport stops for a flight. |
| `FlightDelay` | Delay minutes by flight and delay category. |

### Step 3a — Import the reference lookup tables

Download the appropriate BTS mapping files and import their contents into the **existing** tables using MySQL Workbench's Table Data Import Wizard or an equivalent CSV import. Map source columns to the target columns explicitly, convert codes where necessary and do not create replacement tables. The PDF (page 12) records the following expected lookup counts for the original project:

| Table | Target columns | Reference row count |
| --- | --- | ---: |
| `States` | `STATE_ABR`, `STATE_NM` | 67 |
| `DelayTypes` | `DELAY_ID`, `NAME` | 5 |
| `CancellationReasons` | `CANCELLATION_CODE`, `DESCRIPTION` | 5 |
| `AirlineNames` | `OP_CARRIER_AIRLINE_ID`, `NAME` | 1,779 |
| `AirportNames` | `AIRPORT_ID`, `NAME` | 6,915 |

In particular, `FlightDelay` assigns the following IDs; ensure `DelayTypes` uses the same mapping before loading the flight records:

| DELAY_ID | Delay category |
| ---: | --- |
| 1 | Carrier |
| 2 | Weather |
| 3 | National Airspace System (NAS) |
| 4 | Security |
| 5 | Late aircraft |

Ensure `CancellationReasons` includes all non-null cancellation codes used in staging (Query 3 expects `B` to represent weather). If the downloaded lookup uses a multi-character code for an uncancelled flight, reconcile it with the `CHAR(1)` schema and the script's handling of blank cancellation codes as `NULL`; do not blindly truncate codes. Check that all originating and destination state abbreviations are present in `States` and that the name lookups cover the required airline and airport IDs.

The supplied archive does not contain the lookup CSVs or the exact download filenames. Updated BTS lookup versions may have different row counts; use compatible reference data rather than forcing the counts to match.

### Step 4 — Populate the normalized tables

Open `Swathi_4LoadingSchemaTables.sql`. Before executing it, remove any standalone lines consisting entirely of hyphens or replace them with valid MySQL comments (for example, `-- ----------------`). The supplied file contains bare hyphen separators that MySQL can interpret as invalid SQL. Run `USE carrier_performance;` first, because this script does not select a database itself.

Run the statements in the following order, preferably one section at a time:

1. `TimePeriod` — parse distinct flight dates and calendar values.
2. `Airlines` — extract distinct airline IDs and carrier codes.
3. `Airports` — combine origin and destination airport records; strip the state suffix from city names.
4. `Routes` — extract distinct origin, destination and distance combinations.
5. `Flights` — join staged records to routes and use `staging_id` as `FLIGHT_ID`.
6. `FlightPerformance` — load the corresponding performance records, convert HHMM values to MySQL `TIME` values and normalize `2400` to `00:00:00`.
7. Run the diversion-airport diagnostic SELECT, then load `FlightDiversion` only after confirming the airport references exist. This converts the five diversion airport columns into separate rows.
8. `FlightDelay` — convert the five delay-minute columns into rows by delay type.
9. Execute `DELETE FROM FlightDelay WHERE MINUTES=0;` to remove zero-minute delay rows.

**Diversion dependency:** The diagnostic SELECT in the script finds diversion airports missing from `Airports` that have a match in `AirportNames`. If any rows are returned, resolve the missing airport records using authoritative airport and state information before running the `FlightDiversion` insert. `AirportNames` alone does not provide the required `Airports.STATE_ABR`. The archive does not supply a remediation insert. To catch missing IDs even when the name lookup is incomplete, run:

```sql
SELECT DISTINCT d.airport_id
FROM (
    SELECT DIV1_AIRPORT_ID AS airport_id FROM staging_flights
    UNION SELECT DIV2_AIRPORT_ID FROM staging_flights
    UNION SELECT DIV3_AIRPORT_ID FROM staging_flights
    UNION SELECT DIV4_AIRPORT_ID FROM staging_flights
    UNION SELECT DIV5_AIRPORT_ID FROM staging_flights
) AS d
LEFT JOIN Airports AS a ON a.AIRPORT_ID = d.airport_id
WHERE d.airport_id IS NOT NULL AND a.AIRPORT_ID IS NULL;
```

Proceed when this returns no rows. Do not disable foreign-key checks to bypass missing parent records. If a flight was excluded by the date conversion, resolve its staging record before loading delay/diversion children, which reference `Flights.FLIGHT_ID`.

### Validate the normalized data

The following are the row counts documented after inserting data in the SQL tables

| Table | Expected rows |
| --- | ---: |
| `TimePeriod` | 181 |
| `Airlines` | 13 |
| `Airports` | 366 |
| `Routes` | 6,823 |
| `Flights` | 3,488,373 |
| `FlightPerformance` | 3,488,373 |
| `FlightDiversion` | 10,230 |
| `FlightDelay` before zero-minute deletion | 3,763,610 |
| `FlightDelay` after zero-minute deletion | 1,218,353 |

For example, run the following after Step 4:

```sql
SELECT 'TimePeriod' AS table_name, COUNT(*) AS row_count FROM TimePeriod
UNION ALL SELECT 'Airlines', COUNT(*) FROM Airlines
UNION ALL SELECT 'Airports', COUNT(*) FROM Airports
UNION ALL SELECT 'Routes', COUNT(*) FROM Routes
UNION ALL SELECT 'Flights', COUNT(*) FROM Flights
UNION ALL SELECT 'FlightPerformance', COUNT(*) FROM FlightPerformance
UNION ALL SELECT 'FlightDiversion', COUNT(*) FROM FlightDiversion
UNION ALL SELECT 'FlightDelay', COUNT(*) FROM FlightDelay;

SELECT MIN(FL_DATE) AS first_date, MAX(FL_DATE) AS last_date FROM Flights;
SELECT COUNT(*) AS unmatched_routes FROM Flights WHERE ROUTE_ID IS NULL;
SELECT COUNT(*) AS zero_minute_delays FROM FlightDelay WHERE MINUTES = 0;
```

`zero_minute_delays` should be zero. Investigate unexpected unmatched routes, warnings or row counts before proceeding. Counts can differ with other datasets or additional airport reference records.

## 4. Create the analysis view

### Step 5 — `Swathi_MySql_Views.sql`

Run the script after all relational and lookup tables are populated. It creates or replaces `vw_flight_detail`, joining flight, date, route, airport, state, airline-name, cancellation-reason and performance information for analysis. Query 6 requires this view.

```sql
SELECT * FROM vw_flight_detail LIMIT 10;
```

The view uses inner joins for several reference tables; missing airline names, states or routes can exclude flight records even if they exist in `Flights`.

## 5. Run the SQL analysis

### Step 6 — `Swathi_All 8 Analysis Queries.sql`

Open the file in MySQL Workbench. Execute each query individually to inspect and export the corresponding result set. The file contains the following analyses:

| Query | Analysis | SQL approach |
| ---: | --- | --- |
| 1 | Directional Differences in Average Airborne Time | CTE, aggregation, self-join; compares routes with over 2,000 flights in each direction. |
| 2 | Late-Arriving Aircraft Delays by Scheduled Departure Hour | CTE, conditional aggregation; computes late-aircraft share of reported delay minutes by hour. |
| 3 | Monthly Cancellation Trends and Weather Share | CTE, conditional aggregation, self-join; monthly cancellation rates and month-over-month change. |
| 4 | Route Recovery After Late Departures | CTE, subquery, aggregation; compares route recovery with the network benchmark. |
| 5 | Aircraft Usage Concentration by Airline | CTE, `ROW_NUMBER()` and cumulative window sums; ranks aircraft by departures. |
| 6 | Top Five Airport Hours for Taxi-Out Congestion | View, nested queries and window functions; identifies airport-hour congestion relative to each airport's benchmark. |
| 7 | Daily Cancellation Spikes Relative to Recent History | CTEs and rolling window functions; flags unusually high cancellation days. |
| 8 | Composite Index for Airline Lookups by Date Range | Filtered aggregation and `EXPLAIN ANALYZE`; evaluates index performance. |

Query 2 counts flights with delay records remaining in `FlightDelay`, rather than exclusively flights with a positive late-aircraft delay. Query 3 groups by month number and is intended for the original single-year analysis; if expanding to multiple years, revise the grouping and month-over-month comparison accordingly.

### Steps 7–8 — Compare index performance (Query 8)

1. Run the Query 8 example SELECT and the `EXPLAIN ANALYZE` statement in the analysis file **before** creating the composite index. Save the original execution plan and actual timing.
2. Check existing indexes with `SHOW INDEX FROM Flights;`. For a valid baseline, `idx_airline_date` must not already exist. Use a fresh project database if needed; do not remove indexes from a shared or production database.
3. Run `Swathi_MySql_Index.sql` once to create:

   ```sql
   CREATE INDEX idx_airline_date
       ON Flights (OP_CARRIER_AIRLINE_ID, FL_DATE);
   ```

4. Run the exact same baseline `EXPLAIN ANALYZE` statement again:

   ```sql
   EXPLAIN ANALYZE
   SELECT f.FL_DATE, SUM(f.CANCELLED) AS cancelled
   FROM Flights AS f
   WHERE f.OP_CARRIER_AIRLINE_ID = 19930
     AND f.FL_DATE BETWEEN '2026-02-01' AND '2026-04-12'
   GROUP BY f.FL_DATE;
   ```

5. Compare the actual execution time, rows processed, access method and index used. Run several times under comparable conditions if evaluating timing. Do not assume the new index improves performance unless the execution plans support that conclusion.

The separate Workbench example SELECT in Query 8 uses airline ID `19805`; the performance benchmark uses `19930`. Keep the benchmark's airline ID and date range identical in the before-and-after comparison. If the date range has no matching rows in your dataset, choose a populated range and use it for both tests.

## 6. Troubleshooting

| Issue | Resolution |
| --- | --- |
| No database selected (1046) | Execute `USE carrier_performance;` in the current connection. |
| Local data loading disabled (for example, 3948 or 2068) | Check server `local_infile`, connect with client `--local-infile=1`, and check local file permissions or client restrictions. |
| File not found | Use the absolute CSV path, straight single quotes and the file's actual filename. |
| Syntax error in the normalization script (1064) | Remove the bare hyphen separator lines or convert them to `-- ` comments. |
| Incorrect date or numeric conversion | Inspect staging values and verify column order, CSV format and expected date strings. |
| Foreign-key constraint failure (1452) | Check parent tables, lookup values and missing diversion airports; do not disable constraints to force the load. |
| Duplicate primary key (1062) | Check whether a CSV or INSERT was run twice, or the data has conflicting source keys. Avoid rerunning a partially completed script in full. |
| View does not exist (1146) | Execute `Swathi_MySql_Views.sql` before Query 6. |
| Duplicate index name (1061) | Check `SHOW INDEX FROM Flights;` and only create the composite index once. |
| Workbench safe-update restriction on zero-minute deletion (1175) | Verify the intended rows with `SELECT COUNT(*) FROM FlightDelay WHERE MINUTES=0;`. If needed, temporarily disable `SQL_SAFE_UPDATES` for this session, perform the documented deletion, then restore the previous setting. |

## 7. References and reproducibility

- Bureau of Transportation Statistics (BTS), [Reporting Carrier On-Time Performance download page](https://transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr) and [field definitions](https://www.transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ) — January–June 2026 flight data, field names and associated reference mappings.
- The seven SQL scripts listed above — implementation of database creation, loading, relational schema, views, indexing and eight analyses.

This README covers the database and SQL analysis workflow. The dashboard implementation is not included in the supplied SQL archive and is outside these execution instructions.
