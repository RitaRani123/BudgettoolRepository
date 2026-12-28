"""Forecast accessors."""
from database.databricks_connection import query_rows

def get_forecasts(fiscal_year=2026, property_id=None):
    where = [f"f.fiscal_year = {int(fiscal_year)}"]
    if property_id is not None:
        where.append(f"f.property_id = {int(property_id)}")
    query = f"""
        SELECT f.*, b.budget_status, b.budget_amount, b.owner_name
        FROM budget_catalog.budget_schema.budget_forecasts f
        LEFT JOIN budget_catalog.budget_schema.budgets b ON f.budget_id = b.budget_id
        WHERE {" AND ".join(where)}
        ORDER BY f.property_id, f.budget_id
    """
    return query_rows(query)
