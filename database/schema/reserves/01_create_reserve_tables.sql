-- Reserves module: table definitions
-- Catalog/schema: budget_catalog.budget_schema
-- Safe to rerun. Does not modify existing Budget Tool tables.

CREATE TABLE IF NOT EXISTS budget_catalog.budget_schema.reserve_components (
    property_id BIGINT NOT NULL,
    fiscal_year INT NOT NULL,
    component_code STRING NOT NULL,
    component_name STRING NOT NULL,
    replacement_cost DECIMAL(18,2) NOT NULL,
    useful_life_years INT NOT NULL,
    current_age_years INT NOT NULL,
    funded_balance DECIMAL(18,2) NOT NULL DEFAULT 0,
    inflation_rate DECIMAL(8,5) NOT NULL DEFAULT 0.03,
    is_demo BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP NOT NULL DEFAULT current_timestamp(),
    updated_at TIMESTAMP NOT NULL DEFAULT current_timestamp()
)
USING DELTA
COMMENT 'Property reserve-study components and replacement funding assumptions';

CREATE TABLE IF NOT EXISTS budget_catalog.budget_schema.reserve_funding (
    property_id BIGINT NOT NULL,
    fiscal_year INT NOT NULL,
    funding_method STRING NOT NULL,
    sirs_funding_method STRING NOT NULL,
    annual_contribution_override DECIMAL(18,2),
    interest_rate DECIMAL(8,5) NOT NULL DEFAULT 0.02,
    inflation_rate DECIMAL(8,5) NOT NULL DEFAULT 0.03,
    is_demo BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP NOT NULL DEFAULT current_timestamp(),
    updated_at TIMESTAMP NOT NULL DEFAULT current_timestamp()
)
USING DELTA
COMMENT 'Annual property reserve funding method and assumptions';

-- Databricks Delta does not enforce primary-key constraints in the same way
-- as a traditional OLTP database. The seed script uses MERGE to avoid duplicates.
