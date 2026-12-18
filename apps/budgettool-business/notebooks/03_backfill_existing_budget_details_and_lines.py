# Databricks notebook source
# MAGIC %md
# MAGIC # Backfill existing budget details and line items
# MAGIC
# MAGIC This notebook populates the NewBudget detail, expense-line, and revenue-line
# MAGIC tables for budgets already present in `budget_catalog.budget_schema.budgets`.
# MAGIC
# MAGIC **Before running**
# MAGIC - Run `02_create_new_budget_tables.py` first.
# MAGIC - Confirm that the current user has INSERT privileges on all three target tables.
# MAGIC - This notebook uses the existing `budgets` and `properties` tables as its source.
# MAGIC
# MAGIC **Backfill rules**
# MAGIC - One detail row per budget.
# MAGIC - Five expense lines per budget, totalling 75% of `budget_amount`.
# MAGIC - Three revenue lines per budget, totalling 100% of `budget_amount`.
# MAGIC - Existing rows are skipped by budget ID and line number, so rerunning the notebook
# MAGIC   will not create duplicate rows. A rerun can fill in rows missing from a partial run.
# MAGIC
# MAGIC **Note:** The SQL uses the source column names `budget_status`, `budget_amount`,
# MAGIC and `currency` from the existing budgets table.

# COMMAND ----------
# MAGIC %sql
# MAGIC USE CATALOG budget_catalog;
# MAGIC USE SCHEMA budget_schema;

# COMMAND ----------
# MAGIC %md
# MAGIC ## 1. Backfill budget header details

# COMMAND ----------
# MAGIC %sql
# MAGIC INSERT INTO budget_catalog.budget_schema.budget_details
# MAGIC SELECT
# MAGIC     b.budget_id,
# MAGIC     concat('FY', b.fiscal_year, ' Operating Budget - ', p.property_name) AS budget_name,
# MAGIC     'Operating' AS budget_function,
# MAGIC     CASE b.budget_status
# MAGIC         WHEN 'Approved' THEN 'Approved'
# MAGIC         WHEN 'In review' THEN 'Proposed'
# MAGIC         WHEN 'Draft' THEN 'Working'
# MAGIC         WHEN 'Rejected' THEN 'Withdrawn'
# MAGIC         ELSE 'Baseline'
# MAGIC     END AS scenario,
# MAGIC     concat('FY', b.fiscal_year) AS budget_period,
# MAGIC     'Rental income flat vs prior year; opex inflation at 3%.' AS assumptions,
# MAGIC     'Backfilled from legacy budgets table.' AS notes,
# MAGIC     concat('CC-', lpad(CAST(b.property_id AS STRING), 4, '0')) AS cost_center,
# MAGIC     CASE
# MAGIC         WHEN b.budget_amount >= 200000 THEN 'Tier 1'
# MAGIC         WHEN b.budget_amount >= 100000 THEN 'Tier 2'
# MAGIC         ELSE 'Tier 3'
# MAGIC     END AS tier,
# MAGIC     p.property_type,
# MAGIC     concat('MCR-', lpad(CAST(b.property_id AS STRING), 4, '0'), '-', b.fiscal_year) AS management_contract_ref,
# MAGIC     'BeetleRim Properties' AS owning_entity,
# MAGIC     'Annual' AS scope_period,
# MAGIC     p.property_type AS business_unit,
# MAGIC     p.property_name AS scope_property,
# MAGIC     current_timestamp() AS created_at
# MAGIC FROM budget_catalog.budget_schema.budgets b
# MAGIC JOIN budget_catalog.budget_schema.properties p
# MAGIC     ON b.property_id = p.property_id
# MAGIC WHERE NOT EXISTS (
# MAGIC     SELECT 1
# MAGIC     FROM budget_catalog.budget_schema.budget_details d
# MAGIC     WHERE d.budget_id = b.budget_id
# MAGIC );

# COMMAND ----------
# MAGIC %md
# MAGIC ## 2. Backfill five expense lines per budget (75% total)

