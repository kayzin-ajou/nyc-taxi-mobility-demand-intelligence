from pathlib import Path
import json
import duckdb
import pandas as pd
import numpy as np

OUTPUT = Path("reports/eda")
DOCS = Path("docs")
FIGURES = Path("reports/figures")

DOCS.mkdir(exist_ok=True)

con = duckdb.connect(
    "database/nyc_taxi.duckdb",
    read_only=True
)

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")

def load(table):
    return con.execute(
        f"SELECT * FROM analytics.{table}"
    ).df()

def query(sql):
    return con.execute(sql).fetchall()[0]

checks = []

def check(name, condition):
    status = "PASS" if condition else "FAIL"
    checks.append({
        "validation": name,
        "status": status
    })
    print(f"{status}: {name}")


print("========== 1. FINAL DATA VALIDATION ==========")

kpi = load("kpi_summary").iloc[0]

expected = query("""
SELECT trip_records, recorded_trip_charges
FROM analytics.kpi_summary
""")

raw = 41_169_720
clean = int(kpi["trip_records"])

audit = pd.read_csv(OUTPUT / "cleaning_audit.csv")

check("Raw records reconciled",
      audit["trip_records"].sum() == raw)

check("Clean records reconciled",
      clean == 39_674_698)

check("Cleaning audit reconciled",
      audit.loc[
          audit["quality_status"] == "accepted",
          "trip_records"
      ].sum() == clean)

tables = [
    "daily_performance",
    "monthly_performance",
    "hourly_performance",
    "weekday_performance",
    "payment_performance",
    "monthly_growth",
    "daily_trend",
    "daily_hourly_performance",
    "weekday_hour_performance",
    "time_period_performance",
    "distance_performance",
    "passenger_performance",
    "rate_performance",
    "route_performance",
    "borough_flow",
    "airport_performance",
    "zone_hour_demand",
    "operational_hourly",
    "operational_zone",
    "operational_distance",
]

for table in tables:
    actual = query(f"""
        SELECT
            SUM(trip_records),
            SUM(recorded_trip_charges)
        FROM analytics.{table}
    """)

    check(f"{table} reconciled", actual == expected)

for table in [
    "zone_performance",
    "borough_performance"
]:
    actual = query(f"""
        SELECT
            SUM(pickup_trips),
            SUM(dropoff_trips),
            SUM(recorded_trip_charges)
        FROM analytics.{table}
    """)

    check(
        f"{table} reconciled",
        actual == (clean, clean, expected[1])
    )

check("366 calendar days",
      len(load("dim_date")) == 366)

check("24 hourly categories",
      len(load("dim_hour")) == 24)

check("265 taxi zones",
      len(load("dim_zone")) == 265)

check("50,074 observed OD routes",
      len(load("route_performance")) == 50_074)

check("Complete daily demand series",
      len(load("daily_performance")) == 366)

missing = pd.read_csv(
    OUTPUT / "missing_hourly_slots.csv"
)

check(
    "Daylight-saving missing hour identified",
    len(missing) == 1
    and str(missing.iloc[0]["date_key"])[:10] == "2024-03-10"
    and int(missing.iloc[0]["hour_key"]) == 2
)

coverage = pd.read_csv(
    OUTPUT / "geospatial_coverage.csv"
).iloc[0]

check(
    "Geographic coverage reconciled",
    coverage["mapped_pickup_trips"] +
    coverage["unmapped_pickup_trips"] == clean
)

geo = json.loads(
    Path("dashboard/data/taxi_zones.geojson").read_text()
)

check("263 geographic features",
      len(geo["features"]) == 263)

routes = load("route_time_comparison")
ops = load("operational_summary").iloc[0]

check("3,308 matched routes",
      len(routes) == 3308)

check(
    "Matched route thresholds",
    routes["peak_trip_records"].ge(100).all()
    and routes["overnight_trip_records"].ge(100).all()
)

check(
    "Matched route median verified",
    np.isclose(
        routes["duration_difference_pct"].median(),
        ops["median_route_duration_difference_pct"]
    )
)

metrics = load("forecast_metrics")
forecast = load("forecast_summary").iloc[0]
predictions = load("forecast_predictions")

selected = forecast["selected_model"]

check("Three forecasting models",
      metrics["model"].nunique() == 3)

