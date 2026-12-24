"""Dedicated Reserves page for the Budget Tool."""
from dash import html, dcc, Input, Output, State, no_update
import dash_bootstrap_components as dbc
from services.reserves_service import (
    get_reserve_options, get_reserve_dashboard, get_reserve_budget_check,
    save_funding_assumptions,
)

COLORS = {"navy": "#173c59", "blue": "#20577d", "muted": "#718096", "border": "#e2e8ef"}
PERIODS = ["Full year", "Q1", "Q2", "Q3", "Q4", "H1", "H2"]
BUSINESS_UNITS = ["Commercial Portfolio", "Residential Portfolio", "Corporate"]


def _card(label, value, note, icon):
    return dbc.Card(dbc.CardBody([
        html.Div([
            html.Div(icon, style={"background": "#eaf1f8", "color": "#37658b", "borderRadius": "9px",
                                  "width": "36px", "height": "36px", "display": "flex",
                                  "alignItems": "center", "justifyContent": "center", "fontSize": "18px"}),
            html.Div([
                html.Div(label.upper(), style={"fontSize": "9px", "fontWeight": "700", "color": "#68788a"}),
                html.Div(value, style={"fontSize": "22px", "fontWeight": "750", "color": COLORS["navy"]}),
                html.Div(note, style={"fontSize": "9px", "color": COLORS["muted"]}),
            ]),
        ], style={"display": "flex", "alignItems": "center", "gap": "11px"}),
    ], style={"padding": "12px 14px"}), style={"border": f'1px solid {COLORS["border"]}',
        "borderRadius": "11px", "boxShadow": "0 2px 6px rgba(20,45,70,.04)", "height": "100%"})


def _money(value):
    return f"${float(value or 0):,.0f}"


def _period_factor(period):
    return {"Q1": .25, "Q2": .25, "Q3": .25, "Q4": .25, "H1": .5, "H2": .5}.get(period, 1.0)


