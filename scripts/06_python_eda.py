from pathlib import Path

import duckdb
import pandas as pd
import numpy as np
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

OUTPUT = Path("reports/eda")
FIGURES = Path("reports/figures")

OUTPUT.mkdir(parents=True, exist_ok=True)
FIGURES.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(
    "database/nyc_taxi.duckdb",
    read_only=True
)

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")

YELLOW = "#EAB308"
DARK = "#24313A"
GRAY = "#94A3B8"

plt.rcParams.update({
    "figure.figsize": (11, 5.5),
    "figure.dpi": 150,
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.labelcolor": DARK,
    "text.color": DARK,
    "axes.grid": True,
    "grid.alpha": 0.15,
    "axes.axisbelow": True,
})

def load(table):
    return con.execute(
        f"SELECT * FROM analytics.{table}"
    ).df()

def save(fig, name):
    fig.tight_layout()
    target = FIGURES / f"{name}.png"
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    print(f"PASS: {target.name}")

daily = load("daily_trend").sort_values("date_key")
monthly = load("monthly_growth").sort_values("month_start")
hourly = load("hourly_performance").sort_values("hour_key")
weekday = load("weekday_performance").sort_values("weekday_number")
heatmap = load("weekday_hour_performance")
distance = load("distance_performance").sort_values("segment_order")
passengers = load("passenger_performance")
payments = load("payment_performance")

daily["date_key"] = pd.to_datetime(daily["date_key"])
monthly["month_start"] = pd.to_datetime(monthly["month_start"])

daily["weekday"] = daily["date_key"].dt.day_name()
daily["is_weekend"] = daily["date_key"].dt.day_of_week >= 5

assert len(daily) == 366
assert daily["trip_records"].sum() == 39_674_698

print("========== 1. DAILY DEMAND STATISTICS ==========")

summary = daily[
    [
        "trip_records",
        "recorded_trip_charges",
        "avg_trip_charge",
        "avg_distance_miles",
        "avg_duration_minutes",
    ]
].describe().T

summary.to_csv(OUTPUT / "daily_descriptive_statistics.csv")
print(summary.round(2).to_string())

print("\n========== 2. WEEKDAY VS WEEKEND ==========")

comparison = daily.groupby("is_weekend").agg(
    observed_days=("trip_records", "size"),
    average_daily_trips=("trip_records", "mean"),
    median_daily_trips=("trip_records", "median"),
    std_daily_trips=("trip_records", "std"),
    total_trips=("trip_records", "sum"),
    total_recorded_charges=("recorded_trip_charges", "sum"),
).reset_index()

comparison["day_type"] = comparison["is_weekend"].map({
    False: "Weekday",
    True: "Weekend",
})

comparison.to_csv(
    OUTPUT / "weekday_weekend_comparison.csv",
    index=False
)

print(comparison.round(2).to_string(index=False))

print("\n========== 3. STATISTICAL ANALYSIS ==========")

workdays = daily.loc[
    ~daily["is_weekend"], "trip_records"
]

weekends = daily.loc[
    daily["is_weekend"], "trip_records"
]

mw = stats.mannwhitneyu(
    workdays,
    weekends,
    alternative="two-sided",
)

rho = stats.spearmanr(
    daily["trip_records"],
    daily["avg_duration_minutes"],
)

corr = con.execute("""
SELECT
    CORR(trip_distance, total_amount)
        AS distance_charge_correlation,
    CORR(trip_distance, duration_minutes)
        AS distance_duration_correlation
FROM analytics.fact_trips
""").fetchone()

results = pd.DataFrame([
    {
        "analysis": "Weekday vs Weekend Daily Trips",
        "method": "Mann-Whitney U",
        "statistic": mw.statistic,
        "p_value": mw.pvalue,
        "observations": len(daily),
    },
    {
        "analysis": "Daily Demand vs Average Trip Duration",
        "method": "Spearman Correlation",
        "statistic": rho.statistic,
        "p_value": rho.pvalue,
        "observations": len(daily),
    },
    {
        "analysis": "Trip Distance vs Recorded Charge",
        "method": "Pearson Correlation",
        "statistic": corr[0],
        "p_value": np.nan,
        "observations": 39_674_698,
    },
    {
        "analysis": "Trip Distance vs Trip Duration",
        "method": "Pearson Correlation",
        "statistic": corr[1],
        "p_value": np.nan,
        "observations": 39_674_698,
    },
])

results.to_csv(
    OUTPUT / "statistical_results.csv",
    index=False
)

print(results.to_string(index=False))

print("\n========== 4. HOURLY COVERAGE CHECK ==========")

missing_hours = con.execute("""
SELECT d.date_key, h.hour_key
FROM analytics.dim_date d
CROSS JOIN analytics.dim_hour h
LEFT JOIN analytics.daily_hourly_performance f
    ON d.date_key = f.date_key
    AND h.hour_key = f.hour_key
WHERE f.date_key IS NULL
ORDER BY 1, 2
""").df()

missing_hours.to_csv(
    OUTPUT / "missing_hourly_slots.csv",
    index=False
)

print(missing_hours.to_string(index=False))

print("\n========== 5. DURATION DISTRIBUTION ==========")

duration = con.execute("""
SELECT
    FLOOR(duration_minutes / 5) * 5
        AS duration_bin_minutes,
    COUNT(*) AS trip_records
FROM analytics.fact_trips
GROUP BY 1
ORDER BY 1
""").df()

