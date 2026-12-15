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
import pandas as pd
from dash import Dash, dcc, html
import plotly.express as px
import dash_bootstrap_components as dbc

import security

dash_app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
server = dash_app.server

# Temporary starter content. Replace this sample with the real Budget Tool
# screens and data logic once those requirements/source files are available.
chart_data = pd.DataFrame({
    "x": list(range(30)),
    "y": [2 ** x for x in range(30)],
})

dash_app.layout = dbc.Container(
    [
        dbc.Row(
            [
                dbc.Col(
                    [
                        html.H1("Budget Tool", className="mt-4"),
                        html.P(
                            "The Databricks App is running. "
                            "Connect the budget data and business screens next."
                        ),
                    ],
                    width=12,
                )
            ]
        ),
        dcc.Graph(
            id="sample-chart",
            figure=px.scatter(
                chart_data,
                x="x",
                y="y",
                labels={"x": "Sample index", "y": "Sample value"},
                template="simple_white",
                title="Application deployment test",
            ),
            style={"height": "500px", "width": "100%"},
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
