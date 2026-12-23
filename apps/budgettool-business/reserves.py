"""Dedicated Reserves page for the Budget Tool."""
from dash import html, dcc, Input, Output, State, callback_context, no_update
import dash_bootstrap_components as dbc
from services.reserves_service import get_reserve_options, get_reserve_dashboard, save_funding_assumptions

COLORS = {"navy": "#173c59", "blue": "#20577d", "muted": "#718096", "border": "#e2e8ef"}

def _card(label, value, note, icon):
    return dbc.Card(dbc.CardBody([
        html.Div(icon, style={"fontSize": "19px", "color": "#47769c"}),
        html.Div(label.upper(), style={"fontSize": "10px", "fontWeight": "700", "color": COLORS["muted"], "marginTop": "7px"}),
        html.Div(value, style={"fontSize": "23px", "fontWeight": "750", "color": COLORS["navy"]}),
        html.Div(note, style={"fontSize": "10px", "color": COLORS["muted"]}),
    ], style={"padding": "13px"}), style={"border": f'1px solid {COLORS["border"]}', "borderRadius": "12px", "height": "100%"})

def _money(value):
    return f"${float(value or 0):,.0f}"

def layout():
    try:
        options = get_reserve_options()
        years = [{"label": str(y), "value": y} for y in options["years"]]
        properties = [{"label": p["property_name"], "value": p["property_id"]} for p in options["properties"]]
        business_units = [{"label": "All business units", "value": "All"}]
        business_units += [{"label": x, "value": x} for x in options["business_units"]]
    except Exception as exc:
        years, properties, business_units = [{"label": "2026", "value": 2026}], [], [{"label": "All business units", "value": "All"}]
        load_error = dbc.Alert(f"Unable to load reserve filters: {exc}", color="danger")
    else:
        load_error = None

    return html.Div([
        dcc.Store(id="reserves-refresh", data=0),
        html.Div([
            html.Div([
                html.Div("PLAN  /  RESERVES", style={"fontSize": "10px", "fontWeight": "700", "letterSpacing": "1px", "color": "#6d8294"}),
                html.H3("Reserve Planning", style={"fontWeight": "800", "color": COLORS["navy"], "margin": "5px 0"}),
                html.Div("Plan long-term property component replacements and annual reserve funding.", style={"fontSize": "12px", "color": "#647789"}),
            ]),
            dbc.Badge("DEMO ASSUMPTIONS", color="warning", text_color="dark", className="px-3 py-2"),
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "gap": "12px", "marginBottom": "15px"}),
        load_error,
        dbc.Alert("The current component costs, ages and funded balances are illustrative demo data. They are not certified reserve-study values.", color="warning", className="py-2", style={"fontSize": "11px"}),
        dbc.Card(dbc.CardBody([
            dbc.Row([
                dbc.Col([dbc.Label("Fiscal year"), dcc.Dropdown(id="reserves-year", options=years, value=2026, clearable=False)], md=2),
                dbc.Col([dbc.Label("Business unit"), dcc.Dropdown(id="reserves-business-unit", options=business_units, value="All", clearable=False)], md=3),
                dbc.Col([dbc.Label("Property"), dcc.Dropdown(id="reserves-property", options=properties, value=None, placeholder="All properties", clearable=True)], md=4),
                dbc.Col([dbc.Label("Funding method"), dcc.Dropdown(id="reserves-funding-method", options=[{"label":x,"value":x} for x in ["Straight line","Pooled"]], value="Straight line", clearable=False)], md=3),
            ], className="g-3"),
            dbc.Row([
                dbc.Col([dbc.Label("SIRS funding method"), dcc.Dropdown(id="reserves-sirs-method", options=[{"label":x,"value":x} for x in ["No reserves","Baseline funding","Full funding","Statutory minimum"]], value="No reserves", clearable=False)], md=4),
                dbc.Col(dbc.Button("Save funding assumptions", id="reserves-save", color="primary", className="mt-4"), md=3),
                dbc.Col(html.Div(id="reserves-save-message", className="mt-4"), md=5),
            ], className="g-3"),
        ]), className="mb-3", style={"border": f'1px solid {COLORS["border"]}', "borderRadius": "12px"}),
        html.Div(id="reserves-kpis", children=dbc.Row([dbc.Col(_card("Annual reserve contribution","—","Calculated for selected scope","↗"),md=4),dbc.Col(_card("% funded","—","Funded balance / replacement cost","◉"),md=4),dbc.Col(_card("Components","—","Replacement components","▦"),md=4)], className="g-3"), className="mb-3"),
        dbc.Card([
            dbc.CardHeader(html.Div([html.Strong("Component funding breakdown"), html.Span(" · Annual contribution estimates", style={"fontSize":"11px","color":COLORS["muted"]})])),
            dbc.CardBody(html.Div(id="reserves-component-table", children="Select filters to load component details.")),
        ], style={"border": f'1px solid {COLORS["border"]}', "borderRadius": "12px"}),
        html.Div(id="reserves-method-note", style={"fontSize":"11px","color":COLORS["muted"],"marginTop":"10px"}),
    ], style={"background":"#f4f7fa","minHeight":"100vh","padding":"20px","fontFamily":"Inter, Arial, sans-serif"})

