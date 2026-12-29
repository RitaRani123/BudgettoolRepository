"""Forecast accessor derived from approved GL monthly budget allocations."""
from database.databricks_connection import query_rows

BUDGET_TABLE = "budget_catalog.budget.budgets"
LINE_TABLE = "budget_catalog.budget.budget_line_items"
MONTH_TABLE = "budget_catalog.budget.budget_months"


def get_forecasts(fiscal_year=2026, property_id=None):
    where = [f"b.fiscal_year = {int(fiscal_year)}", "b.budget_status = 'Approved'"]
    if property_id not in (None, ""):
        where.append(f"b.property_id = {int(property_id)}")
    return query_rows(f"""
        SELECT b.property_id, b.budget_id, b.fiscal_year,
               SUM(bm.budget_amount) AS forecast_year_end
        FROM {BUDGET_TABLE} b
        JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE {" AND ".join(where)}
        GROUP BY b.property_id, b.budget_id, b.fiscal_year
        ORDER BY b.property_id, b.budget_id
    """)
