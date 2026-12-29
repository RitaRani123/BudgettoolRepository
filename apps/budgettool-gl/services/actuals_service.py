"""Year-to-date actual proxy calculated from approved GL monthly allocations.

The current GL model stores budget allocations, not posted transaction actuals.
This service therefore returns the approved budget amount elapsed from January 1
through today, prorating the current month by elapsed calendar days.
"""
from database.databricks_connection import query_rows

BUDGET_TABLE = "budget_catalog.budget.budgets"
LINE_TABLE = "budget_catalog.budget.budget_line_items"
MONTH_TABLE = "budget_catalog.budget.budget_months"


def get_actuals(fiscal_year=2026, property_id=None):
    where = [f"b.fiscal_year = {int(fiscal_year)}", "b.budget_status = 'Approved'"]
    if property_id not in (None, ""):
        where.append(f"b.property_id = {int(property_id)}")
    return query_rows(f"""
        SELECT b.property_id, b.budget_id, b.fiscal_year,
               bm.month_number, bm.month_name,
               SUM(CASE
                   WHEN bm.month_number < month(current_date()) THEN bm.budget_amount
                   WHEN bm.month_number = month(current_date())
                   THEN bm.budget_amount * dayofmonth(current_date()) /
                        dayofmonth(last_day(current_date()))
                   ELSE 0 END) AS actual_amount
        FROM {BUDGET_TABLE} b
        JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE {" AND ".join(where)}
          AND bm.month_number <= month(current_date())
        GROUP BY b.property_id, b.budget_id, b.fiscal_year,
                 bm.month_number, bm.month_name
        ORDER BY b.property_id, bm.month_number
    """)
