from pathlib import Path
import shutil
import pandas as pd
import json

EDA = Path("reports/eda")
FORECAST = Path("reports/forecasting")
TARGET = Path("dashboard/data")

TARGET.mkdir(parents=True, exist_ok=True)

sources = [
    "kpi_summary",
    "cleaning_audit",
    "monthly_growth",
    "daily_trend",
    "hourly_performance",
    "weekday_performance",
    "weekday_hour_performance",
    "payment_performance",
    "distance_performance",
    "passenger_performance",
    "borough_performance",
    "zone_performance",
    "top_100_routes",
    "borough_flow",
    "airport_performance",
    "airport_zone_performance",
    "zone_hour_demand",
    "operational_hourly",
    "operational_zone",
    "operational_distance",
    "route_time_comparison",
    "operational_summary",
    "statistical_results",
    "geospatial_coverage",
    "business_insights",
    "final_validation",
]

for name in sources:
    source = EDA / f"{name}.csv"
    assert source.exists(), source
    shutil.copy2(source, TARGET / source.name)
    print(f"PASS: {source.name}")

for name in [
    "forecast_summary",
    "forecast_metrics",
    "forecast_predictions",
    "model_metadata"
]:
    ext = ".json" if name == "model_metadata" else ".csv"
    source = FORECAST / f"{name}{ext}"
    assert source.exists(), source
    shutil.copy2(source, TARGET / source.name)
    print(f"PASS: {source.name}")

geo = json.loads(
    (TARGET / "taxi_zones.geojson").read_text()
)

assert len(geo["features"]) == 263

kpi = pd.read_csv(TARGET / "kpi_summary.csv")
assert int(kpi.iloc[0]["trip_records"]) == 39674698

assert Path(
    "dashboard/powerbi/NYC_Taxi_PowerBI_Report.pdf"
).stat().st_size > 0

print("\nPASS: Dashboard datasets validated")
print("========== STEP 14.1 COMPLETE ==========")
