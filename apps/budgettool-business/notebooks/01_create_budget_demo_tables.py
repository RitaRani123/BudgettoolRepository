# Databricks notebook source
# MAGIC %md
# MAGIC # Budget Intelligence - Create synthetic demo tables
# MAGIC
# MAGIC Creates six Delta tables in `budget_catalog.budget_schema`.
# MAGIC All records are synthetic demo data. Re-running this notebook replaces the demo tables.

# COMMAND ----------
from datetime import date
from pyspark.sql import functions as F

CATALOG = "budget_catalog"
SCHEMA = "budget_schema"
FULL_SCHEMA = f"{CATALOG}.{SCHEMA}"

spark.sql(f"CREATE CATALOG IF NOT EXISTS {CATALOG}")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {FULL_SCHEMA}")
spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"USE SCHEMA {SCHEMA}")

# COMMAND ----------
# Property master: 50 sample properties similar to the dashboard screenshot.
property_seed = [
    ("Aspen Meadows", "Residential", "Atlanta", "GA"),
    ("Atlas Commerce Tower", "Office", "Fort Myers", "FL"),
    ("Bayside Towers", "Residential", "St. Petersburg", "FL"),
    ("Beacon Professional Center", "Office", "Sarasota", "FL"),
    ("Birchwood Commons", "Residential", "Clearwater", "FL"),
    ("Bridgeway Outlets", "Retail", "Sarasota", "FL"),
    ("Brookside Cottages", "Residential", "Naples", "FL"),
    ("Capital Square Offices", "Office", "St. Petersburg", "FL"),
    ("Cedar Heights", "Residential", "Naples", "FL"),
    ("Central Plaza Office Tower", "Office", "Miami", "FL"),
    ("Cobblestone Retail Row", "Retail", "Raleigh", "NC"),
    ("Crescent Tech Hub", "Office", "Boca Raton", "FL"),
    ("Crossroads Market", "Retail", "Atlanta", "GA"),
    ("Cypress Landing", "Residential", "Clearwater", "FL"),
    ("Eastgate Shopping Center", "Retail", "Savannah", "GA"),
    ("Evergreen Residences", "Residential", "Orlando", "FL"),
    ("Fairview Business Park", "Office", "Tampa", "FL"),
    ("Gulfview Apartments", "Residential", "Tampa", "FL"),
    ("Harbor Point Mall", "Retail", "Jacksonville", "FL"),
    ("Innovation Square", "Office", "Austin", "TX"),
    ("Lakewood Estates", "Residential", "Orlando", "FL"),
    ("Magnolia Corporate Center", "Office", "Atlanta", "GA"),
    ("Market Street Shops", "Retail", "Miami", "FL"),
    ("Oak Ridge Apartments", "Residential", "Charlotte", "NC"),
    ("Parkside Plaza", "Office", "Raleigh", "NC"),
    ("Pinecrest Village", "Residential", "Tampa", "FL"),
    ("Riverwalk Center", "Retail", "Jacksonville", "FL"),
    ("Seaside Office Campus", "Office", "Clearwater", "FL"),
    ("Silverleaf Community", "Residential", "Savannah", "GA"),
    ("Southpoint Galleria", "Retail", "Orlando", "FL"),
    ("Springfield Commons", "Residential", "Austin", "TX"),
    ("Summit Financial Plaza", "Office", "Charlotte", "NC"),
    ("The Oaks at Midtown", "Residential", "Atlanta", "GA"),
    ("Town Center West", "Retail", "Tampa", "FL"),
    ("Trinity Medical Offices", "Office", "Miami", "FL"),
    ("University Park Homes", "Residential", "Raleigh", "NC"),
    ("Valley View Center", "Retail", "Austin", "TX"),
    ("Waterfront Residences", "Residential", "Jacksonville", "FL"),
    ("Westlake Business Center", "Office", "Orlando", "FL"),
    ("Willow Creek Shops", "Retail", "Savannah", "GA"),
    ("Windermere Apartments", "Residential", "Tampa", "FL"),
    ("Woodland Corporate Park", "Office", "Atlanta", "GA"),
    ("Bay Colony Retail", "Retail", "Naples", "FL"),
    ("Blue Heron Residences", "Residential", "Miami", "FL"),
    ("Canyon Point Offices", "Office", "Austin", "TX"),
    ("Discovery Commerce Park", "Office", "Charlotte", "NC"),
    ("Garden District Shops", "Retail", "New Orleans", "LA"),
    ("Lakeshore Living", "Residential", "Orlando", "FL"),
    ("Marina Bay Center", "Retail", "Jacksonville", "FL"),
    ("Northstar Office Plaza", "Office", "Raleigh", "NC"),
]
owners = ["Priya Nair", "Marcus Chen", "Daniel Okafor", "Liam Haddad"]
statuses = ["Approved", "No budget", "In review", "Draft", "Approved",
            "No budget", "Rejected", "No budget", "No budget", "Approved",
            "In review", "Rejected", "Rejected", "Draft", "Approved"]

