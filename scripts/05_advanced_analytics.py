from pathlib import Path
import duckdb

OUTPUT = Path("reports/eda")
OUTPUT.mkdir(parents=True, exist_ok=True)

con = duckdb.connect("database/nyc_taxi.duckdb")

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

print("========== BUILD ADVANCED ANALYTICS ==========")

con.execute(
    Path("sql/03_advanced_analytics.sql").read_text()
)

tables = [
    "monthly_growth",
    "daily_trend",
    "daily_hourly_performance",
    "weekday_hour_performance",
    "time_period_performance",
    "distance_performance",
    "passenger_performance",
    "rate_performance",
]

expected = con.execute("""
SELECT trip_records, recorded_trip_charges
FROM analytics.kpi_summary
""").fetchone()

print("\n========== EXPORT & VALIDATION ==========")

for table in tables:

    df = con.execute(
        f"SELECT * FROM analytics.{table}"
    ).df()

    df.to_csv(
        OUTPUT / f"{table}.csv",
        index=False
    )

    actual = con.execute(f"""
        SELECT
            SUM(trip_records),
            SUM(recorded_trip_charges)
        FROM analytics.{table}
    """).fetchone()

    assert actual == expected, table

    print(f"\nPASS: {table} | {len(df):,} rows")

    if len(df) <= 30:
        print(df.to_string(index=False))

print("\n========== PEAK DEMAND ==========")

print(con.execute("""
SELECT
    weekday,
    hour_label,
    trip_records,
    avg_daily_trips
FROM analytics.weekday_hour_performance
ORDER BY avg_daily_trips DESC
LIMIT 10
""").df().to_string(index=False))

print("\n========== HIGHEST DEMAND DAYS ==========")

print(con.execute("""
SELECT
    date_key,
    trip_records,
    recorded_trip_charges
FROM analytics.daily_trend
ORDER BY trip_records DESC
LIMIT 10
""").df().to_string(index=False))

print("\n========== VALIDATION ==========")

assert con.execute("""
SELECT COUNT(*) FROM analytics.monthly_growth
""").fetchone()[0] == 12

assert con.execute("""
SELECT COUNT(*) FROM analytics.daily_trend
""").fetchone()[0] == 366

assert con.execute("""
SELECT COUNT(*) FROM analytics.weekday_hour_performance
""").fetchone()[0] == 168

assert con.execute("""
SELECT COUNT(*) FROM analytics.distance_performance
""").fetchone()[0] == 5

con.execute("CHECKPOINT")
con.close()

print("PASS: All 8 analytical tables reconciled")
print("========== STEP 06 COMPLETE ==========")
