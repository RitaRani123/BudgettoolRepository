# Databricks notebook source
# MAGIC %md
# MAGIC # Seed property-specific Chart of Accounts sample data for 50 properties
# MAGIC Uses the existing property master in budget_catalog.budget_schema.properties (property IDs 1 through 50).
# MAGIC Creates one FY2027 sample budget per property, property-specific Chart of Accounts mappings,
# MAGIC six unified revenue/expense line items per budget, and 12 monthly allocations per line item.
# MAGIC MERGE keys are deterministic so rerunning this notebook updates the same sample records.
# COMMAND ----------
from decimal import Decimal, ROUND_HALF_UP

spark.sql("USE CATALOG budget_catalog")
spark.sql("USE SCHEMA budget_gl_schema")

# COMMAND ----------
# Load and validate the actual property master records.
property_rows = spark.sql("""
SELECT property_id, property_name
FROM budget_catalog.budget_schema.properties
WHERE property_id BETWEEN 1 AND 50
ORDER BY property_id
""").collect()

property_ids = [int(row["property_id"]) for row in property_rows]
expected_property_ids = list(range(1, 51))
if property_ids != expected_property_ids:
    missing_ids = sorted(set(expected_property_ids) - set(property_ids))
    raise ValueError(
        "Expected property IDs 1 through 50 in "
        "budget_catalog.budget_schema.properties. "
        f"Found {len(property_ids)} records. Missing IDs: {missing_ids}. "
        "Resolve the property master IDs before seeding."
    )

property_names = {int(row["property_id"]): row["property_name"] for row in property_rows}