assert duration["trip_records"].sum() == 39_674_698

duration.to_csv(
    OUTPUT / "trip_duration_distribution.csv",
    index=False
)

print(duration.head(12).to_string(index=False))

print("\n========== 6. CREATE VISUALIZATIONS ==========")

# 01. Daily demand and moving averages
fig, ax = plt.subplots()

ax.plot(
    daily["date_key"],
    daily["trip_records"],
    color=GRAY,
    alpha=0.55,
    label="Daily Trips",
)

ax.plot(
    daily["date_key"],
    daily["rolling_7day_trips"],
    color=YELLOW,
    linewidth=2,
    label="7-Day Average",
)

ax.plot(
    daily["date_key"],
    daily["rolling_30day_trips"],
    color=DARK,
    linewidth=2,
    label="30-Day Average",
)

ax.set_title("Daily Taxi Demand and Rolling Trends")
ax.set_ylabel("Trip Records")
ax.legend()
ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))

save(fig, "01_daily_demand_trend")


# 02. Monthly demand
fig, ax = plt.subplots()

ax.bar(
    monthly["year_month"],
    monthly["trip_records"] / 1e6,
    color=YELLOW,
)

ax.set_title("Monthly Taxi Demand")
ax.set_ylabel("Million Trip Records")
ax.tick_params(axis="x", rotation=45)

save(fig, "02_monthly_demand")


# 03. Monthly growth
growth = monthly.dropna(
    subset=["mom_trip_growth_pct"]
)

fig, ax = plt.subplots()

ax.bar(
    growth["year_month"],
    growth["mom_trip_growth_pct"],
    color=[
        YELLOW if value >= 0 else "#DC2626"
        for value in growth["mom_trip_growth_pct"]
    ],
)

ax.axhline(0, color=DARK, linewidth=0.8)
ax.set_title("Month-over-Month Trip Growth")
ax.set_ylabel("Growth (%)")
ax.tick_params(axis="x", rotation=45)

save(fig, "03_monthly_growth")


# 04. Hourly demand
fig, ax = plt.subplots()

ax.plot(
    hourly["hour_key"],
    hourly["avg_daily_trips"],
    color=YELLOW,
    marker="o",
    linewidth=2.5,
)

ax.set_title("Average Daily Taxi Demand by Hour")
ax.set_xlabel("Hour of Day")
ax.set_ylabel("Average Trips")
ax.set_xticks(range(0, 24, 2))

save(fig, "04_hourly_demand")


# 05. Weekday demand
fig, ax = plt.subplots()

ax.bar(
    weekday["weekday"],
    weekday["avg_daily_trips"],
    color=[
        DARK if day == "Thursday" else YELLOW
        for day in weekday["weekday"]
    ],
)

ax.set_title("Average Daily Demand by Weekday")
ax.set_ylabel("Average Trip Records")
ax.tick_params(axis="x", rotation=25)
ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))

save(fig, "05_weekday_demand")


# 06. Demand heatmap
days = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

pivot = heatmap.pivot(
    index="weekday",
    columns="hour_key",
    values="avg_daily_trips",
).reindex(days)

fig, ax = plt.subplots(figsize=(14, 5.5))

image = ax.imshow(
    pivot.values,
    aspect="auto",
    cmap="YlOrBr",
)

ax.set_yticks(range(7))
ax.set_yticklabels(days)
ax.set_xticks(range(24))
ax.set_xticklabels(range(24))
ax.set_xlabel("Hour of Day")
ax.set_title("Average Taxi Demand: Weekday × Hour")
ax.grid(False)

fig.colorbar(image, ax=ax, label="Average Trips")

save(fig, "06_weekday_hour_heatmap")


# 07. Distance segments
fig, ax = plt.subplots()

ax.bar(
    distance["distance_segment"],
    distance["trip_share_pct"],
    color=YELLOW,
)

ax.set_title("Trip Distribution by Distance Segment")
ax.set_ylabel("Trip Share (%)")

save(fig, "07_distance_segments")


# 08. Passenger segments
fig, ax = plt.subplots()

data = passengers.sort_values("trip_records")

ax.barh(
    data["passenger_segment"],
    data["trip_records"] / 1e6,
    color=YELLOW,
)

ax.set_title("Passenger Segment Distribution")
ax.set_xlabel("Million Trip Records")

save(fig, "08_passenger_segments")


# 09. Payment distribution
fig, ax = plt.subplots()

data = payments.sort_values("trip_share_pct")

ax.barh(
    data["payment_name"],
    data["trip_share_pct"],
    color=YELLOW,
)

ax.set_title("Payment Method Distribution")
ax.set_xlabel("Trip Share (%)")

save(fig, "09_payment_distribution")


# 10. Duration distribution
fig, ax = plt.subplots()

ax.bar(
    duration["duration_bin_minutes"],
    duration["trip_records"] / 1e6,
    width=4.5,
    color=YELLOW,
)

ax.set_title("Trip Duration Distribution")
ax.set_xlabel("Trip Duration (5-Minute Bins)")
ax.set_ylabel("Million Trip Records")

save(fig, "10_trip_duration_distribution")

con.close()

print("\n========== VALIDATION ==========")

assert len(list(FIGURES.glob("*.png"))) >= 10

print("PASS: 10 EDA visualizations")
print("PASS: Statistical analysis")
print("PASS: Duration distribution reconciled")
print("========== STEP 07 COMPLETE ==========")
