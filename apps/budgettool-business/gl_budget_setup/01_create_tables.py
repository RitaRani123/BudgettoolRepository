# Databricks notebook source
# MAGIC %md
# MAGIC # Create isolated GL Budget schema
# MAGIC Creates budget_catalog.budget_gl_schema without changing budget_schema.
# COMMAND ----------
catalog_name = "budget_catalog"
schema_name = "budget_gl_schema"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{catalog_name}`.`{schema_name}`")
spark.sql(f"USE CATALOG `{catalog_name}`")
spark.sql(f"USE SCHEMA `{schema_name}`")

# COMMAND ----------
spark.sql("""
CREATE TABLE IF NOT EXISTS gl_accounts (
  gl_account_id BIGINT NOT NULL,
  gl_account_number STRING NOT NULL,
  account_name STRING NOT NULL,
  account_type STRING NOT NULL,
  is_active BOOLEAN NOT NULL
) USING DELTA
""")
spark.sql("""
CREATE TABLE IF NOT EXISTS gl_sub_accounts (
  gl_sub_account_id BIGINT NOT NULL,
  gl_account_id BIGINT NOT NULL,
  sub_account_code STRING NOT NULL,
  sub_account_name STRING NOT NULL,
  is_active BOOLEAN NOT NULL
) USING DELTA
""")
spark.sql("""
CREATE TABLE IF NOT EXISTS chart_of_accounts (
  chart_of_accounts_id BIGINT NOT NULL,
  gl_account_id BIGINT NOT NULL,
  super_entity_id BIGINT,
  chart_code STRING NOT NULL,
  chart_name STRING NOT NULL,
  is_active BOOLEAN NOT NULL
) USING DELTA
""")
spark.sql("""
CREATE TABLE IF NOT EXISTS gl_entities (
  gl_entity_id BIGINT NOT NULL,
  super_entity_id BIGINT,
  entity_name STRING NOT NULL,
  entity_type STRING NOT NULL,
  is_active BOOLEAN NOT NULL
) USING DELTA
""")
spark.sql("""
CREATE TABLE IF NOT EXISTS budgets (
  budget_id BIGINT NOT NULL,
  property_id BIGINT NOT NULL,
  gl_entity_id BIGINT NOT NULL,
  fiscal_year INT NOT NULL,
  budget_name STRING NOT NULL,
  budget_status STRING NOT NULL
) USING DELTA
""")
spark.sql("""
CREATE TABLE IF NOT EXISTS budget_line_items (
  budget_line_item_id BIGINT NOT NULL,
  budget_id BIGINT NOT NULL,
  gl_sub_account_id BIGINT NOT NULL,
  chart_of_accounts_id BIGINT NOT NULL,
  line_description STRING NOT NULL,
  is_active BOOLEAN NOT NULL
) USING DELTA
""")
spark.sql("""
CREATE TABLE IF NOT EXISTS budget_months (
  budget_month_id BIGINT NOT NULL,
  budget_line_item_id BIGINT NOT NULL,
  month_number INT NOT NULL,
  month_name STRING NOT NULL,
  budget_amount DECIMAL(18,2) NOT NULL
) USING DELTA
""")
display(spark.sql("SHOW TABLES"))
