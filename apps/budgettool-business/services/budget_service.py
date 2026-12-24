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


def _table_available(table_name):
    """Return False for an absent optional table; preserve real connection errors elsewhere."""
    try:
        query_rows(f"SELECT * FROM {table_name} LIMIT 0")
        return True
    except Exception:
        return False


def get_budget_planning_records(fiscal_year=2026):
    """Return budget headers with optional detail/line-item enrichment.

    The core demo notebook creates properties, budgets, actuals, forecasts,
    approvals and users. New Budget detail/line tables are provisioned by a
    separate notebook, so Budget Planning must remain usable before that
    optional setup has been run.
    """
    details_available = _table_available(DETAIL_TABLE)
    expenses_available = _table_available(EXPENSE_TABLE)
    revenues_available = _table_available(REVENUE_TABLE)

    if details_available:
        detail_columns = (
            "d.budget_name, d.budget_function, d.scenario, d.budget_period, "
            "d.business_unit, d.created_at"
        )
        detail_join = f"LEFT JOIN {DETAIL_TABLE} d ON b.budget_id = d.budget_id"
        scenario_expr = "COALESCE(d.scenario, 'Base')"
        period_expr = "COALESCE(d.budget_period, 'Full year')"
        business_unit_expr = "d.business_unit"
        name_expr = "d.budget_name"
        function_expr = "d.budget_function"
        created_expr = "d.created_at"
    else:
        detail_columns = (
            "CAST(NULL AS STRING) AS budget_name, "
            "CAST(NULL AS STRING) AS budget_function, "
            "CAST(NULL AS STRING) AS scenario, "
            "CAST(NULL AS STRING) AS budget_period, "
            "CAST(NULL AS STRING) AS business_unit, "
            "CAST(NULL AS TIMESTAMP) AS created_at"
        )
        detail_join = ""
        scenario_expr = "'Base'"
        period_expr = "'Full year'"
        business_unit_expr = "p.property_type"
        name_expr = "CAST(NULL AS STRING)"
        function_expr = "CAST(NULL AS STRING)"
        created_expr = "CAST(NULL AS TIMESTAMP)"

    if expenses_available:
        expenditure_join = (
            f"LEFT JOIN (SELECT budget_id, SUM(amount) AS expenditure "
            f"FROM {EXPENSE_TABLE} GROUP BY budget_id) e ON e.budget_id = b.budget_id"
        )
        expenditure_expr = "COALESCE(e.expenditure, 0)"
    else:
        # Actuals are part of the core schema and provide a meaningful fallback.
        expenditure_join = (
            "LEFT JOIN (SELECT budget_id, SUM(actual_amount) AS expenditure "
            "FROM budget_catalog.budget_schema.budget_actuals GROUP BY budget_id) e "
            "ON e.budget_id = b.budget_id"
        )
        expenditure_expr = "COALESCE(e.expenditure, 0)"

    if revenues_available:
        revenue_join = (
            f"LEFT JOIN (SELECT budget_id, SUM(amount) AS revenue "
            f"FROM {REVENUE_TABLE} GROUP BY budget_id) r ON r.budget_id = b.budget_id"
        )
        revenue_expr = "COALESCE(r.revenue, 0)"
    else:
        revenue_join = ""
        revenue_expr = "CAST(0 AS DOUBLE)"

    if details_available:
        updated_expr = "d.created_at"
    else:
        updated_expr = (
            "(SELECT MAX(a.updated_date) FROM budget_catalog.budget_schema.budget_approvals a "
            "WHERE a.budget_id = b.budget_id)"
        )

    query = (
        "SELECT b.budget_id, b.property_id, b.fiscal_year, b.budget_amount, "
        "b.budget_status, b.owner_name, b.currency, "
        "p.property_name, p.property_type, p.city, "
        + detail_columns + ", "
        + expenditure_expr + " AS expenditure, "
        + revenue_expr + " AS revenue, "
        + updated_expr + " AS updated_at "
        "FROM budget_catalog.budget_schema.budgets b "
        "LEFT JOIN budget_catalog.budget_schema.properties p "
        "ON b.property_id = p.property_id AND b.fiscal_year = p.fiscal_year "
        + detail_join + " "
        + expenditure_join + " "
        + revenue_join + " "
        + "WHERE b.fiscal_year = " + str(int(fiscal_year))
        + " ORDER BY b.budget_id DESC"
    )
    rows = query_rows(query)
    result = []
    for row in rows:
        record = dict(row)
        record["budget_name"] = record.get("budget_name") or (
            (record.get("property_name") or "Property")
            + " – FY" + str(record.get("fiscal_year") or fiscal_year)
            + " Operating Budget"
        )
        record["practice"] = record.get("budget_function") or "Property operations"
        record["property_function_label"] = record.get("property_name") or record.get("budget_function") or "—"
        record["delivery_centre"] = (
            (record.get("city") or "—") + " Delivery Centre" if record.get("city") else "—"
        )
        record["scenario"] = record.get("scenario") or "Base"
        record["budget_period"] = record.get("budget_period") or "Full year"
        record["business_unit"] = record.get("business_unit") or record.get("property_type") or "All business units"
        record["version"] = "v1"
        record["created_by"] = record.get("owner_name") or "—"
        record["modified_by"] = record.get("owner_name") or "—"
        record["locked"] = "—"
        record["budget_id_label"] = "BUD-" + str(record.get("budget_id") or "")
        property_path = "/property/" + str(record.get("property_id") or "")
        product_name = str(record.get("property_type") or "Property")
        if product_name.casefold() == "office":
            product_name = "Property"
        product_query = product_name.replace(" ", "%20")
        record["actions"] = (
            "[◉](" + property_path + ") "
            "[▥](/executive-summary) "
            "[⇄](/alerts?product=" + product_query + ") "
            "[＋](/new-budget)"
        )
        record["budget_amount"] = float(record.get("budget_amount") or 0)
        record["expenditure"] = float(record.get("expenditure") or 0)
        record["revenue"] = float(record.get("revenue") or 0)
        updated_value = record.get("updated_at")
        if updated_value:
            try:
                record["updated"] = updated_value.strftime("%b %d, %Y")
            except AttributeError:
                record["updated"] = str(updated_value)[:10]
        else:
            record["updated"] = "—"
        result.append(record)
    return result

