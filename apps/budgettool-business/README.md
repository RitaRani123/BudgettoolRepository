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

## Databricks App configuration

Configure these environment variables in the Databricks App configuration. Store the token as a Databricks secret / secret-backed environment variable; never commit credentials to Git.

- `DATABRICKS_HOST`: workspace hostname, for example `https://<workspace-host>`.
- `DATABRICKS_HTTP_PATH`: SQL Warehouse HTTP path.
- `DATABRICKS_TOKEN`: access token supplied securely to the app.
- `BUDGET_FISCAL_YEAR`: optional fiscal year, defaults to `2026`.

The identity represented by the token needs CAN USE on the SQL Warehouse and SELECT privileges on the catalog, schema and six tables. Example grants (run as an authorized catalog owner; replace the principal with your app service principal):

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

1. Configure the environment variables and SQL Warehouse permissions above.
2. Commit and push this folder to the Git branch connected to Databricks.
3. In Databricks Apps, confirm the source points to `apps/budgettool-business`.
4. Deploy/redeploy and inspect application logs if startup fails.

The app reads the `PORT` environment variable supplied by Databricks Apps.
