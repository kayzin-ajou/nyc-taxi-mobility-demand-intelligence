from pathlib import Path
from datetime import datetime

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.drawing.image import Image

EDA = Path("reports/eda")
FORECAST = Path("reports/forecasting")
FIGURES = Path("reports/figures")
OUTPUT = Path("reports/excel")

OUTPUT.mkdir(parents=True, exist_ok=True)

TARGET = OUTPUT / "NYC_Taxi_Business_Analytics_Report.xlsx"

DARK = "24313A"
YELLOW = "FACC15"
LIGHT = "FEF9C3"
WHITE = "FFFFFF"
GRAY = "64748B"
GREEN = "15803D"

wb = Workbook()

dashboard = wb.active
dashboard.title = "Executive Dashboard"

dashboard.sheet_view.showGridLines = False
dashboard.sheet_properties.tabColor = YELLOW

def read(name, folder=EDA):
    return pd.read_csv(
        folder / f"{name}.csv",
        keep_default_na=False,
        na_values=[""]
    )

def clean(value):
    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value

def number_format(column):
    column = column.lower()

    if column.endswith("_pct"):
        return '0.00"%"'

    if "charge" in column or "fare" in column:
        return '$#,##0.00'

    if (
        column.startswith("avg_")
        or "mae" in column
        or "rmse" in column
        or "minutes" in column
        or "miles" in column
        or "mph" in column
        or "hours" in column
        or "difference" in column
    ):
        return '#,##0.00'

    if column == "p_value":
        return "0.000E+00"

    if column == "statistic":
        return "0.0000"

    if column.endswith("_id") or column.endswith("_key"):
        return "0"

    return "#,##0"

frames = {}