def _clean_lines(lines, label, allow_incomplete=False):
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
        if not category and not allow_incomplete:
            raise ValueError(f"Select a category for {label.lower()} line {number}.")
        if quantity < 0 or unit_cost < 0 or amount < 0:
            raise ValueError(f"{label} line {number} cannot contain negative values.")
        if amount <= 0 and not allow_incomplete:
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

    allow_incomplete = status == "Draft"
    expenses = _clean_lines(expense_lines, "Expense", allow_incomplete=allow_incomplete)
    revenues = _clean_lines(revenue_lines, "Revenue", allow_incomplete=allow_incomplete)
    expense_total = round(sum(line["amount"] for line in expenses), 2)
    if not allow_incomplete and expense_total <= 0:
        raise ValueError("Add at least one expense line with an amount before submitting.")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            # Validate every table needed for this multi-table write before the
            # first INSERT. This avoids leaving an orphan budget header when an
            # optional New Budget table has not yet been provisioned.
            required_write_tables = (
                DETAIL_TABLE, EXPENSE_TABLE, REVENUE_TABLE,
                FORECAST_TABLE, APPROVAL_TABLE,
            )
            for required_table in required_write_tables:
                try:
                    cursor.execute(f"SELECT * FROM {required_table} LIMIT 0")
                except Exception as exc:
                    raise ValueError(
                        "New Budget cannot be saved because a required Unity Catalog "
                        "table is missing or inaccessible: " + required_table
                        + ". Run notebooks/02_create_new_budget_tables.py and grant "
                        "the Databricks App service principal USE CATALOG, USE SCHEMA, "
                        "SELECT and MODIFY permissions on budget_catalog.budget_schema."
                    ) from exc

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




