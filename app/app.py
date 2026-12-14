from pathlib import Path
import json

import streamlit as st
import pandas as pd
import plotly.express as px

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dashboard/data"

YELLOW = "#EAB308"
DARK = "#24313A"
GRAY = "#94A3B8"
PALETTE = [YELLOW, DARK, GRAY, "#D97706", "#CBD5E1",
           "#64748B", "#A16207", "#E2E8F0"]

st.set_page_config(
    page_title="NYC Taxi Mobility Intelligence",
    page_icon="🚕",
    layout="wide"
)

st.markdown("""
<style>

.block-container {
    max-width: 1600px;
    padding-top: 3.5rem;
    padding-bottom: 3rem;
    padding-left: 3.5rem;
    padding-right: 3.5rem;
}

[data-testid="stSidebar"] {
    background: #F3F4F6;
    border-right: 1px solid #E5E7EB;
}

@media (min-width: 1000px) {
    [data-testid="stSidebar"] {
        width: 230px !important;
        min-width: 230px !important;
        max-width: 230px !important;
    }
}

[data-testid="stSidebar"] p {
    font-size: 0.94rem;
    line-height: 1.6;
}

[data-testid="stSidebar"] a {
    color: #2457A7;
    text-decoration: underline;
}

[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 12px;
    padding: 18px;
    min-height: 108px;
}

[data-testid="stMetricLabel"] p {
    font-size: 0.92rem;
    font-weight: 500;
}

[data-testid="stMetricValue"] {
    font-size: 1.85rem;
    font-weight: 700;
    color: #202124;
}

h1 {
    font-size: 2.6rem !important;
    font-weight: 750 !important;
    letter-spacing: -0.035em;
    color: #202124;
}

h2 {
    font-size: 1.65rem !important;
    font-weight: 700 !important;
    color: #202124;
}

h3 {
    font-weight: 650 !important;
    color: #202124;
}

[data-testid="stCaptionContainer"] {
    color: #737373;
}

[data-testid="stSidebar"] [data-testid="stDownloadButton"] button {
    background: transparent;
    border: none;
    padding-left: 0;
    color: #2457A7;
    text-decoration: underline;
    justify-content: flex-start;
}

hr {
    border-color: #E5E7EB !important;
}

@media (max-width: 768px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }
}

</style>
""", unsafe_allow_html=True)


@st.cache_data
def load(name):
    return pd.read_csv(
        DATA / f"{name}.csv",
        keep_default_na=False,
        na_values=[""]
    )


@st.cache_data
def load_geo():
    geo = json.loads(
        (DATA / "taxi_zones.geojson").read_text()
    )
    for feature in geo["features"]:
        props = feature["properties"]
        props["location_id"] = str(props["location_id"])
    return geo


def display(fig):
    fig.update_layout(
        template="plotly_white",
        font=dict(
            family="Arial, sans-serif",
            color="#202124",
            size=12
        ),
        title_font=dict(size=16, color="#202124"),
        title_x=0.01,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        height=fig.layout.height or 350,
        margin=dict(l=20, r=20, t=50, b=25),
        legend_title_text="",
        hoverlabel=dict(bgcolor="white"),
    )

    if fig.layout.title.text:
        fig.update_layout(
            title_text=f"<b>{fig.layout.title.text}</b>"
        )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


def metrics(items):
    cols = st.columns(len(items))
    for col, (label, value) in zip(cols, items):
        col.metric(label, value)


def table(df, height=350):
    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True,
        height=height
    )


def heading(title, description):
    st.title(title)
    st.caption(description)
    st.divider()


def bar(df, x, y, title, horizontal=False):
    fig = px.bar(
        df,
        x=x,
        y=y,
        title=title,
        orientation="h" if horizontal else "v",
        color_discrete_sequence=[YELLOW]
    )
    if horizontal:
        fig.update_yaxes(autorange="reversed")
    display(fig)


def line(df, x, y, title):
    fig = px.line(
        df,
        x=x,
        y=y,
        title=title,
        color_discrete_sequence=[YELLOW, DARK, GRAY]
    )
    display(fig)


def donut(df, names, values, title):
    fig = px.pie(
        df,
        names=names,
        values=values,
        hole=0.65,
        title=title,
        color_discrete_sequence=PALETTE
    )
    display(fig)


kpi = load("kpi_summary").iloc[0]
forecast = load("forecast_summary").iloc[0]
ops = load("operational_summary").iloc[0]

raw_count = int(load("cleaning_audit")["trip_records"].sum())
clean_count = int(kpi["trip_records"])

st.sidebar.markdown("**NYC Taxi Analytics**")

