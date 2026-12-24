# Budget Intelligence — Databricks App

## Application architecture

- `app.py`: Dash property dashboard, UI layout and callbacks.
- `executive_summary.py`: Executive Summary built from live property portfolio data.
- `database/databricks_connection.py`: Shared Databricks SQL connection.
- `services/property_service.py`: Property list and KPI queries against Unity Catalog.
- `notebooks/01_create_budget_demo_tables.py`: Creates the six sample Delta tables.
- `app.yaml`: Databricks Apps start command.
- `requirements.txt`: Python dependencies.
- `security.py`: HTTP security headers and origin validation.
- `app_diagnostics.py`: crash and exception diagnostics.

## Unity Catalog source

The app reads from:

`budget_catalog.budget_schema`

- `properties`
- `budgets`
- `budget_actuals`
- `budget_forecasts`
- `budget_approvals`
- `users`

The selected fiscal year defaults to 2026. Set `BUDGET_FISCAL_YEAR` in the Databricks App environment to change it.

## Sign-in and current-user display

Databricks Apps handles application sign-in before the dashboard is served. When a user opens the app without an active Databricks session, the Databricks platform redirects them through the workspace identity provider (SSO) or workspace one-time-password flow, depending on workspace configuration. Do not add a separate app password form or store user passwords in this repository.

The dashboard reads the authenticated user's identity from the Databricks Apps reverse-proxy headers:
- `X-Forwarded-Preferred-Username` (preferred display name)
- `X-Forwarded-Email` (fallback; the email local part is displayed)

The welcome banner and top-right user label use this request identity rather than a hardcoded demo account. These headers are supplied when the app is accessed through Databricks Apps; local development displays "Workspace user" unless the headers are simulated.

To control who can open the app, grant the appropriate users or groups `CAN_USE` permission on the Databricks App. Authentication is provided by the Databricks platform, while app permissions determine who is authorized to launch it.

## Databricks App configuration

Configure these environment variables in the Databricks App configuration. Store the token as a Databricks secret / secret-backed environment variable; never commit credentials to Git.

- `DATABRICKS_HOST`: automatically provided by Databricks Apps.
- `DATABRICKS_CLIENT_ID` and `DATABRICKS_CLIENT_SECRET`: automatically provided for the app's managed service principal.
- `DATABRICKS_WAREHOUSE_ID`: populated by the SQL Warehouse app resource binding in `app.yaml`.
- `DATABRICKS_HTTP_PATH`: optional manual/local override; the app derives the HTTP path from the warehouse ID when this is not set.
- `BUDGET_FISCAL_YEAR`: optional fiscal year, defaults to `2026`.

The `app.yaml` binds `DATABRICKS_WAREHOUSE_ID` to the resource key `sql-warehouse`. In Databricks Apps > Settings > Resources, add a SQL Warehouse resource and keep its resource key as `sql-warehouse` (or update the `valueFrom` entry to match your chosen key). Grant the app **Can use** permission.

The connection uses OAuth machine-to-machine authentication with the Databricks App service principal. Do not create or store a personal access token for this app. Add the SQL Warehouse to the app under Settings > Resources with **Can use** permission. The service principal needs SELECT on the six tables. Example grants (run as an authorized catalog owner; replace the principal with your app service principal):

```sql
GRANT USE CATALOG ON CATALOG budget_catalog TO `<app-principal>`;
GRANT USE SCHEMA ON SCHEMA budget_catalog.budget_schema TO `<app-principal>`;
GRANT SELECT ON ALL TABLES IN SCHEMA budget_catalog.budget_schema TO `<app-principal>`;
GRANT SELECT ON FUTURE TABLES IN SCHEMA budget_catalog.budget_schema TO `<app-principal>`;
```

Also grant CAN USE on the SQL Warehouse to the same application identity.

## Data behavior

- Property rows are loaded from `properties` and joined to budget, actual, forecast and approval data.
- KPI cards use SQL aggregations, not Python sample values.
- Actual spending is scoped to the selected fiscal year through the budget relationship.
- Executive Summary only reports the property portfolio data currently represented in Unity Catalog. It does not invent figures for other business units.
- If the database connection or query fails, the property dashboard displays an error rather than falling back to synthetic data.

