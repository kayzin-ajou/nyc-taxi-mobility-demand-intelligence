from pathlib import Path
import json

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dashboard/data"

CLEAN = 39674698
CHARGES = 1135579200.30


def load(name):
    return pd.read_csv(DATA / f"{name}.csv")


def test_raw_records():
    assert load("cleaning_audit").trip_records.sum() == 41169720


def test_clean_records():
    assert load("kpi_summary").iloc[0].trip_records == CLEAN


def test_recorded_charges():
    assert load("kpi_summary").iloc[0].recorded_trip_charges == pytest.approx(CHARGES, abs=0.01)


def test_retention():
    assert CLEAN / 41169720 * 100 == pytest.approx(96.3686, abs=0.0001)


@pytest.mark.parametrize("name", [
    "monthly_growth",
    "daily_trend",
    "hourly_performance",
    "weekday_performance",
    "weekday_hour_performance",
    "payment_performance",
    "distance_performance",
    "passenger_performance",
    "borough_flow",
    "airport_performance",
    "zone_hour_demand",
    "operational_hourly",
    "operational_zone",
    "operational_distance"
])
def test_aggregate_totals(name):
    df = load(name)
    assert df.trip_records.sum() == CLEAN
    assert df.recorded_trip_charges.sum() == pytest.approx(CHARGES, abs=0.01)


def test_daily_coverage():
    df = load("daily_trend")
    assert len(df) == 366
    assert df.date_key.is_unique


def test_hourly_coverage():
    assert len(load("hourly_performance")) == 24


def test_heatmap():
    assert len(load("weekday_hour_performance")) == 168


def test_zones():
    df = load("zone_performance")
    assert len(df) == 265
    assert df.pickup_trips.sum() == CLEAN
    assert df.dropoff_trips.sum() == CLEAN


def test_geojson():
    geo = json.loads((DATA / "taxi_zones.geojson").read_text())
    assert len(geo["features"]) == 263


def test_map_coverage():
    df = load("geospatial_coverage").iloc[0]
    assert df.mapped_pickup_trips + df.unmapped_pickup_trips == CLEAN


def test_top_routes():
    assert len(load("top_100_routes")) == 100


def test_airport_trips():
    df = load("airport_performance")
    assert df[df.trip_type != "Non-Airport"].trip_records.sum() == 4009989


def test_matched_routes():
    df = load("route_time_comparison")
    assert len(df) == 3308
    assert df.peak_trip_records.ge(100).all()
    assert df.overnight_trip_records.ge(100).all()


def test_selected_model():
    df = load("forecast_summary").iloc[0]
    assert df.selected_model == "Ridge Regression"


def test_forecast_improvement():
    df = load("forecast_summary").iloc[0]
    expected = (1 - df.selected_test_mae / df.baseline_test_mae) * 100
    assert df.test_mae_improvement_pct == pytest.approx(expected)


def test_forecast_predictions():
    df = load("forecast_predictions")
    assert len(df) == 276
    assert not df.duplicated(["date_key", "model", "split"]).any()
    assert df.predicted_trips.ge(0).all()


def test_model_selection():
    df = load("forecast_metrics")
    best = df[df.split == "Validation"].sort_values("mae").iloc[0]
    assert best.model == "Ridge Regression"


def test_business_insights():
    assert len(load("business_insights")) == 9


def test_validation_results():
    assert load("final_validation").status.eq("PASS").all()


@pytest.mark.parametrize("page", [
    "Executive Overview",
    "Demand Analytics",
    "Geographic Intelligence",
    "Route & Airport",
    "Operational Efficiency",
    "Demand Forecasting",
    "Business Insights"
])
def test_streamlit_page(page):
    app = AppTest.from_file(
        str(ROOT / "app/app.py"),
        default_timeout=60
    )

    app.run()
    assert not app.exception

    app.sidebar.radio[0].set_value(page).run()

    assert not app.exception
    assert len(app.title) >= 1