# Keep a local copy of the property master inside the isolated GL schema.
spark.sql("""
MERGE INTO properties AS target
USING (
    SELECT property_id, property_name, property_type, city, state,
           property_manager, current_status, fiscal_year
    FROM budget_catalog.budget_schema.properties
    WHERE property_id BETWEEN 1 AND 50
) AS source
ON target.property_id = source.property_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")
print(f"Validated {len(property_rows)} properties:")
for row in property_rows:
    print(f"  {row['property_id']}: {row['property_name']}")

# Validate that the target tables match 01_create_tables.py before MERGE.
expected_columns = {
    "properties": {"property_id", "property_name", "property_type", "city", "state", "property_manager", "current_status", "fiscal_year"},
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
# Shared GL account definitions. Each property receives its own COA mapping below.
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
 (11001L,4001L,'4000-01','Base Rental Income',true),
 (11002L,4001L,'4000-02','Parking Income',true),
 (12001L,4002L,'4100-01','Other Property Income',true),
 (21001L,5001L,'5000-01','General Repairs',true),
 (22001L,5002L,'5100-01','Electricity',true),
 (23001L,5003L,'5200-01','Property Insurance',true),
 (24001L,5004L,'5300-01','Management Fees',true)
 AS s(gl_sub_account_id,gl_account_id,sub_account_code,sub_account_name,is_active)
) s ON t.gl_sub_account_id=s.gl_sub_account_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
# Generate six property-specific Chart of Accounts mappings for every property.
# IDs are deterministic: 900000 + property_id * 10 + account sequence.
coa_rows = []
coa_sequence = [
    (1, 4001, "4000", "Rental Income"),
    (2, 4002, "4100", "Other Income"),
    (3, 5001, "5000", "Repairs & Maintenance"),
    (4, 5002, "5100", "Utilities"),
    (5, 5003, "5200", "Insurance"),
    (6, 5004, "5300", "Property Management Fees")
]
for property_id in property_ids:
    property_name = property_names[property_id]
    for sequence, gl_account_id, base_code, account_name in coa_sequence:
        coa_rows.append((
            900000 + property_id * 10 + sequence,
            property_id,
            gl_account_id,
            f"{base_code}-P{property_id:02d}",
            f"{account_name} - {property_name}",
            True
        ))

coa_df = spark.createDataFrame(
    coa_rows,
    "chart_of_accounts_id BIGINT, property_id BIGINT, gl_account_id BIGINT, "
    "chart_code STRING, chart_name STRING, is_active BOOLEAN"
)
coa_df.createOrReplaceTempView("seed_chart_of_accounts")
spark.sql("""
MERGE INTO chart_of_accounts t USING seed_chart_of_accounts s
ON t.chart_of_accounts_id=s.chart_of_accounts_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
# Create one FY2027 draft budget per property.
budget_rows = [
    (100000 + property_id, property_id, 2027,
     f"{property_names[property_id]} FY2027 Operating Budget", "Draft")
    for property_id in property_ids
]
budget_df = spark.createDataFrame(
    budget_rows,
    "budget_id BIGINT, property_id BIGINT, fiscal_year INT, "
    "budget_name STRING, budget_status STRING"
)
budget_df.createOrReplaceTempView("seed_budgets")
spark.sql("""
MERGE INTO budgets t USING seed_budgets s
ON t.budget_id=s.budget_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
# Six line items per property: three revenue and three expense lines.
# Every line uses the COA mapping belonging to the same property.
line_definitions = [
    (1, 11001, 1, "Base Rental Income", 144000.00),
    (2, 11002, 1, "Parking Income", 12000.00),
    (3, 12001, 2, "Other Property Income", 6000.00),
    (4, 21001, 3, "General Repairs", 12000.00),
    (5, 22001, 4, "Electricity", 24000.00),
    (6, 23001, 5, "Property Insurance", 18000.00)
]
line_rows = []
annual_amounts = {}
for property_id in property_ids:
    budget_id = 100000 + property_id
    for line_sequence, sub_account_id, coa_sequence_id, description, annual_amount in line_definitions:
        line_item_id = 2000000 + property_id * 10 + line_sequence
        chart_id = 900000 + property_id * 10 + coa_sequence_id
        line_rows.append((
            line_item_id, budget_id, sub_account_id, chart_id,
            description, True
        ))
        annual_amounts[line_item_id] = annual_amount

line_df = spark.createDataFrame(
    line_rows,
    "budget_line_item_id BIGINT, budget_id BIGINT, gl_sub_account_id BIGINT, "
    "chart_of_accounts_id BIGINT, line_description STRING, is_active BOOLEAN"
)
line_df.createOrReplaceTempView("seed_budget_line_items")
spark.sql("""
MERGE INTO budget_line_items t USING seed_budget_line_items s
ON t.budget_line_item_id=s.budget_line_item_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
# Generate 12 monthly allocations for every line item (50 properties x 6 lines x 12 months).
months = [
    (1, "January"), (2, "February"), (3, "March"), (4, "April"),
    (5, "May"), (6, "June"), (7, "July"), (8, "August"),
    (9, "September"), (10, "October"), (11, "November"), (12, "December")
]
month_rows = []
for line_item_id, annual_amount in annual_amounts.items():
    annual_decimal = Decimal(str(annual_amount)).quantize(Decimal("0.01"))
    monthly_amount = (annual_decimal / Decimal("12")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    for month_number, month_name in months:
        # Assign any rounding remainder to December so the 12 months equal the annual amount.
        amount = (
            annual_decimal - (monthly_amount * Decimal("11"))
            if month_number == 12 else monthly_amount
        )
        budget_month_id = 50000000 + line_item_id * 100 + month_number
        month_rows.append((
            budget_month_id, line_item_id, month_number, month_name, amount
        ))

month_df = spark.createDataFrame(
    month_rows,
    "budget_month_id BIGINT, budget_line_item_id BIGINT, month_number INT, "
    "month_name STRING, budget_amount DECIMAL(18,2)"
)
month_df.createOrReplaceTempView("seed_budget_months")
spark.sql("""
MERGE INTO budget_months t USING seed_budget_months s
ON t.budget_month_id=s.budget_month_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
print(f"Properties copied into GL schema: {len(property_ids)}")
print(f"Property-specific Chart of Accounts rows: {len(coa_rows)}")
print(f"Budget headers: {len(budget_rows)}")
print(f"Budget line items: {len(line_rows)}")
print(f"Monthly allocations: {len(month_rows)}")
print("Sample data seeded successfully for property IDs 1 through 50.")
