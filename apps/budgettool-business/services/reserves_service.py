"""Read and update services for the Reserves module."""
from database.databricks_connection import query_rows, get_connection

CATALOG_SCHEMA = "budget_catalog.budget_schema"

def get_reserve_options():
    years = query_rows(f"SELECT DISTINCT fiscal_year FROM {CATALOG_SCHEMA}.reserve_components ORDER BY fiscal_year DESC")
    properties = query_rows(f"""
        SELECT DISTINCT p.property_id, p.property_name, p.property_type
        FROM {CATALOG_SCHEMA}.properties p
        INNER JOIN {CATALOG_SCHEMA}.reserve_components r ON p.property_id = r.property_id AND p.fiscal_year = r.fiscal_year
        ORDER BY p.property_name
    """)
    return {
        "years": [int(r["fiscal_year"]) for r in years],
        "properties": properties,
        "business_units": sorted({str(r.get("property_type") or "Other") for r in properties}),
    }

def get_reserve_dashboard(fiscal_year=2026, business_unit="All", property_id=None):
    where = [f"r.fiscal_year = {int(fiscal_year)}"]
    if property_id not in (None, ""):
        where.append(f"r.property_id = {int(property_id)}")
    if business_unit and business_unit != "All":
        safe = str(business_unit).replace("'", "''")
        where.append(f"p.property_type = '{safe}'")
    rows = query_rows(f"""
        SELECT r.property_id, p.property_name, p.property_type,
            r.component_code, r.component_name, r.replacement_cost,
            r.useful_life_years, r.current_age_years, r.funded_balance,
            r.inflation_rate, f.funding_method, f.sirs_funding_method,
            CASE WHEN r.useful_life_years > r.current_age_years
                 THEN (r.replacement_cost - r.funded_balance) /
                      (r.useful_life_years - r.current_age_years)
                 ELSE NULL END AS annual_contribution
        FROM {CATALOG_SCHEMA}.reserve_components r
        LEFT JOIN {CATALOG_SCHEMA}.properties p
          ON r.property_id = p.property_id AND r.fiscal_year = p.fiscal_year
        LEFT JOIN {CATALOG_SCHEMA}.reserve_funding f
          ON r.property_id = f.property_id AND r.fiscal_year = f.fiscal_year
        WHERE {" AND ".join(where)}
        ORDER BY p.property_name, r.component_name
    """)
    return {"components": rows, "property_count": len({r.get("property_id") for r in rows})}

def save_funding_assumptions(property_id, fiscal_year, funding_method, sirs_funding_method):
    allowed_funding = {"Straight line", "Pooled"}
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
