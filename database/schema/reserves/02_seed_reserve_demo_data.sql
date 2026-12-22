-- Reserves module: clearly labelled demonstration data
-- Run after 01_create_reserve_tables.sql.
-- Creates demo components only for properties with FY2026 property_metrics rows.
-- No existing property, budget, or metric records are changed.
-- Re-running this script updates the matching demo rows rather than duplicating them.

USE CATALOG budget_catalog;
USE SCHEMA budget_schema;

MERGE INTO reserve_components AS target
USING (
    SELECT
        pm.property_id,
        pm.fiscal_year,
        c.component_code,
        c.component_name,
        CAST(GREATEST(COALESCE(pm.rentable_area_sq_ft, 100000D) * c.cost_per_sq_ft, c.minimum_cost) AS DECIMAL(18,2)) AS replacement_cost,
        c.useful_life_years,
        c.current_age_years,
        CAST(GREATEST(COALESCE(pm.rentable_area_sq_ft, 100000D) * c.cost_per_sq_ft, c.minimum_cost) * c.funded_pct AS DECIMAL(18,2)) AS funded_balance,
        CAST(0.03 AS DECIMAL(8,5)) AS inflation_rate
    FROM property_metrics pm
    CROSS JOIN (
        SELECT * FROM VALUES
            ('ROOF', 'Roofing', 6.50D, 25000D, 25, 12, 0.30D),
            ('HVAC', 'HVAC systems', 4.00D, 18000D, 18, 7, 0.25D),
            ('ELEV', 'Elevators', 2.20D, 12000D, 25, 10, 0.35D),
            ('PAINT', 'Exterior painting', 1.50D, 8000D, 10, 4, 0.40D),
            ('PAVE', 'Parking and paving', 1.80D, 10000D, 20, 8, 0.20D)
    ) AS c(component_code, component_name, cost_per_sq_ft, minimum_cost, useful_life_years, current_age_years, funded_pct)
    WHERE pm.fiscal_year = 2026
) AS source
ON  target.property_id = source.property_id
AND target.fiscal_year = source.fiscal_year
AND target.component_code = source.component_code
AND target.is_demo = true
WHEN MATCHED THEN UPDATE SET
    target.component_name = source.component_name,
    target.replacement_cost = source.replacement_cost,
    target.useful_life_years = source.useful_life_years,
    target.current_age_years = source.current_age_years,
    target.funded_balance = source.funded_balance,
    target.inflation_rate = source.inflation_rate,
    target.updated_at = current_timestamp()
WHEN NOT MATCHED THEN INSERT (
    property_id, fiscal_year, component_code, component_name,
    replacement_cost, useful_life_years, current_age_years,
    funded_balance, inflation_rate, is_demo, created_at, updated_at
) VALUES (
    source.property_id, source.fiscal_year, source.component_code, source.component_name,
    source.replacement_cost, source.useful_life_years, source.current_age_years,
    source.funded_balance, source.inflation_rate, true, current_timestamp(), current_timestamp()
);

MERGE INTO reserve_funding AS target
USING (
    SELECT DISTINCT
        property_id,
        fiscal_year,
        'Straight line' AS funding_method,
        'No reserves' AS sirs_funding_method,
        CAST(NULL AS DECIMAL(18,2)) AS annual_contribution_override,
        CAST(0.02 AS DECIMAL(8,5)) AS interest_rate,
        CAST(0.03 AS DECIMAL(8,5)) AS inflation_rate
    FROM property_metrics
    WHERE fiscal_year = 2026
) AS source
ON  target.property_id = source.property_id
AND target.fiscal_year = source.fiscal_year
AND target.is_demo = true
WHEN MATCHED THEN UPDATE SET
    target.funding_method = source.funding_method,
    target.sirs_funding_method = source.sirs_funding_method,
    target.annual_contribution_override = source.annual_contribution_override,
    target.interest_rate = source.interest_rate,
    target.inflation_rate = source.inflation_rate,
    target.updated_at = current_timestamp()
WHEN NOT MATCHED THEN INSERT (
    property_id, fiscal_year, funding_method, sirs_funding_method,
    annual_contribution_override, interest_rate, inflation_rate,
    is_demo, created_at, updated_at
) VALUES (
    source.property_id, source.fiscal_year, source.funding_method, source.sirs_funding_method,
    source.annual_contribution_override, source.interest_rate, source.inflation_rate,
    true, current_timestamp(), current_timestamp()
);

-- Validation: expected 5 demo components per property with FY2026 metrics.
SELECT is_demo, fiscal_year, COUNT(*) AS component_rows,
       COUNT(DISTINCT property_id) AS properties
FROM reserve_components
GROUP BY is_demo, fiscal_year
ORDER BY fiscal_year, is_demo;