property_rows = []
for i, (name, kind, city, state) in enumerate(property_seed, start=1):
    status = statuses[(i - 1) % len(statuses)]
    property_rows.append((i, name, kind, city, state, owners[(i - 1) % 4], status, 2026))

properties_df = spark.createDataFrame(
    property_rows,
    ["property_id", "property_name", "property_type", "city", "state", "property_manager", "current_status", "fiscal_year"]
)
properties_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.properties")

# COMMAND ----------
# Users / budget owners.
user_rows = [
    (1, "Priya Nair", "priya.nair@example.com", "Budget Owner"),
    (2, "Marcus Chen", "marcus.chen@example.com", "Budget Owner"),
    (3, "Daniel Okafor", "daniel.okafor@example.com", "Budget Owner"),
    (4, "Liam Haddad", "liam.haddad@example.com", "Budget Owner"),
    (5, "Demo Administrator", "admin@example.com", "Administrator"),
]
users_df = spark.createDataFrame(user_rows, ["user_id", "user_name", "email", "role"])
users_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.users")

# COMMAND ----------
# Budget records. Properties marked "No budget" intentionally have no budget row.
amounts = [337269, 91800, 53800, 237155, 184600, 125400, 231800, 3285400, 67200, 1256527]
budget_rows = []
budget_id = 1001
for i, row in enumerate(property_rows):
    property_id, name, kind, city, state, owner, status, fiscal_year = row
    if status == "No budget":
        continue
    amount = amounts[i % len(amounts)]
    budget_rows.append((budget_id, property_id, fiscal_year, amount, status, owner, "USD"))
    budget_id += 1

budgets_df = spark.createDataFrame(
    budget_rows,
    ["budget_id", "property_id", "fiscal_year", "budget_amount", "budget_status", "owner_name", "currency"]
)
budgets_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.budgets")

# COMMAND ----------
# Monthly actual spending for nine months of FY2026.
actual_rows = []
for b in budget_rows:
    bid, pid, fy, amount, status, owner, currency = b
    if status in ("Draft", "Rejected", "In review"):
        continue
    monthly = round((amount * 0.774) / 9, 2)
    for month in range(1, 10):
        actual_rows.append((bid * 100 + month, bid, pid, date(fy, month, 1), monthly, "USD"))

actuals_df = spark.createDataFrame(
    actual_rows,
    ["actual_id", "budget_id", "property_id", "period_start", "actual_amount", "currency"]
)
actuals_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.budget_actuals")

# COMMAND ----------
# Year-end forecast values; a small variance is applied to approved budgets.
forecast_rows = []
for b in budget_rows:
    bid, pid, fy, amount, status, owner, currency = b
    factor = 1.025 if status == "Approved" else 1.0
    forecast_rows.append((bid, pid, fy, round(amount * factor, 2), round(amount * 0.774, 2), "Synthetic forecast"))
forecasts_df = spark.createDataFrame(
    forecast_rows,
    ["budget_id", "property_id", "fiscal_year", "forecast_year_end", "actuals_to_date", "forecast_note"]
)
forecasts_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.budget_forecasts")

# COMMAND ----------
# Approval queue/history for budgets that have a workflow status.
approval_rows = []
approval_id = 1
for b in budget_rows:
    bid, pid, fy, amount, status, owner, currency = b
    if status in ("Approved", "In review", "Rejected"):
        approver = "Demo AR Specialist" if status == "Approved" else "Controller"
        note = {
            "Approved": "Approved for FY2026",
            "In review": "Waiting on Controller review",
            "Rejected": "Missing occupancy assumptions; resubmit with updated drivers",
        }[status]
        approval_rows.append((approval_id, bid, pid, status, approver, note, date(2026, 12, 15)))
        approval_id += 1

approvals_df = spark.createDataFrame(
    approval_rows,
    ["approval_id", "budget_id", "property_id", "approval_status", "approver_name", "comments", "updated_date"]
)
approvals_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.budget_approvals")

# COMMAND ----------
# Verify all tables and sample rows.
display(spark.sql(f"SHOW TABLES IN {FULL_SCHEMA}"))

# COMMAND ----------
for table_name in ["properties", "budgets", "budget_actuals", "budget_forecasts", "budget_approvals", "users"]:
    print(f"{FULL_SCHEMA}.{table_name}")
    display(spark.table(f"{FULL_SCHEMA}.{table_name}").limit(5))

# COMMAND ----------
# MAGIC %md
# MAGIC ## Tables created
# MAGIC - properties
# MAGIC - budgets
# MAGIC - budget_actuals
# MAGIC - budget_forecasts
# MAGIC - budget_approvals
# MAGIC - users
# MAGIC
# MAGIC All tables are Delta tables. Re-running this notebook overwrites these demo tables.


# COMMAND ----------
# NewBudget persistence tables. The app service also creates these lazily,
# so the save workflow remains resilient if this notebook is not rerun.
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

