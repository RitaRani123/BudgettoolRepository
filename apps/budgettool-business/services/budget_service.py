"""Budget table accessors."""
from database.databricks_connection import query_rows
TABLE = "budget_catalog.budget_schema.budgets"

def get_budgets(fiscal_year=2026, property_id=None):
    where = [f"fiscal_year = {int(fiscal_year)}"]
    if property_id is not None:
        where.append(f"property_id = {int(property_id)}")
    return query_rows(f"SELECT * FROM {TABLE} WHERE " + " AND ".join(where) + " ORDER BY property_id, budget_id")


def create_budget(property_id, fiscal_year, amount, owner_name, currency="USD"):
    """Create a Draft budget and its initial year-end forecast in Unity Catalog."""
    from database.databricks_connection import get_connection

    if property_id is None or not str(property_id).strip():
        raise ValueError("Select a property.")
    if isinstance(fiscal_year, bool) or not str(fiscal_year).isdigit():
        raise ValueError("Enter a valid fiscal year.")
    fiscal_year = int(fiscal_year)
    if fiscal_year < 2000 or fiscal_year > 2100:
        raise ValueError("Fiscal year must be between 2000 and 2100.")
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        raise ValueError("Enter a valid budget amount.")
    if amount <= 0:
        raise ValueError("Budget amount must be greater than zero.")
    owner_name = str(owner_name or "").strip()
    if not owner_name or len(owner_name) > 120:
        raise ValueError("Enter a budget owner (up to 120 characters).")
    currency = str(currency or "USD").strip().upper()
    if currency != "USD":
        raise ValueError("Unsupported currency.")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT COALESCE(MAX(budget_id), 1000) + 1 FROM {TABLE}")
            budget_id = int(cursor.fetchone()[0])
            cursor.execute(
                "SELECT COUNT(*) FROM budget_catalog.budget_schema.properties "
                "WHERE property_id = ? AND fiscal_year = ?",
                [int(property_id), fiscal_year],
            )
            if int(cursor.fetchone()[0]) == 0:
                raise ValueError("The selected property does not exist for this fiscal year.")
            cursor.execute(
                f"INSERT INTO {TABLE} "
                "(budget_id, property_id, fiscal_year, budget_amount, budget_status, owner_name, currency) "
                "VALUES (?, ?, ?, ?, 'Draft', ?, ?)",
                [budget_id, int(property_id), fiscal_year, amount, owner_name, currency],
            )
            cursor.execute(
                "INSERT INTO budget_catalog.budget_schema.budget_forecasts "
                "(budget_id, property_id, fiscal_year, forecast_year_end, actuals_to_date, forecast_note) "
                "VALUES (?, ?, ?, ?, 0, 'Initial forecast created with new budget')",
                [budget_id, int(property_id), fiscal_year, amount],
            )
    return budget_id
