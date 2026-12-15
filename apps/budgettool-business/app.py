"""Budget Tool Databricks App (Dash)."""
# Install diagnostics before importing application/framework modules.
import os as _diag_os
import sys as _diag_sys

_diag_dir = _diag_os.path.dirname(_diag_os.path.abspath(__file__))
if _diag_dir not in _diag_sys.path:
    _diag_sys.path.insert(0, _diag_dir)

import app_diagnostics  # noqa: E402
app_diagnostics.install_diagnostics()

import os
from dash import Dash, html
import dash_bootstrap_components as dbc

import security

dash_app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
server = dash_app.server

dash_app.layout = dbc.Container(
    [
        html.H1("Budget Tool", className="mt-4 mb-4"),
        dbc.Row(
            [
                dbc.Col(
                    dbc.Card(
                        dbc.CardBody(
                            [
                                html.Div(
                                    [
                                        html.Span(
                                            "Employee Count",
                                            className="text-muted fw-semibold",
                                        ),
                                        html.I(className="bi bi-people fs-4 text-primary"),
                                    ],
                                    className="d-flex justify-content-between align-items-center",
                                ),
                                html.H2("100", className="display-4 fw-bold mt-3 mb-1"),
                                html.P("Total Employees", className="text-muted mb-0"),
                            ]
                        ),
                        className="shadow-sm border-0",
                    ),
                    xs=12,
                    sm=6,
                    md=4,
                    lg=3,
                )
            ],
            className="g-3",
        ),
    ],
    fluid=True,
)

security.init_app(server, extra_script_sources=dash_app.csp_hashes())

if __name__ == "__main__":
    # Databricks Apps provides PORT. Bind to all interfaces and keep debug off.
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    dash_app.run(host=host, port=port, debug=False)
