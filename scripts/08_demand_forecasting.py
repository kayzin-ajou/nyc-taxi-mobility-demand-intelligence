from pathlib import Path
import json

import duckdb
import numpy as np
import pandas as pd
import joblib

from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error
from sklearn.metrics import mean_squared_error

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

OUTPUT = Path("reports/forecasting")
FIGURES = Path("reports/figures")
MODELS = Path("models")

for folder in [OUTPUT, FIGURES, MODELS]:
    folder.mkdir(parents=True, exist_ok=True)

con = duckdb.connect("database/nyc_taxi.duckdb")

con.execute("SET memory_limit='2GB'")
con.execute("SET threads=2")

print("========== 1. LOAD DAILY DEMAND ==========")

df = con.execute("""
SELECT
    date_key,
    trip_records
FROM analytics.daily_performance
ORDER BY date_key
""").df()

df["date_key"] = pd.to_datetime(df["date_key"])
df["trip_records"] = df["trip_records"].astype(float)

assert len(df) == 366
assert df["trip_records"].sum() == 39_674_698
assert df["date_key"].is_unique
assert df["date_key"].diff().dropna().eq(
    pd.Timedelta(days=1)
).all()

print(f"Daily observations: {len(df)}")

print("\n========== 2. FEATURE ENGINEERING ==========")

target = df["trip_records"]

for lag in [1, 7, 14, 21, 28]:
    df[f"lag_{lag}"] = target.shift(lag)

for window in [7, 14, 28]:
    df[f"rolling_mean_{window}"] = (
        target.shift(1).rolling(window).mean()
    )

    df[f"rolling_std_{window}"] = (
        target.shift(1).rolling(window).std()
    )

weekday = df["date_key"].dt.day_of_week

df["weekday_sin"] = np.sin(2 * np.pi * weekday / 7)
df["weekday_cos"] = np.cos(2 * np.pi * weekday / 7)
df["is_weekend"] = (weekday >= 5).astype(int)

FEATURES = [
    column for column in df.columns
    if column not in ["date_key", "trip_records"]
]

data = df.dropna().reset_index(drop=True)

print(f"Features: {len(FEATURES)}")
print(f"Usable observations: {len(data)}")

print("\n========== 3. TIME-SERIES SPLIT ==========")

train = data[data["date_key"] < "2024-10-01"].copy()

validation = data[
    (data["date_key"] >= "2024-10-01") &
    (data["date_key"] < "2024-12-01")
].copy()

test = data[
    data["date_key"] >= "2024-12-01"
].copy()

assert len(train) == 246
assert len(validation) == 61
assert len(test) == 31

assert train["date_key"].max() < validation["date_key"].min()
assert validation["date_key"].max() < test["date_key"].min()

for name, part in [
    ("Training", train),
    ("Validation", validation),
    ("Test", test),
]:
    print(
        f"{name}: {len(part)} days | "
        f"{part.date_key.min().date()} to "
        f"{part.date_key.max().date()}"
    )

def make_models():
    return {
        "Seasonal Naive": None,

        "Ridge Regression": make_pipeline(
            StandardScaler(),
            Ridge(alpha=10.0)
        ),

        "Gradient Boosting":
            HistGradientBoostingRegressor(
                max_iter=150,
                learning_rate=0.05,
                max_leaf_nodes=15,
                min_samples_leaf=12,
                l2_regularization=1.0,
                random_state=42
            )
    }

def predict(model, frame):
    if model is None:
        values = frame["lag_7"].to_numpy()
    else:
        values = model.predict(frame[FEATURES])

    return np.maximum(values, 0)

metrics = []
predictions = []

def evaluate(name, split, frame, predicted):

    actual = frame["trip_records"].to_numpy()
    errors = predicted - actual

    metrics.append({
        "model": name,
        "split": split,
        "observations": len(actual),
        "mae": mean_absolute_error(actual, predicted),
        "rmse": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "mape_pct": np.mean(
            np.abs(errors) / actual
        ) * 100,
        "wape_pct": (
            np.abs(errors).sum() / actual.sum()
        ) * 100,
        "bias_pct": (
            errors.sum() / actual.sum()
        ) * 100,
    })

    predictions.append(pd.DataFrame({
        "date_key": frame["date_key"].to_numpy(),
        "model": name,
        "split": split,
        "actual_trips": actual,
        "predicted_trips": predicted,
        "error": errors,
        "absolute_error": np.abs(errors),
    }))

print("\n========== 4. VALIDATION MODEL COMPARISON ==========")

for name, model in make_models().items():

    if model is not None:
        model.fit(
            train[FEATURES],
            train["trip_records"]
        )

    predicted = predict(model, validation)

    evaluate(
        name,
        "Validation",
        validation,
        predicted
    )

validation_metrics = pd.DataFrame(metrics).sort_values("mae")

print(validation_metrics.round(4).to_string(index=False))

best_model_name = validation_metrics.iloc[0]["model"]

print(f"\nSelected Model: {best_model_name}")

print("\n========== 5. FINAL TEST EVALUATION ==========")

train_full = pd.concat(
    [train, validation],
    ignore_index=True
)

final_models = make_models()

for name, model in final_models.items():

    if model is not None:
        model.fit(
            train_full[FEATURES],
            train_full["trip_records"]
        )

    predicted = predict(model, test)

    evaluate(
        name,
        "Test",
        test,
        predicted
    )

metrics_df = pd.DataFrame(metrics)
predictions_df = pd.concat(
    predictions,
    ignore_index=True
)

