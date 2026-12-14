
-- 1. Pickup and Dropoff Zone Performance

CREATE OR REPLACE TABLE analytics.zone_performance AS
WITH pickups AS (
    SELECT
        pickup_location_id AS location_id,
        COUNT(*) AS pickup_trips,
        SUM(total_amount) AS recorded_trip_charges,
        AVG(total_amount) AS avg_trip_charge,
        AVG(duration_minutes) AS avg_duration_minutes,
        AVG(trip_distance) AS avg_distance_miles
    FROM analytics.fact_trips
    GROUP BY 1
),
dropoffs AS (
    SELECT
        dropoff_location_id AS location_id,
        COUNT(*) AS dropoff_trips
    FROM analytics.fact_trips
    GROUP BY 1
)
SELECT
    z.*,
    COALESCE(p.pickup_trips, 0) AS pickup_trips,
    COALESCE(d.dropoff_trips, 0) AS dropoff_trips,
    COALESCE(p.pickup_trips, 0) -
        COALESCE(d.dropoff_trips, 0) AS net_pickup_flow,
    COALESCE(p.recorded_trip_charges, 0)
        AS recorded_trip_charges,
    ROUND(p.avg_trip_charge, 2) AS avg_trip_charge,
    ROUND(p.avg_duration_minutes, 2) AS avg_duration_minutes,
    ROUND(p.avg_distance_miles, 2) AS avg_distance_miles,
    ROUND(
        COALESCE(p.pickup_trips, 0) * 100.0 /
        SUM(COALESCE(p.pickup_trips, 0)) OVER (),
        4
    ) AS pickup_share_pct
FROM analytics.dim_zone z
LEFT JOIN pickups p USING(location_id)
LEFT JOIN dropoffs d USING(location_id)
ORDER BY pickup_trips DESC;


-- 2. Borough Performance

CREATE OR REPLACE TABLE analytics.borough_performance AS
SELECT
    borough,
    SUM(pickup_trips) AS pickup_trips,
    SUM(dropoff_trips) AS dropoff_trips,
    SUM(net_pickup_flow) AS net_pickup_flow,
    SUM(recorded_trip_charges) AS recorded_trip_charges,
    ROUND(
        SUM(recorded_trip_charges) /
        NULLIF(SUM(pickup_trips), 0), 2
    ) AS avg_trip_charge,
    ROUND(
        SUM(pickup_trips) * 100.0 /
        SUM(SUM(pickup_trips)) OVER (), 2
    ) AS pickup_share_pct
FROM analytics.zone_performance
GROUP BY 1
ORDER BY pickup_trips DESC;


-- 3. Origin-Destination Route Analytics

CREATE OR REPLACE TABLE analytics.route_performance AS
WITH routes AS (
    SELECT
        pickup_location_id,
        dropoff_location_id,
        COUNT(*) AS trip_records,
        SUM(total_amount) AS recorded_trip_charges,
        ROUND(AVG(total_amount), 2) AS avg_trip_charge,
        ROUND(AVG(trip_distance), 2) AS avg_distance_miles,
        ROUND(AVG(duration_minutes), 2) AS avg_duration_minutes,
        ROUND(AVG(speed_mph), 2) AS avg_speed_mph
    FROM analytics.fact_trips
    GROUP BY 1, 2
)
SELECT
    r.*,
    p.zone_name AS pickup_zone,
    p.borough AS pickup_borough,
    d.zone_name AS dropoff_zone,
    d.borough AS dropoff_borough,
    p.is_airport AS pickup_airport,
    d.is_airport AS dropoff_airport
FROM routes r
JOIN analytics.dim_zone p
    ON r.pickup_location_id = p.location_id
JOIN analytics.dim_zone d
    ON r.dropoff_location_id = d.location_id
ORDER BY trip_records DESC;


-- 4. Borough-to-Borough Flow

CREATE OR REPLACE TABLE analytics.borough_flow AS
SELECT
    pickup_borough,
    dropoff_borough,
    SUM(trip_records) AS trip_records,
    SUM(recorded_trip_charges) AS recorded_trip_charges,
    ROUND(
        SUM(recorded_trip_charges) /
        SUM(trip_records), 2
    ) AS avg_trip_charge
FROM analytics.route_performance
GROUP BY 1, 2
ORDER BY trip_records DESC;


-- 5. Airport Trip Performance

CREATE OR REPLACE TABLE analytics.airport_performance AS
SELECT
    CASE
        WHEN p.is_airport AND d.is_airport
            THEN 'Airport to Airport'
        WHEN p.is_airport
            THEN 'Airport Pickup'
        WHEN d.is_airport
            THEN 'Airport Dropoff'
        ELSE 'Non-Airport'
    END AS trip_type,
    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,
    ROUND(AVG(f.total_amount), 2) AS avg_trip_charge,
    ROUND(AVG(f.trip_distance), 2) AS avg_distance_miles,
    ROUND(AVG(f.duration_minutes), 2) AS avg_duration_minutes,
    ROUND(
        COUNT(*) * 100.0 /
        SUM(COUNT(*)) OVER (), 2
    ) AS trip_share_pct
FROM analytics.fact_trips f
JOIN analytics.dim_zone p
    ON f.pickup_location_id = p.location_id
JOIN analytics.dim_zone d
    ON f.dropoff_location_id = d.location_id
GROUP BY 1
ORDER BY trip_records DESC;


-- 6. Individual Airport Demand

CREATE OR REPLACE TABLE analytics.airport_zone_performance AS
SELECT *
FROM analytics.zone_performance
WHERE is_airport
ORDER BY pickup_trips DESC;


-- 7. Zone-Hour Demand

CREATE OR REPLACE TABLE analytics.zone_hour_demand AS
SELECT
    f.pickup_location_id AS location_id,
    z.zone_name,
    z.borough,
    f.hour_key,
    COUNT(*) AS trip_records,
    SUM(f.total_amount) AS recorded_trip_charges,
    ROUND(COUNT(*) / 366.0, 2) AS avg_daily_trips,
    ROUND(AVG(f.duration_minutes), 2) AS avg_duration_minutes
FROM analytics.fact_trips f
JOIN analytics.dim_zone z
    ON f.pickup_location_id = z.location_id
GROUP BY 1, 2, 3, 4
ORDER BY 1, 4;

