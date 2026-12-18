"""Create and retrieve budgets in Unity Catalog."""
from database.databricks_connection import query_rows

TABLE = "budget_catalog.budget_schema.budgets"
FORECAST_TABLE = "budget_catalog.budget_schema.budget_forecasts"
DETAIL_TABLE = "budget_catalog.budget_schema.budget_details"
EXPENSE_TABLE = "budget_catalog.budget_schema.budget_expense_lines"
REVENUE_TABLE = "budget_catalog.budget_schema.budget_revenue_lines"
APPROVAL_TABLE = "budget_catalog.budget_schema.budget_approvals"


def get_budgets(fiscal_year=2026, property_id=None):
    where = [f"fiscal_year = {int(fiscal_year)}"]
    if property_id is not None:
        where.append(f"property_id = {int(property_id)}")
    return query_rows(f"SELECT * FROM {TABLE} WHERE " + " AND ".join(where) + " ORDER BY property_id, budget_id")


def _ensure_budget_tables(cursor):
    """Create the NewBudget detail tables if the setup notebook has not created them yet."""
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {DETAIL_TABLE} (
            budget_id BIGINT, budget_name STRING, budget_function STRING,
            scenario STRING, budget_period STRING, assumptions STRING, notes STRING,
            cost_center STRING, tier STRING, property_type STRING,
            management_contract_ref STRING, owning_entity STRING,
            scope_period STRING, business_unit STRING, scope_property STRING,
            created_at TIMESTAMP
        ) USING DELTA
    """)
    for table in (EXPENSE_TABLE, REVENUE_TABLE):
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {table} (
                budget_id BIGINT, property_id BIGINT, line_number INT,
                category STRING, description STRING, quantity DOUBLE,
                unit_cost DOUBLE, amount DOUBLE, phasing STRING,
                currency STRING, created_at TIMESTAMP
            ) USING DELTA
        """)


def _clean_lines(lines, label):
    cleaned = []
    for number, line in enumerate(lines or [], start=1):
        category = str(line.get("category") or "").strip()
        description = str(line.get("description") or "").strip()
        try:
            quantity = float(line.get("quantity") or 0)
            unit_cost = float(line.get("unit_cost") or 0)
            amount = float(line.get("amount") or 0)
        except (TypeError, ValueError):
            raise ValueError(f"{label} line {number} contains an invalid number.")
        if not category and not description and not amount and not unit_cost:
            continue
        if not category:
            raise ValueError(f"Select a category for {label.lower()} line {number}.")
        if quantity < 0 or unit_cost < 0 or amount < 0:
            raise ValueError(f"{label} line {number} cannot contain negative values.")
        if amount <= 0:
            raise ValueError(f"Enter an amount or quantity and unit cost for {label.lower()} line {number}.")
        cleaned.append({
            "category": category, "description": description,
            "quantity": quantity, "unit_cost": unit_cost, "amount": amount,
            "phasing": str(line.get("phasing") or "Even"),
        })
    return cleaned


