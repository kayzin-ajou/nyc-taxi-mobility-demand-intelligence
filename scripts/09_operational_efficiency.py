from pathlib import Path

import duckdb
import pandas as pd
import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUTPUT = Path("reports/eda")
FIGURES = Path("reports/figures")

con = duckdb.connect("database/nyc_taxi.duckdb")

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

print("========== 1. BUILD OPERATIONAL ANALYTICS ==========")

con.execute(
    Path("sql/05_operational_efficiency.sql").read_text()
)

tables = [
    "operational_hourly",
    "operational_zone",
    "operational_distance",
    "route_time_comparison",
]

expected = con.execute("""
SELECT trip_records, recorded_trip_charges
FROM analytics.kpi_summary
""").fetchall()[0]

data = {}

for table in tables:

    df = con.execute(
        f"SELECT * FROM analytics.{table}"
    ).df()

    assert not df.empty

    df.to_csv(OUTPUT / f"{table}.csv", index=False)

    data[table] = df

    if table != "route_time_comparison":

        actual = con.execute(f"""
            SELECT
                SUM(trip_records),
                SUM(recorded_trip_charges)
            FROM analytics.{table}
        """).fetchall()[0]

        assert actual == expected, table

        assert df["low_speed_share_pct"].between(0, 100).all()

    print(f"PASS: {table} | {len(df):,} rows")


hourly = data["operational_hourly"].sort_values("hour_key")
zones = data["operational_zone"]
distance = data["operational_distance"]
routes = data["route_time_comparison"]

print("\n========== 2. HOURLY EFFICIENCY ==========")

print(hourly.to_string(index=False))

print("\n========== 3. LOWEST AVERAGE SPEED ZONES ==========")

eligible_zones = zones[
    (zones["trip_records"] >= 1000) &
    (~zones["borough"].isin(["Unknown", "N/A"]))
]

print(
    eligible_zones.nsmallest(10, "avg_speed_mph")[
        [
            "zone_name",
            "borough",
            "trip_records",
            "avg_speed_mph",
            "low_speed_share_pct"
        ]
    ].to_string(index=False)
)

print("\n========== 4. DISTANCE SEGMENT EFFICIENCY ==========")

print(distance.to_string(index=False))

print("\n========== 5. MATCHED ROUTE COMPARISON ==========")

print(f"Eligible matched routes: {len(routes):,}")

assert routes["peak_trip_records"].ge(100).all()
assert routes["overnight_trip_records"].ge(100).all()

assert not routes.duplicated([
    "pickup_location_id",
    "dropoff_location_id"
]).any()

assert np.isfinite(routes["duration_difference_pct"]).all()

eligible_counts = con.execute("""
SELECT
    COUNT_IF(hour_key BETWEEN 14 AND 19),
    COUNT_IF(hour_key BETWEEN 0 AND 5)
FROM analytics.fact_trips
""").fetchall()[0]

assert routes["peak_trip_records"].sum() <= eligible_counts[0]
assert routes["overnight_trip_records"].sum() <= eligible_counts[1]

print(routes.head(10)[[
    "pickup_zone",
    "dropoff_zone",
    "peak_trip_records",
    "overnight_trip_records",
    "peak_avg_duration_minutes",
    "overnight_avg_duration_minutes",
    "duration_difference_pct"
]].to_string(index=False))

summary = pd.DataFrame([{
    "eligible_matched_routes": len(routes),

    "matched_peak_trips":
        routes["peak_trip_records"].sum(),

    "matched_overnight_trips":
        routes["overnight_trip_records"].sum(),

    "median_route_duration_difference_pct":
        routes["duration_difference_pct"].median(),

    "routes_with_longer_peak_duration_pct":
        (routes["duration_difference_pct"] > 0).mean() * 100,

    "minimum_trips_per_period": 100,
}])

summary.to_csv(
    OUTPUT / "operational_summary.csv",
    index=False
)

con.register("summary_frame", summary)

con.execute("""
CREATE OR REPLACE TABLE analytics.operational_summary
AS SELECT * FROM summary_frame
""")

con.unregister("summary_frame")

print("\n========== 6. OPERATIONAL SUMMARY ==========")

print(summary.round(2).to_string(index=False))

print("\n========== 7. VISUALIZATIONS ==========")

plt.rcParams.update({
    "figure.dpi": 150,
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.grid": True,
    "grid.alpha": 0.15,
    "axes.axisbelow": True
})

YELLOW = "#EAB308"
DARK = "#24313A"

def save(fig, name):
    fig.tight_layout()
    fig.savefig(
        FIGURES / f"{name}.png",
        bbox_inches="tight"
    )
    plt.close(fig)
    print(f"PASS: {name}.png")


# 18. Hourly travel speed

fig, ax = plt.subplots(figsize=(11, 5))

ax.plot(
    hourly["hour_key"],
    hourly["avg_speed_mph"],
    marker="o",
    color=YELLOW,
    linewidth=2.5
)

ax.set_title("Average Trip Speed by Hour")
ax.set_xlabel("Hour of Day")
ax.set_ylabel("Average Speed (mph)")
ax.set_xticks(range(0, 24, 2))

save(fig, "18_hourly_trip_speed")


# 19. Recorded charge per occupied trip hour

fig, ax = plt.subplots(figsize=(11, 5))

ax.bar(
    hourly["hour_key"],
    hourly["recorded_charge_per_trip_hour"],
    color=YELLOW
)

ax.set_title("Recorded Charges per Trip Hour")
ax.set_xlabel("Hour of Day")
ax.set_ylabel("Recorded Charges per Trip Hour ($)")
ax.set_xticks(range(0, 24, 2))

save(fig, "19_hourly_charge_efficiency")


# 20. Matched route travel-time comparison

top = routes.head(10).copy()

labels = (
    top["pickup_zone"] + " → " +
    top["dropoff_zone"]
)

x = np.arange(len(top))

fig, ax = plt.subplots(figsize=(13, 8))

ax.barh(
    x - 0.18,
    top["overnight_avg_duration_minutes"],
    height=0.36,
    color=DARK,
    label="Overnight"
)

ax.barh(
    x + 0.18,
    top["peak_avg_duration_minutes"],
    height=0.36,
    color=YELLOW,
    label="Peak"
)

ax.set_yticks(x)
ax.set_yticklabels(labels)
ax.invert_yaxis()
ax.set_xlabel("Average Trip Duration (Minutes)")
ax.set_title("Peak vs Overnight: Matched Taxi Routes")
ax.legend()

save(fig, "20_matched_route_duration")


assert len(hourly) == 24
assert len(distance) == 5

con.execute("CHECKPOINT")
con.close()

print("\nPASS: Operational totals reconciled")
print("PASS: Matched route thresholds validated")
print("PASS: 3 operational visualizations created")
print("========== STEP 10 COMPLETE ==========")
