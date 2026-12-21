"""Persistent storage for Budget Estimator scenarios in Unity Catalog."""
import json
import uuid

from database.databricks_connection import get_connection

TABLE = "budget_catalog.budget_schema.estimator_scenarios"


def save_estimator_scenario(scenario_name, result, notes="", created_by="Budget Tool User"):
    """Save the current estimator result and its complete calculation snapshot."""
    name = str(scenario_name or "").strip()
    if not name:
        raise ValueError("Enter a scenario name.")
    if len(name) > 160:
        raise ValueError("Scenario name cannot exceed 160 characters.")
    if not isinstance(result, dict) or not result.get("property_id"):
        raise ValueError("A calculated property estimate is required.")
    scenario_id = uuid.uuid4().hex
    payload = json.dumps(result, ensure_ascii=False, default=str, separators=(",", ":"))
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT * FROM {TABLE} LIMIT 0")
            cursor.execute(
                f"INSERT INTO {TABLE} "
                "(scenario_id, scenario_name, property_id, property_name, fiscal_year, "
                "recommended_amount, low_amount, high_amount, estimation_method, notes, "
                "created_by, scenario_payload, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp())",
                [
                    scenario_id, name, int(result["property_id"]),
                    str(result.get("property_name") or ""), int(result.get("fiscal_year") or 2026),
                    float(result.get("recommended") or 0), float(result.get("low") or 0),
                    float(result.get("high") or 0), str(result.get("method") or ""),
                    str(notes or ""), str(created_by or "Budget Tool User"), payload,
                ],
            )
    return scenario_id