metrics_df["selected_model"] = (
    metrics_df["model"] == best_model_name
)

test_metrics = metrics_df[
    metrics_df["split"] == "Test"
].sort_values("mae")

print(test_metrics.round(4).to_string(index=False))

baseline_mae = test_metrics.loc[
    test_metrics["model"] == "Seasonal Naive",
    "mae"
].iloc[0]

selected_mae = test_metrics.loc[
    test_metrics["model"] == best_model_name,
    "mae"
].iloc[0]

improvement = (
    1 - selected_mae / baseline_mae
) * 100

summary = pd.DataFrame([{
    "selected_model": best_model_name,
    "selection_metric": "Validation MAE",
    "forecast_horizon_days": 1,
    "training_days": len(train),
    "validation_days": len(validation),
    "refit_training_days": len(train_full),
    "test_days": len(test),
    "baseline_test_mae": baseline_mae,
    "selected_test_mae": selected_mae,
    "test_mae_improvement_pct": improvement
}])

print("\n========== 6. FORECAST SUMMARY ==========")

print(summary.round(4).to_string(index=False))

print("\n========== 7. EXPORT RESULTS ==========")

outputs = {
    "forecast_metrics": metrics_df,
    "forecast_predictions": predictions_df,
    "forecast_summary": summary,
}

for name, frame in outputs.items():

    frame.to_csv(
        OUTPUT / f"{name}.csv",
        index=False
    )

    con.register("export_frame", frame)

    con.execute(f"""
        CREATE OR REPLACE TABLE analytics.{name}
        AS SELECT * FROM export_frame
    """)

    con.unregister("export_frame")

    print(f"PASS: {name} | {len(frame)} rows")

joblib.dump(
    {
        "model_name": best_model_name,
        "estimator": final_models[best_model_name],
        "features": FEATURES,
        "training_cutoff": "2024-11-30"
    },
    MODELS / "demand_forecast.joblib"
)

metadata = {
    "selected_model": best_model_name,
    "target": "Next-day observed clean taxi trips",
    "forecast_horizon_days": 1,
    "selection_metric": "Validation MAE",
    "evaluation": "Rolling one-day-ahead evaluation",
    "features": FEATURES,
    "test_mae_improvement_pct": float(improvement),
    "limitations": [
        "Only one calendar year of historical data",
        "No weather, event or external supply features",
        "Observed trips are not total market demand",
        "Actual previous-day counts required"
    ]
}

(OUTPUT / "model_metadata.json").write_text(
    json.dumps(metadata, indent=2)
)

print("PASS: Model and metadata saved")

print("\n========== 8. FORECAST VISUALIZATIONS ==========")

plt.rcParams.update({
    "figure.dpi": 150,
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.grid": True,
    "grid.alpha": 0.15
})

# 16. Actual vs predicted demand

fig, ax = plt.subplots(figsize=(13, 6))

selected = predictions_df[
    (predictions_df["split"] == "Test") &
    (predictions_df["model"] == best_model_name)
].sort_values("date_key")

ax.plot(
    selected["date_key"],
    selected["actual_trips"],
    color="#24313A",
    linewidth=2.5,
    marker="o",
    label="Actual Demand"
)

ax.plot(
    selected["date_key"],
    selected["predicted_trips"],
    color="#EAB308",
    linewidth=2.5,
    marker="o",
    label=best_model_name
)

ax.set_title("December 2024: Next-Day Taxi Demand Forecast")
ax.set_ylabel("Daily Trip Records")
ax.yaxis.set_major_formatter(
    StrMethodFormatter("{x:,.0f}")
)
ax.legend()

fig.autofmt_xdate()
fig.tight_layout()

fig.savefig(
    FIGURES / "16_demand_forecast.png",
    bbox_inches="tight"
)

plt.close(fig)

# 17. Model comparison

fig, ax = plt.subplots(figsize=(11, 6))

model_names = list(make_models())
x = np.arange(len(model_names))

val_scores = metrics_df[
    metrics_df["split"] == "Validation"
].set_index("model").reindex(model_names)

test_scores = test_metrics.set_index(
    "model"
).reindex(model_names)

ax.bar(
    x - 0.18,
    val_scores["mae"],
    width=0.36,
    color="#94A3B8",
    label="Validation MAE"
)

ax.bar(
    x + 0.18,
    test_scores["mae"],
    width=0.36,
    color="#EAB308",
    label="Test MAE"
)

ax.set_xticks(x)
ax.set_xticklabels(model_names)
ax.set_ylabel("Mean Absolute Error")
ax.set_title("Demand Forecasting Model Comparison")
ax.legend()

fig.tight_layout()

fig.savefig(
    FIGURES / "17_forecast_model_comparison.png",
    bbox_inches="tight"
)

plt.close(fig)

print("PASS: Forecast visualization")
print("PASS: Model comparison visualization")

print("\n========== 9. VALIDATION ==========")

assert len(metrics_df) == 6
assert len(predictions_df) == (61 + 31) * 3
assert predictions_df["predicted_trips"].ge(0).all()
assert np.isfinite(predictions_df["predicted_trips"]).all()
assert metrics_df["mae"].ge(0).all()

assert not predictions_df.duplicated(
    ["date_key", "model", "split"]
).any()

con.execute("CHECKPOINT")
con.close()

print("PASS: Chronological split")
print("PASS: Historical-only lag features")
print("PASS: Model selection based on validation")
print("PASS: All forecast outputs validated")

print("========== STEP 09 COMPLETE ==========")
