"""Property Metrics workspace backed by Unity Catalog property and metric tables."""
import csv
import io
import os
from dash import Input, Output, State, ALL, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
from database.databricks_connection import query_rows, get_connection

SCHEMA = "budget_catalog.budget_schema"
FY = lambda: int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
METRIC_FIELDS = [
    ("rentable_area_sq_ft", "Rentable area (sq ft)", "number"),
    ("units_suites", "Units / suites", "number"),
    ("occupancy_pct", "Occupancy (%)", "number"),
    ("energy_consumption_kwh", "Energy consumption (kWh)", "number"),
    ("maintenance_requests", "Maintenance requests", "number"),
    ("lease_renewals", "Lease renewals / new leases", "number"),
    ("outlook_pct", "Outlook (%)", "number"),
]

def _sql(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"

def _execute(statement):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(statement)

def get_rows(fiscal_year=None):
    year = int(fiscal_year or FY())
    return query_rows(f"""
        SELECT p.property_id, p.property_name, p.property_type, p.city, p.state,
               p.property_manager,
               m.rentable_area_sq_ft, m.units_suites, m.occupancy_pct,
               m.energy_consumption_kwh, m.maintenance_requests,
               m.lease_renewals, m.outlook_pct, m.updated_at
        FROM {SCHEMA}.properties p
        LEFT JOIN {SCHEMA}.property_metrics m
          ON p.property_id = m.property_id AND m.fiscal_year = {year}
        WHERE p.fiscal_year = {year}
        ORDER BY p.property_name
    """)

def save_metrics(property_id, values, fiscal_year=None):
    year = int(fiscal_year or FY())
    pid = int(property_id)
    columns = [x[0] for x in METRIC_FIELDS]
    vals = [float(values.get(c)) if values.get(c) not in (None, "") else None for c in columns]
    assignments = ", ".join(f"{c} = {_sql(v)}" for c, v in zip(columns, vals))
    _execute(f"""
        MERGE INTO {SCHEMA}.property_metrics AS target
        USING (SELECT {pid} AS property_id, {year} AS fiscal_year) AS source
        ON target.property_id = source.property_id AND target.fiscal_year = source.fiscal_year
        WHEN MATCHED THEN UPDATE SET {assignments}, updated_at = current_timestamp()
        WHEN NOT MATCHED THEN INSERT (property_id, fiscal_year, {", ".join(columns)}, updated_at)
        VALUES ({pid}, {year}, {", ".join(_sql(v) for v in vals)}, current_timestamp())
    """)

def add_property(name, kind, city, state, manager, values, fiscal_year=None):
    year = int(fiscal_year or FY())
    existing = query_rows(f"SELECT COALESCE(MAX(property_id), 0) AS max_id FROM {SCHEMA}.properties")
    pid = int((existing[0] if existing else {}).get("max_id") or 0) + 1
    _execute(f"""
        INSERT INTO {SCHEMA}.properties
        (property_id, property_name, property_type, city, state, property_manager, current_status, fiscal_year)
        VALUES ({pid}, {_sql(name)}, {_sql(kind)}, {_sql(city)}, {_sql(state)}, {_sql(manager)}, 'No budget', {year})
    """)
    save_metrics(pid, values, year)
    return pid

def _fmt(value, suffix=""):
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
        return f"{number:,.1f}{suffix}" if number % 1 else f"{number:,.0f}{suffix}"
    except (TypeError, ValueError):
        return str(value)

def _metric_card(label, value, unit, icon, tint):
    return dbc.Card(dbc.CardBody([
        html.Div([
            html.Div(html.I(className=f"bi {icon}"), className="pm-kpi-icon", style={"background": tint}),
            html.Div([
                html.Div(label.upper(), className="pm-kpi-label"),
                html.Div(value, className="pm-kpi-value"),
                html.Div(unit, className="pm-kpi-unit"),
            ])
        ], className="pm-kpi-inner")
    ], className="pm-kpi-body"), className="pm-kpi-card")

def _table(rows):
    headers = [
        ("Property", "property_name"), ("Property type", "property_type"),
        ("Rentable area (sq ft)", "rentable_area_sq_ft"), ("Units / suites", "units_suites"),
        ("Occupancy (%)", "occupancy_pct"), ("Energy consumption (kWh)", "energy_consumption_kwh"),
        ("Maintenance requests", "maintenance_requests"), ("Lease renewals / new leases", "lease_renewals"),
        ("Outlook", "outlook_pct"), ("Budget linked", "budget_linked"),
    ]
    head = html.Thead(html.Tr([html.Th(label, **{"data-sort": key}) for label, key in headers] + [html.Th("Actions")]))
    body = []
    for row in rows:
        body.append(html.Tr([
            html.Td(html.Div([
                dcc.Link(row.get("property_name") or "Unnamed", href=f"/property/{row['property_id']}", className="pm-property-link"),
                html.Div(f"{row.get('city') or ''}{', ' if row.get('city') and row.get('state') else ''}{row.get('state') or ''}", className="pm-subtext")
            ])),
            html.Td(row.get("property_type") or "—"),
            html.Td(_fmt(row.get("rentable_area_sq_ft"))),
            html.Td(_fmt(row.get("units_suites"))),
            html.Td(_fmt(row.get("occupancy_pct"), "%")),
            html.Td(_fmt(row.get("energy_consumption_kwh"))),
            html.Td(_fmt(row.get("maintenance_requests"))),
            html.Td(_fmt(row.get("lease_renewals"))),
            html.Td(_fmt(row.get("outlook_pct"), "%")),
            html.Td("—"),
            html.Td(dbc.Button("✎", id={"type":"pm-edit","id":int(row["property_id"])}, size="sm", color="light", className="pm-action") )
        ]))
    if not body:
        body = [html.Tr([html.Td("No properties found for this fiscal year.", colSpan=11, className="pm-empty")])]
    return dbc.Table([head, html.Tbody(body)], bordered=False, hover=True, responsive=True, className="pm-table")

def layout():
    year = FY()
    try:
        rows = get_rows(year)
        error = None
    except Exception as exc:
        rows, error = [], str(exc)
    populated = [r for r in rows if r.get("rentable_area_sq_ft") is not None]
    def total(field):
        return sum(float(r.get(field) or 0) for r in rows)
    avg_occ = (sum(float(r["occupancy_pct"]) for r in rows if r.get("occupancy_pct") is not None) /
               max(1, sum(1 for r in rows if r.get("occupancy_pct") is not None)))
    return html.Div([
        dcc.Store(id="pm-refresh", data=0),
        dcc.Store(id="pm-selected-property"),
        dcc.Download(id="pm-csv-download"),
        html.Div([
            html.Div([html.Div("PLAN", className="pm-eyebrow"), html.H3("Property Metrics", className="pm-title"),
                      html.Div("Operating volumes that feed the Estimator, forecasts and Budget Planning.", className="pm-subtitle")]),
            html.Div([
                dcc.Dropdown(id="pm-year", options=[{"label":f"FY{year}","value":year}], value=year, clearable=False, className="pm-filter", placeholder="Fiscal year"),
                dcc.Dropdown(id="pm-period", options=[{"label":"Full year","value":"Full year"},{"label":"Monthly","value":"Monthly"},{"label":"Quarterly","value":"Quarterly"}], value="Full year", clearable=False, className="pm-filter"),
                dcc.Dropdown(id="pm-business-unit", options=[{"label":"All business units","value":"All"}], value="All", clearable=False, className="pm-filter"),
                dcc.Dropdown(id="pm-property-filter", options=[{"label":"All property","value":"All"}]+[{"label":r["property_name"],"value":str(r["property_id"])} for r in rows], value="All", clearable=False, className="pm-filter"),
            ], className="pm-filters"),
        ], className="pm-heading-row"),
        html.Div([
            _metric_card("Rentable area", _fmt(total("rentable_area_sq_ft")), "sq ft", "bi-box", "#eaf2f8"),
            _metric_card("Units / suites", _fmt(total("units_suites")), "units", "bi-speedometer2", "#eaf2f8"),
            _metric_card("Occupancy (avg)", _fmt(avg_occ, "%") if any(r.get("occupancy_pct") is not None for r in rows) else "—", "average", "bi-percent", "#eaf2f8"),
            _metric_card("Energy consumption", _fmt(total("energy_consumption_kwh")), "kWh", "bi-lightning-charge", "#eaf2f8"),
            _metric_card("Maintenance requests", _fmt(total("maintenance_requests")), "requests", "bi-tools", "#eaf2f8"),
            _metric_card("Lease renewals / new leases", _fmt(total("lease_renewals")), "leases", "bi-file-earmark-text", "#eaf2f8"),
            _metric_card("Volume factor vs plan", "—", "Applied to variable cost forecasts", "bi-arrows-expand", "#edf5ee"),
        ], className="pm-kpi-grid", id="pm-kpis"),
        html.Div([
            html.Div([html.Strong("♧ Connected data flow"), html.Span(f"  Estimator: {len(populated)} properties have metric inputs · {len(rows)} properties in portfolio.", id="pm-flow-status")]),
            html.Div([dcc.Link("Open Estimator", href="/budget-estimator", className="pm-outline-button"), dcc.Link("Forecasting", href="/executive-summary", className="pm-outline-button")], className="pm-flow-actions")
        ], className="pm-flow-bar"),
        html.Div([
            html.Div([html.Div([html.Strong(f"Property · FY{year}"), html.Div("Annual operating volumes. Editing a value updates the estimator inputs.", className="pm-subtext")]),
                      dbc.Button("+ Add property", id="pm-add-property", color="primary", size="sm", className="pm-add-button")], className="pm-table-title"),
            html.Div([
                dbc.Input(id="pm-search", placeholder="⌕  Search...", type="search", debounce=True, className="pm-search"),
                dbc.Button("⇩ CSV", id="pm-export", color="light", outline=True, size="sm"),
            ], className="pm-table-tools"),
            html.Div(id="pm-table-wrap", children=_table(rows)),
            html.Div(id="pm-message", className="pm-message"),
        ], className="pm-table-card"),
        dbc.Modal([
            dbc.ModalHeader(dbc.ModalTitle(id="pm-modal-title")),
            dbc.ModalBody([
                dbc.Row([
                    dbc.Col([dbc.Label("Property name"), dbc.Input(id="pm-name", placeholder="Property name")], md=6),
                    dbc.Col([dbc.Label("Property type"), dcc.Dropdown(id="pm-kind", options=[{"label":x,"value":x} for x in ["Residential","Office","Retail","Industrial","Mixed Use"]], placeholder="Select type")], md=6),
                    dbc.Col([dbc.Label("City"), dbc.Input(id="pm-city")], md=6),
                    dbc.Col([dbc.Label("State"), dbc.Input(id="pm-state")], md=6),
                    dbc.Col([dbc.Label("Property manager"), dbc.Input(id="pm-manager")], md=12),
                ], className="g-2 mb-3", id="pm-property-fields"),
                html.Div("OPERATING METRICS", className="pm-modal-section"),
                dbc.Row([dbc.Col([dbc.Label(label), dbc.Input(id={"type":"pm-field","field":key}, type="number", min=0, step="any")], md=6) for key,label,_ in METRIC_FIELDS], className="g-2"),
            ]),
            dbc.ModalFooter([dbc.Button("Cancel", id="pm-cancel", color="light"), dbc.Button("Save metrics", id="pm-save", color="primary")])
        ], id="pm-modal", is_open=False, size="lg", centered=True),
    ], className="pm-page", **{"data-fiscal-year":str(year)}, children=None) if False else _wrap_layout(year, rows, error, populated)

def _wrap_layout(year, rows, error, populated):
    # Build the same visible page without duplicating its child tree.
    page = layout_base(year, rows, error, populated)
    return page

def layout_base(year, rows, error, populated):
    # Re-enter the layout builder through the declarative helper.
    return _page_content(year, rows, error, populated)

def _page_content(year, rows, error, populated):
    # UI factory kept separate so the page remains easy to maintain.
    return html.Div([
        dcc.Store(id="pm-refresh", data=0), dcc.Store(id="pm-selected-property"),
        dcc.Download(id="pm-csv-download"),
        html.Div([html.Div([html.Div("PLAN",className="pm-eyebrow"),html.H3("Property Metrics",className="pm-title"),html.Div("Operating volumes that feed the Estimator, forecasts and Budget Planning.",className="pm-subtitle")]),
        html.Div([dcc.Dropdown(id="pm-year",options=[{"label":f"FY{year}","value":year}],value=year,clearable=False,className="pm-filter"),dcc.Dropdown(id="pm-period",options=[{"label":"Full year","value":"Full year"},{"label":"Monthly","value":"Monthly"},{"label":"Quarterly","value":"Quarterly"}],value="Full year",clearable=False,className="pm-filter"),dcc.Dropdown(id="pm-business-unit",options=[{"label":"All business units","value":"All"}],value="All",clearable=False,className="pm-filter"),dcc.Dropdown(id="pm-property-filter",options=[{"label":"All property","value":"All"}]+[{"label":r["property_name"],"value":str(r["property_id"])} for r in rows],value="All",clearable=False,className="pm-filter")],className="pm-filters")],className="pm-heading-row"),
        html.Div([_metric_card("Rentable area",_fmt(sum(float(r.get("rentable_area_sq_ft") or 0) for r in rows)),"sq ft","bi-box","#eaf2f8"),_metric_card("Units / suites",_fmt(sum(float(r.get("units_suites") or 0) for r in rows)),"units","bi-speedometer2","#eaf2f8"),_metric_card("Occupancy (avg)",_fmt(sum(float(r["occupancy_pct"]) for r in rows if r.get("occupancy_pct") is not None)/max(1,sum(1 for r in rows if r.get("occupancy_pct") is not None)),"%") if any(r.get("occupancy_pct") is not None for r in rows) else "—","average","bi-percent","#eaf2f8"),_metric_card("Energy consumption",_fmt(sum(float(r.get("energy_consumption_kwh") or 0) for r in rows)),"kWh","bi-lightning-charge","#eaf2f8"),_metric_card("Maintenance requests",_fmt(sum(float(r.get("maintenance_requests") or 0) for r in rows)),"requests","bi-tools","#eaf2f8"),_metric_card("Lease renewals / new leases",_fmt(sum(float(r.get("lease_renewals") or 0) for r in rows)),"leases","bi-file-earmark-text","#eaf2f8"),_metric_card("Volume factor vs plan","—","Applied to variable cost forecasts","bi-arrows-expand","#edf5ee")],className="pm-kpi-grid"),
        html.Div([html.Div([html.Strong("♧ Connected data flow"),html.Span(f"  Estimator: {len(populated)} properties have metric inputs · {len(rows)} properties in portfolio.",id="pm-flow-status")]),html.Div([dcc.Link("Open Estimator",href="/budget-estimator",className="pm-outline-button"),dcc.Link("Forecasting",href="/executive-summary",className="pm-outline-button")],className="pm-flow-actions")],className="pm-flow-bar"),
        html.Div([html.Div([html.Div([html.Strong(f"Property · FY{year}"),html.Div("Annual operating volumes. Editing a value updates the estimator inputs.",className="pm-subtext")]),dbc.Button("+ Add property",id="pm-add-property",color="primary",size="sm",className="pm-add-button")],className="pm-table-title"),html.Div([dbc.Input(id="pm-search",placeholder="⌕  Search...",type="search",debounce=True,className="pm-search"),dbc.Button("⇩ CSV",id="pm-export",color="light",outline=True,size="sm")],className="pm-table-tools"),html.Div(id="pm-table-wrap",children=_table(rows)),html.Div(id="pm-message",className="pm-message")],className="pm-table-card"),
        dbc.Modal([dbc.ModalHeader(dbc.ModalTitle(id="pm-modal-title")),dbc.ModalBody([dbc.Row([dbc.Col([dbc.Label("Property name"),dbc.Input(id="pm-name",placeholder="Property name")],md=6),dbc.Col([dbc.Label("Property type"),dcc.Dropdown(id="pm-kind",options=[{"label":x,"value":x} for x in ["Residential","Office","Retail","Industrial","Mixed Use"]],placeholder="Select type")],md=6),dbc.Col([dbc.Label("City"),dbc.Input(id="pm-city")],md=6),dbc.Col([dbc.Label("State"),dbc.Input(id="pm-state")],md=6),dbc.Col([dbc.Label("Property manager"),dbc.Input(id="pm-manager")],md=12)],className="g-2 mb-3",id="pm-property-fields"),html.Div("OPERATING METRICS",className="pm-modal-section"),dbc.Row([dbc.Col([dbc.Label(label),dbc.Input(id={"type":"pm-field","field":key},type="number",min=0,step="any")],md=6) for key,label,_ in METRIC_FIELDS],className="g-2")]),dbc.ModalFooter([dbc.Button("Cancel",id="pm-cancel",color="light"),dbc.Button("Save metrics",id="pm-save",color="primary")])],id="pm-modal",is_open=False,size="lg",centered=True)
    ],className="pm-page")

def register_callbacks(app):
    @app.callback(Output("pm-table-wrap","children"),Output("pm-flow-status","children"),Input("pm-search","value"),Input("pm-refresh","data"),Input("pm-year","value"))
    def refresh_table(search, refresh, year):
        try: rows=get_rows(year)
        except Exception as exc: return dbc.Alert(f"Could not load property metrics: {exc}",color="danger"),"Unity Catalog query failed"
        if search:
            q=search.casefold()
            rows=[r for r in rows if any(q in str(r.get(k) or "").casefold() for k in ("property_name","property_type","city","state","property_manager"))]
        count=sum(1 for r in rows if r.get("rentable_area_sq_ft") is not None)
        return _table(rows), f"Estimator: {count} properties have metric inputs · {len(rows)} properties in portfolio."

    @app.callback(Output("pm-modal","is_open"),Output("pm-modal-title","children"),Output("pm-selected-property","data"),Output("pm-name","value"),Output("pm-kind","value"),Output("pm-city","value"),Output("pm-state","value"),Output("pm-manager","value"),Output({"type":"pm-field","field":ALL},"value"),Input("pm-add-property","n_clicks"),Input({"type":"pm-edit","id":ALL},"n_clicks"),Input("pm-cancel","n_clicks"),State("pm-year","value"),prevent_initial_call=True)
    def open_modal(add_click, edit_clicks, cancel_click, year):
        trig=ctx.triggered_id
        if trig=="pm-cancel": return False,no_update,no_update,no_update,no_update,no_update,no_update,no_update,[no_update]*len(METRIC_FIELDS)
        if trig=="pm-add-property": return True,"Add property and operating metrics",None,"","Residential","","","",[None]*len(METRIC_FIELDS)
        if isinstance(trig,dict) and trig.get("type")=="pm-edit":
            pid=int(trig["id"]); row=next((r for r in get_rows(year) if int(r["property_id"])==pid),None)
            if not row: raise PreventUpdate
            return True,"Edit property metrics",pid,row.get("property_name"),row.get("property_type"),row.get("city"),row.get("state"),row.get("property_manager"),[row.get(c) for c,_,_ in METRIC_FIELDS]
        raise PreventUpdate

    @app.callback(Output("pm-modal","is_open",allow_duplicate=True),Output("pm-message","children"),Output("pm-refresh","data"),Input("pm-save","n_clicks"),State("pm-selected-property","data"),State("pm-year","value"),State("pm-name","value"),State("pm-kind","value"),State("pm-city","value"),State("pm-state","value"),State("pm-manager","value"),State({"type":"pm-field","field":ALL},"value"),State("pm-refresh","data"),prevent_initial_call=True)
    def persist_metrics(clicks,pid,year,name,kind,city,state,manager,field_values,refresh):
        if not clicks: raise PreventUpdate
        values={field[0]:value for field,value in zip(METRIC_FIELDS,field_values)}
        try:
            if pid is None:
                if not name or not name.strip(): return True,dbc.Alert("Property name is required.",color="warning"),no_update
                add_property(name.strip(),kind or "Residential",city or "",state or "",manager or "",values,year)
                message="Property and operating metrics saved."
            else:
                save_metrics(pid,values,year); message="Property metrics updated."
            return False,dbc.Alert(message,color="success",duration=3500),int(refresh or 0)+1
        except Exception as exc:
            return True,dbc.Alert(f"Save failed. Verify MODIFY privileges on properties and property_metrics. Details: {exc}",color="danger"),no_update

    @app.callback(Output("pm-csv-download","data"),Input("pm-export","n_clicks"),State("pm-year","value"),prevent_initial_call=True)
    def export_metrics(clicks,year):
        if not clicks: raise PreventUpdate
        rows=get_rows(year); output=io.StringIO()
        fields=["property_id","property_name","property_type","city","state"]+[f[0] for f in METRIC_FIELDS]
        writer=csv.DictWriter(output,fieldnames=fields); writer.writeheader()
        for row in rows: writer.writerow({k:row.get(k) for k in fields})
        return dcc.send_string(output.getvalue(),f"property_metrics_FY{year}.csv")