PAGES = [
    "Executive Overview",
    "Demand Analytics",
    "Geographic Intelligence",
    "Route & Airport",
    "Operational Efficiency",
    "Demand Forecasting",
    "Business Insights",
]

page = st.sidebar.radio(
    "Navigation",
    PAGES,
    label_visibility="visible"
)

st.sidebar.divider()
st.sidebar.markdown("**Dataset**")
st.sidebar.write("NYC Yellow Taxi Trip Records")
st.sidebar.markdown("**Period**")
st.sidebar.write("January – December 2024")
st.sidebar.divider()

st.sidebar.markdown(
    "[Official Data Source]"
    "(https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)"
)

pdf = ROOT / "dashboard/powerbi/NYC_Taxi_PowerBI_Report.pdf"

if pdf.exists():
    st.sidebar.download_button(
        "Power BI Report (PDF)",
        data=pdf.read_bytes(),
        file_name=pdf.name,
        mime="application/pdf"
    )




# PAGE 1
if page == "Executive Overview":

    heading(
        "Executive Overview",
        "Taxi mobility, demand patterns and operational intelligence."
    )

    metrics([
        ("Clean Trips", f"{clean_count/1e6:.2f}M"),
        ("Recorded Charges", f"${kpi['recorded_trip_charges']/1e9:.3f}bn"),
        ("Avg. Trip Charge", f"${kpi['avg_trip_charge']:.2f}"),
        ("Data Retention", f"{clean_count/raw_count*100:.2f}%")
    ])

    monthly = load("monthly_growth").sort_values("year_month")
    hourly = load("hourly_performance").sort_values("hour_key")

    st.subheader("Business Performance")

    c1, c2 = st.columns([2, 1])

    with c1:
        fig = px.line(
            monthly,
            x="year_month",
            y="trip_records",
            markers=True,
            title="Monthly Taxi Demand",
            color_discrete_sequence=[YELLOW],
            labels={
                "year_month": "",
                "trip_records": "Trip Records"
            }
        )
        fig.update_traces(
            line=dict(width=3),
            marker=dict(size=7)
        )
        display(fig)

    with c2:
        donut(
            load("payment_performance"),
            "payment_name",
            "trip_records",
            "Payment Distribution"
        )

    st.subheader("Demand Patterns")

    c1, c2 = st.columns(2)

    with c1:
        line(
            hourly,
            "hour_label",
            "avg_daily_trips",
            "Hourly Demand Pattern"
        )

    with c2:
        bar(
            load("weekday_performance").sort_values(
                "weekday_number"
            ),
            "weekday",
            "avg_daily_trips",
            "Average Daily Demand by Weekday"
        )

    st.info(
        "Recorded charges represent reported trip charges, "
        "not operator revenue or driver profit."
    )


# PAGE 2
elif page == "Demand Analytics":

    heading(
        "Demand Analytics",
        "Temporal trends, seasonality and trip segmentation"
    )

    daily = load("daily_trend").sort_values("date_key")
    monthly = load("monthly_growth").sort_values("year_month")
    heat = load("weekday_hour_performance")

    metrics([
        ("Average Daily Trips", f"{daily.trip_records.mean():,.0f}"),
        ("Highest Demand Day", f"{daily.trip_records.max():,.0f}"),
        ("Peak Hour", "18:00"),
        ("Busiest Weekday", "Thursday")
    ])

    line(
        daily, "date_key",
        ["trip_records", "rolling_7day_trips",
         "rolling_30day_trips"],
        "Daily Demand and Rolling Trends"
    )

    c1, c2 = st.columns(2)

    with c1:
        bar(monthly, "year_month", "mom_trip_growth_pct",
            "Month-over-Month Growth (%)")

    with c2:
        donut(load("passenger_performance"),
              "passenger_segment", "trip_records",
              "Passenger Segments")

    days = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ]

    matrix = heat.pivot(
        index="weekday",
        columns="hour_key",
        values="avg_daily_trips"
    ).reindex(days)

    fig = px.imshow(
        matrix,
        aspect="auto",
        color_continuous_scale="YlOrBr",
        labels=dict(
            x="Hour of Day",
            y="Weekday",
            color="Average Trips"
        ),
        title="Weekday × Hour Demand Heatmap"
    )
    display(fig)

    bar(
        load("distance_performance").sort_values("segment_order"),
        "distance_segment", "trip_share_pct",
        "Trip Distribution by Distance (%)"
    )


