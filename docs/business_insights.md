# NYC Taxi Mobility & Demand Intelligence

## Executive Summary

- Raw records: 41,169,720
- Clean trip records: 39,674,698
- Retention rate: 96.37%
- Recorded trip charges: $1,135,579,200.30
- Average trip charge: $28.62
- Analysis period: January to December 2024
- Selected forecasting model: Ridge Regression
- Final validation checks: 45 passed

## Business Insights

### Demand Planning

**Priority:** High

**Finding:** Thursday at 18:00 averages 8,880 trips.

**Recommended Action:** Prioritize vehicle availability during recurring peak hours.

**Monitoring KPI:** Hourly completed trips

### Geographic Allocation

**Priority:** High

**Finding:** Manhattan accounts for 88.83% of pickups.

**Recommended Action:** Test location-specific vehicle allocation strategies.

**Monitoring KPI:** Pickup trips by zone

### Travel Time Planning

**Priority:** High

**Finding:** Median matched-route peak duration is 49.06% longer than overnight duration.

**Recommended Action:** Use time-dependent trip duration estimates.

**Monitoring KPI:** Route-level trip duration

### Demand Forecasting

**Priority:** High

**Finding:** Ridge Regression reduces test MAE by 58.53% against the seasonal naive baseline.

**Recommended Action:** Pilot next-day demand forecasts for capacity planning.

**Monitoring KPI:** Forecast MAE and WAPE

### Airport Operations

**Priority:** Medium

**Finding:** 4,009,989 trips involve airports (10.11% of clean records).

**Recommended Action:** Evaluate airport-specific scheduling and staging.

**Monitoring KPI:** Airport pickup and dropoff volumes

### Short-Distance Mobility

**Priority:** Medium

**Finding:** 71.39% of trips cover three miles or less.

**Recommended Action:** Evaluate dispatch efficiency for short urban trips.

**Monitoring KPI:** Short-trip duration and volume

### Seasonal Planning

**Priority:** Medium

**Finding:** 2024-10 has the highest monthly volume at 3,679,270 trips.

**Recommended Action:** Validate recurring monthly patterns using additional years.

**Monitoring KPI:** Monthly trips and average daily trips

### Operational Efficiency

**Priority:** Medium

**Finding:** 15:00 has the lowest average trip speed at 9.15 mph.

**Recommended Action:** Test additional travel-time allowances during slow periods.

**Monitoring KPI:** Average trip speed and duration

### Payment Intelligence

**Priority:** Medium

**Finding:** Credit card trips represent 76.03% of records.

**Recommended Action:** Monitor payment reliability and payment-type distributions.

**Monitoring KPI:** Payment type share

## Limitations

- The analysis covers NYC Yellow Taxi records in 2024 only.
- Recorded trips do not measure unmet passenger demand.
- Recorded charges are not operator revenue or driver profit.
- Cash tips are not included in the reported tip field.
- Cleaning thresholds are project-defined analytical rules.
- Unknown passenger counts are retained as a separate segment.
- Origin-destination pairs do not represent actual GPS routes.
- Trip speed is a proxy, not a direct traffic congestion measure.
- Matched-route comparisons do not control for every confounder.
- Idle time, waiting time, operating costs and empty mileage are unavailable.
- Forecasts require recent actual trip counts and are historical evaluations.
- Forecasting does not include weather, events or fleet availability.
- Exploratory statistical tests do not establish causation.
- Local timestamps are not independently corrected for daylight-saving transitions.
- Recommended actions require operational testing before implementation.