# COMMAND ----------
# MAGIC %sql
# MAGIC INSERT INTO budget_catalog.budget_schema.budget_expense_lines
# MAGIC SELECT
# MAGIC     b.budget_id,
# MAGIC     b.property_id,
# MAGIC     l.pos + 1 AS line_number,
# MAGIC     l.item.category,
# MAGIC     concat(l.item.category, ' - FY', b.fiscal_year, ' - ', p.property_name) AS description,
# MAGIC     CASE
# MAGIC         WHEN l.item.category IN ('Utilities', 'Maintenance & Repairs') THEN 12.0
# MAGIC         ELSE 1.0
# MAGIC     END AS quantity,
# MAGIC     round(
# MAGIC         b.budget_amount * l.item.weight /
# MAGIC         CASE
# MAGIC             WHEN l.item.category IN ('Utilities', 'Maintenance & Repairs') THEN 12.0
# MAGIC             ELSE 1.0
# MAGIC         END,
# MAGIC         2
# MAGIC     ) AS unit_cost,
# MAGIC     round(b.budget_amount * l.item.weight, 2) AS amount,
# MAGIC     CASE
# MAGIC         WHEN l.item.category IN ('Utilities', 'Maintenance & Repairs') THEN 'Monthly'
# MAGIC         ELSE 'Annual'
# MAGIC     END AS phasing,
# MAGIC     b.currency,
# MAGIC     current_timestamp() AS created_at
# MAGIC FROM budget_catalog.budget_schema.budgets b
# MAGIC JOIN budget_catalog.budget_schema.properties p
# MAGIC     ON b.property_id = p.property_id
# MAGIC LATERAL VIEW posexplode(array(
# MAGIC     struct('Maintenance & Repairs' AS category, 0.30 AS weight),
# MAGIC     struct('Utilities' AS category, 0.15 AS weight),
# MAGIC     struct('Insurance' AS category, 0.12 AS weight),
# MAGIC     struct('Property Management' AS category, 0.10 AS weight),
# MAGIC     struct('Taxes & Fees' AS category, 0.08 AS weight)
# MAGIC )) l AS pos, item
# MAGIC WHERE NOT EXISTS (
# MAGIC     SELECT 1
# MAGIC     FROM budget_catalog.budget_schema.budget_expense_lines e
# MAGIC     WHERE e.budget_id = b.budget_id
# MAGIC       AND e.line_number = l.pos + 1
# MAGIC );

# COMMAND ----------
# MAGIC %md
# MAGIC ## 3. Backfill three revenue lines per budget (100% total)

# COMMAND ----------
# MAGIC %sql
# MAGIC INSERT INTO budget_catalog.budget_schema.budget_revenue_lines
# MAGIC SELECT
# MAGIC     b.budget_id,
# MAGIC     b.property_id,
# MAGIC     l.pos + 1 AS line_number,
# MAGIC     l.item.category,
# MAGIC     concat(l.item.category, ' - FY', b.fiscal_year, ' - ', p.property_name) AS description,
# MAGIC     12.0 AS quantity,
# MAGIC     round(b.budget_amount * l.item.weight / 12.0, 2) AS unit_cost,
# MAGIC     round(b.budget_amount * l.item.weight, 2) AS amount,
# MAGIC     'Monthly' AS phasing,
# MAGIC     b.currency,
# MAGIC     current_timestamp() AS created_at
# MAGIC FROM budget_catalog.budget_schema.budgets b
# MAGIC JOIN budget_catalog.budget_schema.properties p
# MAGIC     ON b.property_id = p.property_id
# MAGIC LATERAL VIEW posexplode(array(
# MAGIC     struct('Rental Income' AS category, 0.85 AS weight),
# MAGIC     struct('Parking & Storage' AS category, 0.08 AS weight),
# MAGIC     struct('Other Income' AS category, 0.07 AS weight)
# MAGIC )) l AS pos, item
# MAGIC WHERE NOT EXISTS (
# MAGIC     SELECT 1
# MAGIC     FROM budget_catalog.budget_schema.budget_revenue_lines r
# MAGIC     WHERE r.budget_id = b.budget_id
# MAGIC       AND r.line_number = l.pos + 1
# MAGIC );

# COMMAND ----------
# MAGIC %md
# MAGIC ## 4. Verify backfill results
# MAGIC
# MAGIC The first result gives an overall row-count and amount summary. The second result
# MAGIC lists any budgets that do not have the expected 1 detail, 5 expense, and 3 revenue
# MAGIC rows, or whose line totals differ from the expected amounts.

