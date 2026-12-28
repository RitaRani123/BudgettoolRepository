"""Budget persistence and retrieval for the BudgetTool GL schema.

Budget headers, line items and monthly allocations are stored exclusively in
budget_catalog.budget_gl_schema. The shared property master remains in
budget_catalog.budget_schema.properties.
"""
from database.databricks_connection import query_rows, get_connection

GL_SCHEMA = "budget_catalog.budget_gl_schema"
PROPERTY_TABLE = "budget_catalog.budget_schema.properties"
TABLE = f"{GL_SCHEMA}.budgets"
LINE_TABLE = f"{GL_SCHEMA}.budget_line_items"
MONTH_TABLE = f"{GL_SCHEMA}.budget_months"
GL_ACCOUNT_TABLE = f"{GL_SCHEMA}.gl_accounts"
SUB_ACCOUNT_TABLE = f"{GL_SCHEMA}.gl_sub_accounts"
COA_TABLE = f"{GL_SCHEMA}.chart_of_accounts"


def _next_id(cursor, table, column, floor=0):
    cursor.execute(f"SELECT COALESCE(MAX({column}), ?) + 1 FROM {table}", [floor])
    return int(cursor.fetchone()[0])


def _table_available(table_name):
    try:
        query_rows(f"SELECT * FROM {table_name} LIMIT 0")
        return True
    except Exception:
        return False


def get_budgets(fiscal_year=2026, property_id=None):
    """Return GL budget headers, optionally filtered by property."""
    where = [f"b.fiscal_year = {int(fiscal_year)}"]
    if property_id not in (None, ""):
        where.append(f"b.property_id = {int(property_id)}")
    return query_rows(
        f"SELECT b.*, p.property_name, p.property_type, p.city "
        f"FROM {TABLE} b LEFT JOIN {PROPERTY_TABLE} p "
        "ON b.property_id = p.property_id "
        "WHERE " + " AND ".join(where) +
        " ORDER BY b.property_id, b.budget_id"
    )


def _budget_line_rows(budget_id):
    """Load line items with their GL account, subaccount and COA labels."""
    return query_rows(f"""
        SELECT li.budget_line_item_id, li.budget_id,
               li.gl_sub_account_id, li.chart_of_accounts_id,
               li.line_description, li.is_active,
               sa.gl_account_id, sa.sub_account_code, sa.sub_account_name,
               ga.gl_account_number, ga.account_name, ga.account_type,
               coa.chart_code, coa.chart_name,
               COALESCE(SUM(bm.budget_amount), 0) AS amount
        FROM {LINE_TABLE} li
        LEFT JOIN {SUB_ACCOUNT_TABLE} sa
          ON li.gl_sub_account_id = sa.gl_sub_account_id
        LEFT JOIN {GL_ACCOUNT_TABLE} ga
          ON sa.gl_account_id = ga.gl_account_id
        LEFT JOIN {COA_TABLE} coa
          ON li.chart_of_accounts_id = coa.chart_of_accounts_id
        LEFT JOIN {MONTH_TABLE} bm
          ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE li.budget_id = {int(budget_id)} AND li.is_active = true
        GROUP BY li.budget_line_item_id, li.budget_id,
                 li.gl_sub_account_id, li.chart_of_accounts_id,
                 li.line_description, li.is_active,
                 sa.gl_account_id, sa.sub_account_code, sa.sub_account_name,
                 ga.gl_account_number, ga.account_name, ga.account_type,
                 coa.chart_code, coa.chart_name
        ORDER BY li.budget_line_item_id
    """)


def _lines_by_type(budget_id, account_type):
    rows = _budget_line_rows(budget_id)
    result = []
    for row in rows:
        record = dict(row)
        if str(record.get("account_type") or "").lower() != account_type.lower():
            continue
        record["category"] = record.get("account_name") or record.get("gl_account_number") or ""
        record["description"] = record.get("line_description") or ""
        record["quantity"] = 1
        record["unit_cost"] = float(record.get("amount") or 0)
        record["amount"] = float(record.get("amount") or 0)
        record["phasing"] = "Monthly"
        result.append(record)
    return result


