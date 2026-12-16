"""Budget table accessors."""
from database.databricks_connection import query_rows
TABLE = "budget_catalog.budget_schema.budgets"

def get_budgets(fiscal_year=2026, property_id=None):
    where = [f"fiscal_year = {int(fiscal_year)}"]
    if property_id is not None:
        where.append(f"property_id = {int(property_id)}")
    return query_rows(f"SELECT * FROM {TABLE} WHERE " + " AND ".join(where) + " ORDER BY property_id, budget_id")
