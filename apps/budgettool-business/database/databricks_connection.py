"""Shared Databricks SQL connection."""
import os
from databricks import sql

def get_connection():
    required = ("DATABRICKS_HOST", "DATABRICKS_HTTP_PATH", "DATABRICKS_TOKEN")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Missing Databricks App configuration: " + ", ".join(missing))
    return sql.connect(
        server_hostname=os.environ["DATABRICKS_HOST"].replace("https://", "").rstrip("/"),
        http_path=os.environ["DATABRICKS_HTTP_PATH"],
        access_token=os.environ["DATABRICKS_TOKEN"],
    )

def query_rows(query, parameters=None):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, parameters or [])
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