def get_budget_planning_records(fiscal_year=2026):
    """Return budget planning rows aggregated from GL monthly allocations."""
    rows = query_rows(f"""
        SELECT b.budget_id, b.property_id, b.fiscal_year, b.budget_status,
               b.budget_name, p.property_name, p.property_type, p.city,
               COALESCE(SUM(CASE WHEN lower(ga.account_type) = 'expenses'
                                 THEN bm.budget_amount ELSE 0 END), 0) AS expenditure,
               COALESCE(SUM(CASE WHEN lower(ga.account_type) = 'revenue'
                                 THEN bm.budget_amount ELSE 0 END), 0) AS revenue
        FROM {TABLE} b
        LEFT JOIN {PROPERTY_TABLE} p ON b.property_id = p.property_id
        LEFT JOIN {LINE_TABLE} li ON b.budget_id = li.budget_id AND li.is_active = true
        LEFT JOIN {SUB_ACCOUNT_TABLE} sa ON li.gl_sub_account_id = sa.gl_sub_account_id
        LEFT JOIN {GL_ACCOUNT_TABLE} ga ON sa.gl_account_id = ga.gl_account_id
        LEFT JOIN {MONTH_TABLE} bm ON li.budget_line_item_id = bm.budget_line_item_id
        WHERE b.fiscal_year = {int(fiscal_year)}
        GROUP BY b.budget_id, b.property_id, b.fiscal_year, b.budget_status,
                 b.budget_name, p.property_name, p.property_type, p.city
        ORDER BY b.budget_id DESC
    """)
    result = []
    for row in rows:
        record = dict(row)
        record["budget_amount"] = float(record.get("expenditure") or 0)
        record["owner_name"] = "—"
        record["currency"] = "USD"
        record["budget_name"] = record.get("budget_name") or (
            f"{record.get('property_name') or 'Property'} – FY{record.get('fiscal_year')} Operating Budget"
        )
        record["budget_function"] = "Property operations"
        record["scenario"] = "Base"
        record["budget_period"] = "Full year"
        record["business_unit"] = record.get("property_type") or "All business units"
        record["practice"] = record["budget_function"]
        record["property_function_label"] = record.get("property_name") or "—"
        record["delivery_centre"] = (
            f"{record.get('city')} Delivery Centre" if record.get("city") else "—"
        )
        record["version"] = "v1"
        record["created_by"] = "—"
        record["modified_by"] = "—"
        record["locked"] = "—"
        record["budget_id_label"] = "BUD-" + str(record.get("budget_id") or "")
        record["updated"] = "—"
        record["actions"] = ""
        result.append(record)
    return result


def _clean_gl_lines(lines, label, allow_incomplete=False):
    cleaned = []
    for number, line in enumerate(lines or [], start=1):
        description = str(line.get("description") or line.get("line_description") or "").strip()
        ids = (line.get("gl_account_id"), line.get("gl_sub_account_id"),
               line.get("chart_of_accounts_id"))
        amount_raw = line.get("amount")
        if all(value in (None, "") for value in (*ids, description, amount_raw)):
            continue
        if any(value in (None, "") for value in ids):
            if allow_incomplete:
                continue
            raise ValueError(f"Select a GL account, subaccount and Chart of Accounts for {label.lower()} line {number}.")
        try:
            gl_account_id, sub_id, coa_id = (int(value) for value in ids)
            amount = round(float(amount_raw or 0), 2)
        except (TypeError, ValueError):
            raise ValueError(f"{label} line {number} contains an invalid ID or amount.")
        if amount < 0:
            raise ValueError(f"{label} line {number} cannot contain a negative amount.")
        if amount <= 0 and not allow_incomplete:
            raise ValueError(f"Enter an amount for {label.lower()} line {number}.")
        cleaned.append({
            "gl_account_id": gl_account_id,
            "gl_sub_account_id": sub_id,
            "chart_of_accounts_id": coa_id,
            "description": description,
            "amount": amount,
            "phasing": str(line.get("phasing") or "Even"),
        })
    return cleaned


