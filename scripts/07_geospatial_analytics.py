from pathlib import Path

import duckdb
import geopandas as gpd
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUTPUT = Path("reports/eda")
FIGURES = Path("reports/figures")
DASHBOARD = Path("dashboard/data")

DASHBOARD.mkdir(parents=True, exist_ok=True)

con = duckdb.connect("database/nyc_taxi.duckdb")

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='database/temp'")

print("========== 1. BUILD GEOSPATIAL ANALYTICS ==========")

con.execute(
    Path("sql/04_geospatial_analytics.sql").read_text()
)

tables = [
    "zone_performance",
    "borough_performance",
    "route_performance",
    "borough_flow",
    "airport_performance",
    "airport_zone_performance",
    "zone_hour_demand",
]

expected = con.execute("""
SELECT trip_records, recorded_trip_charges
FROM analytics.kpi_summary
""").fetchone()

for table in tables:

    df = con.execute(
        f"SELECT * FROM analytics.{table}"
    ).df()

    df.to_csv(OUTPUT / f"{table}.csv", index=False)

    if table != "airport_zone_performance":

        metric = (
            "pickup_trips"
            if table in [
                "zone_performance",
                "borough_performance"
            ]
            else "trip_records"
        )

        actual = con.execute(f"""
            SELECT
                SUM({metric}),
                SUM(recorded_trip_charges)
            FROM analytics.{table}
        """).fetchone()

        assert actual == expected, table

    print(f"PASS: {table} | {len(df):,} rows")


print("\n========== 2. TOP PICKUP ZONES ==========")

zones = con.execute("""
SELECT *
FROM analytics.zone_performance
ORDER BY pickup_trips DESC
""").df()

print(zones[
    [
        "location_id", "zone_name", "borough",
        "pickup_trips", "dropoff_trips",
        "pickup_share_pct"
    ]
].head(10).to_string(index=False))

assert len(zones) == 265
assert zones["pickup_trips"].sum() == expected[0]
assert zones["dropoff_trips"].sum() == expected[0]
assert zones["net_pickup_flow"].sum() == 0


print("\n========== 3. TOP ROUTES ==========")

routes = con.execute("""
SELECT *
FROM analytics.route_performance
ORDER BY trip_records DESC
LIMIT 100
""").df()

routes.to_csv(
    OUTPUT / "top_100_routes.csv",
    index=False
)

print(routes[
    [
        "pickup_zone", "dropoff_zone",
        "trip_records", "avg_trip_charge",
        "avg_duration_minutes"
    ]
].head(15).to_string(index=False))


print("\n========== 4. BOROUGH PERFORMANCE ==========")

boroughs = con.execute("""
SELECT *
FROM analytics.borough_performance
ORDER BY pickup_trips DESC
""").df()

print(boroughs.to_string(index=False))


print("\n========== 5. AIRPORT PERFORMANCE ==========")

airports = con.execute("""
SELECT *
FROM analytics.airport_performance
""").df()

print(airports.to_string(index=False))

print(con.execute("""
SELECT
    zone_name,
    pickup_trips,
    dropoff_trips,
    avg_trip_charge
FROM analytics.airport_zone_performance
""").df().to_string(index=False))


print("\n========== 6. LOAD TAXI ZONE GEOMETRY ==========")

shapefiles = list(
    Path("data/raw/geospatial").rglob("*.shp")
)

assert len(shapefiles) >= 1

geometry = gpd.read_file(shapefiles[0])

geometry.columns = [
    str(column).lower()
    for column in geometry.columns
]

geometry["location_id"] = geometry["locationid"].astype(int)

geometry = geometry[
    ["location_id", "geometry"]
].copy()

assert geometry.crs is not None

geometry["geometry"] = geometry.geometry.make_valid()

geometry = geometry.dissolve(
    by="location_id",
    as_index=False
)

assert geometry["location_id"].is_unique
assert geometry["location_id"].isin(zones["location_id"]).all()

geo = geometry.merge(
    zones,
    on="location_id",
    how="left",
    validate="one_to_one"
)

assert geo["pickup_trips"].notna().all()

mapped_trips = int(geo["pickup_trips"].sum())

