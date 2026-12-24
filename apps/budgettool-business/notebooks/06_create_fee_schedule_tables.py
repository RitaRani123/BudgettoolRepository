# Databricks notebook source
# MAGIC %md
# MAGIC # Fee Schedule tables and demo data
# MAGIC Creates dedicated Delta tables for the Plan > Fee Schedule workspace.
# MAGIC Run after the core budget demo tables and the budget_details backfill.
# MAGIC Re-running is safe: demo rows for the selected fiscal years are replaced.
# COMMAND ----------
from pyspark.sql import functions as F
from pyspark.sql import types as T

SCHEMA = "budget_catalog.budget_schema"
spark.sql(f"USE CATALOG budget_catalog")
spark.sql(f"USE SCHEMA budget_schema")

# COMMAND ----------
# Create dedicated Fee Schedule tables.
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {SCHEMA}.fee_schedule_settings (
  property_id BIGINT, fiscal_year INT, billing_frequency STRING,
  same_ownership_percentage BOOLEAN, updated_at TIMESTAMP
) USING DELTA
""")
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {SCHEMA}.fee_schedule_unit_types (
  property_id BIGINT, fiscal_year INT, unit_type_code STRING, unit_type_name STRING,
  unit_remarks STRING, ownership_pct DOUBLE, number_of_units INT,
  current_payment DOUBLE, proposed_monthly_without_reserves DOUBLE,
  proposed_monthly_reserves DOUBLE, bulk_cable_tv_per_unit DOUBLE,
  proposed_monthly_per_unit_maintenance DOUBLE, updated_at TIMESTAMP
) USING DELTA
""")
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {SCHEMA}.fee_schedule_charges (
  property_id BIGINT, fiscal_year INT, unit_type_code STRING,
  charge_code STRING, charge_name STRING, amount_per_unit DOUBLE,
  billing_frequency STRING, charge_category STRING, is_active BOOLEAN,
  updated_at TIMESTAMP
) USING DELTA
""")
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {SCHEMA}.fee_schedule_recurring_charges (
  property_id BIGINT, fiscal_year INT, charge_code STRING,
  charge_name STRING, description STRING, amount DOUBLE,
  billing_frequency STRING, effective_date DATE, end_date DATE,
  is_active BOOLEAN, updated_at TIMESTAMP
) USING DELTA
""")

# COMMAND ----------
# Generate repeatable demo schedules for all properties in the core portfolio.
# Unit counts and charges are synthetic starter assumptions and can be edited in the app.
spark.sql(f"""
DELETE FROM {SCHEMA}.fee_schedule_settings WHERE fiscal_year IN (2025, 2026, 2027)
""")
spark.sql(f"""
INSERT INTO {SCHEMA}.fee_schedule_settings
SELECT p.property_id, fy.fiscal_year, 'Monthly', true, current_timestamp()
FROM {SCHEMA}.properties p
CROSS JOIN (SELECT explode(array(2025, 2026, 2027)) AS fiscal_year) fy
""")

spark.sql(f"""
DELETE FROM {SCHEMA}.fee_schedule_unit_types WHERE fiscal_year IN (2025, 2026, 2027)
""")
spark.sql(f"""
INSERT INTO {SCHEMA}.fee_schedule_unit_types
SELECT p.property_id, fy.fiscal_year, u.unit_type_code, u.unit_type_name,
       u.unit_remarks, u.ownership_pct, u.number_of_units,
       u.current_payment, u.proposed_without_reserves,
       u.proposed_reserves, u.cable_tv, u.maintenance, current_timestamp()
FROM {SCHEMA}.properties p
CROSS JOIN (SELECT explode(array(2025, 2026, 2027)) AS fiscal_year) fy
CROSS JOIN (
  SELECT * FROM VALUES
    ('0000-A', 'A / 1 bedroom', '1 bedroom', 0.5000D, 60, 612.00D, 781.17D, 46.64D, 56.80D, 884.61D),
    ('0000-B', 'B / 2 bedroom', '2 bedroom', 0.8000D, 50, 862.00D, 1249.87D, 74.62D, 56.80D, 1381.29D),
    ('0000-C', 'C / 3 bedroom', '3 bedroom', 1.0000D, 30, 1075.00D, 1562.33D, 93.28D, 56.80D, 1712.41D)
  AS u(unit_type_code, unit_type_name, unit_remarks, ownership_pct, number_of_units,
       current_payment, proposed_without_reserves, proposed_reserves, cable_tv, maintenance)
) u
""")

spark.sql(f"""
DELETE FROM {SCHEMA}.fee_schedule_charges WHERE fiscal_year IN (2025, 2026, 2027)
""")
spark.sql(f"""
INSERT INTO {SCHEMA}.fee_schedule_charges
SELECT property_id, fiscal_year, unit_type_code, charge_code, charge_name,
       amount_per_unit, billing_frequency, charge_category, true, current_timestamp()
FROM {SCHEMA}.fee_schedule_unit_types
LATERAL VIEW explode(array(
  named_struct('charge_code','MAINT','charge_name','Unit maintenance',
    'amount_per_unit',proposed_monthly_per_unit_maintenance,'billing_frequency','Monthly','charge_category','Maintenance'),
  named_struct('charge_code','CABLE','charge_name','Bulk cable television',
    'amount_per_unit',bulk_cable_tv_per_unit,'billing_frequency','Monthly','charge_category','Contract')
)) x AS charge
LATERAL VIEW explode(array(charge)) y AS ignored
""".replace("SELECT property_id, fiscal_year, unit_type_code, charge_code, charge_name,\n       amount_per_unit, billing_frequency, charge_category, true, current_timestamp()\nFROM", "SELECT property_id, fiscal_year, unit_type_code, charge.charge_code, charge.charge_name,\n       charge.amount_per_unit, charge.billing_frequency, charge.charge_category, true, current_timestamp()\nFROM").replace("LATERAL VIEW explode(array(charge)) y AS ignored",""))

spark.sql(f"""
DELETE FROM {SCHEMA}.fee_schedule_recurring_charges WHERE fiscal_year IN (2025, 2026, 2027)
""")
spark.sql(f"""
INSERT INTO {SCHEMA}.fee_schedule_recurring_charges
SELECT p.property_id, fy.fiscal_year, 'ADMIN', 'Administrative fee',
       'Monthly property administration charge', 25.00D, 'Monthly',
       make_date(fy.fiscal_year, 1, 1), CAST(NULL AS DATE), true, current_timestamp()
FROM {SCHEMA}.properties p
CROSS JOIN (SELECT explode(array(2025, 2026, 2027)) AS fiscal_year) fy
""")

# COMMAND ----------
display(spark.sql(f"""
SELECT 'fee_schedule_settings' AS table_name, COUNT(*) AS rows FROM {SCHEMA}.fee_schedule_settings
UNION ALL SELECT 'fee_schedule_unit_types', COUNT(*) FROM {SCHEMA}.fee_schedule_unit_types
UNION ALL SELECT 'fee_schedule_charges', COUNT(*) FROM {SCHEMA}.fee_schedule_charges
UNION ALL SELECT 'fee_schedule_recurring_charges', COUNT(*) FROM {SCHEMA}.fee_schedule_recurring_charges
"""))
