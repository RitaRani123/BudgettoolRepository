# BudgetTool property-based GL Budget setup notebooks

**Target catalog:** `budget_catalog`  
**New isolated schema:** `budget_gl_schema`

Properties are the single master for both property and entity identity. There is no separate `gl_entities` table in this model. Each property has its own Chart of Accounts mapping.

The existing `budget_schema` is not modified by the table-creation notebook.

## Files and run order

1. `01_create_tables.py` — creates six simplified GL budget tables.
2. `02_seed_dummy_data.py` — seeds all 50 properties (IDs 1–50), one FY2027 budget per property, six property-specific Chart of Accounts mappings, six budget line items, and 12 monthly amounts per line item. Uses MERGE for repeatable sample IDs.
3. `03_validate_relationships.py` — checks row counts, validates property-to-COA consistency, and displays the joined hierarchy.
4. `00_run_all.py` — optional orchestrator; update `notebook_folder` to the actual Databricks Workspace notebook folder first.

## Tables

- `gl_accounts` — Revenue and Expenses account categories.
- `gl_sub_accounts` — detailed sub-account classifications.
- `chart_of_accounts` — property-specific account mapping, linked to `properties.property_id`.
- `budgets` — budget header linked directly to `properties.property_id`.
- `budget_line_items` — unified revenue and expense budget lines.
- `budget_months` — monthly amounts linked to `budget_line_items.budget_line_item_id`.

## Sample data assumptions

- Property IDs `1` through `50` must already exist in `budget_catalog.budget_schema.properties` for the current seed notebook.
- The sample seed script displays these property records before seeding. Confirm the IDs and names match your actual properties.
- Each property's Chart of Accounts rows have their own IDs and `property_id`. Shared GL account definitions are mapped separately for each property.
- The sample budgets and monthly amounts are illustrative test data, not actual financial records.

## Important

- This package creates six simplified target tables, not the full legacy SQL Server DDL.
- Unity Catalog does not enforce these foreign-key relationships. Validate IDs and joins in the application.
- The table-creation script uses `CREATE TABLE IF NOT EXISTS`; it does not alter previously created versions of these tables. If you already ran the earlier setup notebook, the old `gl_entities` table and old Chart of Accounts columns may remain. Do not drop or overwrite data blindly. Use a fresh test schema or plan a reviewed migration before rerunning.
- Run in the separate test schema first. Review existing definitions and data before migration or application changes.