# COMMAND ----------
# MAGIC %sql
# MAGIC WITH rev AS (
# MAGIC     SELECT budget_id, COUNT(*) AS line_count, SUM(amount) AS total
# MAGIC     FROM budget_catalog.budget_schema.budget_revenue_lines
# MAGIC     GROUP BY budget_id
# MAGIC ),
# MAGIC exp AS (
# MAGIC     SELECT budget_id, COUNT(*) AS line_count, SUM(amount) AS total
# MAGIC     FROM budget_catalog.budget_schema.budget_expense_lines
# MAGIC     GROUP BY budget_id
# MAGIC )
# MAGIC SELECT
# MAGIC     (SELECT COUNT(*) FROM budget_catalog.budget_schema.budgets) AS source_budgets,
# MAGIC     (SELECT COUNT(*) FROM budget_catalog.budget_schema.budget_details) AS details_rows,
# MAGIC     (SELECT COUNT(*) FROM budget_catalog.budget_schema.budget_expense_lines) AS expense_rows,
# MAGIC     (SELECT COUNT(*) FROM budget_catalog.budget_schema.budget_revenue_lines) AS revenue_rows,
# MAGIC     COUNT(*) AS budgets_with_expense_and_revenue_lines,
# MAGIC     SUM(CASE WHEN r.line_count = 3
# MAGIC               AND abs(r.total - b.budget_amount) < 1 THEN 1 ELSE 0 END) AS revenue_matches_amount,
# MAGIC     SUM(CASE WHEN e.line_count = 5
# MAGIC               AND abs(e.total - b.budget_amount * 0.75) < 1 THEN 1 ELSE 0 END) AS expense_matches_75pct
# MAGIC FROM budget_catalog.budget_schema.budgets b
# MAGIC JOIN rev r ON r.budget_id = b.budget_id
# MAGIC JOIN exp e ON e.budget_id = b.budget_id;

# COMMAND ----------
# MAGIC %sql
# MAGIC SELECT
# MAGIC     b.budget_id,
# MAGIC     b.fiscal_year,
# MAGIC     p.property_name,
# MAGIC     CASE WHEN d.budget_id IS NULL THEN 0 ELSE 1 END AS detail_rows,
# MAGIC     COALESCE(e.line_count, 0) AS expense_lines,
# MAGIC     COALESCE(r.line_count, 0) AS revenue_lines,
# MAGIC     COALESCE(e.total, 0) AS expense_total,
# MAGIC     COALESCE(r.total, 0) AS revenue_total,
# MAGIC     b.budget_amount,
# MAGIC     CASE
# MAGIC         WHEN d.budget_id IS NOT NULL
# MAGIC          AND COALESCE(e.line_count, 0) = 5
# MAGIC          AND COALESCE(r.line_count, 0) = 3
# MAGIC          AND abs(COALESCE(e.total, 0) - b.budget_amount * 0.75) < 1
# MAGIC          AND abs(COALESCE(r.total, 0) - b.budget_amount) < 1
# MAGIC         THEN 'OK'
# MAGIC         ELSE 'CHECK'
# MAGIC     END AS backfill_status
# MAGIC FROM budget_catalog.budget_schema.budgets b
# MAGIC JOIN budget_catalog.budget_schema.properties p
# MAGIC     ON b.property_id = p.property_id
# MAGIC LEFT JOIN budget_catalog.budget_schema.budget_details d
# MAGIC     ON d.budget_id = b.budget_id
# MAGIC LEFT JOIN (
# MAGIC     SELECT budget_id, COUNT(*) AS line_count, SUM(amount) AS total
# MAGIC     FROM budget_catalog.budget_schema.budget_expense_lines
# MAGIC     GROUP BY budget_id
# MAGIC ) e ON e.budget_id = b.budget_id
# MAGIC LEFT JOIN (
# MAGIC     SELECT budget_id, COUNT(*) AS line_count, SUM(amount) AS total
# MAGIC     FROM budget_catalog.budget_schema.budget_revenue_lines
# MAGIC     GROUP BY budget_id
# MAGIC ) r ON r.budget_id = b.budget_id
# MAGIC WHERE d.budget_id IS NULL
# MAGIC    OR COALESCE(e.line_count, 0) != 5
# MAGIC    OR COALESCE(r.line_count, 0) != 3
# MAGIC    OR abs(COALESCE(e.total, 0) - b.budget_amount * 0.75) >= 1
# MAGIC    OR abs(COALESCE(r.total, 0) - b.budget_amount) >= 1
# MAGIC ORDER BY b.fiscal_year, p.property_name;
