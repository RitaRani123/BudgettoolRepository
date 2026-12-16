"""Unity Catalog read services for the property dashboard."""
from database.databricks_connection import query_rows

CATALOG_SCHEMA = "budget_catalog.budget_schema"
STATUSES = ["Approved", "In review", "Draft", "Rejected", "No budget"]

def get_properties(fiscal_year=2026):
    query = f"""
    WITH budget_rollup AS (
        SELECT property_id, COUNT(DISTINCT budget_id) AS budgets,
            SUM(CASE WHEN budget_status = 'Approved' THEN budget_amount ELSE 0 END) AS approved_amount,
            SUM(budget_amount) AS total_amount, MAX_BY(owner_name, budget_id) AS owner,
            CASE
                WHEN MAX(CASE WHEN budget_status = 'In review' THEN 1 ELSE 0 END) = 1 THEN 'In review'
                WHEN MAX(CASE WHEN budget_status = 'Draft' THEN 1 ELSE 0 END) = 1 THEN 'Draft'
                WHEN MAX(CASE WHEN budget_status = 'Rejected' THEN 1 ELSE 0 END) = 1 THEN 'Rejected'
                WHEN MAX(CASE WHEN budget_status = 'Approved' THEN 1 ELSE 0 END) = 1 THEN 'Approved'
                ELSE 'No budget' END AS status
        FROM {CATALOG_SCHEMA}.budgets
        WHERE fiscal_year = {int(fiscal_year)}
        GROUP BY property_id
    ),
    actual_rollup AS (
        SELECT x.property_id, SUM(x.actual_amount) AS actual_amount
        FROM {CATALOG_SCHEMA}.budget_actuals x
        INNER JOIN {CATALOG_SCHEMA}.budgets b ON x.budget_id = b.budget_id
        WHERE b.fiscal_year = {int(fiscal_year)}
        GROUP BY x.property_id
    ),
    forecast_rollup AS (
        SELECT property_id, SUM(forecast_year_end) AS forecast_year_end
        FROM {CATALOG_SCHEMA}.budget_forecasts
        WHERE fiscal_year = {int(fiscal_year)} GROUP BY property_id
    ),
    approval_latest AS (
        SELECT property_id, MAX_BY(comments, updated_date) AS comments
        FROM {CATALOG_SCHEMA}.budget_approvals GROUP BY property_id
    )
    SELECT p.property_id, p.property_name AS name, p.property_type AS kind,
        CONCAT(p.city, ', ', p.state) AS city,
        COALESCE(b.status, 'No budget') AS status, COALESCE(b.budgets, 0) AS budgets,
        COALESCE(b.owner, '—') AS owner,
        CASE WHEN COALESCE(b.status, 'No budget') = 'Approved'
             THEN COALESCE(b.approved_amount, 0) ELSE COALESCE(b.total_amount, 0) END AS amount,
        CASE WHEN COALESCE(b.approved_amount, 0) > 0
             THEN ROUND(COALESCE(a.actual_amount, 0) / b.approved_amount * 100, 1)
             ELSE NULL END AS utilization,
        COALESCE(f.forecast_year_end, 0) AS forecast_year_end,
        COALESCE(a.actual_amount, 0) AS actual_amount,
        COALESCE(al.comments, CASE WHEN b.property_id IS NULL THEN 'No FY budget yet'
             ELSE CONCAT('Budget status: ', b.status) END) AS detail
    FROM {CATALOG_SCHEMA}.properties p
    LEFT JOIN budget_rollup b ON p.property_id = b.property_id
    LEFT JOIN actual_rollup a ON p.property_id = a.property_id
    LEFT JOIN forecast_rollup f ON p.property_id = f.property_id
    LEFT JOIN approval_latest al ON p.property_id = al.property_id
    WHERE p.fiscal_year = {int(fiscal_year)}
    ORDER BY p.property_name
    """
    rows = query_rows(query)
    for row in rows:
        row["amount"] = float(row.get("amount") or 0)
        row["utilization"] = float(row["utilization"]) if row.get("utilization") is not None else None
        row["budgets"] = int(row.get("budgets") or 0)
        row["status"] = row.get("status") or "No budget"
    return rows

def get_property_kpis(fiscal_year=2026):
    query = f"""
    WITH b AS (
        SELECT SUM(CASE WHEN budget_status = 'Approved' THEN budget_amount ELSE 0 END) AS approved_budget,
            COUNT(DISTINCT CASE WHEN budget_status = 'In review' THEN budget_id END) AS pending_approvals
        FROM {CATALOG_SCHEMA}.budgets WHERE fiscal_year = {int(fiscal_year)}
    ),
    a AS (
        SELECT SUM(x.actual_amount) AS actual_spend
        FROM {CATALOG_SCHEMA}.budget_actuals x
        INNER JOIN {CATALOG_SCHEMA}.budgets y ON x.budget_id = y.budget_id
        WHERE y.fiscal_year = {int(fiscal_year)} AND y.budget_status = 'Approved'
    ),
    f AS (
        SELECT SUM(forecast_year_end) AS forecast_year_end
        FROM {CATALOG_SCHEMA}.budget_forecasts
        WHERE fiscal_year = {int(fiscal_year)}
          AND budget_id IN (SELECT budget_id FROM {CATALOG_SCHEMA}.budgets
             WHERE fiscal_year = {int(fiscal_year)} AND budget_status = 'Approved')
    )
    SELECT COALESCE(b.approved_budget, 0) AS approved_budget,
        COALESCE(a.actual_spend, 0) AS actual_spend,
        COALESCE(f.forecast_year_end, 0) AS forecast_year_end,
        COALESCE(b.pending_approvals, 0) AS pending_approvals,
        COALESCE(approvals.pending_approvals, 0) AS pending_approvals,
        (SELECT COUNT(DISTINCT x.budget_id)
         FROM {CATALOG_SCHEMA}.budget_forecasts x
         INNER JOIN {CATALOG_SCHEMA}.budgets y ON x.budget_id = y.budget_id
         WHERE x.fiscal_year = {int(fiscal_year)}
           AND y.fiscal_year = {int(fiscal_year)}
           AND y.budget_status = 'Approved'
           AND x.forecast_year_end > y.budget_amount) AS open_alerts
    FROM b CROSS JOIN a CROSS JOIN f CROSS JOIN approvals
    """
    rows = query_rows(query)
    result = rows[0] if rows else {}
    return {
        key: float(result.get(key) or 0) if key in ("approved_budget", "actual_spend", "forecast_year_end")
        else int(result.get(key) or 0)
        for key in ("approved_budget", "actual_spend", "forecast_year_end", "pending_approvals", "open_alerts")
    }
