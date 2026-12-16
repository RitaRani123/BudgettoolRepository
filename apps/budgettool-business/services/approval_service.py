"""Budget approval workflow accessors."""
from database.databricks_connection import query_rows

def get_approvals(fiscal_year=2026, approval_status=None):
    where = [f"b.fiscal_year = {int(fiscal_year)}"]
    if approval_status:
        safe_status = approval_status.replace("'", "''")
        where.append(f"a.approval_status = '{safe_status}'")
    query = f"""
        SELECT a.*, b.fiscal_year, b.budget_amount, b.owner_name
        FROM budget_catalog.budget_schema.budget_approvals a
        INNER JOIN budget_catalog.budget_schema.budgets b ON a.budget_id = b.budget_id
        WHERE {" AND ".join(where)}
        ORDER BY a.updated_date DESC
    """
    return query_rows(query)