# PAGE 3
elif page == "Geographic Intelligence":

    heading(
        "Geographic Intelligence",
        "Spatial concentration of observed taxi pickups"
    )

    zones = load("zone_performance")
    coverage = load("geospatial_coverage").iloc[0]

    metrics([
        ("Taxi Zones", f"{len(zones):,}"),
        ("Mapped Zones", f"{int(coverage['mapped_zones']):,}"),
        ("Map Coverage", f"{coverage['mapped_share_pct']:.2f}%")
    ])

    boroughs = sorted(zones["borough"].dropna().unique())

    selected = st.selectbox(
        "Pickup Borough",
        ["All Boroughs"] + boroughs
    )

    subset = zones.copy()

    if selected != "All Boroughs":
        subset = subset[subset["borough"] == selected].copy()

    subset["location_id"] = subset["location_id"].astype(str)

    fig = px.choropleth(
        subset,
        geojson=load_geo(),
        locations="location_id",
        featureidkey="properties.location_id",
        color="pickup_trips",
        hover_name="zone_name",
        hover_data=["borough", "dropoff_trips"],
        color_continuous_scale="YlOrBr",
        title="NYC Taxi Pickup Demand by Zone"
    )

    fig.update_geos(
        fitbounds="locations",
        visible=False
    )

    fig.update_layout(height=620)
    display(fig)

    top = subset.nlargest(15, "pickup_trips")

    c1, c2 = st.columns(2)

    with c1:
        bar(top, "pickup_trips", "zone_name",
            "Top Pickup Zones", True)

    with c2:
        donut(load("borough_performance"),
              "borough", "pickup_trips",
              "Citywide Pickup Share by Borough")

    table(subset.sort_values("pickup_trips", ascending=False))

    st.caption(
        "Unmapped zones are retained in numerical totals. "
        "Geographic boundaries are simplified."
    )


# PAGE 4
elif page == "Route & Airport":

    heading(
        "Route & Airport Intelligence",
        "Origin-destination flows and airport-related trips"
    )

    routes = load("top_100_routes")
    airports = load("airport_performance")

    airport_only = airports[
        airports["trip_type"] != "Non-Airport"
    ]

    metrics([
        ("Observed OD Routes", "50,074"),
        ("Airport Trips", f"{airport_only.trip_records.sum():,.0f}"),
        ("Airport Trip Share", f"{airport_only.trip_records.sum()/clean_count*100:.2f}%")
    ])

    count = st.slider(
        "Number of top routes",
        min_value=5,
        max_value=30,
        value=10
    )

    top = routes.nlargest(count, "trip_records").copy()

    top["Route"] = (
        top["pickup_zone"] + " → " + top["dropoff_zone"]
    )

    bar(top, "trip_records", "Route", "Top OD Routes", True)

    c1, c2 = st.columns(2)

    with c1:
        bar(airport_only, "trip_records", "trip_type",
            "Airport Trip Demand", True)

    with c2:
        bar(load("airport_zone_performance"),
            "pickup_trips", "zone_name",
            "Airport Pickup Volume", True)

    flow = load("borough_flow").pivot(
        index="pickup_borough",
        columns="dropoff_borough",
        values="trip_records"
    ).fillna(0)

    display(px.imshow(
        flow,
        aspect="auto",
        color_continuous_scale="YlOrBr",
        labels=dict(
            x="Dropoff Borough",
            y="Pickup Borough",
            color="Trips"
        ),
        title="Borough-to-Borough Flow"
    ))

    table(top[[
        "pickup_zone", "dropoff_zone",
        "trip_records", "avg_trip_charge",
        "avg_duration_minutes"
    ]])

    st.caption("OD routes are zone pairs, not GPS trajectories.")


# PAGE 5
elif page == "Operational Efficiency":

    heading(
        "Operational Efficiency",
        "Trip speed, recorded charges and travel time comparisons"
    )

    hourly = load("operational_hourly").sort_values("hour_key")

    metrics([
        ("Avg. Trip Duration", f"{kpi['avg_duration_minutes']:.2f} min"),
        ("Avg. Speed", f"{kpi['avg_speed_mph']:.2f} mph"),
        ("Matched Routes", f"{int(ops['eligible_matched_routes']):,}"),
        ("Median Peak Increase", f"{ops['median_route_duration_difference_pct']:.2f}%")
    ])

    c1, c2 = st.columns(2)

    with c1:
        line(hourly, "hour_label", "avg_speed_mph",
             "Average Trip Speed by Hour")

    with c2:
        bar(hourly, "hour_label",
            "recorded_charge_per_trip_hour",
            "Recorded Charges per Trip Hour ($)")

    c1, c2 = st.columns(2)

    with c1:
        bar(
            load("operational_distance"),
            "distance_segment",
            "recorded_charge_per_trip_hour",
            "Efficiency by Trip Distance"
        )

    with c2:
        line(hourly, "hour_label",
             "low_speed_share_pct",
             "Share of Trips Below 8 mph (%)")

    routes = load("route_time_comparison")

    top = routes.nlargest(10, "peak_trip_records").copy()
    top["Route"] = (
        top["pickup_zone"] + " → " + top["dropoff_zone"]
    )

    fig = px.bar(
        top,
        x=["peak_avg_duration_minutes",
           "overnight_avg_duration_minutes"],
        y="Route",
        barmode="group",
        orientation="h",
        color_discrete_sequence=[YELLOW, DARK],
        title="Peak vs Overnight Trip Duration"
    )

    fig.update_yaxes(autorange="reversed")
    display(fig)

    table(routes[[
        "pickup_zone", "dropoff_zone",
        "peak_trip_records",
        "peak_avg_duration_minutes",
        "overnight_avg_duration_minutes",
        "duration_difference_pct"
    ]])

    st.caption(
        "Peak: 14:00–19:59 | Overnight: 00:00–05:59. "
        "At least 100 trips per period. "
        "Comparisons are observational, not causal."
    )


