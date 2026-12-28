# Databricks notebook source
# MAGIC %md
# MAGIC # Seed property-specific Chart of Accounts sample data
# MAGIC Assumes property IDs 101 and 102 already exist in budget_catalog.budget_schema.properties.
# MAGIC Revenue and expense lines share budget_line_items. Properties replace the separate GL entity master.
# MAGIC MERGE makes reruns idempotent for these sample IDs.
# COMMAND ----------
spark.sql("USE CATALOG budget_catalog")
spark.sql("USE SCHEMA budget_gl_schema")

# COMMAND ----------
# Validate sample property IDs before creating dependent records.
property_rows = spark.sql("""
SELECT property_id, property_name
FROM budget_catalog.budget_schema.properties
WHERE property_id IN (101, 102)
ORDER BY property_id
""").collect()

if len(property_rows) != 2:
    raise ValueError(
        "Seed data requires property_id 101 and 102 in "
        "budget_catalog.budget_schema.properties. "
        f"Found {len(property_rows)} matching properties. "
        "Update the sample property IDs in this notebook to your real IDs."
    )

print("Validated property master records:")
for row in property_rows:
    print(f"property_id={row['property_id']}, property_name={row['property_name']}")

# Validate that the target tables match 01_create_tables.py before MERGE.
expected_columns = {
    "gl_accounts": {"gl_account_id", "gl_account_number", "account_name", "account_type", "is_active"},
    "gl_sub_accounts": {"gl_sub_account_id", "gl_account_id", "sub_account_code", "sub_account_name", "is_active"},
    "chart_of_accounts": {"chart_of_accounts_id", "property_id", "gl_account_id", "chart_code", "chart_name", "is_active"},
    "budgets": {"budget_id", "property_id", "fiscal_year", "budget_name", "budget_status"},
    "budget_line_items": {"budget_line_item_id", "budget_id", "gl_sub_account_id", "chart_of_accounts_id", "line_description", "is_active"},
    "budget_months": {"budget_month_id", "budget_line_item_id", "month_number", "month_name", "budget_amount"}
}
for table_name, required_columns in expected_columns.items():
    actual_columns = set(spark.table(table_name).columns)
    missing_columns = required_columns - actual_columns
    extra_columns = actual_columns - required_columns
    if missing_columns or extra_columns:
        raise ValueError(
            f"Table {table_name} does not match 01_create_tables.py. "
            f"Missing columns: {sorted(missing_columns)}; "
            f"extra columns: {sorted(extra_columns)}. "
            "Use a fresh test schema or migrate the existing table definition before seeding."
        )

# COMMAND ----------
spark.sql("""
MERGE INTO gl_accounts t USING (
 SELECT * FROM VALUES
 (4001L,'4000','Rental Income','Revenue',true),
 (4002L,'4100','Other Income','Revenue',true),
 (5001L,'5000','Repairs & Maintenance','Expenses',true),
 (5002L,'5100','Utilities','Expenses',true),
 (5003L,'5200','Insurance','Expenses',true),
 (5004L,'5300','Property Management Fees','Expenses',true)
 AS s(gl_account_id,gl_account_number,account_name,account_type,is_active)
) s ON t.gl_account_id=s.gl_account_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
spark.sql("""
MERGE INTO gl_sub_accounts t USING (
 SELECT * FROM VALUES
 (11001L,4001L,'4000-01','Apartment Rent',true),
 (11002L,4001L,'4000-02','Parking Income',true),
 (12001L,4002L,'4100-01','Late Fee Income',true),
 (21001L,5001L,'5000-01','General Repairs',true),
 (21002L,5001L,'5000-02','Plumbing Repairs',true),
 (22001L,5002L,'5100-01','Electricity',true),
 (22002L,5002L,'5100-02','Water',true),
 (23001L,5003L,'5200-01','Property Insurance',true),
 (24001L,5004L,'5300-01','Management Fees',true)
 AS s(gl_sub_account_id,gl_account_id,sub_account_code,sub_account_name,is_active)
) s ON t.gl_sub_account_id=s.gl_sub_account_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
# Each property has its own Chart of Accounts mapping.
spark.sql("""
MERGE INTO chart_of_accounts t USING (
 SELECT * FROM VALUES
 (9001L,101L,4001L,'4000-RIV','Rental Income - Riverside',true),
 (9002L,101L,4002L,'4100-RIV','Other Income - Riverside',true),
 (9003L,101L,5001L,'5000-RIV','Repairs & Maintenance - Riverside',true),
 (9004L,101L,5002L,'5100-RIV','Utilities - Riverside',true),
 (9005L,101L,5003L,'5200-RIV','Insurance - Riverside',true),
 (9006L,101L,5004L,'5300-RIV','Management Fees - Riverside',true),
 (9011L,102L,4001L,'4000-SUN','Rental Income - Sunset',true),
 (9012L,102L,4002L,'4100-SUN','Other Income - Sunset',true),
 (9013L,102L,5001L,'5000-SUN','Repairs & Maintenance - Sunset',true),
 (9014L,102L,5002L,'5100-SUN','Utilities - Sunset',true),
 (9015L,102L,5004L,'5300-SUN','Management Fees - Sunset',true)
 AS s(chart_of_accounts_id,property_id,gl_account_id,chart_code,chart_name,is_active)
) s ON t.chart_of_accounts_id=s.chart_of_accounts_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
spark.sql("""
MERGE INTO budgets t USING (
 SELECT * FROM VALUES
 (1001L,101L,2027,'Riverside FY2027 Operating Budget','Draft'),
 (1002L,102L,2027,'Sunset FY2027 Operating Budget','Approved'),
 (1003L,101L,2026,'Riverside FY2026 Operating Budget','Approved')
 AS s(budget_id,property_id,fiscal_year,budget_name,budget_status)
) s ON t.budget_id=s.budget_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
spark.sql("""
MERGE INTO budget_line_items t USING (
 SELECT * FROM VALUES
 (2001L,1001L,11001L,9001L,'Apartment Rent',true),
 (2002L,1001L,11002L,9001L,'Parking Income',true),
 (2003L,1001L,21001L,9003L,'General Repairs',true),
 (2004L,1001L,22001L,9004L,'Electricity',true),
 (2005L,1001L,23001L,9005L,'Property Insurance',true),
 (2006L,1002L,11001L,9011L,'Retail Rental Income',true),
 (2007L,1002L,21001L,9013L,'General Repairs',true),
 (2008L,1002L,24001L,9015L,'Management Fees',true),
 (2009L,1003L,11001L,9001L,'Apartment Rent',true)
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
 (2004L,72000.00),(2005L,36000.00),(2006L,12000.00),
 (2007L,24000.00),(2008L,18000.00),(2009L,132000.00)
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
print("Property-specific Chart of Accounts sample data seeded.")