def register_callbacks(app):
    @app.callback(
        Output("reserves-kpis","children"), Output("reserves-component-table","children"),
        Output("reserves-method-note","children"),
        Input("reserves-year","value"), Input("reserves-business-unit","value"),
        Input("reserves-property","value"), Input("reserves-funding-method","value"),
        Input("reserves-refresh","data"),
    )
    def refresh_reserves(year, business_unit, property_id, funding_method, _refresh):
        try:
            data = get_reserve_dashboard(year or 2026, business_unit or "All", property_id)
            rows = data["components"]
            total_cost = sum(float(r.get("replacement_cost") or 0) for r in rows)
            funded = sum(float(r.get("funded_balance") or 0) for r in rows)
            annual = sum(float(r.get("annual_contribution") or 0) for r in rows) if funding_method == "Straight line" else None
            funded_pct = (funded / total_cost * 100) if total_cost else 0
            annual_text = _money(annual) if annual is not None else "Method needed"
            kpis = dbc.Row([
                dbc.Col(_card("Annual reserve contribution", annual_text, "Straight-line estimate" if annual is not None else "Pooled calculation requires an approved allocation rule", "↗"), md=4),
                dbc.Col(_card("% funded", f"{funded_pct:.1f}%", f"{_money(funded)} funded of {_money(total_cost)} replacement cost", "◉"), md=4),
                dbc.Col(_card("Components", f"{len(rows):,}", f"{data['property_count']:,} properties in scope", "▦"), md=4),
            ], className="g-3")
            if not rows:
                table = dbc.Alert("No reserve component rows were found for these filters.", color="info")
            else:
                header = html.Thead(html.Tr([html.Th(x) for x in ["Property","Component","Replacement cost","Useful life","Current age","Funded balance","Annual contribution"]]))
                body = html.Tbody([html.Tr([
                    html.Td(r.get("property_name") or str(r.get("property_id"))),
                    html.Td(r.get("component_name")),
                    html.Td(_money(r.get("replacement_cost"))),
                    html.Td(f"{r.get('useful_life_years')} yrs"),
                    html.Td(f"{r.get('current_age_years')} yrs"),
                    html.Td(_money(r.get("funded_balance"))),
                    html.Td("Review" if r.get("annual_contribution") is None else _money(r.get("annual_contribution"))),
                ]) for r in rows])
                table = dbc.Table([header,body], bordered=False, hover=True, responsive=True, size="sm", className="mb-0", style={"fontSize":"11px","whiteSpace":"nowrap"})
            note = ("Straight-line estimate: (replacement cost − funded balance) ÷ remaining useful life. Components at or beyond useful life are marked Review. "
                    if funding_method == "Straight line" else
                    "Pooled funding is selectable, but its annual contribution is intentionally not calculated until you confirm the pooled allocation methodology.")
            note += " SIRS choices are stored as planning assumptions only; this app does not determine statutory compliance."
            return kpis, table, note
        except Exception as exc:
            alert = dbc.Alert(f"Unable to load reserve data: {exc}", color="danger")
            return alert, alert, "Check Unity Catalog permissions and reserve table data."

    @app.callback(
        Output("reserves-save-message","children"), Output("reserves-refresh","data"),
        Input("reserves-save","n_clicks"),
        State("reserves-year","value"), State("reserves-property","value"),
        State("reserves-funding-method","value"), State("reserves-sirs-method","value"),
        State("reserves-refresh","data"), prevent_initial_call=True,
    )
    def save_reserves(_clicks, year, property_id, funding_method, sirs_method, refresh):
        if not property_id:
            return dbc.Alert("Select one property before saving its assumptions.", color="warning", className="py-1"), no_update
        try:
            save_funding_assumptions(int(property_id), int(year), funding_method, sirs_method)
            return dbc.Alert("Funding assumptions saved.", color="success", className="py-1"), (refresh or 0) + 1
        except Exception as exc:
            return dbc.Alert(f"Save failed: {exc}", color="danger", className="py-1"), no_update
