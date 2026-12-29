"""Approval accessors.

Approval status is stored on budget_catalog.budget.budgets; there is no
separate shared approval table in the requested schema design.
"""
from database.databricks_connection import query_rows

BUDGET_TABLE = "budget_catalog.budget.budgets"


def get_approvals(fiscal_year=2026, approval_status=None):
    where = [f"fiscal_year = {int(fiscal_year)}"]
    if approval_status:
        safe_status = str(approval_status).replace("'", "''")
        where.append(f"budget_status = '{safe_status}'")
    return query_rows(f"""
        SELECT budget_id, property_id, fiscal_year, budget_name, budget_status
        FROM {BUDGET_TABLE}
        WHERE {" AND ".join(where)}
        ORDER BY budget_id DESC
    """)
