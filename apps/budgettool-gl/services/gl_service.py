"""GL master-data services for BudgetTool GL.

Property master data is intentionally reused from budget_schema.properties.
All GL account and mapping data is read from budget_gl_schema.
"""
from database.databricks_connection import query_rows

PROPERTY_TABLE = "budget_catalog.budget_schema.properties"
GL_SCHEMA = "budget_catalog.budget_gl_schema"
GL_ACCOUNTS = f"{GL_SCHEMA}.gl_accounts"
GL_SUB_ACCOUNTS = f"{GL_SCHEMA}.gl_sub_accounts"
CHART_OF_ACCOUNTS = f"{GL_SCHEMA}.chart_of_accounts"


def get_property_directory():
    """Return one current property row per property_id from the shared master."""
    return query_rows(f"""
        SELECT property_id,
               MAX_BY(property_name, fiscal_year) AS name,
               MAX_BY(property_type, fiscal_year) AS kind,
               CONCAT(
                   COALESCE(MAX_BY(city, fiscal_year), ''),
                   CASE WHEN MAX_BY(state, fiscal_year) IS NOT NULL
                        THEN CONCAT(', ', MAX_BY(state, fiscal_year)) ELSE '' END
               ) AS city
        FROM {PROPERTY_TABLE}
        GROUP BY property_id
        ORDER BY name
    """)


def get_gl_accounts(account_type=None):
    """Return active GL accounts, optionally filtered to Revenue or Expenses."""
    where = "WHERE is_active = true"
    if account_type:
        safe_type = str(account_type).replace("'", "''")
        where += f" AND lower(account_type) = lower('{safe_type}')"
    return query_rows(
        f"SELECT gl_account_id, gl_account_number, account_name, account_type "
        f"FROM {GL_ACCOUNTS} {where} ORDER BY gl_account_number"
    )


def get_gl_sub_accounts(gl_account_id=None):
    """Return active subaccounts, optionally filtered by parent GL account."""
    where = "WHERE is_active = true"
    if gl_account_id not in (None, ""):
        where += f" AND gl_account_id = {int(gl_account_id)}"
    return query_rows(
        f"SELECT gl_sub_account_id, gl_account_id, sub_account_code, sub_account_name "
        f"FROM {GL_SUB_ACCOUNTS} {where} ORDER BY sub_account_code"
    )


def get_property_chart_of_accounts(property_id, gl_account_id=None):
    """Return active COA mappings for the selected property only."""
    if property_id in (None, ""):
        return []
    where = f"WHERE is_active = true AND property_id = {int(property_id)}"
    if gl_account_id not in (None, ""):
        where += f" AND gl_account_id = {int(gl_account_id)}"
    return query_rows(
        f"SELECT chart_of_accounts_id, property_id, gl_account_id, chart_code, chart_name "
        f"FROM {CHART_OF_ACCOUNTS} {where} ORDER BY chart_code"
    )


def get_budget_line_choices(property_id, account_type):
    """Return GL account/subaccount/COA choices for one property and account type."""
    accounts = get_gl_accounts(account_type)
    account_ids = [int(row["gl_account_id"]) for row in accounts]
    if not account_ids or property_id in (None, ""):
        return []
    account_id_list = ",".join(str(value) for value in account_ids)
    subaccounts = query_rows(
        f"SELECT gl_sub_account_id, gl_account_id, sub_account_code, sub_account_name "
        f"FROM {GL_SUB_ACCOUNTS} WHERE is_active = true "
        f"AND gl_account_id IN ({account_id_list}) ORDER BY sub_account_code"
    )
    coa = get_property_chart_of_accounts(property_id)
    coa_by_account = {}
    for row in coa:
        coa_by_account.setdefault(int(row["gl_account_id"]), []).append(row)
    result = []
    for subaccount in subaccounts:
        parent_id = int(subaccount["gl_account_id"])
        parent = next((row for row in accounts if int(row["gl_account_id"]) == parent_id), {})
        for mapping in coa_by_account.get(parent_id, []):
            result.append({
                "gl_account_id": parent_id,
                "gl_account_number": parent.get("gl_account_number"),
                "account_name": parent.get("account_name"),
                "account_type": parent.get("account_type"),
                "gl_sub_account_id": int(subaccount["gl_sub_account_id"]),
                "sub_account_code": subaccount.get("sub_account_code"),
                "sub_account_name": subaccount.get("sub_account_name"),
                "chart_of_accounts_id": int(mapping["chart_of_accounts_id"]),
                "chart_code": mapping.get("chart_code"),
                "chart_name": mapping.get("chart_name"),
                "label": (
                    f"{parent.get('gl_account_number')} · {parent.get('account_name')} / "
                    f"{subaccount.get('sub_account_name')} / {mapping.get('chart_code')}"
                ),
            })
    return result
