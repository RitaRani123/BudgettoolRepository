"""Create Budget page for Budget Intelligence."""
import os
from dash import dcc, html, get_relative_path
from services.property_service import get_properties

PRIMARY = "#17496b"


def layout():
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    properties = get_properties(fiscal_year=fiscal_year)
    options = [
        {"label": f'{row["name"]} · {row.get("city", "")}', "value": str(row["property_id"])}
        for row in properties
    ]
    return html.Div([
        html.Div([
            html.Div("BUDGET INTELLIGENCE  /  CREATE NEW BUDGET",
                     style={"fontSize": "9px", "letterSpacing": "1px", "color": "#b9d5e8"}),
            html.H4("Create New Budget", style={"fontWeight": "800", "margin": "7px 0 3px"}),
            html.Div("Enter the details below to create a budget record.",
                     style={"fontSize": "11px", "opacity": ".85"}),
        ], style={"background": "#102f4b", "color": "white", "padding": "20px 24px",
                  "borderRadius": "12px"}),
        html.Div([
            dcc.Link("← Back to Budget Summary", href=get_relative_path("/"),
                     style={"fontSize": "11px", "color": PRIMARY, "textDecoration": "none"}),
            html.H5("Budget information", style={"fontSize": "15px", "fontWeight": "750",
                                                   "color": "#18344b", "marginTop": "16px"}),
            html.Div([
                html.Label("Property *", style={"fontSize": "11px", "fontWeight": "700"}),
                dcc.Dropdown(id="new-budget-property", options=options, placeholder="Select a property",
                             clearable=False, style={"fontSize": "12px"}),
                html.Label("Fiscal year *", style={"fontSize": "11px", "fontWeight": "700",
                                                    "marginTop": "14px"}),
                dcc.Input(id="new-budget-fiscal-year", type="number", min=2000, max=2100,
                          step=1, value=fiscal_year, style={"width": "100%", "padding": "9px",
                          "border": "1px solid #ced6df", "borderRadius": "6px"}),
                html.Label("Budget amount *", style={"fontSize": "11px", "fontWeight": "700",
                                                      "marginTop": "14px"}),
                dcc.Input(id="new-budget-amount", type="number", min=0.01, step=0.01,
                          placeholder="Enter budget amount", style={"width": "100%", "padding": "9px",
                          "border": "1px solid #ced6df", "borderRadius": "6px"}),
                html.Label("Budget owner *", style={"fontSize": "11px", "fontWeight": "700",
                                                     "marginTop": "14px"}),
                dcc.Input(id="new-budget-owner", type="text", maxLength=120,
                          placeholder="Enter budget owner name", style={"width": "100%", "padding": "9px",
                          "border": "1px solid #ced6df", "borderRadius": "6px"}),
                html.Label("Currency", style={"fontSize": "11px", "fontWeight": "700",
                                               "marginTop": "14px"}),
                dcc.Dropdown(id="new-budget-currency",
                             options=[{"label": "USD — US Dollar", "value": "USD"}],
                             value="USD", clearable=False, style={"fontSize": "12px"}),
                html.Div("New budgets are initially saved with Draft status. They can be reviewed and approved through your budget workflow.",
                         style={"fontSize": "10px", "color": "#718096", "marginTop": "14px"}),
                html.Div(id="new-budget-message"),
                html.Div([
                    dcc.Link("Cancel", href=get_relative_path("/"),
                             style={"fontSize": "11px", "padding": "9px 16px",
                                    "border": "1px solid #cbd5df", "borderRadius": "6px",
                                    "textDecoration": "none", "color": "#425466"}),
                    html.Button("Save Budget", id="save-new-budget", n_clicks=0,
                                style={"background": PRIMARY, "color": "white", "border": "0",
                                       "borderRadius": "6px", "padding": "10px 18px",
                                       "fontSize": "11px", "fontWeight": "700", "cursor": "pointer"}),
                ], style={"display": "flex", "justifyContent": "flex-end", "gap": "10px",
                          "marginTop": "20px"}),
            ], style={"background": "white", "border": "1px solid #e0e6eb",
                      "borderRadius": "12px", "padding": "20px", "maxWidth": "650px"}),
        ], style={"padding": "20px", "maxWidth": "1100px", "margin": "0 auto"}),
    ], style={"background": "#f3f6f9", "minHeight": "100vh", "fontFamily": "Arial, sans-serif",
              "padding": "18px"})
