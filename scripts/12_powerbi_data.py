from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill

EDA = Path("reports/eda")
FORECAST = Path("reports/forecasting")
OUTPUT = Path("dashboard/powerbi")

OUTPUT.mkdir(parents=True, exist_ok=True)

TARGET = OUTPUT / "NYC_Taxi_PowerBI_Data.xlsx"

wb = Workbook()
wb.remove(wb.active)

def read(name, folder=EDA):
    return pd.read_csv(
        folder / f"{name}.csv",
        keep_default_na=False,
        na_values=[""]
    )

def add_table(name, df):

    assert not df.empty, name

    ws = wb.create_sheet(name)

    ws.append(list(df.columns))

    for row in df.itertuples(index=False, name=None):
        ws.append([
            None if pd.isna(value)
            else value.item() if hasattr(value, "item")
            else value
            for value in row
        ])

    table = Table(
        displayName=name,
        ref=ws.dimensions
    )

    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium9",
        showRowStripes=True,
        showColumnStripes=False
    )

    ws.add_table(table)
    ws.freeze_panes = "A2"

    for cell in ws[1]:
        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )

        cell.fill = PatternFill(
            "solid",
            fgColor="24313A"
        )

    for i, column in enumerate(df.columns, 1):
        ws.column_dimensions[
            get_column_letter(i)
        ].width = min(
            max(len(column) + 3, 16),
            42
        )

    print(f"PASS: {name:<25} {len(df):>8,} rows")


print("========== BUILD POWER BI TABLES ==========")

sources = {
    "KPI": "kpi_summary",
    "Monthly": "monthly_growth",
    "Daily": "daily_trend",
    "Hourly": "hourly_performance",
    "Weekday": "weekday_performance",
    "DemandHeatmap": "weekday_hour_performance",
    "Payment": "payment_performance",
    "Distance": "distance_performance",
    "Passenger": "passenger_performance",
    "Borough": "borough_performance",
    "Zones": "zone_performance",
    "TopRoutes": "top_100_routes",
    "BoroughFlow": "borough_flow",
    "Airport": "airport_performance",
    "AirportZones": "airport_zone_performance",
    "ZoneHourly": "zone_hour_demand",
    "HourlyEfficiency": "operational_hourly",
    "ZoneEfficiency": "operational_zone",
    "DistanceEfficiency": "operational_distance",
    "MatchedRoutes": "route_time_comparison",
    "OperationalSummary": "operational_summary",
    "DataQuality": "cleaning_audit",
    "BusinessInsights": "business_insights",
    "Validation": "final_validation",
    "GeographicCoverage": "geospatial_coverage"
}

for name, source in sources.items():
    df = read(source)
    add_table(name, df)

for name, source in {
    "ForecastMetrics": "forecast_metrics",
    "ForecastPredictions": "forecast_predictions",
    "ForecastSummary": "forecast_summary"
}.items():
    add_table(name, read(source, FORECAST))

kpi = read("kpi_summary").iloc[0]
audit = read("cleaning_audit")

raw = int(audit["trip_records"].sum())
clean = int(kpi["trip_records"])

overview = pd.DataFrame([{
    "raw_records": raw,
    "clean_records": clean,
    "excluded_records": raw - clean,
    "retention_pct": clean / raw * 100,
    "recorded_trip_charges": kpi["recorded_trip_charges"],
    "avg_trip_charge": kpi["avg_trip_charge"],
    "avg_duration_minutes": kpi["avg_duration_minutes"],
    "avg_distance_miles": kpi["avg_distance_miles"],
    "taxi_zones": 265,
    "origin_destination_routes": 50074
}])

add_table("ExecutiveOverview", overview)

predictions = read(
    "forecast_predictions",
    FORECAST
)

summary = read(
    "forecast_summary",
    FORECAST
).iloc[0]

selected = predictions[
    (predictions["model"] == summary["selected_model"]) &
    (predictions["split"] == "Test")
].sort_values("date_key")

assert len(selected) == 31

add_table("SelectedModelTest", selected)

print("\n========== SAVE & VALIDATE ==========")

wb.save(TARGET)

verified = load_workbook(TARGET)

assert len(verified.sheetnames) == 30

assert all(
    len(ws.tables) == 1
    for ws in verified.worksheets
)

assert verified["ExecutiveOverview"]["A2"].value == 41169720
assert verified["ExecutiveOverview"]["B2"].value == 39674698

print(f"Tables: {len(verified.sheetnames)}")
print(f"Workbook: {TARGET}")
print(f"File size: {TARGET.stat().st_size / 1024**2:.2f} MB")

verified.close()

print("PASS: All Power BI tables validated")
print("========== STEP 13.1 COMPLETE ==========")