def _monthly_amounts(amount, phasing):
    """Allocate annual amount into 12 month rows, preserving cents exactly."""
    amount_cents = int(round(float(amount) * 100))
    mode = str(phasing or "Even").strip().lower()
    allocations = [0] * 12
    if mode in ("annual", "yearly", "full year"):
        allocations[11] = amount_cents
    elif mode == "quarterly":
        base, remainder = divmod(amount_cents, 4)
        for index in (2, 5, 8, 11):
            allocations[index] = base
        allocations[11] += remainder
    else:
        base, remainder = divmod(amount_cents, 12)
        allocations = [base] * 12
        allocations[-1] += remainder
    return [value / 100 for value in allocations]


def save_budget(
    property_id, fiscal_year, owner_name=None, budget_name=None, amount=0,
    status="Draft", currency="USD", budget_function=None, scenario="Base",
    budget_period="Annual", assumptions=None, notes=None, cost_center=None,
    tier=None, property_type=None, management_contract_ref=None,
    owning_entity=None, scope_period="Full year", business_unit="All business units",
    scope_property="ALL", expense_lines=None, revenue_lines=None,
):
    """Validate and save one budget header, GL lines and 12-month allocations."""
    if property_id in (None, ""):
        raise ValueError("Select a property before saving.")
    if isinstance(fiscal_year, bool) or not str(fiscal_year).isdigit():
        raise ValueError("Select a valid fiscal year.")
    fiscal_year = int(fiscal_year)
    if not 2000 <= fiscal_year <= 2100:
        raise ValueError("Fiscal year must be between 2000 and 2100.")
    if status not in ("Draft", "In review"):
        raise ValueError("Unsupported budget status.")
    expenses = _clean_gl_lines(expense_lines, "Expense", allow_incomplete=(status == "Draft"))
    revenues = _clean_gl_lines(revenue_lines, "Revenue", allow_incomplete=(status == "Draft"))
    if status == "In review" and not expenses:
        raise ValueError("Add at least one complete expense line before submitting.")
    all_lines = [(line, "Expenses") for line in expenses] + [(line, "Revenue") for line in revenues]

    with get_connection() as connection:
        with connection.cursor() as cursor:
            # Validate all six GL tables and the shared property master before writes.
            for table_name in (TABLE, LINE_TABLE, MONTH_TABLE, GL_ACCOUNT_TABLE,
                               SUB_ACCOUNT_TABLE, COA_TABLE, PROPERTY_TABLE):
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 0")
            cursor.execute(
                f"SELECT COUNT(*) FROM {PROPERTY_TABLE} WHERE property_id = ?",
                [int(property_id)],
            )
            if int(cursor.fetchone()[0]) == 0:
                raise ValueError("The selected property does not exist in the shared property master.")

            # Validate account type, subaccount parent and property-specific COA mapping.
            for line, expected_type in all_lines:
                cursor.execute(
                    f"SELECT COUNT(*) FROM {GL_ACCOUNT_TABLE} ga "
                    f"JOIN {SUB_ACCOUNT_TABLE} sa ON sa.gl_account_id = ga.gl_account_id "
                    f"JOIN {COA_TABLE} coa ON coa.gl_account_id = ga.gl_account_id "
                    "WHERE ga.gl_account_id = ? AND sa.gl_sub_account_id = ? "
                    "AND coa.chart_of_accounts_id = ? AND coa.property_id = ? "
                    "AND ga.is_active = true AND sa.is_active = true AND coa.is_active = true "
                    "AND lower(ga.account_type) = lower(?)",
                    [line["gl_account_id"], line["gl_sub_account_id"],
                     line["chart_of_accounts_id"], int(property_id), expected_type],
                )
                if int(cursor.fetchone()[0]) == 0:
                    raise ValueError(
                        f"Invalid GL selection: the {expected_type.lower()} account, subaccount "
                        "and property Chart of Accounts mapping do not match."
                    )

            budget_id = _next_id(cursor, TABLE, "budget_id", floor=1000)
            annual_expenses = round(sum(line["amount"] for line in expenses), 2)
            cursor.execute(
                f"INSERT INTO {TABLE} (budget_id, property_id, fiscal_year, budget_name, budget_status) "
                "VALUES (?, ?, ?, ?, ?)",
                [budget_id, int(property_id), fiscal_year,
                 str(budget_name or f"FY{fiscal_year} Budget"), status],
            )
            next_line_id = _next_id(cursor, LINE_TABLE, "budget_line_item_id")
            next_month_id = _next_id(cursor, MONTH_TABLE, "budget_month_id")
            month_names = ("January", "February", "March", "April", "May", "June",
                           "July", "August", "September", "October", "November", "December")
            for offset, (line, _kind) in enumerate(all_lines):
                line_id = next_line_id + offset
                cursor.execute(
                    f"INSERT INTO {LINE_TABLE} "
                    "(budget_line_item_id, budget_id, gl_sub_account_id, chart_of_accounts_id, "
                    "line_description, is_active) VALUES (?, ?, ?, ?, ?, true)",
                    [line_id, budget_id, line["gl_sub_account_id"],
                     line["chart_of_accounts_id"], line["description"]],
                )
                monthly = _monthly_amounts(line["amount"], line["phasing"])
                for month_number, (month_name, month_amount) in enumerate(zip(month_names, monthly), start=1):
                    cursor.execute(
                        f"INSERT INTO {MONTH_TABLE} "
                        "(budget_month_id, budget_line_item_id, month_number, month_name, budget_amount) "
                        "VALUES (?, ?, ?, ?, ?)",
                        [next_month_id, line_id, month_number, month_name, month_amount],
                    )
                    next_month_id += 1
    return budget_id


