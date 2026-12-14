from pathlib import Path
import duckdb
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports/eda"
OUTPUT.mkdir(parents=True, exist_ok=True)

files = sorted(Path("data/raw").glob("yellow_tripdata_2024-*.parquet"))
assert len(files) == 12

con = duckdb.connect()

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

con.execute("""
CREATE VIEW trips AS
SELECT *
FROM read_parquet(
    'data/raw/yellow_tripdata_2024-*.parquet',
    union_by_name=true,
    filename=true
)
""")

def report(name, query):
    df = con.execute(query).df()
    df.to_csv(OUTPUT / f"{name}.csv", index=False)
    print(f"\n========== {name.upper()} ==========")
    print(df.to_string(index=False))
    return df

print("========== MONTHLY DATA FILES ==========")

total = 0

for file in files:
    rows = pq.read_metadata(file).num_rows
    total += rows
    print(f"{file.name}: {rows:,}")

print(f"\nTotal raw records: {total:,}")

schema = report("data_schema", """
DESCRIBE trips
""")

report("data_sample", """
SELECT * EXCLUDE(filename)
FROM trips
LIMIT 5
""")

# Do not save individual trip samples as public reports.
(OUTPUT / "data_sample.csv").unlink()

report("data_overview", """
SELECT
    COUNT(*) AS total_records,
    MIN(tpep_pickup_datetime) AS earliest_pickup,
    MAX(tpep_pickup_datetime) AS latest_pickup,
    MIN(trip_distance) AS min_distance,
    MAX(trip_distance) AS max_distance,
    ROUND(AVG(trip_distance), 4) AS avg_distance,
    MIN(total_amount) AS min_total_amount,
    MAX(total_amount) AS max_total_amount,
    ROUND(AVG(total_amount), 4) AS avg_total_amount
FROM trips
""")

report("data_quality", """
SELECT
    COUNT(*) AS total_records,

    COUNT_IF(tpep_pickup_datetime IS NULL)
        AS missing_pickup,

    COUNT_IF(tpep_dropoff_datetime IS NULL)
        AS missing_dropoff,

    COUNT_IF(passenger_count IS NULL)
        AS missing_passenger_count,

    COUNT_IF(passenger_count <= 0)
        AS nonpositive_passengers,

    COUNT_IF(trip_distance IS NULL)
        AS missing_distance,

    COUNT_IF(trip_distance <= 0)
        AS nonpositive_distance,

    COUNT_IF(trip_distance > 100)
        AS distance_over_100_miles,

    COUNT_IF(fare_amount < 0)
        AS negative_fares,

    COUNT_IF(total_amount < 0)
        AS negative_total_amount,

    COUNT_IF(total_amount = 0)
        AS zero_total_amount,

    COUNT_IF(total_amount IS NULL)
        AS missing_total_amount,

    COUNT_IF(tpep_dropoff_datetime <= tpep_pickup_datetime)
        AS invalid_trip_duration,

    COUNT_IF(
        DATE_DIFF(
            'second',
            tpep_pickup_datetime,
            tpep_dropoff_datetime
        ) > 10800
    ) AS duration_over_3_hours,

    COUNT_IF(
        tpep_pickup_datetime < TIMESTAMP '2024-01-01'
        OR tpep_pickup_datetime >= TIMESTAMP '2025-01-01'
    ) AS pickup_outside_2024,

    COUNT_IF(
        PULocationID IS NULL
        OR DOLocationID IS NULL
    ) AS missing_location

FROM trips
""")

report("monthly_raw_records", """
SELECT
    regexp_extract(
        filename,
        'yellow_tripdata_([0-9]{4}-[0-9]{2})',
        1
    ) AS source_month,
    COUNT(*) AS trip_records,
    ROUND(AVG(trip_distance), 2) AS avg_distance,
    ROUND(AVG(total_amount), 2) AS avg_total_amount
FROM trips
GROUP BY 1
ORDER BY 1
""")

report("payment_type_distribution", """
SELECT payment_type, COUNT(*) AS trip_records
FROM trips
GROUP BY payment_type
ORDER BY trip_records DESC
""")

report("location_quality", """
WITH zones AS (
    SELECT LocationID
    FROM read_csv_auto('data/raw/taxi_zone_lookup.csv')
)
SELECT
    COUNT_IF(p.LocationID IS NULL) AS unmatched_pickup_zones,
    COUNT_IF(d.LocationID IS NULL) AS unmatched_dropoff_zones
FROM trips t
LEFT JOIN zones p ON t.PULocationID = p.LocationID
LEFT JOIN zones d ON t.DOLocationID = d.LocationID
""")

actual = con.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
assert actual == total

con.close()

print("\nPASS: Raw record counts reconciled")
print("========== STEP 02 COMPLETE ==========")