## Deploy

1. Add the SQL Warehouse resource in Databricks Apps > Settings > Resources using resource key `sql-warehouse`, grant **Can use**, and grant the service principal the Unity Catalog permissions above.
2. Commit and push this folder to the Git branch connected to Databricks.
3. In Databricks Apps, confirm the source points to `apps/budgettool-business`.
4. Deploy/redeploy and inspect application logs if startup fails.

The app reads the `PORT` environment variable supplied by Databricks Apps.


## Property Metrics workspace

The Plan > Property Metrics page reads the property portfolio from `properties` and joins annual operating measures from `property_metrics`.

Before using Add Property / Edit Metrics, open `apps/budgettool-business/notebooks/04_create_property_metrics_table.py` in Databricks and run **all cells** using a principal that has `USE CATALOG`, `USE SCHEMA`, and `CREATE TABLE` on `budget_catalog.budget_schema`. Verify that `SHOW TABLES IN budget_catalog.budget_schema LIKE 'property_metrics'` returns the table. The table is intentionally created empty; the app does not invent operating values. Until the notebook is run, the app still loads the property portfolio and approved budget amounts, shows a setup warning, and leaves operating metric fields blank.

The Databricks App service principal requires:
- `SELECT` on `properties` and `property_metrics`
- `MODIFY` on `properties` and `property_metrics` to add properties and save metrics

Example grants (run as an authorized catalog owner; replace the principal):

```sql
GRANT SELECT, MODIFY ON TABLE budget_catalog.budget_schema.properties TO `<app-principal>`;
GRANT SELECT, MODIFY ON TABLE budget_catalog.budget_schema.property_metrics TO `<app-principal>`;
```

Property Metrics includes portfolio KPI rollups, property search/filter, CSV export, add-property and edit-metrics workflows, and a direct link to Budget Estimator. The Forecasting shortcut currently opens Executive Dashboard.


## Plan > Fee Schedule workspace

The Fee Schedule page is available at `/fee-schedule` and uses four dedicated Delta tables:

- `fee_schedule_settings`
- `fee_schedule_unit_types`
- `fee_schedule_charges`
- `fee_schedule_recurring_charges`

After pulling the latest branch, run `notebooks/06_create_fee_schedule_tables.py` in Databricks. It creates these tables and repeatable sample rows for FY2025–FY2027 based on the existing property portfolio. The unit-type values are starter/demo assumptions and should be reviewed and replaced with approved property data before financial use.

The Fee Schedule app service principal needs:
- `SELECT` on all four Fee Schedule tables, `properties`, `budgets`, and `budget_details`.
- `MODIFY` on `fee_schedule_settings` and `fee_schedule_unit_types` to save settings and unit types.

Example grants (run as an authorized catalog owner; replace the principal):

```sql
GRANT SELECT ON TABLE budget_catalog.budget_schema.fee_schedule_settings TO `<app-principal>`;
GRANT SELECT, MODIFY ON TABLE budget_catalog.budget_schema.fee_schedule_unit_types TO `<app-principal>`;
GRANT SELECT ON TABLE budget_catalog.budget_schema.fee_schedule_charges TO `<app-principal>`;
GRANT SELECT ON TABLE budget_catalog.budget_schema.fee_schedule_recurring_charges TO `<app-principal>`;
GRANT SELECT ON TABLE budget_catalog.budget_schema.properties TO `<app-principal>`;
GRANT SELECT ON TABLE budget_catalog.budget_schema.budgets TO `<app-principal>`;
GRANT SELECT ON TABLE budget_catalog.budget_schema.budget_details TO `<app-principal>`;
GRANT MODIFY ON TABLE budget_catalog.budget_schema.fee_schedule_settings TO `<app-principal>`;
```

The page includes fiscal year, budget period, business-unit and property filters; budget-source and billing-frequency selectors; KPI cards; the four schedule tabs; CSV export; browser print; and a Manage Unit Types upsert form.
