# BudgetTool GL Budget setup notebooks

**Target catalog:** `budget_catalog`  
**New isolated schema:** `budget_gl_schema`

The existing `budget_schema` is not modified by the table-creation notebook.

## Files and run order

1. `01_create_tables.py` — creates the seven simplified GL budget tables.
2. `02_seed_dummy_data.py` — inserts related sample records using MERGE.
3. `03_validate_relationships.py` — checks row counts and displays the joined hierarchy.
4. `00_run_all.py` — optional orchestrator; update `notebook_folder` to the actual Databricks Workspace notebook folder first.

## Important assumptions

- Property IDs `101` and `102` must already exist in `budget_catalog.budget_schema.properties`.
- Tables created: `gl_accounts`, `gl_sub_accounts`, `chart_of_accounts`, `gl_entities`, `budgets`, `budget_line_items`, and `budget_months`.
- Revenue and Expenses share `budget_line_items`.
- `budget_months` references `budget_line_item_id` and stores 12 monthly rows per line.
- `chart_of_accounts.super_entity_id` is retained as an identifier. This package does not create `super_entity`; confirm that sample IDs 10 and 20 match your source data.
- Unity Catalog does not enforce these foreign-key relationships. Validate IDs and joins in the application.
- These are simplified target table definitions, not the full legacy SQL Server DDL.
- Run in the separate test schema first. Review existing definitions and data before migration or application changes.
