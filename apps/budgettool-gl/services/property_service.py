"""Unity Catalog read services for the property dashboard."""
from database.databricks_connection import query_rows

CATALOG_SCHEMA = "budget_catalog.budget_schema"
GL_SCHEMA = "budget_catalog.budget"
PROPERTY_TABLE = f"{CATALOG_SCHEMA}.properties"
BUDGET_TABLE = f"{GL_SCHEMA}.budgets"
LINE_TABLE = f"{GL_SCHEMA}.budget_line_items"
MONTH_TABLE = f"{GL_SCHEMA}.budget_months"
SUB_ACCOUNT_TABLE = f"{GL_SCHEMA}.gl_sub_accounts"
GL_ACCOUNT_TABLE = f"{GL_SCHEMA}.gl_accounts"
STATUSES = ["Approved", "In review", "Draft", "Rejected", "No budget"]


def _budget_rollup_cte(fiscal_year):
    """Aggregate approved and total expenditure from the new GL budget tables."""
    year = int(fiscal_year)
    return f"""
    budget_rollup AS (
        SELECT b.property_id,
            COUNT(DISTINCT b.budget_id) AS budgets,
            SUM(CASE WHEN b.budget_status = 'Approved'
                     THEN CASE WHEN lower(ga.account_type) = 'expenses'
                               THEN bm.budget_amount ELSE 0 END ELSE 0 END) AS approved_amount,
            SUM(CASE WHEN lower(ga.account_type) = 'expenses'
                     THEN bm.budget_amount ELSE 0 END) AS total_amount,
            CASE
                WHEN MAX(CASE WHEN b.budget_status = 'In review' THEN 1 ELSE 0 END) = 1 THEN 'In review'
                WHEN MAX(CASE WHEN b.budget_status = 'Draft' THEN 1 ELSE 0 END) = 1 THEN 'Draft'
                WHEN MAX(CASE WHEN b.budget_status = 'Rejected' THEN 1 ELSE 0 END) = 1 THEN 'Rejected'
                WHEN MAX(CASE WHEN b.budget_status = 'Approved' THEN 1 ELSE 0 END) = 1 THEN 'Approved'
                ELSE 'No budget' END AS status
        FROM {BUDGET_TABLE} b
        LEFT JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        LEFT JOIN {SUB_ACCOUNT_TABLE} sa ON li.gl_sub_account_id = sa.gl_sub_account_id
        LEFT JOIN {GL_ACCOUNT_TABLE} ga ON sa.gl_account_id = ga.gl_account_id
        LEFT JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE b.fiscal_year = {year}
        GROUP BY b.property_id
    )
    """


def get_properties(fiscal_year=2026):
    year = int(fiscal_year)
    query = f"""
    WITH {_budget_rollup_cte(year)},
    actual_rollup AS (
        SELECT b.property_id,
            SUM(CASE WHEN bm.month_number < month(current_date()) THEN bm.budget_amount
                     WHEN bm.month_number = month(current_date())
                     THEN bm.budget_amount * dayofmonth(current_date()) /
                          dayofmonth(last_day(current_date()))
                     ELSE 0 END) AS actual_amount
        FROM {BUDGET_TABLE} b
        JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        JOIN {SUB_ACCOUNT_TABLE} sa ON li.gl_sub_account_id = sa.gl_sub_account_id
        JOIN {GL_ACCOUNT_TABLE} ga ON sa.gl_account_id = ga.gl_account_id
        JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE b.fiscal_year = {year} AND b.budget_status = 'Approved' AND lower(ga.account_type) = 'expenses'
        GROUP BY b.property_id
    ),
    forecast_rollup AS (
        SELECT b.property_id, SUM(bm.budget_amount) AS forecast_year_end
        FROM {BUDGET_TABLE} b
        JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        JOIN {SUB_ACCOUNT_TABLE} sa ON li.gl_sub_account_id = sa.gl_sub_account_id
        JOIN {GL_ACCOUNT_TABLE} ga ON sa.gl_account_id = ga.gl_account_id
        JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE b.fiscal_year = {year} AND b.budget_status = 'Approved' AND lower(ga.account_type) = 'expenses'
        GROUP BY b.property_id
    )
    SELECT p.property_id, p.property_name AS name, p.property_type AS kind,
        CONCAT(p.city, ', ', p.state) AS city,
        COALESCE(b.status, 'No budget') AS status, COALESCE(b.budgets, 0) AS budgets,
        '—' AS owner, COALESCE(b.approved_amount, 0) AS approved_amount,
        CASE WHEN COALESCE(b.status, 'No budget') = 'Approved'
             THEN COALESCE(b.approved_amount, 0) ELSE COALESCE(b.total_amount, 0) END AS amount,
        CASE WHEN COALESCE(b.approved_amount, 0) > 0
             THEN ROUND(COALESCE(a.actual_amount, 0) / b.approved_amount * 100, 1)
             ELSE NULL END AS utilization,
        COALESCE(f.forecast_year_end, 0) AS forecast_year_end,
        COALESCE(a.actual_amount, 0) AS actual_amount,
        CASE WHEN b.property_id IS NULL THEN 'No FY budget yet'
             ELSE CONCAT('Budget status: ', b.status) END AS detail
    FROM {PROPERTY_TABLE} p
    LEFT JOIN budget_rollup b ON p.property_id = b.property_id
    LEFT JOIN actual_rollup a ON p.property_id = a.property_id
    LEFT JOIN forecast_rollup f ON p.property_id = f.property_id
    WHERE p.fiscal_year = {year}
    ORDER BY p.property_name
    """
    rows = query_rows(query)
    for row in rows:
        row["amount"] = float(row.get("amount") or 0)
        row["approved_amount"] = float(row.get("approved_amount") or 0)
        row["utilization"] = float(row["utilization"]) if row.get("utilization") is not None else None
        row["budgets"] = int(row.get("budgets") or 0)
        row["status"] = row.get("status") or "No budget"
    return rows


