
-- 1. Hourly Operational Efficiency

CREATE OR REPLACE TABLE analytics.operational_hourly AS
SELECT
    h.hour_key,
    h.hour_label,
    h.time_period,

    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,

    ROUND(SUM(f.duration_seconds) / 3600.0, 2)
        AS total_trip_hours,

    ROUND(AVG(f.duration_minutes), 2)
        AS avg_duration_minutes,

    ROUND(AVG(f.speed_mph), 2)
        AS avg_speed_mph,

    ROUND(
        SUM(f.trip_distance) * 3600 /
        NULLIF(SUM(f.duration_seconds), 0), 2
    ) AS distance_weighted_speed_mph,

    ROUND(
        SUM(f.total_amount) * 3600 /
        NULLIF(SUM(f.duration_seconds), 0), 2
    ) AS recorded_charge_per_trip_hour,

    ROUND(
        COUNT_IF(f.speed_mph < 8) * 100.0 /
        COUNT(*), 2
    ) AS low_speed_share_pct

FROM analytics.fact_trips f
JOIN analytics.dim_hour h USING(hour_key)
GROUP BY 1, 2, 3
ORDER BY 1;


-- 2. Pickup Zone Operational Efficiency

CREATE OR REPLACE TABLE analytics.operational_zone AS
WITH metrics AS (
    SELECT
        pickup_location_id AS location_id,
        COUNT(*) AS trip_records,
        SUM(total_amount) AS recorded_trip_charges,

        ROUND(AVG(duration_minutes), 2)
            AS avg_duration_minutes,

        ROUND(AVG(trip_distance), 2)
            AS avg_distance_miles,

        ROUND(AVG(speed_mph), 2)
            AS avg_speed_mph,

        ROUND(
            SUM(total_amount) * 3600 /
            NULLIF(SUM(duration_seconds), 0), 2
        ) AS recorded_charge_per_trip_hour,

        ROUND(
            COUNT_IF(speed_mph < 8) * 100.0 /
            COUNT(*), 2
        ) AS low_speed_share_pct

    FROM analytics.fact_trips
    GROUP BY 1
)
SELECT
    m.*,
    z.zone_name,
    z.borough,
    z.is_airport
FROM metrics m
JOIN analytics.dim_zone z USING(location_id)
ORDER BY trip_records DESC;


-- 3. Distance Segment Efficiency

CREATE OR REPLACE TABLE analytics.operational_distance AS
SELECT
    distance_segment,
    COUNT(*) AS trip_records,
    SUM(total_amount) AS recorded_trip_charges,

    ROUND(AVG(duration_minutes), 2)
        AS avg_duration_minutes,

    ROUND(AVG(speed_mph), 2)
        AS avg_speed_mph,

    ROUND(
        SUM(total_amount) * 3600 /
        NULLIF(SUM(duration_seconds), 0), 2
    ) AS recorded_charge_per_trip_hour,

    ROUND(
        SUM(total_amount) /
        NULLIF(SUM(trip_distance), 0), 2
    ) AS recorded_charge_per_mile,

    ROUND(
        COUNT_IF(speed_mph < 8) * 100.0 /
        COUNT(*), 2
    ) AS low_speed_share_pct

FROM analytics.fact_trips
GROUP BY 1
ORDER BY AVG(trip_distance);


-- 4. Matched Route Time Comparison
-- Peak: 14:00-19:59
-- Overnight: 00:00-05:59

CREATE OR REPLACE TABLE analytics.route_time_comparison AS
WITH metrics AS (
    SELECT
        pickup_location_id,
        dropoff_location_id,

        COUNT(*) FILTER (
            WHERE hour_key BETWEEN 14 AND 19
        ) AS peak_trip_records,

        COUNT(*) FILTER (
            WHERE hour_key BETWEEN 0 AND 5
        ) AS overnight_trip_records,

        AVG(duration_minutes) FILTER (
            WHERE hour_key BETWEEN 14 AND 19
        ) AS peak_duration,

        AVG(duration_minutes) FILTER (
            WHERE hour_key BETWEEN 0 AND 5
        ) AS overnight_duration,

        AVG(trip_distance) FILTER (
            WHERE hour_key BETWEEN 14 AND 19
        ) AS peak_distance,

        AVG(trip_distance) FILTER (
            WHERE hour_key BETWEEN 0 AND 5
        ) AS overnight_distance

    FROM analytics.fact_trips

    WHERE hour_key BETWEEN 14 AND 19
       OR hour_key BETWEEN 0 AND 5

    GROUP BY 1, 2
)

SELECT
    m.pickup_location_id,
    m.dropoff_location_id,
    p.zone_name AS pickup_zone,
    d.zone_name AS dropoff_zone,
    p.borough AS pickup_borough,
    d.borough AS dropoff_borough,

    peak_trip_records,
    overnight_trip_records,

    ROUND(peak_duration, 2)
        AS peak_avg_duration_minutes,

    ROUND(overnight_duration, 2)
        AS overnight_avg_duration_minutes,

    ROUND(peak_duration - overnight_duration, 2)
        AS duration_difference_minutes,

    ROUND(
        (peak_duration /
         NULLIF(overnight_duration, 0) - 1) * 100,
        2
    ) AS duration_difference_pct,

    ROUND(peak_distance, 2)
        AS peak_avg_distance_miles,

    ROUND(overnight_distance, 2)
        AS overnight_avg_distance_miles

FROM metrics m

JOIN analytics.dim_zone p
    ON m.pickup_location_id = p.location_id

JOIN analytics.dim_zone d
    ON m.dropoff_location_id = d.location_id

WHERE peak_trip_records >= 100
  AND overnight_trip_records >= 100

ORDER BY peak_trip_records DESC;

