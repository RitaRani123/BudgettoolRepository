# Reserves module database setup

These scripts add persistent data structures for the Budget Tool **Plan > Reserves** page.

## Target
- Catalog: `budget_catalog`
- Schema: `budget_schema`

## Files and execution order
1. `01_create_reserve_tables.sql` — creates the two Delta tables.
2. `02_seed_reserve_demo_data.sql` — creates clearly marked FY2026 demonstration records for properties that already have FY2026 rows in `property_metrics`.

Run both scripts in Databricks SQL Editor, in this order. The seed script is safe to rerun: it uses `MERGE` and only updates rows where `is_demo = true`.

## Tables

### `reserve_components`
One row per property, fiscal year, and reserve component. Includes replacement cost, useful life, current age, funded balance, inflation assumption, and an `is_demo` flag.

### `reserve_funding`
One row per property and fiscal year. Stores the funding method, SIRS funding method, optional annual contribution override, interest rate, inflation rate, and `is_demo` flag.

## Demo-data assumptions
The seed script creates five illustrative components (roofing, HVAC, elevators, exterior painting, parking/paving). Replacement costs are estimated from rentable area with minimum cost floors. Ages, useful lives, funded percentages, inflation, and interest are illustrative assumptions, not an engineering reserve study or financial recommendation.

Only FY2026 properties found in `property_metrics` are seeded. If that table has no FY2026 rows, the script creates the tables but inserts no demo rows. Existing tables and existing non-demo reserve records are not overwritten.

## Calculation guidance for the application
For a component with positive remaining life:

`remaining_life_years = greatest(useful_life_years - current_age_years, 1)`

A simple straight-line annual contribution estimate is:

`(replacement_cost - funded_balance) / remaining_life_years`

For a component with age greater than or equal to useful life, the application should flag it for review rather than silently divide by zero. The UI's pooled-funding and SIRS calculations must be implemented as separate business rules and validated with the business owner; do not treat the illustrative seed assumptions as certified reserve-study calculations.

## Useful validation queries

```sql
SELECT * FROM budget_catalog.budget_schema.reserve_components
WHERE fiscal_year = 2026
ORDER BY property_id, component_name;

SELECT * FROM budget_catalog.budget_schema.reserve_funding
WHERE fiscal_year = 2026
ORDER BY property_id;

SELECT is_demo, fiscal_year, COUNT(*) AS rows,
       COUNT(DISTINCT property_id) AS properties
FROM budget_catalog.budget_schema.reserve_components
GROUP BY is_demo, fiscal_year;
```

## Important
These scripts create and seed database tables; they do not deploy the Databricks App or wire the Reserves page callbacks. App integration, data permissions, and runtime testing are separate steps.