def get_property_directory():
    """Read the shared property master; do not create a second properties table."""
    from services.gl_service import get_property_directory as get_gl_property_directory
    return get_gl_property_directory()


def get_property_kpis(fiscal_year=2026):
    year = int(fiscal_year)
    query = f"""
    WITH {_budget_rollup_cte(year)},
    b AS (SELECT SUM(approved_amount) AS approved_budget FROM budget_rollup),
    a AS (
        SELECT SUM(CASE WHEN bm.month_number < month(current_date()) THEN bm.budget_amount
                        WHEN bm.month_number = month(current_date())
                        THEN bm.budget_amount * dayofmonth(current_date()) /
                             dayofmonth(last_day(current_date()))
                        ELSE 0 END) AS actual_spend
        FROM {BUDGET_TABLE} b
        JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        JOIN {SUB_ACCOUNT_TABLE} sa ON li.gl_sub_account_id = sa.gl_sub_account_id
        JOIN {GL_ACCOUNT_TABLE} ga ON sa.gl_account_id = ga.gl_account_id
        JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE b.fiscal_year = {year} AND b.budget_status = 'Approved' AND lower(ga.account_type) = 'expenses'
    ),
    f AS (
        SELECT SUM(bm.budget_amount) AS forecast_year_end
        FROM {BUDGET_TABLE} b
        JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        JOIN {SUB_ACCOUNT_TABLE} sa ON li.gl_sub_account_id = sa.gl_sub_account_id
        JOIN {GL_ACCOUNT_TABLE} ga ON sa.gl_account_id = ga.gl_account_id
        JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE b.fiscal_year = {year} AND b.budget_status = 'Approved' AND lower(ga.account_type) = 'expenses'
    ),
    approvals AS (SELECT 0 AS pending_approvals),
    alerts AS (
        SELECT COUNT(DISTINCT f.property_id) AS open_alerts
        FROM {CATALOG_SCHEMA}.budget_forecasts f
        LEFT JOIN budget_rollup b ON f.property_id = b.property_id
        WHERE f.fiscal_year = {year}
          AND f.forecast_year_end > COALESCE(b.approved_amount, 0)
    )
    SELECT COALESCE(b.approved_budget, 0) AS approved_budget,
        COALESCE(a.actual_spend, 0) AS actual_spend,
        COALESCE(f.forecast_year_end, 0) AS forecast_year_end,
        COALESCE(approvals.pending_approvals, 0) AS pending_approvals,
        COALESCE(alerts.open_alerts, 0) AS open_alerts
    FROM b CROSS JOIN a CROSS JOIN f CROSS JOIN approvals CROSS JOIN alerts
    """
    rows = query_rows(query)
    result = rows[0] if rows else {}
    return {
        key: float(result.get(key) or 0) if key in ("approved_budget", "actual_spend", "forecast_year_end")
        else int(result.get(key) or 0)
        for key in ("approved_budget", "actual_spend", "forecast_year_end", "pending_approvals", "open_alerts")
    }


def get_property_budget_context(property_id, fiscal_year=2026):
    """Return property profile and budget history using the GL budget tables."""
    try:
        property_key = int(property_id)
        year = int(fiscal_year)
    except (TypeError, ValueError):
        return None
    property_rows = query_rows(
        f"SELECT * FROM {PROPERTY_TABLE} "
        f"WHERE property_id = {property_key} AND fiscal_year = {year} LIMIT 1"
    )
    if not property_rows:
        return None
    from services.budget_service import get_budget_planning_records
    budgets = [
        dict(row) for row in get_budget_planning_records(year - 1) + get_budget_planning_records(year)
        if int(row.get("property_id") or 0) == property_key
    ]
    approved_previous = sum(
        float(row.get("budget_amount") or 0) for row in budgets
        if int(row.get("fiscal_year") or 0) == year - 1
        and str(row.get("budget_status") or "").casefold() == "approved"
    )
    current_budgets = [row for row in budgets if int(row.get("fiscal_year") or 0) == year]
    return {
        "profile": property_rows[0],
        "approved_previous": approved_previous,
        "current_budgets": current_budgets,
        "budgets": budgets,
    }
