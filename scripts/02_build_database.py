from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/nyc_taxi.duckdb"
OUTPUT = ROOT / "reports/eda"

con = duckdb.connect(str(DB))

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

print("========== 1. CREATE SCHEMAS ==========")

for schema in ["raw", "clean", "analytics"]:
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

print("========== 2. REGISTER RAW DATA ==========")

con.execute("""
CREATE OR REPLACE VIEW raw.trips AS
SELECT *
FROM read_parquet(
    'data/raw/yellow_tripdata_2024-*.parquet',
    union_by_name=true,
    filename=true
)
""")

raw_count = con.execute("""
SELECT COUNT(*) FROM raw.trips
""").fetchone()[0]

assert raw_count == 41_169_720

print(f"Raw records: {raw_count:,}")

print("========== 3. DATA QUALITY RULES ==========")

con.execute("""
CREATE OR REPLACE VIEW raw.classified_trips AS

WITH prepared AS (
    SELECT *,
        DATE_DIFF(
            'second',
            tpep_pickup_datetime,
            tpep_dropoff_datetime
        ) AS duration_seconds
    FROM raw.trips
),
derived AS (
    SELECT *,
        trip_distance * 3600.0 /
        NULLIF(duration_seconds, 0) AS speed_mph
    FROM prepared
)

SELECT *,
    CASE
        WHEN tpep_pickup_datetime IS NULL
          OR tpep_dropoff_datetime IS NULL
            THEN 'missing_datetime'

        WHEN tpep_pickup_datetime < TIMESTAMP '2024-01-01'
          OR tpep_pickup_datetime >= TIMESTAMP '2025-01-01'
            THEN 'outside_2024'

        WHEN duration_seconds <= 0
          OR duration_seconds > 10800
            THEN 'invalid_duration'

        WHEN trip_distance IS NULL
          OR NOT isfinite(trip_distance)
          OR trip_distance <= 0
          OR trip_distance > 100
            THEN 'invalid_distance'

        WHEN speed_mph > 100
            THEN 'unrealistic_speed'

        WHEN fare_amount IS NULL
          OR NOT isfinite(fare_amount)
          OR fare_amount < 0
          OR fare_amount > 1000
            THEN 'invalid_fare'

        WHEN total_amount IS NULL
          OR NOT isfinite(total_amount)
          OR total_amount <= 0
          OR total_amount > 1000
            THEN 'invalid_total_amount'

        WHEN PULocationID IS NULL
          OR DOLocationID IS NULL
            THEN 'missing_location'

        ELSE 'accepted'
    END AS quality_status

FROM derived
""")

audit = con.execute("""
SELECT
    quality_status,
    COUNT(*) AS trip_records,
    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        4
    ) AS share_pct
FROM raw.classified_trips
GROUP BY quality_status
ORDER BY trip_records DESC
""").df()

audit.to_csv(
    OUTPUT / "cleaning_audit.csv",
    index=False
)

print(audit.to_string(index=False))

print("========== 4. BUILD CLEAN TRIPS ==========")

con.execute("""
CREATE OR REPLACE TABLE clean.trips AS

SELECT
    VendorID AS vendor_id,

    tpep_pickup_datetime AS pickup_datetime,
    tpep_dropoff_datetime AS dropoff_datetime,

    CAST(tpep_pickup_datetime AS DATE) AS pickup_date,

    passenger_count AS reported_passenger_count,

    CASE
        WHEN passenger_count BETWEEN 1 AND 6
            THEN passenger_count
        ELSE NULL
    END AS passenger_count,

    trip_distance,

    duration_seconds,
    duration_seconds / 60.0 AS duration_minutes,
    speed_mph,

    RatecodeID AS rate_code_id,
    store_and_fwd_flag,

    PULocationID AS pickup_location_id,
    DOLocationID AS dropoff_location_id,

    payment_type,

    CAST(fare_amount AS DECIMAL(12,2)) AS fare_amount,

    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    congestion_surcharge,
    Airport_fee AS airport_fee,

    CAST(total_amount AS DECIMAL(12,2)) AS total_amount,

    regexp_extract(
        filename,
        'yellow_tripdata_([0-9]{4}-[0-9]{2})',
        1
    ) AS source_month

FROM raw.classified_trips

WHERE quality_status = 'accepted'
""")

print("PASS: Clean trip table created")

print("========== 5. TAXI ZONE DIMENSION ==========")

con.execute("""
CREATE OR REPLACE TABLE clean.taxi_zones AS

SELECT
    CAST(LocationID AS INTEGER) AS location_id,
    Borough AS borough,
    Zone AS zone_name,
    service_zone

FROM read_csv_auto(
    'data/raw/taxi_zone_lookup.csv'
)
""")

zones = con.execute("""
SELECT COUNT(*) FROM clean.taxi_zones
""").fetchone()[0]

print(f"Taxi zones: {zones:,}")

print("========== 6. CLEAN DATA VALIDATION ==========")

summary = con.execute("""
SELECT
    COUNT(*) AS clean_trip_records,

    MIN(pickup_date) AS start_date,
    MAX(pickup_date) AS end_date,

    ROUND(SUM(total_amount), 2)
        AS recorded_trip_charges,

    ROUND(AVG(total_amount), 2)
        AS average_trip_charge,

    ROUND(AVG(fare_amount), 2)
        AS average_fare,

    ROUND(AVG(trip_distance), 2)
        AS average_distance_miles,

    ROUND(AVG(duration_minutes), 2)
        AS average_duration_minutes,

    ROUND(AVG(speed_mph), 2)
        AS average_speed_mph,

    COUNT_IF(passenger_count IS NULL)
        AS unknown_passenger_count

FROM clean.trips
""").df()

print(summary.to_string(index=False))

summary.to_csv(
    OUTPUT / "clean_data_summary.csv",
    index=False
)

clean_count = int(summary.iloc[0]["clean_trip_records"])
removed = raw_count - clean_count

expected = int(
    audit.loc[
        audit["quality_status"] == "accepted",
        "trip_records"
    ].iloc[0]
)

assert clean_count == expected
assert int(audit["trip_records"].sum()) == raw_count

invalid = con.execute("""
SELECT COUNT(*)
FROM clean.trips
WHERE trip_distance <= 0
   OR trip_distance > 100
   OR duration_seconds <= 0
   OR duration_seconds > 10800
   OR speed_mph > 100
   OR fare_amount < 0
   OR total_amount <= 0
   OR pickup_date < DATE '2024-01-01'
   OR pickup_date > DATE '2024-12-31'
""").fetchone()[0]

assert invalid == 0

print("\n========== 7. CLEANING RESULTS ==========")
print(f"Raw records:      {raw_count:,}")
print(f"Clean records:    {clean_count:,}")
print(f"Excluded records: {removed:,}")
print(f"Retention rate:   {clean_count/raw_count*100:.4f}%")
print(f"Exclusion rate:   {removed/raw_count*100:.4f}%")

con.execute("CHECKPOINT")
con.close()

print(f"\nDatabase size: {DB.stat().st_size/1024**2:,.2f} MB")
print("PASS: Data reconciliation")
print("PASS: Data quality validation")
print("========== STEP 03 COMPLETE ==========")
