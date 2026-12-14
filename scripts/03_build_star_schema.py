from pathlib import Path
import duckdb

con = duckdb.connect("database/nyc_taxi.duckdb")

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

print("========== BUILD STAR SCHEMA ==========")

con.execute(
    Path("sql/01_star_schema.sql").read_text()
)

tables = [
    "dim_date",
    "dim_hour",
    "dim_zone",
    "dim_payment",
    "dim_rate",
    "fact_trips",
]

print("\n========== TABLE VALIDATION ==========")

for table in tables:
    count = con.execute(
        f"SELECT COUNT(*) FROM analytics.{table}"
    ).fetchone()[0]

    assert count > 0
    print(f"PASS: {table:<20} {count:>12,} rows")

assert con.execute("""
SELECT COUNT(*) FROM analytics.dim_date
""").fetchone()[0] == 366

assert con.execute("""
SELECT COUNT(*) FROM analytics.dim_hour
""").fetchone()[0] == 24

assert con.execute("""
SELECT COUNT(*) FROM analytics.dim_zone
""").fetchone()[0] == 265

for table, key in [
    ("dim_date", "date_key"),
    ("dim_hour", "hour_key"),
    ("dim_zone", "location_id"),
    ("dim_payment", "payment_key"),
    ("dim_rate", "rate_key"),
]:
    total, unique = con.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT {key})
        FROM analytics.{table}
    """).fetchone()

    assert total == unique, table

print("\n========== RELATIONSHIP VALIDATION ==========")

result = con.execute("""
SELECT
    COUNT(*) AS joined_records,
    COUNT_IF(d.date_key IS NULL) AS missing_date,
    COUNT_IF(h.hour_key IS NULL) AS missing_hour,
    COUNT_IF(pu.location_id IS NULL) AS missing_pickup,
    COUNT_IF(dz.location_id IS NULL) AS missing_dropoff,
    COUNT_IF(p.payment_key IS NULL) AS missing_payment,
    COUNT_IF(r.rate_key IS NULL) AS missing_rate

FROM analytics.fact_trips f

LEFT JOIN analytics.dim_date d
    ON f.date_key = d.date_key

LEFT JOIN analytics.dim_hour h
    ON f.hour_key = h.hour_key

LEFT JOIN analytics.dim_zone pu
    ON f.pickup_location_id = pu.location_id

LEFT JOIN analytics.dim_zone dz
    ON f.dropoff_location_id = dz.location_id

LEFT JOIN analytics.dim_payment p
    ON f.payment_key = p.payment_key

LEFT JOIN analytics.dim_rate r
    ON f.rate_key = r.rate_key
""").df()

print(result.to_string(index=False))

assert int(result.iloc[0]["joined_records"]) == 39_674_698
assert (result.iloc[0, 1:] == 0).all()

result.to_csv(
    "reports/eda/star_schema_validation.csv",
    index=False
)

print("\n========== PAYMENT DISTRIBUTION ==========")

print(con.execute("""
SELECT
    p.payment_name,
    COUNT(*) AS trips
FROM analytics.fact_trips f
JOIN analytics.dim_payment p USING(payment_key)
GROUP BY 1
ORDER BY 2 DESC
""").df().to_string(index=False))

con.execute("CHECKPOINT")
con.close()

print("\nPASS: All dimension relationships validated")
print("========== STEP 04 COMPLETE ==========")