def save_budget(
    property_id, fiscal_year, owner_name, budget_name, amount,
    status="Draft", currency="USD", budget_function=None, scenario="Base",
    budget_period="Annual", assumptions=None, notes=None, cost_center=None,
    tier=None, property_type=None, management_contract_ref=None,
    owning_entity=None, scope_period="Full year", business_unit="All business units",
    scope_property="ALL", expense_lines=None, revenue_lines=None,
):
    """Persist the budget header, metadata, line items, forecast and submission record."""
    from database.databricks_connection import get_connection

    if property_id is None or not str(property_id).strip():
        raise ValueError("Select a property before saving.")
    if isinstance(fiscal_year, bool) or not str(fiscal_year).isdigit():
        raise ValueError("Select a valid fiscal year.")
    fiscal_year = int(fiscal_year)
    if fiscal_year < 2000 or fiscal_year > 2100:
        raise ValueError("Fiscal year must be between 2000 and 2100.")
    owner_name = str(owner_name or "").strip()
    if not owner_name or len(owner_name) > 120:
        raise ValueError("Select a budget owner.")
    budget_name = str(budget_name or "").strip()
    if not budget_name:
        raise ValueError("Enter a budget name.")
    if not budget_function:
        raise ValueError("Select a property / function.")
    if status not in ("Draft", "In review"):
        raise ValueError("Unsupported budget status.")
    currency = str(currency or "USD").strip().upper()
    if currency != "USD":
        raise ValueError("Unsupported currency.")

    expenses = _clean_lines(expense_lines, "Expense")
    revenues = _clean_lines(revenue_lines, "Revenue")
    expense_total = round(sum(line["amount"] for line in expenses), 2)
    revenue_total = round(sum(line["amount"] for line in revenues), 2)
    if expense_total <= 0:
        raise ValueError("Add at least one expense line with an amount before saving.")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            _ensure_budget_tables(cursor)
            cursor.execute(
                f"SELECT COUNT(*) FROM budget_catalog.budget_schema.properties "
                "WHERE property_id = ? AND fiscal_year = ?",
                [int(property_id), fiscal_year],
            )
            if int(cursor.fetchone()[0]) == 0:
                raise ValueError("The selected property does not exist for this fiscal year.")
            cursor.execute(f"SELECT COALESCE(MAX(budget_id), 1000) + 1 FROM {TABLE}")
            budget_id = int(cursor.fetchone()[0])
            cursor.execute(
                f"INSERT INTO {TABLE} "
                "(budget_id, property_id, fiscal_year, budget_amount, budget_status, owner_name, currency) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [budget_id, int(property_id), fiscal_year, expense_total, status, owner_name, currency],
            )
            cursor.execute(
                f"INSERT INTO {DETAIL_TABLE} "
                "(budget_id, budget_name, budget_function, scenario, budget_period, assumptions, notes, "
                "cost_center, tier, property_type, management_contract_ref, owning_entity, scope_period, "
                "business_unit, scope_property, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp())",
                [budget_id, budget_name, budget_function, scenario, budget_period, assumptions, notes,
                 cost_center, tier, property_type, management_contract_ref, owning_entity,
                 scope_period, business_unit, str(scope_property or "ALL")],
            )
            for table, lines in ((EXPENSE_TABLE, expenses), (REVENUE_TABLE, revenues)):
                for line_number, line in enumerate(lines, start=1):
                    cursor.execute(
                        f"INSERT INTO {table} "
                        "(budget_id, property_id, line_number, category, description, quantity, unit_cost, "
                        "amount, phasing, currency, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp())",
                        [budget_id, int(property_id), line_number, line["category"], line["description"],
                         line["quantity"], line["unit_cost"], line["amount"], line["phasing"], currency],
                    )
            cursor.execute(
                f"INSERT INTO {FORECAST_TABLE} "
                "(budget_id, property_id, fiscal_year, forecast_year_end, actuals_to_date, forecast_note) "
                "VALUES (?, ?, ?, ?, 0, ?)",
                [budget_id, int(property_id), fiscal_year, expense_total,
                 "Initial forecast created with new budget"],
            )
            if status == "In review":
                cursor.execute(f"SELECT COALESCE(MAX(approval_id), 0) + 1 FROM {APPROVAL_TABLE}")
                approval_id = int(cursor.fetchone()[0])
                cursor.execute(
                    f"INSERT INTO {APPROVAL_TABLE} "
                    "(approval_id, budget_id, property_id, approval_status, approver_name, comments, updated_date) "
                    "VALUES (?, ?, ?, 'In review', 'Controller', 'Submitted from NewBudget', current_date())",
                    [approval_id, budget_id, int(property_id)],
                )
    return budget_id


# Backward-compatible basic creation helper for any older callers.
def create_budget(property_id, fiscal_year, amount, owner_name, currency="USD"):
    return save_budget(
        property_id=property_id, fiscal_year=fiscal_year, amount=amount,
        owner_name=owner_name, budget_name="Budget", budget_function="Property operations",
        expense_lines=[{"category": "Other", "description": "Budget total",
                        "quantity": 1, "unit_cost": amount, "amount": amount}],
        currency=currency,
    )
