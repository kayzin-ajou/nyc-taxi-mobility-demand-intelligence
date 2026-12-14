
-- 1. Monthly Growth

CREATE OR REPLACE TABLE analytics.monthly_growth AS
WITH base AS (
    SELECT *,
        LAG(trip_records) OVER (
            ORDER BY month_start
        ) AS previous_month_trips,

        LAG(recorded_trip_charges) OVER (
            ORDER BY month_start
        ) AS previous_month_charges,

        LAG(avg_daily_trips) OVER (
            ORDER BY month_start
        ) AS previous_avg_daily_trips

    FROM analytics.monthly_performance
)
SELECT *,
    ROUND(
        (trip_records / NULLIF(previous_month_trips, 0) - 1)
        * 100, 2
    ) AS mom_trip_growth_pct,

    ROUND(
        (recorded_trip_charges /
         NULLIF(previous_month_charges, 0) - 1)
        * 100, 2
    ) AS mom_charge_growth_pct,

    ROUND(
        (avg_daily_trips /
         NULLIF(previous_avg_daily_trips, 0) - 1)
        * 100, 2
    ) AS mom_daily_demand_growth_pct

FROM base
ORDER BY month_start;


-- 2. Daily Rolling Trends

CREATE OR REPLACE TABLE analytics.daily_trend AS
SELECT *,
    ROUND(AVG(trip_records) OVER (
        ORDER BY date_key
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_7day_trips,

    ROUND(AVG(trip_records) OVER (
        ORDER BY date_key
        ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_30day_trips,

    ROUND(AVG(recorded_trip_charges) OVER (
        ORDER BY date_key
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_7day_charges

FROM analytics.daily_performance
ORDER BY date_key;


-- 3. Daily Hourly Demand

CREATE OR REPLACE TABLE analytics.daily_hourly_performance AS
SELECT
    date_key,
    hour_key,
    COUNT(*) AS trip_records,
    SUM(total_amount) AS recorded_trip_charges,
    ROUND(AVG(duration_minutes), 2) AS avg_duration_minutes,
    ROUND(AVG(speed_mph), 2) AS avg_speed_mph
FROM analytics.fact_trips
GROUP BY 1, 2
ORDER BY 1, 2;


-- 4. Weekday-Hour Demand Heatmap

CREATE OR REPLACE TABLE analytics.weekday_hour_performance AS
WITH day_counts AS (
    SELECT weekday_number, COUNT(*) AS calendar_days
    FROM analytics.dim_date
    GROUP BY 1
)
SELECT
    d.weekday_number,
    d.weekday,
    h.hour_key,
    h.hour_label,
    SUM(f.trip_records) AS trip_records,
    SUM(f.recorded_trip_charges) AS recorded_trip_charges,
    c.calendar_days,

    ROUND(
        SUM(f.trip_records) / c.calendar_days,
        2
    ) AS avg_daily_trips

FROM analytics.daily_hourly_performance f
JOIN analytics.dim_date d USING(date_key)
JOIN analytics.dim_hour h USING(hour_key)
JOIN day_counts c USING(weekday_number)
GROUP BY 1, 2, 3, 4, 7
ORDER BY 1, 3;


-- 5. Time Period Performance

CREATE OR REPLACE TABLE analytics.time_period_performance AS
SELECT
    h.time_period,
    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,
    ROUND(AVG(f.total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(f.trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(f.duration_minutes), 2) AS avg_duration_minutes,
    ROUND(AVG(f.speed_mph), 2) AS avg_speed_mph,

    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS trip_share_pct

FROM analytics.fact_trips f
JOIN analytics.dim_hour h USING(hour_key)
GROUP BY 1
ORDER BY trip_records DESC;


-- 6. Distance Segment Analysis

CREATE OR REPLACE TABLE analytics.distance_performance AS
SELECT
    distance_segment,

    CASE distance_segment
        WHEN '0-1 miles' THEN 1
        WHEN '1-3 miles' THEN 2
        WHEN '3-5 miles' THEN 3
        WHEN '5-10 miles' THEN 4
        ELSE 5
    END AS segment_order,

    COUNT(*) AS trip_records,
    SUM(total_amount) AS recorded_trip_charges,
    ROUND(AVG(total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(duration_minutes), 2) AS avg_duration_minutes,

    ROUND(
        SUM(total_amount) /
        NULLIF(SUM(trip_distance), 0), 2
    ) AS recorded_charge_per_mile,

    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS trip_share_pct

FROM analytics.fact_trips
GROUP BY 1, 2
ORDER BY 2;


-- 7. Passenger Segmentation

CREATE OR REPLACE TABLE analytics.passenger_performance AS
SELECT
    passenger_segment,
    COUNT(*) AS trip_records,
    SUM(total_amount) AS recorded_trip_charges,
    ROUND(AVG(total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(duration_minutes), 2) AS avg_duration_minutes,

    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS trip_share_pct

FROM analytics.fact_trips
GROUP BY 1
ORDER BY trip_records DESC;


-- 8. Rate Code Analysis

CREATE OR REPLACE TABLE analytics.rate_performance AS
SELECT
    r.rate_key,
    r.rate_name,
    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,
    ROUND(AVG(f.total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(f.trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(f.duration_minutes), 2) AS avg_duration_minutes,

    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS trip_share_pct

FROM analytics.fact_trips f
JOIN analytics.dim_rate r USING(rate_key)
GROUP BY 1, 2
ORDER BY trip_records DESC;

