"""Shared Databricks SQL connection using the app's managed service principal."""
import os
from databricks import sql
from databricks.sdk.core import Config, oauth_service_principal


def get_connection():
    # Databricks Apps injects DATABRICKS_HOST, DATABRICKS_CLIENT_ID,
    # and DATABRICKS_CLIENT_SECRET for the app's service principal.
    host = os.environ.get("DATABRICKS_SERVER_HOSTNAME") or os.environ.get("DATABRICKS_HOST")

    # The preferred setup binds a SQL Warehouse resource in app.yaml:
    # DATABRICKS_WAREHOUSE_ID is populated from valueFrom: sql-warehouse.
    # DATABRICKS_HTTP_PATH remains supported for manual/local configuration.
    http_path = os.environ.get("DATABRICKS_HTTP_PATH")
    warehouse_id = os.environ.get("DATABRICKS_WAREHOUSE_ID")
    if not http_path and warehouse_id:
        http_path = f"/sql/1.0/warehouses/{warehouse_id}"

    if not host or not http_path:
        missing = []
        if not host:
            missing.append("DATABRICKS_HOST")
        if not http_path:
            missing.append("SQL Warehouse resource (DATABRICKS_WAREHOUSE_ID)")
        raise RuntimeError("Missing Databricks App configuration: " + ", ".join(missing))

    hostname = host.replace("https://", "").replace("http://", "").rstrip("/")
    client_id = os.environ.get("DATABRICKS_CLIENT_ID")
    client_secret = os.environ.get("DATABRICKS_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise RuntimeError(
            "Databricks App service-principal OAuth credentials are unavailable. "
            "Run this app in Databricks Apps and verify its app identity configuration."
        )

    def credential_provider():
        config = Config(
            host=f"https://{hostname}",
            client_id=client_id,
            client_secret=client_secret,
        )
        return oauth_service_principal(config)

    return sql.connect(
        server_hostname=hostname,
        http_path=http_path,
        credentials_provider=credential_provider,
    )


def query_rows(query, parameters=None):
    """Execute a read-only query and return rows as dictionaries."""
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, parameters or [])
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
