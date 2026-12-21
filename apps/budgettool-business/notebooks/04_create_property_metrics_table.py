# Databricks notebook source
# MAGIC %md
# MAGIC # Property Metrics - create and seed demo operating metrics
# MAGIC
# MAGIC Run after notebook 01 has created the FY2026 demo properties.
# MAGIC The demo property master in notebook 01 is synthetic, so this notebook seeds
# MAGIC clearly identified synthetic operating metrics for those same 50 demo properties.
# MAGIC Portfolio totals intentionally match the Property Metrics reference dashboard:
# MAGIC 5,182,400 sq ft, 3,089 units, 88.7% average occupancy, 44,134,000 kWh,
# MAGIC 27,380 maintenance requests, 1,473 lease renewals, and a 1.007x volume factor.
# MAGIC
# MAGIC IMPORTANT: Existing property_metrics rows are never overwritten. Demo values are
# MAGIC inserted only when the table is empty. For production data, replace this demo seed
# MAGIC with verified source-system measurements before presenting them as actuals.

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
)
USING DELTA
""")

# Add the new driver field safely when the table was created by an earlier version.
existing_columns = {c.lower() for c in spark.table(f"{FULL_SCHEMA}.property_metrics").columns}
if "volume_factor_vs_plan" not in existing_columns:
    spark.sql(f"ALTER TABLE {FULL_SCHEMA}.property_metrics ADD COLUMNS (volume_factor_vs_plan DOUBLE)")

# Seed only an empty table. Never replace user-entered or production measurements.
existing_count = spark.table(f"{FULL_SCHEMA}.property_metrics").count()
if existing_count == 0:
    properties = (
        spark.table(f"{FULL_SCHEMA}.properties")
        .where(F.col("fiscal_year") == FISCAL_YEAR)
        .select("property_id", "property_type")
        .orderBy("property_id")
        .collect()
    )
    if not properties:
        raise RuntimeError("No FY2026 properties found. Run notebook 01 before notebook 04.")

    # Weighted allocation keeps larger residential/office assets proportionally larger.
    weights = [
        1.30 if (p["property_type"] or "").lower() == "residential"
        else 1.15 if (p["property_type"] or "").lower() == "office"
        else 1.00
        for p in properties
    ]

    def allocate(total, weights, integer=True):
        weight_sum = sum(weights)
        raw = [total * w / weight_sum for w in weights]
        base = [int(x) for x in raw] if integer else raw
        if integer:
            remainder = int(total - sum(base))
            order = sorted(range(len(raw)), key=lambda i: raw[i] - base[i], reverse=True)
            for i in order[:remainder]:
                base[i] += 1
        return base

    areas = allocate(5182400, weights)
    units = allocate(3089, weights)
    energy = allocate(44134000, weights)
    maintenance = allocate(27380, weights)
    renewals = allocate(1473, weights)

    # 25 values at 88.0 and 25 at 89.4 produce an exact 88.7% average.
    occupancy = [88.0 if i < len(properties) / 2 else 89.4 for i in range(len(properties))]
    rows = []
    for i, prop in enumerate(properties):
        rows.append((
            int(prop["property_id"]), FISCAL_YEAR, float(areas[i]), float(units[i]),
            float(occupancy[i]), float(energy[i]), int(maintenance[i]), int(renewals[i]),
            0.0, 1.007, None
        ))

    schema = T.StructType([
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
        T.StructField("updated_at", T.TimestampType(), True),
    ])
    demo_df = spark.createDataFrame(rows, schema).withColumn("updated_at", F.current_timestamp())
    demo_df.write.format("delta").mode("append").saveAsTable(f"{FULL_SCHEMA}.property_metrics")
    print(f"Inserted {len(rows)} synthetic FY{FISCAL_YEAR} demo property metric rows.")
else:
    print(f"Skipped demo seed: {existing_count} existing property_metrics rows were preserved.")

# COMMAND ----------
# Validate portfolio totals used by the Property Metrics KPI cards.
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
display(spark.sql(f"SELECT * FROM {FULL_SCHEMA}.property_metrics WHERE fiscal_year = {FISCAL_YEAR} ORDER BY property_id LIMIT 10"))