check(
    "Model selected by validation MAE",
    metrics[
        metrics["split"] == "Validation"
    ].sort_values("mae").iloc[0]["model"] == selected
)

check("276 forecast predictions",
      len(predictions) == 276)

check(
    "Unique forecast predictions",
    not predictions.duplicated(
        ["date_key", "model", "split"]
    ).any()
)

test = predictions[
    (predictions["model"] == selected) &
    (predictions["split"] == "Test")
]

check("31 holdout test days",
      len(test) == 31)

check(
    "Selected model test MAE reproduced",
    np.isclose(
        (test["actual_trips"] -
         test["predicted_trips"]).abs().mean(),
        forecast["selected_test_mae"]
    )
)

check(
    "Forecast improvement verified",
    np.isclose(
        (
            1 - forecast["selected_test_mae"] /
            forecast["baseline_test_mae"]
        ) * 100,
        forecast["test_mae_improvement_pct"]
    )
)

check(
    "Saved forecasting model",
    Path("models/demand_forecast.joblib").stat().st_size > 0
)

check(
    "20 visualizations generated",
    len(list(FIGURES.glob("*.png"))) == 20
)

validation = pd.DataFrame(checks)

validation.to_csv(
    OUTPUT / "final_validation.csv",
    index=False
)

assert validation["status"].eq("PASS").all()

print(f"\nPASS: {len(validation)} final validation checks")


print("\n========== 2. BUSINESS INSIGHTS ==========")

peak = load("weekday_hour_performance").sort_values(
    "avg_daily_trips", ascending=False
).iloc[0]

month = load("monthly_performance").sort_values(
    "trip_records", ascending=False
).iloc[0]

borough = load("borough_performance").sort_values(
    "pickup_trips", ascending=False
).iloc[0]

airport = load("airport_performance")
airport = airport[airport["trip_type"] != "Non-Airport"]

airport_trips = airport["trip_records"].sum()
airport_share = airport_trips / clean * 100

distance = load("distance_performance")

short_share = distance.loc[
    distance["segment_order"] <= 2,
    "trip_records"
].sum() / clean * 100

slowest = load("operational_hourly").sort_values(
    "avg_speed_mph"
).iloc[0]

insights = pd.DataFrame([
    {
        "priority": "High",
        "category": "Demand Planning",
        "finding": (
            f"{peak['weekday']} at {peak['hour_label']} "
            f"averages {peak['avg_daily_trips']:,.0f} trips."
        ),
        "recommended_action":
            "Prioritize vehicle availability during recurring peak hours.",
        "monitoring_kpi": "Hourly completed trips"
    },
    {
        "priority": "High",
        "category": "Geographic Allocation",
        "finding": (
            f"{borough['borough']} accounts for "
            f"{borough['pickup_share_pct']:.2f}% of pickups."
        ),
        "recommended_action":
            "Test location-specific vehicle allocation strategies.",
        "monitoring_kpi": "Pickup trips by zone"
    },
    {
        "priority": "High",
        "category": "Travel Time Planning",
        "finding": (
            "Median matched-route peak duration is "
            f"{ops['median_route_duration_difference_pct']:.2f}% "
            "longer than overnight duration."
        ),
        "recommended_action":
            "Use time-dependent trip duration estimates.",
        "monitoring_kpi": "Route-level trip duration"
    },
    {
        "priority": "High",
        "category": "Demand Forecasting",
        "finding": (
            f"{selected} reduces test MAE by "
            f"{forecast['test_mae_improvement_pct']:.2f}% "
            "against the seasonal naive baseline."
        ),
        "recommended_action":
            "Pilot next-day demand forecasts for capacity planning.",
        "monitoring_kpi": "Forecast MAE and WAPE"
    },
    {
        "priority": "Medium",
        "category": "Airport Operations",
        "finding": (
            f"{airport_trips:,.0f} trips involve airports "
            f"({airport_share:.2f}% of clean records)."
        ),
        "recommended_action":
            "Evaluate airport-specific scheduling and staging.",
        "monitoring_kpi": "Airport pickup and dropoff volumes"
    },
    {
        "priority": "Medium",
        "category": "Short-Distance Mobility",
        "finding": (
            f"{short_share:.2f}% of trips cover "
            "three miles or less."
        ),
        "recommended_action":
            "Evaluate dispatch efficiency for short urban trips.",
        "monitoring_kpi": "Short-trip duration and volume"
    },
    {
        "priority": "Medium",
        "category": "Seasonal Planning",
        "finding": (
            f"{month['year_month']} has the highest monthly "
            f"volume at {month['trip_records']:,.0f} trips."
        ),
        "recommended_action":
            "Validate recurring monthly patterns using additional years.",
        "monitoring_kpi": "Monthly trips and average daily trips"
    },
    {
        "priority": "Medium",
        "category": "Operational Efficiency",
        "finding": (
            f"{slowest['hour_label']} has the lowest "
            f"average trip speed at {slowest['avg_speed_mph']:.2f} mph."
        ),
        "recommended_action":
            "Test additional travel-time allowances during slow periods.",
        "monitoring_kpi": "Average trip speed and duration"
    },
    {
        "priority": "Medium",
        "category": "Payment Intelligence",
        "finding": (
            f"Credit card trips represent "
            f"{kpi['credit_card_share_pct']:.2f}% of records."
        ),
        "recommended_action":
            "Monitor payment reliability and payment-type distributions.",
        "monitoring_kpi": "Payment type share"
    },
])

