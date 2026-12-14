from pathlib import Path
import duckdb

OUTPUT = Path("reports/eda")
OUTPUT.mkdir(parents=True, exist_ok=True)

con = duckdb.connect("database/nyc_taxi.duckdb")

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

print("========== BUILD BUSINESS KPIs ==========")

con.execute(
    Path("sql/02_business_kpis.sql").read_text()
)

tables = [
    "kpi_summary",
    "daily_performance",
    "monthly_performance",
    "hourly_performance",
    "weekday_performance",
    "payment_performance",
]

print("\n========== EXPORT ANALYTICS ==========")

for table in tables:
    df = con.execute(
        f"SELECT * FROM analytics.{table}"
    ).df()

    df.to_csv(OUTPUT / f"{table}.csv", index=False)

    print(f"PASS: {table} | {len(df):,} rows")

    if table != "daily_performance":
        print(df.to_string(index=False))
        print()

print("========== DATA RECONCILIATION ==========")

expected = con.execute("""
SELECT trip_records, recorded_trip_charges
FROM analytics.kpi_summary
""").fetchone()

assert expected[0] == 39_674_698

for table in tables[1:]:
    actual = con.execute(f"""
        SELECT
            SUM(trip_records),
            SUM(recorded_trip_charges)
        FROM analytics.{table}
    """).fetchone()

    assert actual == expected, table
    print(f"PASS: {table} totals reconciled")

for table, count in [
    ("daily_performance", 366),
    ("monthly_performance", 12),
    ("hourly_performance", 24),
    ("weekday_performance", 7),
]:
    actual = con.execute(
        f"SELECT COUNT(*) FROM analytics.{table}"
    ).fetchone()[0]

    assert actual == count, table

con.execute("CHECKPOINT")
con.close()

print("\nPASS: All business KPIs validated")
print("========== STEP 05 COMPLETE ==========")