def layout():
    try:
        options = get_reserve_options(2026, "All")
        property_options = [{"label": "All Properties", "value": "All"}] + [
            {"label": p["property_name"], "value": p["property_id"]} for p in options["properties"]
        ]
        unit_values = sorted(set(options["business_units"]) | set(BUSINESS_UNITS))
        unit_options = [{"label": "All Business Units", "value": "All"}] + [
            {"label": x, "value": x} for x in unit_values
        ]
        load_error = None
    except Exception as exc:
        property_options = [{"label": "All Properties", "value": "All"}]
        unit_options = [{"label": "All Business Units", "value": "All"}]
        load_error = dbc.Alert(f"Unable to load reserve filters: {exc}", color="danger")
    return html.Div([
        dcc.Store(id="reserves-refresh", data=0),
        dcc.Download(id="reserves-csv-download"),
        html.Div([
            dcc.Dropdown(id="reserves-year", options=[{"label": f"FY{y}", "value": y} for y in (2025, 2026, 2027)],
                         value=2026, clearable=False, searchable=False, style={"width": "115px"}),
            dcc.Dropdown(id="reserves-period", options=[{"label": x, "value": x} for x in PERIODS],
                         value="Full year", clearable=False, searchable=False, style={"width": "130px"}),
            dcc.Dropdown(id="reserves-business-unit", options=unit_options, value="All",
                         clearable=False, searchable=False, style={"width": "165px"}),
            dcc.Dropdown(id="reserves-property", options=property_options, value="All",
                         clearable=False, searchable=True, style={"width": "175px"}),
            dbc.Button("▤ Views", color="light", outline=True, size="sm", className="ms-auto"),
        ], style={"display": "flex", "gap": "8px", "alignItems": "center", "flexWrap": "wrap", "marginBottom": "16px"}),
        html.Div([
            html.Div([
                html.Div("PLAN", style={"fontSize": "9px", "fontWeight": "700", "letterSpacing": "1px", "color": "#718096"}),
                html.H4("Reserves", style={"fontWeight": "800", "color": COLORS["navy"], "margin": "2px 0"}),
                html.Div("Component study, straight-line and pooled funding, and the link to your budget.",
                         style={"fontSize": "11px", "color": "#718096"}),
            ]),
        ], style={"marginBottom": "16px"}),
        load_error,
        dbc.Card(dbc.CardBody(dbc.Row([
            dbc.Col([dbc.Label("Property", style={"fontSize": "10px"}),
                     dcc.Dropdown(id="reserves-selected-property", options=property_options,
                                  value="All", clearable=False, searchable=True)], md=4),
            dbc.Col([dbc.Label("Funding method", style={"fontSize": "10px"}),
                     dcc.Dropdown(id="reserves-funding-method",
                         options=[{"label": x, "value": x} for x in ("Straight line", "Pooled", "Both", "No reserves")],
                         value="Straight line", clearable=False)], md=4),
            dbc.Col([dbc.Label("SIRS funding method", style={"fontSize": "10px"}),
                     dcc.Dropdown(id="reserves-sirs-method",
                         options=[{"label": x, "value": x} for x in
                                  ("No reserves", "Baseline funding", "Full funding", "Statutory minimum")],
                         value="No reserves", clearable=False)], md=4),
        ], className="g-3")), className="mb-3",
            style={"border": f'1px solid {COLORS["border"]}', "borderRadius": "11px"}),
        html.Div(id="reserves-kpis", className="mb-3"),
        dbc.Card([
            dbc.CardHeader(html.Div([
                html.Strong(id="reserves-table-title", children="Straight Line Reserves", style={"fontSize": "12px"}),
                html.Div([
                    dbc.Button("↓ CSV", id="reserves-csv-button", color="light", outline=True, size="sm", className="me-1"),
                    dbc.Button("Print", id="reserves-print-button", color="light", outline=True, size="sm"),
                ]),
            ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"})),
            dbc.CardBody([
                html.Div(id="reserves-scope-label", style={"fontSize": "10px", "color": COLORS["muted"], "marginBottom": "12px"}),
                html.Div(id="reserves-component-table"),
                html.Div(id="reserves-method-note", style={"fontSize": "10px", "color": COLORS["muted"], "marginTop": "10px"}),
            ]),
        ], style={"border": f'1px solid {COLORS["border"]}', "borderRadius": "11px"}),
        dbc.Card(dbc.CardBody([
            html.Div("Budget check", style={"fontWeight": "750", "fontSize": "12px", "color": COLORS["navy"]}),
            html.Div("Does the reserve schedule match the budget?", style={"fontSize": "10px", "color": COLORS["muted"]}),
            html.Div(id="reserves-budget-check", style={"marginTop": "12px"}),
            dbc.Button("Save funding assumptions", id="reserves-save", color="primary", size="sm", className="mt-2"),
            html.Div(id="reserves-save-message", className="mt-2"),
        ]), className="mt-3", style={"border": f'1px solid {COLORS["border"]}', "borderRadius": "11px"}),
    ], style={"background": "#f4f7fa", "minHeight": "100vh", "padding": "16px 20px",
              "fontFamily": "Inter, Arial, sans-serif"})


def register_callbacks(app):
    @app.callback(
        Output("reserves-property", "options"),
        Output("reserves-selected-property", "options"),
        Input("reserves-year", "value"), Input("reserves-business-unit", "value"),
    )
    def update_reserve_properties(year, business_unit):
        try:
            opts = get_reserve_options(year or 2026, business_unit or "All")
            props = [{"label": "All Properties", "value": "All"}] + [
                {"label": p["property_name"], "value": p["property_id"]} for p in opts["properties"]
            ]
            return props, props
        except Exception:
            return [{"label": "All Properties", "value": "All"}], [{"label": "All Properties", "value": "All"}]

    @app.callback(
        Output("reserves-kpis", "children"), Output("reserves-component-table", "children"),
        Output("reserves-table-title", "children"), Output("reserves-method-note", "children"), Output("reserves-scope-label", "children"),
        Output("reserves-budget-check", "children"),
        Input("reserves-year", "value"), Input("reserves-period", "value"),
        Input("reserves-business-unit", "value"), Input("reserves-property", "value"),
        Input("reserves-selected-property", "value"), Input("reserves-funding-method", "value"),
        Input("reserves-sirs-method", "value"), Input("reserves-refresh", "data"),
    )
    def refresh_reserves(year, period, business_unit, top_property, selected_property, funding_method, sirs_method, _refresh):
        try:
            property_id = selected_property if selected_property not in (None, "", "All") else (
                top_property if top_property not in (None, "", "All") else None)
            data = get_reserve_dashboard(year or 2026, business_unit or "All", property_id, funding_method or "Straight line", sirs_method or "No reserves")
            rows = data["components"]
            total_cost = sum(float(r.get("replacement_cost") or 0) for r in rows)
            funded = sum(float(r.get("funded_balance") or 0) for r in rows)
            annual_full = sum(float(r.get("annual_contribution") or 0) for r in rows
                              if r.get("annual_contribution") is not None)
            annual = annual_full * _period_factor(period or "Full year") if funding_method in ("Straight line", "Both") else (0 if funding_method == "No reserves" else None)
            funded_pct = funded / total_cost * 100 if total_cost else 0
            kpis = dbc.Row([
                dbc.Col(_card("Annual reserve contribution", _money(annual) if annual is not None else "—",
                              f"{period or 'Full year'} contribution estimate", "♧"), md=4),
                dbc.Col(_card("% funded", f"{funded_pct:.1f}%",
                              f"{_money(funded)} funded of {_money(total_cost)}", "◷"), md=4),
                dbc.Col(_card("Components", f"{len(rows):,}",
                              f"{data['property_count']:,} properties in scope", "⚒"), md=4),
            ], className="g-3")
            if not rows:
                table = dbc.Alert("No reserve components found for the selected filters.", color="info")
            else:
                headers = ["DESCRIPTION", "COST OF REPLACEMENT", "USEFUL LIFE (YRS)",
                           "EST. USEFUL REMAINING LIFE (YRS)", "ACCUMULATED BALANCE",
                           "ADDITIONAL RESERVE FUNDING THRU YEAR END", "TOTAL RESERVES THRU YEAR END",
                           "ESTIMATED EXPENSES THRU YEAR END"]
                head = html.Thead(html.Tr([html.Th(h, style={"background": "#17496b", "color": "white",
                    "fontSize": "8px", "padding": "10px", "whiteSpace": "nowrap"}) for h in headers]))
                body_rows = []
                totals = [0.0] * 5
                for r in rows:
                    cost = float(r.get("replacement_cost") or 0)
                    balance = float(r.get("funded_balance") or 0)
                    contribution = float(r.get("annual_contribution") or 0) if r.get("annual_contribution") is not None else 0
                    additional = contribution * _period_factor(period or "Full year")
                    total_reserves = balance + additional
                    remaining = int(r.get("remaining_life_years") or 0)
                    expense = cost if remaining == 0 else 0
                    totals[0] += cost; totals[1] += balance; totals[2] += additional
                    totals[3] += total_reserves; totals[4] += expense
                    body_rows.append(html.Tr([
                        html.Td(r.get("component_name") or "—"),
                        html.Td(_money(cost)), html.Td(r.get("useful_life_years")),
                        html.Td(remaining), html.Td(_money(balance)), html.Td(_money(additional)),
                        html.Td(_money(total_reserves)), html.Td(_money(expense)),
                    ], style={"fontSize": "9px", "borderBottom": "1px solid #e8edf2"}))
                body_rows.append(html.Tr([
                    html.Th(f"Total ({len(rows)})"), html.Th(_money(totals[0])), html.Th("—"),
                    html.Th("—"), html.Th(_money(totals[1])), html.Th(_money(totals[2])),
                    html.Th(_money(totals[3])), html.Th(_money(totals[4])),
                ], style={"fontSize": "9px", "background": "#f4f7fa"}))
                table = html.Div(dbc.Table([head, html.Tbody(body_rows)], bordered=False, hover=True,
                    size="sm", className="mb-0", style={"minWidth": "1050px", "whiteSpace": "nowrap"}),
                    style={"overflowX": "auto"})
            if funding_method == "Pooled":
                note = "Showing only properties saved with Pooled funding. Pooled contribution is not calculated until an approved allocation methodology is configured."
            elif funding_method == "No reserves":
                note = "No reserves selected. No reserve components or annual contribution are included."
            elif funding_method == "Both":
                note = "Showing components for both funding approaches. Annual contribution shown is the straight-line estimate; pooled allocation remains pending methodology approval."
            else:
                note = "Showing only properties saved with Straight line funding. Annual estimate = (replacement cost − funded balance) ÷ remaining useful life. Period filter prorates the annual estimate. Components at end of useful life are shown as estimated expenses."
            note += " SIRS selections are planning assumptions, not a statutory compliance determination."
            budget = get_reserve_budget_check(year or 2026, business_unit or "All", property_id)
            schedule = annual_full if funding_method in ("Straight line", "Both") else 0
            match = abs(schedule - budget) < 0.01
            check = html.Div([
                html.Span("Reserve Contributions", style={"fontWeight": "650"}),
                html.Span(f"Schedule {_money(schedule)}   ·   Budget {_money(budget)}", style={"marginLeft": "auto", "fontSize": "10px"}),
                dbc.Badge("Matches budget" if match else "Review variance",
                          color="success" if match else "warning", className="ms-2"),
            ], style={"display": "flex", "alignItems": "center", "gap": "8px", "border": "1px solid #e8edf2",
                      "borderRadius": "8px", "padding": "10px", "fontSize": "10px"})
            scope = f"Showing {property_id if property_id else 'All Properties'} · FY{year} · {business_unit or 'All Business Units'} · {period or 'Full year'}"
            return kpis, table, (funding_method or "Straight line") + " Reserves", note, scope, check
        except Exception as exc:
            alert = dbc.Alert(f"Unable to load reserve data: {exc}", color="danger")
            return alert, alert, (funding_method or "Straight line") + " Reserves", "Check Unity Catalog table permissions and data.", "", ""

    @app.callback(
        Output("reserves-save-message", "children"), Output("reserves-refresh", "data"),
        Input("reserves-save", "n_clicks"), State("reserves-year", "value"),
        State("reserves-selected-property", "value"), State("reserves-property", "value"),
        State("reserves-funding-method", "value"), State("reserves-sirs-method", "value"),
        State("reserves-refresh", "data"), prevent_initial_call=True,
    )
    def save_reserves(_clicks, year, selected_property, top_property, funding_method, sirs_method, refresh):
        property_id = selected_property if selected_property not in (None, "", "All") else top_property
        if property_id in (None, "", "All"):
            return dbc.Alert("Select an individual property before saving assumptions.", color="warning"), no_update
        try:
            save_funding_assumptions(int(property_id), int(year), funding_method, sirs_method)
            return dbc.Alert("Funding assumptions saved.", color="success"), (refresh or 0) + 1
        except Exception as exc:
            return dbc.Alert(f"Save failed: {exc}", color="danger"), no_update

    @app.callback(
        Output("reserves-csv-download", "data"), Input("reserves-csv-button", "n_clicks"),
        State("reserves-year", "value"), State("reserves-period", "value"),
        State("reserves-business-unit", "value"), State("reserves-property", "value"),
        prevent_initial_call=True,
    )
    def download_reserves_csv(_clicks, year, period, business_unit, property_id):
        import csv, io
        rows = get_reserve_dashboard(year or 2026, business_unit or "All",
                                     property_id if property_id not in (None, "", "All") else None)["components"]
        output = io.StringIO()
        fields = ["property_id", "property_name", "component_code", "component_name", "replacement_cost",
                  "useful_life_years", "current_age_years", "remaining_life_years", "funded_balance", "annual_contribution"]
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
        return dcc.send_string(output.getvalue(), f"reserves_FY{year}_{period or 'Full-year'}.csv")