insights.to_csv(
    OUTPUT / "business_insights.csv",
    index=False
)

for _, item in insights.iterrows():
    print(f"\n[{item['priority']}] {item['category']}")
    print(f"Finding: {item['finding']}")
    print(f"Action: {item['recommended_action']}")


print("\n========== 3. DOCUMENTATION ==========")

limitations = [
    "The analysis covers NYC Yellow Taxi records in 2024 only.",
    "Recorded trips do not measure unmet passenger demand.",
    "Recorded charges are not operator revenue or driver profit.",
    "Cash tips are not included in the reported tip field.",
    "Cleaning thresholds are project-defined analytical rules.",
    "Unknown passenger counts are retained as a separate segment.",
    "Origin-destination pairs do not represent actual GPS routes.",
    "Trip speed is a proxy, not a direct traffic congestion measure.",
    "Matched-route comparisons do not control for every confounder.",
    "Idle time, waiting time, operating costs and empty mileage are unavailable.",
    "Forecasts require recent actual trip counts and are historical evaluations.",
    "Forecasting does not include weather, events or fleet availability.",
    "Exploratory statistical tests do not establish causation.",
    "Local timestamps are not independently corrected for daylight-saving transitions.",
    "Recommended actions require operational testing before implementation."
]

lines = [
    "# NYC Taxi Mobility & Demand Intelligence",
    "",
    "## Executive Summary",
    "",
    f"- Raw records: {raw:,}",
    f"- Clean trip records: {clean:,}",
    f"- Retention rate: {clean/raw*100:.2f}%",
    f"- Recorded trip charges: ${kpi['recorded_trip_charges']:,.2f}",
    f"- Average trip charge: ${kpi['avg_trip_charge']:.2f}",
    "- Analysis period: January to December 2024",
    f"- Selected forecasting model: {selected}",
    f"- Final validation checks: {len(validation)} passed",
    "",
    "## Business Insights",
    ""
]

for _, item in insights.iterrows():
    lines.extend([
        f"### {item['category']}",
        "",
        f"**Priority:** {item['priority']}",
        "",
        f"**Finding:** {item['finding']}",
        "",
        f"**Recommended Action:** {item['recommended_action']}",
        "",
        f"**Monitoring KPI:** {item['monitoring_kpi']}",
        ""
    ])

lines.extend([
    "## Limitations",
    ""
])

lines.extend(f"- {item}" for item in limitations)

(DOCS / "business_insights.md").write_text(
    "\n".join(lines),
    encoding="utf-8"
)

(DOCS / "methodology_limitations.md").write_text(
    "# Methodology and Limitations\n\n" +
    "\n".join(f"- {item}" for item in limitations),
    encoding="utf-8"
)

print("PASS: business_insights.csv")
print("PASS: final_validation.csv")
print("PASS: business_insights.md")
print("PASS: methodology_limitations.md")

con.close()

print("\n========== FINAL ANALYTICS STATUS ==========")
print(f"Business insights: {len(insights)}")
print(f"Validation checks: {len(validation)}")
print("Visualizations: 20")
print("Forecasting models: 3")
print("STATUS: ALL ANALYTICS VALIDATED")

print("========== STEP 11 COMPLETE ==========")
