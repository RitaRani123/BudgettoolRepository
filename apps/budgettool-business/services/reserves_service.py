"""Read and update services for the Reserves module."""
from database.databricks_connection import query_rows, get_connection

CATALOG_SCHEMA = "budget_catalog.budget_schema"


def get_reserve_options(fiscal_year=2026, business_unit="All"):
    """Return reserve filters. Business unit is sourced from budget_details."""
    years = [2025, 2026, 2027]
    business_units = query_rows(f"""
        SELECT DISTINCT TRIM(d.business_unit) AS business_unit
        FROM {CATALOG_SCHEMA}.budget_details d
        INNER JOIN {CATALOG_SCHEMA}.budgets b ON b.budget_id = d.budget_id
        WHERE d.business_unit IS NOT NULL AND TRIM(d.business_unit) <> ''
        ORDER BY business_unit
    """)
    safe_unit = str(business_unit or "All").replace("'", "''")
    properties = query_rows(f"""
        SELECT DISTINCT p.property_id, p.property_name
        FROM {CATALOG_SCHEMA}.properties p
        INNER JOIN {CATALOG_SCHEMA}.reserve_components r
          ON p.property_id = r.property_id AND p.fiscal_year = r.fiscal_year
        WHERE r.fiscal_year = {int(fiscal_year)}
          AND (
            '{safe_unit}' = 'All'
            OR EXISTS (
                SELECT 1
                FROM {CATALOG_SCHEMA}.budgets b
                INNER JOIN {CATALOG_SCHEMA}.budget_details d ON d.budget_id = b.budget_id
                WHERE b.property_id = p.property_id
                  AND b.fiscal_year = p.fiscal_year
                  AND d.business_unit = '{safe_unit}'
            )
          )
        ORDER BY p.property_name
    """)
    return {
        "years": years,
        "properties": properties,
        "business_units": [str(r["business_unit"]) for r in business_units],
    }


def get_reserve_dashboard(fiscal_year=2026, business_unit="All", property_id=None,
                          funding_method="Straight line", sirs_funding_method=None):
    """Fetch only components belonging to the selected funding method."""
    method = str(funding_method or "Straight line")
    if method == "No reserves":
        return {"components": [], "property_count": 0}

    where = [f"r.fiscal_year = {int(fiscal_year)}"]
    if property_id not in (None, ""):
        where.append(f"r.property_id = {int(property_id)}")
    if business_unit and business_unit != "All":
        safe = str(business_unit).replace("'", "''")
        where.append(f"""EXISTS (
            SELECT 1 FROM {CATALOG_SCHEMA}.budgets b
            INNER JOIN {CATALOG_SCHEMA}.budget_details d ON d.budget_id = b.budget_id
            WHERE b.property_id = r.property_id
              AND b.fiscal_year = r.fiscal_year
              AND d.business_unit = '{safe}'
        )""")

    # "Both" intentionally includes both funding approaches. For a single
    # approach, exclude rows whose saved property-level assumption differs.
    if method in ("Straight line", "Pooled"):
        safe_method = method.replace("'", "''")
        where.append(f"f.funding_method = '{safe_method}'")
    elif method != "Both":
        raise ValueError(f"Unsupported funding method: {method}")

    if sirs_funding_method and sirs_funding_method != "All":
        safe_sirs = str(sirs_funding_method).replace("'", "''")
        where.append(f"COALESCE(f.sirs_funding_method, 'No reserves') = '{safe_sirs}'")

    rows = query_rows(f"""
        SELECT r.property_id, p.property_name,
            r.component_code, r.component_name, r.replacement_cost,
            r.useful_life_years, r.current_age_years, r.funded_balance,
            r.inflation_rate, f.funding_method, f.sirs_funding_method,
            CASE WHEN r.useful_life_years > r.current_age_years
                 THEN (r.replacement_cost - r.funded_balance) /
                      (r.useful_life_years - r.current_age_years)
                 ELSE NULL END AS annual_contribution,
            GREATEST(r.useful_life_years - r.current_age_years, 0) AS remaining_life_years
        FROM {CATALOG_SCHEMA}.reserve_components r
        LEFT JOIN {CATALOG_SCHEMA}.properties p
          ON r.property_id = p.property_id AND r.fiscal_year = p.fiscal_year
        LEFT JOIN {CATALOG_SCHEMA}.reserve_funding f
          ON r.property_id = f.property_id AND r.fiscal_year = f.fiscal_year
        WHERE {" AND ".join(where)}
        ORDER BY p.property_name, r.component_name
    """)
    return {"components": rows, "property_count": len({r.get("property_id") for r in rows})}


def get_reserve_budget_check(fiscal_year=2026, business_unit="All", property_id=None):
    filters = [f"b.fiscal_year = {int(fiscal_year)}"]
    if property_id not in (None, ""):
        filters.append(f"b.property_id = {int(property_id)}")
    if business_unit and business_unit != "All":
        safe = str(business_unit).replace("'", "''")
        filters.append(f"d.business_unit = '{safe}'")
    rows = query_rows(f"""
        SELECT COALESCE(SUM(b.budget_amount), 0) AS budget_amount
        FROM {CATALOG_SCHEMA}.budgets b
        LEFT JOIN {CATALOG_SCHEMA}.budget_details d ON d.budget_id = b.budget_id
        WHERE {" AND ".join(filters)}
    """)
    return float((rows[0] or {}).get("budget_amount") or 0) if rows else 0.0


def save_funding_assumptions(property_id, fiscal_year, funding_method, sirs_funding_method):
    allowed_funding = {"Straight line", "Pooled", "Both", "No reserves"}
    allowed_sirs = {"No reserves", "Baseline funding", "Full funding", "Statutory minimum"}
    if funding_method not in allowed_funding or sirs_funding_method not in allowed_sirs:
        raise ValueError("Unsupported funding assumption.")
    sql = f"""
        MERGE INTO {CATALOG_SCHEMA}.reserve_funding AS target
        USING (SELECT {int(property_id)} AS property_id, {int(fiscal_year)} AS fiscal_year,
            '{funding_method}' AS funding_method, '{sirs_funding_method}' AS sirs_funding_method) AS source
        ON target.property_id = source.property_id AND target.fiscal_year = source.fiscal_year
        WHEN MATCHED THEN UPDATE SET
            target.funding_method = source.funding_method,
            target.sirs_funding_method = source.sirs_funding_method,
            target.updated_at = current_timestamp()
        WHEN NOT MATCHED THEN INSERT
            (property_id, fiscal_year, funding_method, sirs_funding_method, is_demo, created_at, updated_at)
        VALUES (source.property_id, source.fiscal_year, source.funding_method, source.sirs_funding_method,
            false, current_timestamp(), current_timestamp())
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql)