def add_sheet(name, df):

    ws = wb.create_sheet(name)

    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = DARK

    headers = list(df.columns)

    ws.append(headers)

    for row in df.itertuples(index=False, name=None):
        ws.append([clean(value) for value in row])

    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor=DARK)
        cell.font = Font(
            name="Calibri",
            color=WHITE,
            bold=True,
            size=11
        )
        cell.alignment = Alignment(
            vertical="center",
            wrap_text=True
        )

    ws.row_dimensions[1].height = 34
    ws.freeze_panes = "B2"

    for i, column in enumerate(headers, 1):

        letter = get_column_letter(i)

        sample = df[column].dropna().astype(str).head(300)

        max_length = max(
            [len(column)] + sample.str.len().tolist()
        )

        ws.column_dimensions[letter].width = min(
            max(max_length + 3, 14),
            48
        )

        for cell in ws[letter][1:]:

            cell.font = Font(
                name="Calibri",
                size=11,
                color=DARK
            )

            if isinstance(cell.value, (int, float)) \
                    and not isinstance(cell.value, bool):

                cell.number_format = number_format(column)

            elif isinstance(cell.value, str):

                cell.alignment = Alignment(
                    vertical="center",
                    wrap_text=True
                )

                if len(cell.value) > 48:
                    ws.row_dimensions[cell.row].height = max(
                        ws.row_dimensions[cell.row].height or 15,
                        min(90, 15 * (len(cell.value) // 42 + 1))
                    )

    table = Table(
        displayName=f"Table{len(wb.worksheets)}",
        ref=ws.dimensions
    )

    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium9",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False
    )

    ws.add_table(table)

    frames[name] = df

    print(f"PASS: {name} | {len(df):,} rows")

    return ws


print("========== 1. BUILD ANALYTICAL SHEETS ==========")

sources = [
    ("KPI Summary", "kpi_summary"),
    ("Monthly Performance", "monthly_growth"),
    ("Daily Performance", "daily_trend"),
    ("Hourly Demand", "hourly_performance"),
    ("Weekday Demand", "weekday_performance"),
    ("Weekday Hour Demand", "weekday_hour_performance"),
    ("Time Period", "time_period_performance"),
    ("Payment Analysis", "payment_performance"),
    ("Distance Segments", "distance_performance"),
    ("Passenger Segments", "passenger_performance"),
    ("Rate Analysis", "rate_performance"),
    ("Borough Performance", "borough_performance"),
    ("Zone Performance", "zone_performance"),
    ("Top 100 Routes", "top_100_routes"),
    ("Borough Flow", "borough_flow"),
    ("Airport Performance", "airport_performance"),
    ("Airport Zones", "airport_zone_performance"),
    ("Zone Hour Demand", "zone_hour_demand"),
    ("Hourly Efficiency", "operational_hourly"),
    ("Zone Efficiency", "operational_zone"),
    ("Distance Efficiency", "operational_distance"),
    ("Matched Route Analysis", "route_time_comparison"),
    ("Operational Summary", "operational_summary"),
    ("Statistical Results", "statistical_results"),
    ("Weekday Weekend", "weekday_weekend_comparison"),
    ("Data Quality", "cleaning_audit"),
    ("Geographic Coverage", "geospatial_coverage"),
    ("Business Insights", "business_insights"),
    ("Final Validation", "final_validation")
]

for sheet_name, file_name in sources:
    add_sheet(sheet_name, read(file_name))

for sheet_name, file_name in [
    ("Forecast Metrics", "forecast_metrics"),
    ("Forecast Predictions", "forecast_predictions"),
    ("Forecast Summary", "forecast_summary")
]:
    add_sheet(sheet_name, read(file_name, FORECAST))


print("\n========== 2. EXECUTIVE DASHBOARD ==========")

kpi = frames["KPI Summary"].iloc[0]
forecast = frames["Forecast Summary"].iloc[0]
ops = frames["Operational Summary"].iloc[0]

raw = int(frames["Data Quality"]["trip_records"].sum())
clean_count = int(kpi["trip_records"])

assert raw == 41_169_720
assert clean_count == 39_674_698

def banner(ws, area, text, size=18):
    ws.merge_cells(area)

    for row in ws[area]:
        for cell in row:
            cell.fill = PatternFill("solid", fgColor=DARK)

    cell = ws[area.split(":")[0]]

    cell.value = text
    cell.font = Font(
        name="Calibri",
        bold=True,
        color=YELLOW,
        size=size
    )

    cell.alignment = Alignment(
        vertical="center",
        indent=1
    )

banner(
    dashboard,
    "A1:N2",
    "NYC TAXI | MOBILITY & DEMAND INTELLIGENCE",
    20
)

dashboard.merge_cells("A3:N3")

dashboard["A3"] = (
    "Executive Business Report | January – December 2024 | "
    "NYC Yellow Taxi"
)

dashboard["A3"].font = Font(
    color=GRAY,
    italic=True,
    size=11
)

for column in range(1, 15):
    dashboard.column_dimensions[
        get_column_letter(column)
    ].width = 12

def card(area, label, value, fmt):

    dashboard.merge_cells(area)

    cell = dashboard[area.split(":")[0]]
    cell.value = value
    cell.number_format = fmt
    cell.font = Font(
        name="Calibri",
        size=23,
        bold=True,
        color=DARK
    )

    cell.alignment = Alignment(
        horizontal="center",
        vertical="center"
    )

    for row in dashboard[area]:
        for item in row:
            item.fill = PatternFill(
                "solid",
                fgColor=LIGHT
            )

    first = dashboard[area.split(":")[0]]
    last = dashboard[area.split(":")[-1]]

    label_row = first.row - 1

    dashboard.merge_cells(
        start_row=label_row,
        start_column=first.column,
        end_row=label_row,
        end_column=last.column
    )

    label_cell = dashboard.cell(
        label_row,
        first.column,
        label
    )

    label_cell.font = Font(
        color=GRAY,
        bold=True,
        size=11
    )

    label_cell.alignment = Alignment(
        horizontal="center"
    )

card(
    "A6:D8",
    "RAW TRIP RECORDS",
    raw,
    "#,##0"
)

card(
    "F6:I8",
    "CLEAN TRIP RECORDS",
    clean_count,
    "#,##0"
)

card(
    "K6:N8",
    "DATA RETENTION",
    clean_count / raw,
    "0.00%"
)

card(
    "A11:D13",
    "RECORDED TRIP CHARGES",
    float(kpi["recorded_trip_charges"]) / 1e9,
    '$0.000"B"'
)

card(
    "F11:I13",
    "AVERAGE TRIP CHARGE",
    float(kpi["avg_trip_charge"]),
    "$0.00"
)

card(
    "K11:N13",
    "FORECAST MAE IMPROVEMENT",
    float(forecast["test_mae_improvement_pct"]) / 100,
    "0.00%"
)

dashboard.freeze_panes = "A4"


print("\n========== 3. INTERACTIVE EXCEL CHARTS ==========")

def chart(
    source, category, values,
    title, position, kind="bar"
):

    ws = wb[source]

    headers = {
        cell.value: cell.column
        for cell in ws[1]
    }

    ch = LineChart() if kind == "line" else BarChart()

    ch.title = title
    ch.width = 14
    ch.height = 8
    ch.legend = None if len(values) == 1 else ch.legend
    ch.style = 10

    for i, column in enumerate(values):

        ref = Reference(
            ws,
            min_col=headers[column],
            min_row=1,
            max_row=ws.max_row
        )

        ch.add_data(ref, titles_from_data=True)

        series = ch.series[-1]

        color = YELLOW if i == 0 else DARK

        if kind == "line":
            series.graphicalProperties.line.solidFill = color
            series.graphicalProperties.line.width = 25000
        else:
            series.graphicalProperties.solidFill = color
            series.graphicalProperties.line.noFill = True

    categories = Reference(
        ws,
        min_col=headers[category],
        min_row=2,
        max_row=ws.max_row
    )

    ch.set_categories(categories)

    dashboard.add_chart(ch, position)

    print(f"PASS: {title}")

chart(
    "Monthly Performance",
    "year_month",
    ["trip_records"],
    "Monthly Taxi Demand",
    "A16"
)

chart(
    "Hourly Demand",
    "hour_label",
    ["avg_daily_trips"],
    "Average Hourly Demand",
    "H16",
    "line"
)

chart(
    "Borough Performance",
    "borough",
    ["pickup_trips"],
    "Pickup Volume by Borough",
    "A33"
)

chart(
    "Hourly Efficiency",
    "hour_label",
    ["avg_speed_mph"],
    "Average Trip Speed by Hour",
    "H33",
    "line"
)

predictions = frames["Forecast Predictions"]

selected_test = predictions[
    (predictions["split"] == "Test") &
    (predictions["model"] == forecast["selected_model"])
].sort_values("date_key")

assert len(selected_test) == 31

add_sheet(
    "Selected Model Test",
    selected_test[[
        "date_key",
        "actual_trips",
        "predicted_trips",
        "absolute_error"
    ]]
)

chart(
    "Selected Model Test",
    "date_key",
    ["actual_trips", "predicted_trips"],
    "Next-Day Demand Forecast",
    "A50",
    "line"
)

test_metrics = frames["Forecast Metrics"]

test_metrics = test_metrics[
    test_metrics["split"] == "Test"
].sort_values("mae")

add_sheet(
    "Model Comparison",
    test_metrics
)

chart(
    "Model Comparison",
    "model",
    ["mae"],
    "Forecast Model Test MAE",
    "H50"
)


print("\n========== 4. DEMAND HEATMAP ==========")

heat = frames["Weekday Hour Demand"]

days = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

pivot = heat.pivot(
    index="weekday",
    columns="hour_key",
    values="avg_daily_trips"
).reindex(days)

ws = wb.create_sheet("Demand Heatmap")

ws.sheet_view.showGridLines = False
ws.sheet_properties.tabColor = YELLOW

banner(
    ws,
    "A1:Y2",
    "AVERAGE TAXI DEMAND | WEEKDAY × HOUR"
)

ws.append([])
ws.append(["Weekday"] + [
    f"{hour:02d}:00" for hour in pivot.columns
])

for day, values in pivot.iterrows():
    ws.append(
        [day] + [float(value) for value in values]
    )

for cell in ws[4]:
    cell.fill = PatternFill("solid", fgColor=DARK)
    cell.font = Font(color=WHITE, bold=True)
    cell.alignment = Alignment(horizontal="center")

ws.column_dimensions["A"].width = 17

for column in range(2, 26):

    ws.column_dimensions[
        get_column_letter(column)
    ].width = 10

    for row in range(5, 12):
        ws.cell(row, column).number_format = "#,##0"

ws.conditional_formatting.add(
    "B5:Y11",
    ColorScaleRule(
        start_type="min",
        start_color="FFFDF0",
        mid_type="percentile",
        mid_value=50,
        mid_color="FACC15",
        end_type="max",
        end_color="B45309"
    )
)

ws.freeze_panes = "B5"

print("PASS: Demand Heatmap")


print("\n========== 5. GEOSPATIAL & VISUAL REPORT ==========")

visual = wb.create_sheet("Visual Report")
visual.sheet_view.showGridLines = False

banner(
    visual,
    "A1:N2",
    "GEOSPATIAL & OPERATIONAL INTELLIGENCE"
)

selected_figures = [
    "12_nyc_pickup_demand_map.png",
    "13_borough_flow_heatmap.png",
    "15_top_routes.png",
    "20_matched_route_duration.png"
]

for name, position in zip(
    selected_figures,
    ["A4", "K4", "A38", "K38"]
):

    path = FIGURES / name

    assert path.exists(), name

    img = Image(path)

    ratio = min(
        580 / img.width,
        530 / img.height
    )

    img.width *= ratio
    img.height *= ratio

    visual.add_image(img, position)

    print(f"PASS: {name}")


print("\n========== 6. METHODOLOGY & SOURCES ==========")

notes = wb.create_sheet("Methodology")

notes.sheet_view.showGridLines = False

banner(
    notes,
    "A1:F2",
    "DATA SOURCES & METHODOLOGY"
)

notes.column_dimensions["A"].width = 110

lines = [
    "Source: NYC Taxi & Limousine Commission",
    "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page",
    "",
    "Dataset: 2024 Yellow Taxi Trip Records",
    "Period: January 1 – December 31, 2024",
    "",
    "KEY LIMITATIONS",
    "Recorded charges are not company revenue or driver profit.",
    "Observed taxi trips do not measure unmet travel demand.",
    "Cash tips are not included in recorded tip data.",
    "OD routes represent zone pairs, not GPS trajectories.",
    "Forecasts are historical next-day evaluations.",
    "The selected model is based on validation MAE.",
    "Matched-route comparisons are observational, not causal.",
    "",
    "Cleaning rules and analytical thresholds are project-defined.",
    "No individual trip records are included in this workbook.",
    "",
    "See docs/methodology_limitations.md for additional details."
]

for i, line in enumerate(lines, 4):

    cell = notes.cell(i, 1, line)

    cell.font = Font(
        name="Calibri",
        color=DARK,
        size=11
    )

    cell.alignment = Alignment(wrap_text=True)

    notes.row_dimensions[i].height = 23

dashboard.merge_cells("A68:N69")

dashboard["A68"] = (
    "Source: NYC TLC | Aggregated 2024 records. "
    "Recorded charges do not represent net revenue. "
    "Forecast results reflect historical evaluation."
)

dashboard["A68"].font = Font(
    color=GRAY,
    italic=True,
    size=11
)

dashboard["A68"].alignment = Alignment(
    wrap_text=True,
    vertical="center"
)


print("\n========== 7. SAVE & VALIDATE WORKBOOK ==========")

wb.active = 0

wb.save(TARGET)

verified = load_workbook(TARGET)

assert len(verified["Executive Dashboard"]._charts) == 6

assert verified["KPI Summary"].max_row == 2

assert verified["Monthly Performance"].max_row == 13

assert verified["Daily Performance"].max_row == 367

assert verified["Selected Model Test"].max_row == 32

assert frames["Final Validation"]["status"].eq("PASS").all()

assert verified["Executive Dashboard"]["A6"].value == raw

assert verified["Executive Dashboard"]["F6"].value == clean_count

print(f"Workbook: {TARGET}")
print(f"Worksheets: {len(verified.sheetnames)}")
print("Excel Charts: 6")
print("Embedded Visualizations: 4")
print("Demand Heatmap: 1")

print(
    f"File Size: "
    f"{TARGET.stat().st_size / 1024**2:.2f} MB"
)

verified.close()

print("PASS: Workbook saved and reopened")
print("PASS: All analytical values validated")
print("========== STEP 12 COMPLETE ==========")