def _get_property_budget(property_id, fiscal_year, status_filter=None):
    if property_id in (None, ""):
        return None
    status_sql = ""
    if status_filter:
        safe_status = str(status_filter).replace("'", "''").lower()
        status_sql = f" AND lower(budget_status) = '{safe_status}'"
    rows = query_rows(
        f"SELECT * FROM {TABLE} WHERE property_id = {int(property_id)} "
        f"AND fiscal_year = {int(fiscal_year)}{status_sql} "
        "ORDER BY budget_id DESC LIMIT 1"
    )
    if not rows:
        return None
    budget = dict(rows[0])
    budget_id = int(budget["budget_id"])
    expenses = _lines_by_type(budget_id, "Expenses")
    revenues = _lines_by_type(budget_id, "Revenue")
    return {"budget": budget, "details": {}, "expenses": expenses, "revenues": revenues}


def get_approved_property_budget(property_id, fiscal_year):
    return _get_property_budget(property_id, fiscal_year, "Approved")


def get_draft_property_budget(property_id, fiscal_year):
    return _get_property_budget(property_id, fiscal_year, "Draft")


def get_previous_property_budget_assistant(property_id, fiscal_year):
    previous_year = int(fiscal_year) - 1
    result = _get_property_budget(property_id, previous_year, "Approved")
    if result is None:
        return {"fiscal_year": previous_year, "budget": None, "expenses": [], "revenues": []}
    result["fiscal_year"] = previous_year
    return result


def create_budget(property_id, fiscal_year, amount, owner_name=None, currency="USD"):
    """Compatibility helper; GL selections are required for persisted line items."""
    raise ValueError(
        "Use the New Budget screen and select a GL account, subaccount and property Chart of Accounts."
    )
