
CREATE OR REPLACE TABLE analytics.kpi_summary AS
SELECT
    COUNT(*) AS trip_records,
    MIN(pickup_date) AS start_date,
    MAX(pickup_date) AS end_date,
    SUM(total_amount) AS recorded_trip_charges,
    SUM(fare_amount) AS recorded_fares,
    ROUND(AVG(total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(fare_amount), 2) AS avg_fare,
    ROUND(AVG(trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(duration_minutes), 2) AS avg_duration_minutes,
    ROUND(AVG(speed_mph), 2) AS avg_speed_mph,
    ROUND(SUM(trip_distance), 2) AS total_distance_miles,
    ROUND(SUM(duration_minutes) / 60, 2) AS total_trip_hours,
    ROUND(AVG(passenger_count), 2) AS avg_known_passengers,
    COUNT(*) FILTER (
        WHERE passenger_count IS NULL
    ) AS unknown_passenger_records,
    COUNT(*) FILTER (
        WHERE payment_type = 1
    ) AS credit_card_trips,
    ROUND(
        COUNT(*) FILTER (WHERE payment_type = 1)
        * 100.0 / COUNT(*), 2
    ) AS credit_card_share_pct,
    ROUND(
        SUM(total_amount) / NULLIF(SUM(trip_distance), 0),
        2
    ) AS recorded_charge_per_mile,
    ROUND(
        SUM(total_amount) * 60 /
        NULLIF(SUM(duration_minutes), 0), 2
    ) AS recorded_charge_per_trip_hour
FROM analytics.fact_trips;


CREATE OR REPLACE TABLE analytics.daily_performance AS
SELECT
    pickup_date AS date_key,
    COUNT(*) AS trip_records,
    SUM(total_amount) AS recorded_trip_charges,
    SUM(fare_amount) AS recorded_fares,
    SUM(trip_distance) AS total_distance_miles,
    SUM(duration_minutes) AS total_duration_minutes,
    ROUND(AVG(total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(duration_minutes), 2) AS avg_duration_minutes
FROM analytics.fact_trips
GROUP BY 1
ORDER BY 1;


CREATE OR REPLACE TABLE analytics.monthly_performance AS
SELECT
    CAST(DATE_TRUNC('month', date_key) AS DATE)
        AS month_start,
    STRFTIME(date_key, '%Y-%m') AS year_month,
    SUM(trip_records) AS trip_records,
    SUM(recorded_trip_charges) AS recorded_trip_charges,
    SUM(recorded_fares) AS recorded_fares,
    ROUND(
        SUM(recorded_trip_charges) / SUM(trip_records),
        2
    ) AS avg_trip_charge,
    ROUND(
        SUM(total_distance_miles) / SUM(trip_records),
        2
    ) AS avg_distance_miles,
    ROUND(
        SUM(total_duration_minutes) / SUM(trip_records),
        2
    ) AS avg_duration_minutes,
    ROUND(AVG(trip_records), 2) AS avg_daily_trips
FROM analytics.daily_performance
GROUP BY 1, 2
ORDER BY 1;


CREATE OR REPLACE TABLE analytics.hourly_performance AS
SELECT
    h.hour_key,
    h.hour_label,
    h.time_period,
    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,
    ROUND(AVG(f.total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(f.trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(f.duration_minutes), 2) AS avg_duration_minutes,
    ROUND(AVG(f.speed_mph), 2) AS avg_speed_mph,
    ROUND(COUNT(*) / 366.0, 2) AS avg_daily_trips
FROM analytics.fact_trips f
JOIN analytics.dim_hour h USING(hour_key)
GROUP BY 1, 2, 3
ORDER BY 1;


CREATE OR REPLACE TABLE analytics.weekday_performance AS
SELECT
    d.weekday_number,
    d.weekday,
    d.is_weekend,
    SUM(f.trip_records) AS trip_records,
    SUM(f.recorded_trip_charges) AS recorded_trip_charges,
    COUNT(*) AS observed_days,
    ROUND(AVG(f.trip_records), 2) AS avg_daily_trips,
    ROUND(
        SUM(f.recorded_trip_charges) / SUM(f.trip_records),
        2
    ) AS avg_trip_charge
FROM analytics.daily_performance f
JOIN analytics.dim_date d USING(date_key)
GROUP BY 1, 2, 3
ORDER BY 1;


CREATE OR REPLACE TABLE analytics.payment_performance AS
SELECT
    p.payment_key,
    p.payment_name,
    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,
    ROUND(AVG(f.total_amount), 2) AS avg_trip_charge,
    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS trip_share_pct
FROM analytics.fact_trips f
JOIN analytics.dim_payment p USING(payment_key)
GROUP BY 1, 2
ORDER BY trip_records DESC;

