"""Actual spending accessors."""
from database.databricks_connection import query_rows

def get_actuals(fiscal_year=2026, property_id=None):
    where = [f"b.fiscal_year = {int(fiscal_year)}"]
    if property_id is not None:
        where.append(f"a.property_id = {int(property_id)}")
    query = f"""
        SELECT a.*, b.fiscal_year
        FROM budget_catalog.budget_schema.budget_actuals a
        INNER JOIN budget_catalog.budget_schema.budgets b ON a.budget_id = b.budget_id
        WHERE {" AND ".join(where)}
        ORDER BY a.period_start, a.property_id
    """
    return query_rows(query)
