# Databricks notebook source
# MAGIC %md
# MAGIC # Seed a Conservative Budget Planning Scenario
# MAGIC
# MAGIC Adds one FY2026 Conservative scenario by cloning an existing budget header
# MAGIC and its detail/line items. Safe to rerun: it checks for an existing
# MAGIC Conservative scenario before inserting. It does not overwrite the source
# MAGIC budget or any existing approved budget.
# MAGIC
# MAGIC Run notebooks 02 and 03 first so the detail and line-item tables exist.
# MAGIC
# MAGIC COMMAND ----------
from pyspark.sql import functions as F

CATALOG = "budget_catalog"
SCHEMA = "budget_schema"
FULL = f"{CATALOG}.{SCHEMA}"
FISCAL_YEAR = 2026
SCENARIO = "Conservative"
UPLIFT = 1.08

spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"USE SCHEMA {SCHEMA}")

required = ["budgets", "properties", "budget_details"]
missing = [t for t in required if not spark.catalog.tableExists(f"{FULL}.{t}")]
if missing:
    raise RuntimeError(
        f"Missing tables: {missing}. Run notebooks 01 and 02 before this notebook."
    )

existing = spark.sql(f"""
    SELECT COUNT(*) AS n
    FROM {FULL}.budget_details d
    JOIN {FULL}.budgets b ON b.budget_id = d.budget_id
    WHERE b.fiscal_year = {FISCAL_YEAR}
      AND lower(trim(d.scenario)) = lower('{SCENARIO}')
""").first()["n"]

if existing:
    print(f"Skipped: {existing} FY{FISCAL_YEAR} {SCENARIO} scenario budget(s) already exist.")
else:
    source = spark.sql(f"""
        SELECT b.*, p.property_name, p.property_type
        FROM {FULL}.budgets b
        JOIN {FULL}.properties p
          ON p.property_id = b.property_id
         AND p.fiscal_year = b.fiscal_year
        WHERE b.fiscal_year = {FISCAL_YEAR}
        ORDER BY CASE WHEN lower(b.budget_status) = 'approved' THEN 0 ELSE 1 END,
                 b.budget_id
        LIMIT 1
    """).first()

    if source is None:
        raise RuntimeError(f"No FY{FISCAL_YEAR} budget exists to use as a template.")

    new_id = int(spark.sql(f"SELECT COALESCE(MAX(budget_id), 1000) + 1 AS id FROM {FULL}.budgets").first()["id"])
    base_amount = float(source["budget_amount"] or 0)
    scenario_amount = round(base_amount * UPLIFT, 2)

    spark.sql(f"""
        INSERT INTO {FULL}.budgets
        (budget_id, property_id, fiscal_year, budget_amount, budget_status, owner_name, currency)
        VALUES
        ({new_id}, {int(source["property_id"])}, {FISCAL_YEAR}, {scenario_amount},
         'Draft', '{str(source["owner_name"] or "Demo Administrator").replace("'", "''")}',
         '{str(source["currency"] or "USD").replace("'", "''")}')
    """)

    source_detail = spark.sql(f"""
        SELECT * FROM {FULL}.budget_details
        WHERE budget_id = {int(source["budget_id"])}
        LIMIT 1
    """).first()

    if source_detail:
        values = {
            "budget_name": f"{source['property_name']} – Conservative Scenario (+8%)",
            "budget_function": source_detail["budget_function"],
            "scenario": SCENARIO,
            "budget_period": source_detail["budget_period"] or f"FY{FISCAL_YEAR}",
            "assumptions": "Conservative planning scenario: 8% uplift over the selected baseline budget.",
            "notes": f"Seeded from budget {int(source['budget_id'])}; source budget remains unchanged.",
            "cost_center": source_detail["cost_center"],
            "tier": source_detail["tier"],
            "property_type": source_detail["property_type"] or source["property_type"],
            "management_contract_ref": source_detail["management_contract_ref"],
            "owning_entity": source_detail["owning_entity"],
            "scope_period": source_detail["scope_period"],
            "business_unit": source_detail["business_unit"] or source["property_type"],
            "scope_property": source["property_name"],
        }
    else:
        values = {
            "budget_name": f"{source['property_name']} – Conservative Scenario (+8%)",
            "budget_function": "Property Operations",
            "scenario": SCENARIO,
            "budget_period": f"FY{FISCAL_YEAR}",
            "assumptions": "Conservative planning scenario: 8% uplift over the selected baseline budget.",
            "notes": f"Seeded from budget {int(source['budget_id'])}; source budget remains unchanged.",
            "cost_center": f"CC-{int(source['property_id']):04d}",
            "tier": "Tier 1" if scenario_amount >= 200000 else ("Tier 2" if scenario_amount >= 100000 else "Tier 3"),
            "property_type": source["property_type"],
            "management_contract_ref": None,
            "owning_entity": None,
            "scope_period": "Annual",
            "business_unit": source["property_type"],
            "scope_property": source["property_name"],
        }

    def sql_value(value):
        if value is None:
            return "NULL"
        return "'" + str(value).replace("'", "''") + "'"

    spark.sql(f"""
        INSERT INTO {FULL}.budget_details
        (budget_id, budget_name, budget_function, scenario, budget_period, assumptions,
         notes, cost_center, tier, property_type, management_contract_ref, owning_entity,
         scope_period, business_unit, scope_property, created_at)
        VALUES
        ({new_id}, {sql_value(values['budget_name'])}, {sql_value(values['budget_function'])},
         '{SCENARIO}', {sql_value(values['budget_period'])}, {sql_value(values['assumptions'])},
         {sql_value(values['notes'])}, {sql_value(values['cost_center'])}, {sql_value(values['tier'])},
         {sql_value(values['property_type'])}, {sql_value(values['management_contract_ref'])},
         {sql_value(values['owning_entity'])}, {sql_value(values['scope_period'])},
         {sql_value(values['business_unit'])}, {sql_value(values['scope_property'])}, current_timestamp())
    """)

    # Copy line items, applying the same 8% scenario uplift. These are optional
    # because the Budget Planning list only requires the header and detail row.
    for table in ["budget_expense_lines", "budget_revenue_lines"]:
        if spark.catalog.tableExists(f"{FULL}.{table}"):
            spark.sql(f"""
                INSERT INTO {FULL}.{table}
                SELECT budget_id * 0 + {new_id}, property_id, line_number, category,
                       concat(description, ' - Conservative +8%'),
                       quantity, unit_cost * {UPLIFT}, amount * {UPLIFT},
                       phasing, currency, current_timestamp()
                FROM {FULL}.{table}
                WHERE budget_id = {int(source["budget_id"])}
            """)

    print(
        f"Created {SCENARIO} scenario: budget_id={new_id}, "
        f"property={source['property_name']}, amount={scenario_amount:,.2f}, "
        f"source_budget_id={int(source['budget_id'])}."
    )

# COMMAND ----------
# Verify the scenario appears in the Budget Planning query.
display(spark.sql(f"""
    SELECT b.budget_id, p.property_name, d.budget_name, d.scenario,
           b.budget_status, b.budget_amount, b.fiscal_year
    FROM {FULL}.budgets b
    JOIN {FULL}.properties p
      ON p.property_id = b.property_id AND p.fiscal_year = b.fiscal_year
    JOIN {FULL}.budget_details d ON d.budget_id = b.budget_id
    WHERE b.fiscal_year = {FISCAL_YEAR}
      AND lower(trim(d.scenario)) = lower('{SCENARIO}')
    ORDER BY b.budget_id DESC
"""))
