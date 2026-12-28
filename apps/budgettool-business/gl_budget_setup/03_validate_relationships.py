# Databricks notebook source
# MAGIC %md
# MAGIC # Validate property-based GL Budget relationships
# MAGIC Properties are the entity master; Chart of Accounts is property-specific.
# COMMAND ----------
spark.sql("USE CATALOG budget_catalog")
spark.sql("USE SCHEMA budget_gl_schema")
for name in ["properties","gl_accounts","gl_sub_accounts","chart_of_accounts",
             "budgets","budget_line_items","budget_months"]:
    print(name, spark.table(name).count())

# COMMAND ----------
# Check that every budget line's chart mapping belongs to the same property as its budget.
display(spark.sql("""
SELECT b.budget_id, b.property_id, bli.budget_line_item_id,
       bli.chart_of_accounts_id, coa.property_id AS coa_property_id
FROM budget_catalog.budget_gl_schema.budgets b
JOIN budget_catalog.budget_gl_schema.budget_line_items bli
  ON bli.budget_id=b.budget_id
JOIN budget_catalog.budget_gl_schema.chart_of_accounts coa
  ON coa.chart_of_accounts_id=bli.chart_of_accounts_id
WHERE b.property_id <> coa.property_id
"""))

# COMMAND ----------
display(spark.sql("""
SELECT p.property_name, b.budget_id, b.fiscal_year, b.budget_status,
       ga.gl_account_number, ga.account_name, ga.account_type,
       gs.gl_sub_account_id, gs.sub_account_name,
       coa.chart_of_accounts_id, coa.chart_code, coa.chart_name,
       bli.budget_line_item_id, bli.line_description,
       bm.month_number, bm.month_name, bm.budget_amount
FROM budget_catalog.budget_gl_schema.budgets b
JOIN budget_catalog.budget_gl_schema.properties p ON p.property_id=b.property_id
JOIN budget_catalog.budget_gl_schema.budget_line_items bli ON bli.budget_id=b.budget_id
JOIN budget_catalog.budget_gl_schema.gl_sub_accounts gs ON gs.gl_sub_account_id=bli.gl_sub_account_id
JOIN budget_catalog.budget_gl_schema.gl_accounts ga ON ga.gl_account_id=gs.gl_account_id
JOIN budget_catalog.budget_gl_schema.chart_of_accounts coa
  ON coa.chart_of_accounts_id=bli.chart_of_accounts_id
 AND coa.property_id=b.property_id
JOIN budget_catalog.budget_gl_schema.budget_months bm
  ON bm.budget_line_item_id=bli.budget_line_item_id
ORDER BY p.property_name,b.budget_id,bli.budget_line_item_id,bm.month_number
"""))
