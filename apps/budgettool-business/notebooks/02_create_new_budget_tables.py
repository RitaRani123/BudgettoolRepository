# Databricks notebook source


# COMMAND ----------
# NewBudget detail and line-item tables.
# Run this notebook once as a user who has CREATE TABLE privileges in budget_schema.
# This is intentionally separate from 01_create_budget_demo_tables.py because that
# demo-seed notebook overwrites its sample property and budget tables when rerun.
CATALOG = "budget_catalog"
SCHEMA = "budget_schema"
FULL_SCHEMA = f"{CATALOG}.{SCHEMA}"

spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"USE SCHEMA {SCHEMA}")

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {FULL_SCHEMA}.budget_details (
    budget_id BIGINT, budget_name STRING, budget_function STRING,
    scenario STRING, budget_period STRING, assumptions STRING, notes STRING,
    cost_center STRING, tier STRING, property_type STRING,
    management_contract_ref STRING, owning_entity STRING,
    scope_period STRING, business_unit STRING, scope_property STRING,
    created_at TIMESTAMP
) USING DELTA
""")

for table_name in ["budget_expense_lines", "budget_revenue_lines"]:
    spark.sql(f"""
    CREATE TABLE IF NOT EXISTS {FULL_SCHEMA}.{table_name} (
        budget_id BIGINT, property_id BIGINT, line_number INT,
        category STRING, description STRING, quantity DOUBLE,
        unit_cost DOUBLE, amount DOUBLE, phasing STRING,
        currency STRING, created_at TIMESTAMP
    ) USING DELTA
    """)

display(spark.sql(f"SHOW TABLES IN {FULL_SCHEMA}"))
