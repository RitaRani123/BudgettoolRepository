# Databricks notebook source
# MAGIC %md
# MAGIC # Create and populate Property Metrics
# MAGIC Run after notebook 01 creates the FY2026 demo properties.
# MAGIC This notebook fills missing FY2026 demo metrics and preserves every existing non-null metric.
# MAGIC Demo portfolio totals are synthetic reference values, not verified operating actuals.

# COMMAND ----------
from pyspark.sql import functions as F
from pyspark.sql import types as T

CATALOG = "budget_catalog"
SCHEMA = "budget_schema"
FULL_SCHEMA = f"{CATALOG}.{SCHEMA}"
FISCAL_YEAR = 2026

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
    volume_factor_vs_plan DOUBLE,
    updated_at TIMESTAMP
) USING DELTA
""")

existing_columns = {c.lower() for c in spark.table(f"{FULL_SCHEMA}.property_metrics").columns}
if "volume_factor_vs_plan" not in existing_columns:
    spark.sql(f"ALTER TABLE {FULL_SCHEMA}.property_metrics ADD COLUMNS (volume_factor_vs_plan DOUBLE)")

properties = (
    spark.table(f"{FULL_SCHEMA}.properties")
    .where(F.col("fiscal_year") == FISCAL_YEAR)
    .select("property_id", "property_type")
    .orderBy("property_id")
    .collect()
)
if not properties:
    raise RuntimeError("No FY2026 properties found. Run notebook 01_create_budget_demo_tables.py first.")

weights = [
    1.30 if (p["property_type"] or "").lower() == "residential"
    else 1.15 if (p["property_type"] or "").lower() == "office"
    else 1.00
    for p in properties
]

def allocate(total, weight_values):
    raw = [total * w / sum(weight_values) for w in weight_values]
    result = [int(v) for v in raw]
    remainder = int(total - sum(result))
    order = sorted(range(len(raw)), key=lambda i: raw[i] - result[i], reverse=True)
    for i in order[:remainder]:
        result[i] += 1
    return result

areas = allocate(5182400, weights)
units = allocate(3089, weights)
energy = allocate(44134000, weights)
maintenance = allocate(27380, weights)
renewals = allocate(1473, weights)
occupancy = [88.0 if i < len(properties) / 2 else 89.4 for i in range(len(properties))]

rows = []
for i, p in enumerate(properties):
    rows.append((
        int(p["property_id"]), FISCAL_YEAR, float(areas[i]), float(units[i]),
        float(occupancy[i]), float(energy[i]), int(maintenance[i]), int(renewals[i]),
        0.0, 1.007
    ))

seed_schema = T.StructType([
    T.StructField("property_id", T.LongType(), False),
    T.StructField("fiscal_year", T.IntegerType(), False),
    T.StructField("rentable_area_sq_ft", T.DoubleType(), True),
    T.StructField("units_suites", T.DoubleType(), True),
    T.StructField("occupancy_pct", T.DoubleType(), True),
    T.StructField("energy_consumption_kwh", T.DoubleType(), True),
    T.StructField("maintenance_requests", T.LongType(), True),
    T.StructField("lease_renewals", T.LongType(), True),
    T.StructField("outlook_pct", T.DoubleType(), True),
    T.StructField("volume_factor_vs_plan", T.DoubleType(), True),
])
seed_df = spark.createDataFrame(rows, seed_schema)
seed_df.createOrReplaceTempView("property_metrics_demo_seed")

# Populate absent rows and fill null metric fields on existing FY2026 rows.
# COALESCE preserves any values that a user has already entered.
spark.sql(f"""
MERGE INTO {FULL_SCHEMA}.property_metrics AS target
USING property_metrics_demo_seed AS source
ON target.property_id = source.property_id
AND target.fiscal_year = source.fiscal_year
WHEN MATCHED THEN UPDATE SET
    target.rentable_area_sq_ft = COALESCE(target.rentable_area_sq_ft, source.rentable_area_sq_ft),
    target.units_suites = COALESCE(target.units_suites, source.units_suites),
    target.occupancy_pct = COALESCE(target.occupancy_pct, source.occupancy_pct),
    target.energy_consumption_kwh = COALESCE(target.energy_consumption_kwh, source.energy_consumption_kwh),
    target.maintenance_requests = COALESCE(target.maintenance_requests, source.maintenance_requests),
    target.lease_renewals = COALESCE(target.lease_renewals, source.lease_renewals),
    target.outlook_pct = COALESCE(target.outlook_pct, source.outlook_pct),
    target.volume_factor_vs_plan = COALESCE(target.volume_factor_vs_plan, source.volume_factor_vs_plan),
    target.updated_at = CASE
        WHEN target.rentable_area_sq_ft IS NULL OR target.units_suites IS NULL
          OR target.occupancy_pct IS NULL OR target.energy_consumption_kwh IS NULL
          OR target.maintenance_requests IS NULL OR target.lease_renewals IS NULL
          OR target.volume_factor_vs_plan IS NULL
        THEN current_timestamp() ELSE target.updated_at END
WHEN NOT MATCHED THEN INSERT (
    property_id, fiscal_year, rentable_area_sq_ft, units_suites, occupancy_pct,
    energy_consumption_kwh, maintenance_requests, lease_renewals, outlook_pct,
    volume_factor_vs_plan, updated_at
) VALUES (
    source.property_id, source.fiscal_year, source.rentable_area_sq_ft, source.units_suites,
    source.occupancy_pct, source.energy_consumption_kwh, source.maintenance_requests,
    source.lease_renewals, source.outlook_pct, source.volume_factor_vs_plan, current_timestamp()
)
""")

# COMMAND ----------
display(spark.sql(f"""
SELECT fiscal_year,
       COUNT(*) AS properties_with_metrics,
       SUM(rentable_area_sq_ft) AS rentable_area_sq_ft,
       SUM(units_suites) AS units_suites,
       ROUND(AVG(occupancy_pct), 1) AS occupancy_pct_avg,
       SUM(energy_consumption_kwh) AS energy_consumption_kwh,
       SUM(maintenance_requests) AS maintenance_requests,
       SUM(lease_renewals) AS lease_renewals,
       ROUND(AVG(volume_factor_vs_plan), 3) AS volume_factor_vs_plan
FROM {FULL_SCHEMA}.property_metrics
WHERE fiscal_year = {FISCAL_YEAR}
GROUP BY fiscal_year
"""))

# COMMAND ----------
display(spark.sql(f"""
SELECT p.property_id, p.property_name, m.*
FROM {FULL_SCHEMA}.properties p
LEFT JOIN {FULL_SCHEMA}.property_metrics m
  ON p.property_id = m.property_id AND m.fiscal_year = {FISCAL_YEAR}
WHERE p.fiscal_year = {FISCAL_YEAR}
ORDER BY p.property_name
LIMIT 10
"""))
