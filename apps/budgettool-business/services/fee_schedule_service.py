"""Unity Catalog read/write services for the Plan > Fee Schedule workspace."""
from database.databricks_connection import query_rows, get_connection

SCHEMA = "budget_catalog.budget_schema"


def _sql(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def get_fee_filter_options(fiscal_year=2026, business_unit="All business units"):
    year = int(fiscal_year)
    unit_filter = ""
    if business_unit and business_unit != "All business units":
        unit_filter = f"AND CASE WHEN lower(COALESCE(d.business_unit,p.property_type))='residential' THEN 'Residential Portfolio' WHEN lower(COALESCE(d.business_unit,p.property_type)) IN ('office','retail','industrial','mixed use') THEN 'Commercial Portfolio' ELSE 'Corporate' END = {_sql(business_unit)}"
    properties = query_rows(f"""
        SELECT DISTINCT p.property_id, p.property_name
        FROM {SCHEMA}.properties p
        LEFT JOIN {SCHEMA}.budgets b ON b.property_id=p.property_id AND b.fiscal_year={year}
        LEFT JOIN {SCHEMA}.budget_details d ON d.budget_id=b.budget_id
        WHERE 1=1 {unit_filter}
        ORDER BY p.property_name
    """)
    units = query_rows(f"""
        SELECT DISTINCT business_unit FROM (
          SELECT CASE
            WHEN lower(p.property_type)='residential' THEN 'Residential Portfolio'
            WHEN lower(p.property_type) IN ('office','retail','industrial','mixed use') THEN 'Commercial Portfolio'
            ELSE 'Corporate' END AS business_unit
          FROM {SCHEMA}.properties p WHERE p.fiscal_year={year}
          UNION
          SELECT DISTINCT d.business_unit FROM {SCHEMA}.budget_details d
          WHERE d.business_unit IS NOT NULL AND trim(d.business_unit)<>''
        ) x WHERE business_unit IS NOT NULL ORDER BY business_unit
    """)
    return {
        "properties": properties,
        "business_units": [r["business_unit"] for r in units],
    }


def get_fee_schedule(fiscal_year=2026, business_unit="All business units",
                     property_id=None, budget_id=None):
    year = int(fiscal_year)
    filters = [f"u.fiscal_year={year}"]
    if property_id not in (None, "", "ALL", "All"):
        filters.append(f"u.property_id={int(property_id)}")
    if business_unit and business_unit != "All business units":
        filters.append(f"""EXISTS (
          SELECT 1 FROM {SCHEMA}.budgets b
          LEFT JOIN {SCHEMA}.budget_details d ON d.budget_id=b.budget_id
          JOIN {SCHEMA}.properties px ON px.property_id=b.property_id
          WHERE b.property_id=u.property_id AND b.fiscal_year=u.fiscal_year
            AND CASE WHEN lower(COALESCE(d.business_unit,px.property_type))='residential' THEN 'Residential Portfolio'
              WHEN lower(COALESCE(d.business_unit,px.property_type)) IN ('office','retail','industrial','mixed use') THEN 'Commercial Portfolio'
              ELSE 'Corporate' END={_sql(business_unit)}
        )""")
    if budget_id not in (None, "", "official"):
        filters.append(f"u.property_id IN (SELECT property_id FROM {SCHEMA}.budgets WHERE budget_id={int(budget_id)} AND fiscal_year={year})")
    elif budget_id == "official":
        filters.append(f"u.property_id IN (SELECT property_id FROM {SCHEMA}.budgets WHERE fiscal_year={year} AND budget_status='Approved')")
    settings = query_rows(f"""
      SELECT property_id, billing_frequency, same_ownership_percentage
      FROM {SCHEMA}.fee_schedule_settings WHERE fiscal_year={year}
    """)
    settings_map = {r["property_id"]: r for r in settings}
    rows = query_rows(f"""
      SELECT u.*, p.property_name
      FROM {SCHEMA}.fee_schedule_unit_types u
      JOIN {SCHEMA}.properties p ON p.property_id=u.property_id
      WHERE {" AND ".join(filters)}
      ORDER BY p.property_name, u.unit_type_code
    """)
    for r in rows:
        r["billing_frequency"] = settings_map.get(r["property_id"], {}).get("billing_frequency", "Monthly")
        r["same_ownership_percentage"] = settings_map.get(r["property_id"], {}).get("same_ownership_percentage", True)
        for k in ("ownership_pct","current_payment","proposed_monthly_without_reserves",
                  "proposed_monthly_reserves","bulk_cable_tv_per_unit",
                  "proposed_monthly_per_unit_maintenance"):
            r[k] = float(r.get(k) or 0)
        r["number_of_units"] = int(r.get("number_of_units") or 0)
    return rows


def get_fee_kpis(rows, fiscal_year=2026, business_unit="All business units",
                 property_id=None, billing_frequency="Monthly"):
    if property_id not in (None, "", "ALL", "All"):
        prop_filter = f"AND u.property_id={int(property_id)}"
    else:
        prop_filter = ""
    if business_unit and business_unit != "All business units":
        unit_filter = f"""AND EXISTS (
          SELECT 1 FROM {SCHEMA}.budgets b
          LEFT JOIN {SCHEMA}.budget_details d ON d.budget_id=b.budget_id
          JOIN {SCHEMA}.properties p ON p.property_id=b.property_id
          WHERE b.property_id=u.property_id AND b.fiscal_year={int(fiscal_year)}
          AND CASE WHEN lower(COALESCE(d.business_unit,p.property_type))='residential' THEN 'Residential Portfolio'
          WHEN lower(COALESCE(d.business_unit,p.property_type)) IN ('office','retail','industrial','mixed use') THEN 'Commercial Portfolio' ELSE 'Corporate' END={_sql(business_unit)}
        )"""
    else:
        unit_filter = ""
    assessments = sum(r["proposed_monthly_without_reserves"] * r["number_of_units"] for r in rows)
    reserve = sum(r["proposed_monthly_reserves"] * r["number_of_units"] for r in rows)
    scoped_ids = sorted({int(r["property_id"]) for r in rows})
    property_fee_filter = ("AND c.property_id IN (" + ",".join(str(x) for x in scoped_ids) + ")") if scoped_ids else "AND 1=0"
    fees = query_rows(f"""
      SELECT COALESCE(SUM(c.amount * CASE c.billing_frequency
        WHEN 'Monthly' THEN 12 WHEN 'Quarterly' THEN 4 WHEN 'Annual' THEN 1 ELSE 12 END),0) AS annual_fees
      FROM {SCHEMA}.fee_schedule_recurring_charges c
      WHERE c.fiscal_year={int(fiscal_year)} AND c.is_active=true {property_fee_filter}
    """)
    units = sum(r["number_of_units"] for r in rows)
    return {
      "required_owner_assessments": assessments * (12 if billing_frequency == "Monthly" else 1),
      "reserve_contribution": reserve * (12 if billing_frequency == "Monthly" else 1),
      "annual_fees_billed": float((fees[0] or {}).get("annual_fees") or 0),
      "units": units,
      "unit_types": len(rows),
      "property_count": len({r["property_id"] for r in rows}),
      "ownership_total": sum(r["ownership_pct"] * r["number_of_units"] for r in rows),
    }


def get_recurring_charges(fiscal_year=2026, property_id=None):
    where = [f"c.fiscal_year={int(fiscal_year)}", "c.is_active=true"]
    if property_id not in (None, "", "ALL", "All"):
        where.append(f"c.property_id={int(property_id)}")
    return query_rows(f"""
      SELECT c.*, p.property_name FROM {SCHEMA}.fee_schedule_recurring_charges c
      JOIN {SCHEMA}.properties p ON p.property_id=c.property_id AND p.fiscal_year=c.fiscal_year
      WHERE {" AND ".join(where)} ORDER BY p.property_name,c.charge_name
    """)


def get_fee_budget_sources(fiscal_year=2026, property_id=None):
    where = [f"b.fiscal_year={int(fiscal_year)}"]
    if property_id not in (None, "", "ALL", "All"):
        where.append(f"b.property_id={int(property_id)}")
    return query_rows(f"""
      SELECT b.budget_id, b.property_id, p.property_name, b.budget_status,
             b.budget_amount, b.owner_name, d.scenario, d.budget_name
      FROM {SCHEMA}.budgets b
      JOIN {SCHEMA}.properties p ON p.property_id=b.property_id AND p.fiscal_year=b.fiscal_year
      LEFT JOIN {SCHEMA}.budget_details d ON d.budget_id=b.budget_id
      WHERE {" AND ".join(where)}
      ORDER BY CASE WHEN b.budget_status='Approved' THEN 0 ELSE 1 END,b.budget_id
    """)


def save_fee_settings(property_id, fiscal_year, billing_frequency, same_ownership_percentage):
    if billing_frequency not in {"Monthly", "Quarterly", "Annually"}:
        raise ValueError("Invalid billing frequency.")
    statement = f"""
      MERGE INTO {SCHEMA}.fee_schedule_settings t
      USING (SELECT {int(property_id)} property_id, {int(fiscal_year)} fiscal_year,
        {_sql(billing_frequency)} billing_frequency,
        {_sql(bool(same_ownership_percentage))} same_ownership_percentage) s
      ON t.property_id=s.property_id AND t.fiscal_year=s.fiscal_year
      WHEN MATCHED THEN UPDATE SET billing_frequency=s.billing_frequency,
        same_ownership_percentage=s.same_ownership_percentage,updated_at=current_timestamp()
      WHEN NOT MATCHED THEN INSERT (property_id,fiscal_year,billing_frequency,same_ownership_percentage,updated_at)
        VALUES (s.property_id,s.fiscal_year,s.billing_frequency,s.same_ownership_percentage,current_timestamp())
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(statement)


def save_unit_type(row, fiscal_year):
    required = ["property_id", "unit_type_code", "unit_type_name"]
    if any(row.get(k) in (None, "") for k in required):
        raise ValueError("Property, unit type code and unit type name are required.")
    fields = ["property_id","fiscal_year","unit_type_code","unit_type_name","unit_remarks",
      "ownership_pct","number_of_units","current_payment","proposed_monthly_without_reserves",
      "proposed_monthly_reserves","bulk_cable_tv_per_unit","proposed_monthly_per_unit_maintenance","updated_at"]
    values = [int(row["property_id"]),int(fiscal_year),row["unit_type_code"],row["unit_type_name"],
      row.get("unit_remarks"),float(row.get("ownership_pct") or 0),int(row.get("number_of_units") or 0),
      float(row.get("current_payment") or 0),float(row.get("proposed_monthly_without_reserves") or 0),
      float(row.get("proposed_monthly_reserves") or 0),float(row.get("bulk_cable_tv_per_unit") or 0),
      float(row.get("proposed_monthly_per_unit_maintenance") or 0)]
    statement = f"""
      MERGE INTO {SCHEMA}.fee_schedule_unit_types t
      USING (SELECT {', '.join(_sql(v) + ' AS ' + k for k,v in zip(fields[:-1],values))}) s
      ON t.property_id=s.property_id AND t.fiscal_year=s.fiscal_year AND t.unit_type_code=s.unit_type_code
      WHEN MATCHED THEN UPDATE SET {', '.join('t.'+k+'=s.'+k for k in fields[3:-1])},t.updated_at=current_timestamp()
      WHEN NOT MATCHED THEN INSERT ({', '.join(fields)})
      VALUES ({', '.join('s.'+k for k in fields[:-1])},current_timestamp())
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(statement)


def delete_unit_type(property_id, fiscal_year, unit_type_code):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM {SCHEMA}.fee_schedule_unit_types WHERE property_id={int(property_id)} AND fiscal_year={int(fiscal_year)} AND unit_type_code={_sql(unit_type_code)}")