def get_approved_property_budget(property_id, fiscal_year):
    """Load the latest approved budget header, details and saved line items for one property/year."""
    if property_id in (None, ""):
        return None
    rows = query_rows(
        f"SELECT * FROM {TABLE} WHERE property_id = {int(property_id)} "
        f"AND fiscal_year = {int(fiscal_year)} AND lower(budget_status) = 'approved' "
        "ORDER BY budget_id DESC LIMIT 1"
    )
    if not rows:
        return None
    budget = dict(rows[0])
    budget_id = int(budget["budget_id"])
    details_rows = query_rows(
        f"SELECT * FROM {DETAIL_TABLE} WHERE budget_id = {budget_id} LIMIT 1"
    ) if _table_available(DETAIL_TABLE) else []
    expenses = [dict(row) for row in query_rows(
        f"SELECT category, description, quantity, unit_cost, amount, phasing "
        f"FROM {EXPENSE_TABLE} WHERE budget_id = {budget_id} ORDER BY line_number"
    )] if _table_available(EXPENSE_TABLE) else []
    revenues = [dict(row) for row in query_rows(
        f"SELECT category, description, quantity, unit_cost, amount, phasing "
        f"FROM {REVENUE_TABLE} WHERE budget_id = {budget_id} ORDER BY line_number"
    )] if _table_available(REVENUE_TABLE) else []
    return {"budget": budget, "details": dict(details_rows[0]) if details_rows else {},
            "expenses": expenses, "revenues": revenues}

def get_previous_property_budget_assistant(property_id, fiscal_year):
    """Load only the selected property's most recent approved prior-year budget and lines."""
    if property_id is None or str(property_id).strip() == "":
        return None
    previous_year = int(fiscal_year) - 1
    rows = query_rows(
        f"SELECT budget_id, budget_amount, currency, budget_status FROM {TABLE} "
        f"WHERE property_id = {int(property_id)} AND fiscal_year = {previous_year} "
        "AND lower(budget_status) = 'approved' ORDER BY budget_id DESC LIMIT 1"
    )
    if not rows:
        return {"fiscal_year": previous_year, "budget": None, "expenses": [], "revenues": []}
    budget = dict(rows[0])
    budget_id = int(budget.get("budget_id"))
    expenses = [dict(row) for row in query_rows(f"SELECT category, description, quantity, unit_cost, amount, phasing FROM {EXPENSE_TABLE} WHERE budget_id = {budget_id} ORDER BY line_number")] if _table_available(EXPENSE_TABLE) else []
    revenues = [dict(row) for row in query_rows(f"SELECT category, description, quantity, unit_cost, amount, phasing FROM {REVENUE_TABLE} WHERE budget_id = {budget_id} ORDER BY line_number")] if _table_available(REVENUE_TABLE) else []
    return {"fiscal_year": previous_year, "budget": budget, "expenses": expenses, "revenues": revenues}


def get_draft_property_budget(property_id, fiscal_year):
    """Load the latest saved draft and its detail and line items for editing."""
    if property_id in (None, ""):
        return None
    rows = query_rows(
        f"SELECT * FROM {TABLE} WHERE property_id = {int(property_id)} "
        f"AND fiscal_year = {int(fiscal_year)} AND lower(budget_status) = 'draft' "
        "ORDER BY budget_id DESC LIMIT 1"
    )
    if not rows:
        return None
    budget = dict(rows[0])
    budget_id = int(budget["budget_id"])
    details_rows = query_rows(f"SELECT * FROM {DETAIL_TABLE} WHERE budget_id = {budget_id} LIMIT 1") if _table_available(DETAIL_TABLE) else []
    expenses = [dict(row) for row in query_rows(f"SELECT category, description, quantity, unit_cost, amount, phasing FROM {EXPENSE_TABLE} WHERE budget_id = {budget_id} ORDER BY line_number")] if _table_available(EXPENSE_TABLE) else []
    revenues = [dict(row) for row in query_rows(f"SELECT category, description, quantity, unit_cost, amount, phasing FROM {REVENUE_TABLE} WHERE budget_id = {budget_id} ORDER BY line_number")] if _table_available(REVENUE_TABLE) else []
    return {"budget": budget, "details": dict(details_rows[0]) if details_rows else {}, "expenses": expenses, "revenues": revenues}
