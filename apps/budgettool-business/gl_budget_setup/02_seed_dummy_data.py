# Databricks notebook source
# MAGIC %md
# MAGIC # Seed related sample data
# MAGIC Assumes property IDs 101 and 102 already exist in budget_catalog.budget_schema.properties.
# MAGIC MERGE makes reruns idempotent for these sample IDs.
# COMMAND ----------
spark.sql("USE CATALOG budget_catalog")
spark.sql("USE SCHEMA budget_gl_schema")

# COMMAND ----------
spark.sql("""
MERGE INTO gl_accounts t USING (
 SELECT * FROM VALUES
 (4001L,'4000','Rental Income','Revenue',true),
 (4002L,'4100','Other Income','Revenue',true),
 (5001L,'5100','Repairs & Maintenance','Expenses',true),
 (5002L,'5200','Utilities','Expenses',true),
 (5003L,'5300','Insurance','Expenses',true)
 AS s(gl_account_id,gl_account_number,account_name,account_type,is_active)
) s ON t.gl_account_id=s.gl_account_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
spark.sql("""
MERGE INTO gl_sub_accounts t USING (
 SELECT * FROM VALUES
 (11001L,4001L,'4000-01','Apartment Rental Income',true),
 (11002L,4001L,'4000-02','Parking Income',true),
 (12001L,4002L,'4100-01','Late Fee Income',true),
 (21001L,5001L,'5100-01','Plumbing Repairs',true),
 (21002L,5001L,'5100-02','Electrical Repairs',true),
 (22001L,5002L,'5200-01','Electricity',true),
 (22002L,5002L,'5200-02','Water',true),
 (23001L,5003L,'5300-01','Property Insurance',true)
 AS s(gl_sub_account_id,gl_account_id,sub_account_code,sub_account_name,is_active)
) s ON t.gl_sub_account_id=s.gl_sub_account_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
spark.sql("""
MERGE INTO gl_entities t USING (
 SELECT * FROM VALUES
 (501L,10L,'Riverside Apartments Entity','Property',true),
 (502L,20L,'Sunset Apartments Entity','Property',true)
 AS s(gl_entity_id,super_entity_id,entity_name,entity_type,is_active)
) s ON t.gl_entity_id=s.gl_entity_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
spark.sql("""
MERGE INTO chart_of_accounts t USING (
 SELECT * FROM VALUES
 (9001L,4001L,10L,'4000-RIV','Rental Income - Riverside',true),
 (9002L,4002L,10L,'4100-RIV','Other Income - Riverside',true),
 (9003L,5001L,10L,'5100-RIV','Repairs - Riverside',true),
 (9004L,5002L,10L,'5200-RIV','Utilities - Riverside',true),
 (9005L,5003L,10L,'5300-RIV','Insurance - Riverside',true),
 (9011L,4001L,20L,'4000-SUN','Rental Income - Sunset',true),
 (9012L,5001L,20L,'5100-SUN','Repairs - Sunset',true)
 AS s(chart_of_accounts_id,gl_account_id,super_entity_id,chart_code,chart_name,is_active)
) s ON t.chart_of_accounts_id=s.chart_of_accounts_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
spark.sql("""
MERGE INTO budgets t USING (
 SELECT * FROM VALUES
 (1001L,101L,501L,2027,'Riverside FY2027 Operating Budget','Draft'),
 (1002L,102L,502L,2027,'Sunset FY2027 Operating Budget','Approved')
 AS s(budget_id,property_id,gl_entity_id,fiscal_year,budget_name,budget_status)
) s ON t.budget_id=s.budget_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
spark.sql("""
MERGE INTO budget_line_items t USING (
 SELECT * FROM VALUES
 (2001L,1001L,11001L,9001L,'Apartment Rental Income',true),
 (2002L,1001L,11002L,9001L,'Parking Income',true),
 (2003L,1001L,21001L,9003L,'Plumbing Repairs',true),
 (2004L,1001L,22001L,9004L,'Electricity',true),
 (2005L,1002L,11001L,9011L,'Apartment Rental Income',true),
 (2006L,1002L,21001L,9012L,'Plumbing Repairs',true)
 AS s(budget_line_item_id,budget_id,gl_sub_account_id,chart_of_accounts_id,line_description,is_active)
) s ON t.budget_line_item_id=s.budget_line_item_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
spark.sql("""
CREATE OR REPLACE TEMP VIEW sample_month_values AS
WITH months AS (
 SELECT * FROM VALUES
 (1,'January'),(2,'February'),(3,'March'),(4,'April'),
 (5,'May'),(6,'June'),(7,'July'),(8,'August'),
 (9,'September'),(10,'October'),(11,'November'),(12,'December')
 AS m(month_number,month_name)
),
annual AS (
 SELECT * FROM VALUES
 (2001L,144000.00),(2002L,12000.00),(2003L,12000.00),
 (2004L,12000.00),(2005L,96000.00),(2006L,24000.00)
 AS a(budget_line_item_id,annual_amount)
)
SELECT
 500000L + (a.budget_line_item_id - 2001L)*12L + m.month_number AS budget_month_id,
 a.budget_line_item_id, m.month_number, m.month_name,
 CAST(CASE WHEN m.month_number=12
   THEN a.annual_amount - ROUND(a.annual_amount/12,2)*11
   ELSE ROUND(a.annual_amount/12,2) END AS DECIMAL(18,2)) AS budget_amount
FROM annual a CROSS JOIN months m
""")
spark.sql("""
MERGE INTO budget_months t USING sample_month_values s
ON t.budget_month_id=s.budget_month_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
print("Sample data seeded.")
