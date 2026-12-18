# Databricks notebook source
# MAGIC %md
# MAGIC # Property Metrics - create operating metrics table
# MAGIC
# MAGIC Run once in the `budget_catalog.budget_schema` catalog before using the Property Metrics page.
# MAGIC The table starts empty by design: the app lets authorized users enter verified property operating metrics.
# MAGIC No sample measurements are fabricated.

# COMMAND ----------
CATALOG = "budget_catalog"
SCHEMA = "budget_schema"
FULL_SCHEMA = f"{CATALOG}.{SCHEMA}"

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {FULL_SCHEMA}")
spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"USE SCHEMA {SCHEMA}")

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {FULL_SCHEMA}.property_metrics (
    property_id BIGINT NOT NULL,
    fiscal_year INT NOT NULL,
    rentable_area_sq_ft DOUBLE,
    units_suites DOUBLE,
    occupancy_pct DOUBLE,
    energy_consumption_kwh DOUBLE,
    maintenance_requests BIGINT,
    lease_renewals BIGINT,
    outlook_pct DOUBLE,
    updated_at TIMESTAMP
)
USING DELTA
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')
""")

display(spark.sql(f"DESCRIBE TABLE {FULL_SCHEMA}.property_metrics"))
display(spark.sql(f"SELECT COUNT(*) AS metric_rows FROM {FULL_SCHEMA}.property_metrics"))


# COMMAND ----------
# Verify the exact fully-qualified table name used by the Dash application.
display(spark.sql(f"SHOW TABLES IN {FULL_SCHEMA} LIKE 'property_metrics'"))
display(spark.sql(f"SELECT COUNT(*) AS property_metric_rows FROM {FULL_SCHEMA}.property_metrics"))
