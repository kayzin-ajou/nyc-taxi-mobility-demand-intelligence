
CREATE OR REPLACE TABLE analytics.dim_date AS
SELECT
    CAST(d AS DATE) AS date_key,
    YEAR(d) AS year,
    QUARTER(d) AS quarter,
    MONTH(d) AS month_number,
    MONTHNAME(d) AS month_name,
    STRFTIME(d, '%Y-%m') AS year_month,
    CAST(DATE_TRUNC('month', d) AS DATE) AS month_start,
    DAY(d) AS day_of_month,
    DAYNAME(d) AS weekday,
    ISODOW(d) AS weekday_number,
    WEEK(d) AS week_number,
    ISODOW(d) IN (6, 7) AS is_weekend
FROM GENERATE_SERIES(
    DATE '2024-01-01',
    DATE '2024-12-31',
    INTERVAL '1 day'
) AS t(d);


CREATE OR REPLACE TABLE analytics.dim_hour AS
SELECT
    h AS hour_key,
    LPAD(CAST(h AS VARCHAR), 2, '0') || ':00' AS hour_label,
    CASE
        WHEN h BETWEEN 0 AND 5 THEN 'Late Night'
        WHEN h BETWEEN 6 AND 9 THEN 'Morning Rush'
        WHEN h BETWEEN 10 AND 15 THEN 'Midday'
        WHEN h BETWEEN 16 AND 19 THEN 'Evening Rush'
        ELSE 'Night'
    END AS time_period
FROM RANGE(24) AS t(h);


CREATE OR REPLACE TABLE analytics.dim_zone AS
SELECT
    location_id,
    borough,
    zone_name,
    service_zone,
    CASE
        WHEN location_id IN (1, 132, 138) THEN TRUE
        ELSE FALSE
    END AS is_airport
FROM clean.taxi_zones;


CREATE OR REPLACE TABLE analytics.dim_payment AS
SELECT DISTINCT
    COALESCE(payment_type, -1) AS payment_key,
    CASE payment_type
        WHEN 0 THEN 'Flex Fare'
        WHEN 1 THEN 'Credit Card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No Charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided Trip'
        ELSE 'Unknown / Other'
    END AS payment_name
FROM clean.trips;


CREATE OR REPLACE TABLE analytics.dim_rate AS
SELECT DISTINCT
    COALESCE(rate_code_id, -1) AS rate_key,
    CASE rate_code_id
        WHEN 1 THEN 'Standard Rate'
        WHEN 2 THEN 'JFK'
        WHEN 3 THEN 'Newark'
        WHEN 4 THEN 'Nassau / Westchester'
        WHEN 5 THEN 'Negotiated Fare'
        WHEN 6 THEN 'Group Ride'
        ELSE 'Unknown / Other'
    END AS rate_name
FROM clean.trips;


CREATE OR REPLACE VIEW analytics.fact_trips AS
SELECT
    *,
    pickup_date AS date_key,
    HOUR(pickup_datetime) AS hour_key,

    COALESCE(payment_type, -1) AS payment_key,
    COALESCE(rate_code_id, -1) AS rate_key,

    CASE
        WHEN passenger_count IS NULL THEN 'Unknown'
        WHEN passenger_count = 1 THEN 'Solo'
        WHEN passenger_count = 2 THEN 'Pair'
        ELSE 'Group'
    END AS passenger_segment,

    CASE
        WHEN trip_distance <= 1 THEN '0-1 miles'
        WHEN trip_distance <= 3 THEN '1-3 miles'
        WHEN trip_distance <= 5 THEN '3-5 miles'
        WHEN trip_distance <= 10 THEN '5-10 miles'
        ELSE '10+ miles'
    END AS distance_segment,

    total_amount / NULLIF(trip_distance, 0)
        AS charge_per_mile,

    total_amount / NULLIF(duration_minutes, 0) * 60
        AS charge_per_trip_hour,

    CASE
        WHEN payment_type = 1 AND fare_amount > 0
        THEN tip_amount / fare_amount * 100
        ELSE NULL
    END AS card_tip_to_fare_pct

FROM clean.trips;

