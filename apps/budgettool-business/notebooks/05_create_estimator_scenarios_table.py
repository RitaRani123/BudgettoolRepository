# Databricks notebook source
# COMMAND ----------
# Provision the persistent Budget Estimator scenario store.
# Run once as a user with CREATE TABLE privileges in budget_catalog.budget_schema.
# The app service principal also needs SELECT and MODIFY on this table.

CATALOG = "budget_catalog"
SCHEMA = "budget_schema"
TABLE = f"{CATALOG}.{SCHEMA}.estimator_scenarios"

spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"USE SCHEMA {SCHEMA}")

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    scenario_id STRING NOT NULL,
    scenario_name STRING NOT NULL,
    property_id BIGINT NOT NULL,
    property_name STRING,
    fiscal_year INT NOT NULL,
    recommended_amount DOUBLE NOT NULL,
    low_amount DOUBLE,
    high_amount DOUBLE,
    estimation_method STRING,
    notes STRING,
    created_by STRING,
    scenario_payload STRING,
    created_at TIMESTAMP
)
USING DELTA
COMMENT 'Persisted Budget Estimator scenarios and calculation snapshots'
""")

display(spark.sql(f"DESCRIBE TABLE {TABLE}"))
display(spark.sql(f"SELECT COUNT(*) AS saved_scenario_count FROM {TABLE}"))