coverage = pd.DataFrame([{
    "lookup_zones": len(zones),
    "mapped_zones": len(geo),
    "total_pickup_trips": expected[0],
    "mapped_pickup_trips": mapped_trips,
    "unmapped_pickup_trips": expected[0] - mapped_trips,
    "mapped_share_pct": mapped_trips / expected[0] * 100
}])

coverage.to_csv(
    OUTPUT / "geospatial_coverage.csv",
    index=False
)

print(coverage.to_string(index=False))

# Simplify boundaries for lightweight dashboard deployment.
geometry = geometry.to_crs("EPSG:2263")

geometry["geometry"] = geometry.geometry.simplify(
    tolerance=50,
    preserve_topology=True
)

geometry = geometry.to_crs("EPSG:4326")

geometry.to_file(
    DASHBOARD / "taxi_zones.geojson",
    driver="GeoJSON"
)

print("PASS: Dashboard GeoJSON created")


print("\n========== 7. GEOSPATIAL VISUALIZATIONS ==========")

plt.rcParams.update({
    "figure.dpi": 150,
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
})

def save(fig, name):
    fig.tight_layout()
    fig.savefig(
        FIGURES / f"{name}.png",
        bbox_inches="tight"
    )
    plt.close(fig)
    print(f"PASS: {name}.png")


# 11. Top pickup zones
data = zones.head(15).sort_values("pickup_trips")

fig, ax = plt.subplots(figsize=(11, 7))

ax.barh(
    data["zone_name"],
    data["pickup_trips"] / 1e6,
    color="#EAB308"
)

ax.set_title("Top 15 Taxi Pickup Zones")
ax.set_xlabel("Million Trip Records")

save(fig, "11_top_pickup_zones")


# 12. Geographic demand map
geo = geo.to_crs("EPSG:2263")

geo["log_pickup_trips"] = np.log10(
    geo["pickup_trips"] + 1
)

fig, ax = plt.subplots(figsize=(10, 10))

geo.plot(
    column="log_pickup_trips",
    cmap="YlOrBr",
    linewidth=0.2,
    edgecolor="white",
    legend=True,
    legend_kwds={
        "label": "Log10(Pickups + 1)",
        "shrink": 0.65
    },
    ax=ax
)

ax.set_title("NYC Yellow Taxi Pickup Demand — 2024")
ax.set_axis_off()

save(fig, "12_nyc_pickup_demand_map")


# 13. Borough flows
flows = con.execute("""
SELECT *
FROM analytics.borough_flow
""").df()

pivot = flows.pivot(
    index="pickup_borough",
    columns="dropoff_borough",
    values="trip_records"
).fillna(0)

fig, ax = plt.subplots(figsize=(10, 8))

image = ax.imshow(
    np.log10(pivot.values + 1),
    cmap="YlOrBr"
)

ax.set_xticks(range(len(pivot.columns)))
ax.set_xticklabels(
    pivot.columns, rotation=45, ha="right"
)

ax.set_yticks(range(len(pivot.index)))
ax.set_yticklabels(pivot.index)

ax.set_xlabel("Dropoff Borough")
ax.set_ylabel("Pickup Borough")
ax.set_title("Borough-to-Borough Taxi Flow")

fig.colorbar(
    image, ax=ax,
    label="Log10(Trips + 1)"
)

save(fig, "13_borough_flow_heatmap")


# 14. Airport demand
data = airports.sort_values("trip_records")

fig, ax = plt.subplots(figsize=(10, 5))

ax.barh(
    data["trip_type"],
    data["trip_records"] / 1e6,
    color="#EAB308"
)

ax.set_title("Airport vs Non-Airport Taxi Demand")
ax.set_xlabel("Million Trip Records")

save(fig, "14_airport_demand")


# 15. Top origin-destination routes
top = routes.head(12).copy()

top["route"] = (
    top["pickup_zone"] + " → " +
    top["dropoff_zone"]
)

top = top.sort_values("trip_records")

fig, ax = plt.subplots(figsize=(13, 7))

ax.barh(
    top["route"],
    top["trip_records"],
    color="#EAB308"
)

ax.set_title("Top 12 Origin-Destination Routes")
ax.set_xlabel("Trip Records")

save(fig, "15_top_routes")

con.execute("CHECKPOINT")
con.close()

print("\nPASS: Geographic totals reconciled")
print("PASS: 5 geographic visualizations created")
print("========== STEP 08 COMPLETE ==========")