# PAGE 6
elif page == "Demand Forecasting":

    heading(
        "Demand Forecasting Intelligence",
        "Historical next-day forecasting and model evaluation"
    )

    results = load("forecast_metrics")
    predictions = load("forecast_predictions")

    metrics([
        ("Selected Model", forecast["selected_model"]),
        ("MAE Improvement", f"{forecast['test_mae_improvement_pct']:.2f}%"),
        ("Test MAE", f"{forecast['selected_test_mae']:,.0f}")
    ])

    selected_model = st.selectbox(
        "Forecast Model",
        [
            "Ridge Regression",
            "Gradient Boosting",
            "Seasonal Naive"
        ]
    )

    split = st.radio(
        "Evaluation Period",
        ["Test", "Validation"],
        horizontal=True
    )

    prediction = predictions[
        (predictions["model"] == selected_model) &
        (predictions["split"] == split)
    ].sort_values("date_key").copy()

    prediction = prediction.rename(columns={
        "actual_trips": "Actual Trips",
        "predicted_trips": "Predicted Trips"
    })

    display(px.line(
        prediction,
        x="date_key",
        y=["Actual Trips", "Predicted Trips"],
        title="Actual vs Predicted Taxi Demand",
        color_discrete_sequence=[DARK, YELLOW]
    ))

    evaluation = results[
        results["split"] == split
    ].sort_values("mae")

    c1, c2 = st.columns(2)

    with c1:
        bar(evaluation, "mae", "model",
            f"{split} MAE by Model", True)

    with c2:
        bar(evaluation, "wape_pct", "model",
            f"{split} WAPE (%)", True)

    report = evaluation[[
        "model", "mae", "rmse", "mape_pct",
        "wape_pct", "bias_pct"
    ]].round(2)

    table(report, height=200)

    st.markdown("### Evaluation Methodology")

    st.write(
        "Training: January–September 2024 "
        "(246 usable days after lag construction). "
        "Validation: October–November. "
        "Test: December. Model selection uses validation MAE."
    )

    st.info(
        "The model predicts next-day observed trips using "
        "previous actual counts. This is not a live forecast."
    )


# PAGE 7
elif page == "Business Insights":

    heading(
        "Business Insights",
        "Evidence-based recommendations and analytical validation"
    )

    insights = load("business_insights")
    validation = load("final_validation")

    metrics([
        ("Business Insights", f"{len(insights)}"),
        ("Validation Checks", f"{len(validation)}"),
        ("Passed Checks", f"{validation.status.eq('PASS').sum()}")
    ])

    priority = st.selectbox(
        "Priority",
        ["All", "High", "Medium"]
    )

    if priority != "All":
        insights = insights[
            insights["priority"] == priority
        ]

    for _, item in insights.iterrows():

        with st.container(border=True):
            st.subheader(item["category"])
            st.caption(f"Priority: {item['priority']}")
            st.write(item["finding"])
            st.markdown("**Recommended Action**")
            st.write(item["recommended_action"])
            st.caption(
                f"Monitoring KPI: {item['monitoring_kpi']}"
            )

    with st.expander("Statistical Analysis"):
        table(load("statistical_results"))

    with st.expander("Data Quality Audit"):
        table(load("cleaning_audit"))

    with st.expander("Validation Results"):
        table(validation)

    with st.expander("Methodology and Limitations"):

        doc = ROOT / "docs/methodology_limitations.md"

        if doc.exists():
            st.markdown(doc.read_text())

    st.caption(
        "Recommended actions require operational testing "
        "before implementation."
    )


st.divider()

st.caption(
    "NYC TLC · 2024 Yellow Taxi Trip Records | "
    "Aggregated analytics portfolio project"
)
