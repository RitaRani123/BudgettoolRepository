# Budget Tool — Databricks App

## Application files
- `app.py`: Dash application entry point.
- `app.yaml`: Databricks Apps start command.
- `requirements.txt`: Python dependencies.
- `security.py`: HTTP security headers and origin validation.
- `app_diagnostics.py`: crash and exception diagnostics.
- `constraints.txt`: dependency version constraints.
- `manifest.yaml`: application metadata.

## Deploy
1. Commit and push this folder to the Git branch connected to Databricks.
2. In Databricks Apps, select the app and its Git-backed source.
3. Confirm the app source points to `apps/budgettool-business`.
4. Deploy/redeploy and inspect the application logs if startup fails.

The app reads the `PORT` environment variable supplied by Databricks Apps.
The current screen is a deployment starter page; connect the actual budget
workflows and data sources before treating it as the completed Budget Tool.
