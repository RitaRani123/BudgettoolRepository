"""Property Metrics workspace backed by Unity Catalog property and metric tables."""
import csv
import io
import os
from dash import Input, Output, State, ALL, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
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
    """Load the portfolio even when the optional property_metrics table is not installed."""
    year = int(fiscal_year or FY())
    # Older deployments may have property_metrics without the optional
    # volume_factor_vs_plan column. Detect the live schema before composing SQL.
    has_volume_factor = False
    try:
        described = query_rows(f"DESCRIBE TABLE {SCHEMA}.property_metrics")
        column_names = {
            str(next(iter(row.values()))).strip().lower()
            for row in described if row and next(iter(row.values())) is not None
        }
        has_volume_factor = "volume_factor_vs_plan" in column_names
    except Exception:
        # The main query below will produce the normal missing-table handling.
        pass
    volume_factor_expr = "m.volume_factor_vs_plan" if has_volume_factor else "CAST(NULL AS DOUBLE)"

    metric_query = f"""
        WITH budget_rollup AS (
            SELECT property_id,
                   SUM(CASE WHEN budget_status = 'Approved' THEN budget_amount ELSE 0 END) AS budget_linked
            FROM {SCHEMA}.budgets
            WHERE fiscal_year = {year}
            GROUP BY property_id
        )
        SELECT p.property_id, p.property_name, p.property_type, p.city, p.state,
               p.property_manager,
               CASE
                 WHEN lower(coalesce(p.property_type, '')) = 'residential' THEN 'Residential Portfolio'
                 WHEN lower(coalesce(p.property_type, '')) IN ('office','retail','industrial','mixed use') THEN 'Commercial Portfolio'
                 ELSE 'Corporate'
               END AS business_unit,
               b.budget_linked, m.property_id AS metrics_property_id,
               m.rentable_area_sq_ft, m.units_suites, m.occupancy_pct,
               m.energy_consumption_kwh, m.maintenance_requests,
               m.lease_renewals, m.outlook_pct, {volume_factor_expr} AS volume_factor_vs_plan, m.updated_at
        FROM {SCHEMA}.properties p
        LEFT JOIN {SCHEMA}.property_metrics m
          ON p.property_id = m.property_id AND m.fiscal_year = {year}
        LEFT JOIN budget_rollup b ON p.property_id = b.property_id
        WHERE p.fiscal_year = {year}
        ORDER BY p.property_name
    """
    try:
        rows = query_rows(metric_query)
        for row in rows:
            row["_metrics_table_missing"] = False
            row["_metrics_populated"] = row.get("metrics_property_id") is not None
        return rows
    except Exception as exc:
        message = str(exc).upper()
        if "TABLE_OR_VIEW_NOT_FOUND" not in message and "PROPERTY_METRICS" not in message:
            raise
        # The optional metrics table has not been created yet. Keep the portfolio
        # usable and render metric fields as NULL until notebook 04 is run.
        fallback_query = f"""
            WITH budget_rollup AS (
                SELECT property_id,
                       SUM(CASE WHEN budget_status = 'Approved' THEN budget_amount ELSE 0 END) AS budget_linked
                FROM {SCHEMA}.budgets
                WHERE fiscal_year = {year}
                GROUP BY property_id
            )
            SELECT p.property_id, p.property_name, p.property_type, p.city, p.state,
                   p.property_manager,
                   CASE
                     WHEN lower(coalesce(p.property_type, '')) = 'residential' THEN 'Residential Portfolio'
                     WHEN lower(coalesce(p.property_type, '')) IN ('office','retail','industrial','mixed use') THEN 'Commercial Portfolio'
                     ELSE 'Corporate'
                   END AS business_unit,
                   b.budget_linked, CAST(NULL AS BIGINT) AS metrics_property_id,
                   CAST(NULL AS DOUBLE) AS rentable_area_sq_ft,
                   CAST(NULL AS DOUBLE) AS units_suites,
                   CAST(NULL AS DOUBLE) AS occupancy_pct,
                   CAST(NULL AS DOUBLE) AS energy_consumption_kwh,
                   CAST(NULL AS BIGINT) AS maintenance_requests,
                   CAST(NULL AS BIGINT) AS lease_renewals,
                   CAST(NULL AS DOUBLE) AS outlook_pct,
                   CAST(NULL AS DOUBLE) AS volume_factor_vs_plan,
                   CAST(NULL AS TIMESTAMP) AS updated_at
            FROM {SCHEMA}.properties p
            LEFT JOIN budget_rollup b ON p.property_id = b.property_id
            WHERE p.fiscal_year = {year}
            ORDER BY p.property_name
        """
        rows = query_rows(fallback_query)
        for row in rows:
            row["_metrics_table_missing"] = True
            row["_metrics_populated"] = False
        return rows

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
            html.Td("$" + _fmt(row.get("budget_linked")) if row.get("budget_linked") is not None else "—"),
            html.Td(html.Div([
                dbc.Button("✎", id={"type":"pm-edit","id":int(row["property_id"])}, size="sm", color="light", className="pm-action", title="Edit property metrics"),
                dbc.Button(html.I(className="bi bi-trash"), id={"type":"pm-delete","id":int(row["property_id"])}, size="sm", color="danger", outline=True, className="pm-action pm-delete-action", title="Delete property")
            ], className="pm-row-actions"))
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
    metrics_missing = bool(rows) and not any(r.get("_metrics_populated") for r in rows)
    return _page_content(year, rows, error, populated, metrics_missing=metrics_missing)


def _page_content(year, rows, error, populated, metrics_missing=False):
    # UI factory kept separate so the page remains easy to maintain.
    return html.Div([
        dbc.Alert(["Unable to load the property portfolio. Verify the app service principal has SELECT on properties and budgets. ", html.Code(error)], color="danger") if error else (dbc.Alert(["Property list loaded. Operating metric values and editing are enabled after you run ", html.Code("notebooks/04_create_property_metrics_table.py"), " in Databricks and grant the app service principal SELECT and MODIFY on ", html.Code("budget_catalog.budget_schema.property_metrics"), "."], color="warning", dismissable=True) if metrics_missing else html.Div()),
        dcc.Store(id="pm-refresh", data=0), dcc.Store(id="pm-selected-property"), dcc.Store(id="pm-delete-selected"), dcc.Store(id="pm-page", data=1),
        dcc.Download(id="pm-csv-download"),
        html.Div([html.Div([html.Div("PLAN",className="pm-eyebrow"),html.H3("Property Metrics",className="pm-title"),html.Div("Operating volumes that feed the Estimator, forecasts and Budget Planning.",className="pm-subtitle")]),
        html.Div([dcc.Dropdown(id="pm-year",options=[{"label":f"FY{year}","value":year}],value=year,clearable=False,className="pm-filter"),dcc.Dropdown(id="pm-period",options=[{"label":"Full year","value":"Full year"}],value="Full year",clearable=False,className="pm-filter"),dcc.Dropdown(id="pm-business-unit",options=[{"label":"All business units","value":"All"},{"label":"Residential Portfolio","value":"Residential Portfolio"},{"label":"Commercial Portfolio","value":"Commercial Portfolio"},{"label":"Corporate","value":"Corporate"}],value="All",clearable=False,className="pm-filter"),dcc.Dropdown(id="pm-property-filter",options=[{"label":"All property","value":"All"}]+[{"label":r["property_name"],"value":str(r["property_id"])} for r in rows],value="All",clearable=False,className="pm-filter")],className="pm-filters")],className="pm-heading-row"),
        html.Div([_metric_card("Rentable area",_fmt(sum(float(r.get("rentable_area_sq_ft") or 0) for r in rows)) if populated else "—","sq ft","bi-box","#eaf2f8"),_metric_card("Units / suites",_fmt(sum(float(r.get("units_suites") or 0) for r in rows)) if any(r.get("units_suites") is not None for r in rows) else "—","units","bi-speedometer2","#eaf2f8"),_metric_card("Occupancy (avg)",_fmt(sum(float(r["occupancy_pct"]) for r in rows if r.get("occupancy_pct") is not None)/max(1,sum(1 for r in rows if r.get("occupancy_pct") is not None)),"%") if any(r.get("occupancy_pct") is not None for r in rows) else "—","average","bi-percent","#eaf2f8"),_metric_card("Energy consumption",_fmt(sum(float(r.get("energy_consumption_kwh") or 0) for r in rows)) if any(r.get("energy_consumption_kwh") is not None for r in rows) else "—","kWh","bi-lightning-charge","#eaf2f8"),_metric_card("Maintenance requests",_fmt(sum(float(r.get("maintenance_requests") or 0) for r in rows)) if any(r.get("maintenance_requests") is not None for r in rows) else "—","requests","bi-tools","#eaf2f8"),_metric_card("Lease renewals / new leases",_fmt(sum(float(r.get("lease_renewals") or 0) for r in rows)) if any(r.get("lease_renewals") is not None for r in rows) else "—","leases","bi-file-earmark-text","#eaf2f8"),_metric_card("Volume factor vs plan",_fmt(sum(float(r["volume_factor_vs_plan"]) for r in rows if r.get("volume_factor_vs_plan") is not None)/max(1,sum(1 for r in rows if r.get("volume_factor_vs_plan") is not None)),"×") if any(r.get("volume_factor_vs_plan") is not None for r in rows) else "—","Applied to variable cost forecasts","bi-arrows-expand","#edf5ee")],className="pm-kpi-grid",id="pm-kpis"),
        html.Div([html.Div([html.Strong("♧ Connected data flow"),html.Span(f"  Estimator: {len(populated)} properties have metric inputs · {len(rows)} properties in portfolio.",id="pm-flow-status")]),html.Div([dcc.Link("Open Estimator",href="/budget-estimator",className="pm-outline-button"),dcc.Link("Forecasting",href="/executive-summary",className="pm-outline-button")],className="pm-flow-actions")],className="pm-flow-bar"),
        html.Div([html.Div([html.Div([html.Strong(f"Property · FY{year}"),html.Div("Annual operating volumes. Editing a value updates the estimator inputs.",className="pm-subtext")]),dbc.Button("+ Add property",id="pm-add-property",color="primary",size="sm",className="pm-add-button")],className="pm-table-title"),html.Div([dbc.Input(id="pm-search",placeholder="⌕  Search...",type="search",debounce=True,className="pm-search"),dbc.Button("⇩ CSV",id="pm-export",color="light",outline=True,size="sm")],className="pm-table-tools"),html.Div(id="pm-table-wrap",children=_table(rows[:10])),html.Div([html.Div("Showing 1–" + str(min(10,len(rows))) + " of " + str(len(rows)) + " properties",id="pm-page-info",className="pm-subtext"),html.Div([dbc.Button("Previous",id="pm-prev",color="light",outline=True,size="sm",disabled=True),dbc.Button("Next",id="pm-next",color="light",outline=True,size="sm",disabled=len(rows)<=10)],className="d-flex gap-2 pm-pagination-controls",style={"display":"flex","visibility":"visible","opacity":"1","gap":"8px"})],className="d-flex justify-content-between align-items-center px-3 py-2 pm-pagination-visible",style={"display":"flex","visibility":"visible","opacity":"1","position":"relative","zIndex":"1"},id="pm-pagination"),html.Div(id="pm-message",className="pm-message")],className="pm-table-card"),
        html.Div([
            html.Div([
                html.Strong("Metric comparison"),
                dcc.Dropdown(
                    id="pm-comparison-metric",
                    options=[{"label":label,"value":key} for key,label,_ in METRIC_FIELDS],
                    value="rentable_area_sq_ft",
                    clearable=False,
                    searchable=False,
                    className="pm-comparison-select",
                    style={"width":"220px","fontSize":"12px"}
                )
            ],style={"display":"flex","alignItems":"center","justifyContent":"space-between","gap":"12px","padding":"14px 18px","borderBottom":"1px solid #e5e9ed"}),
            html.Div(
                dcc.Graph(
                    id="pm-comparison-chart",
                    config={"displayModeBar":False,"responsive":True},
                    style={"width":"100%","height":"1050px"},
                    figure=go.Figure().update_layout(
                        annotations=[{"text":"Loading property metrics…","xref":"paper","yref":"paper","x":0.5,"y":0.5,"showarrow":False}],
                        margin={"l":130,"r":35,"t":15,"b":35},
                        paper_bgcolor="white",plot_bgcolor="white",height=1050
                    )
                ),
                className="pm-comparison-scroll",
                style={
                    "height":"440px",
                    "maxHeight":"440px",
                    "overflowY":"scroll",
                    "overflowX":"hidden",
                    "scrollbarGutter":"stable",
                    "minHeight":"0",
                    "width":"100%",
                    "position":"relative"
                }
            )
        ],className="pm-chart-card",style={"background":"#fff","border":"1px solid #dfe5ea","borderRadius":"12px","marginTop":"16px","overflow":"visible"}),
        dbc.Modal([dbc.ModalHeader(dbc.ModalTitle(id="pm-modal-title")),dbc.ModalBody([
            html.Div([dbc.Label("Property *"),dcc.Dropdown(id="pm-property-choice",options=[{"label":r.get("property_name"),"value":int(r["property_id"])} for r in rows],placeholder="Select property",clearable=False)],id="pm-property-choice-wrap",style={"display":"none","marginBottom":"14px"}),
            dbc.Row([dbc.Col([dbc.Label("Property name *"),dbc.Input(id="pm-name",placeholder="Property name")],md=6),dbc.Col([dbc.Label("Property type"),dcc.Dropdown(id="pm-kind",options=[{"label":x,"value":x} for x in ["Residential","Office","Retail","Industrial","Mixed Use"]],placeholder="Select type")],md=6),dbc.Col([dbc.Label("City"),dbc.Input(id="pm-city")],md=6),dbc.Col([dbc.Label("State"),dbc.Input(id="pm-state")],md=6),dbc.Col([dbc.Label("Property manager"),dbc.Input(id="pm-manager")],md=12)],className="g-2 mb-3",id="pm-property-fields"),
            html.Div("ANNUAL VOLUMES",className="pm-modal-section"),
            html.Div("Plan figures for FY2026. They pre-fill the Estimator and Forecasting.",className="pm-subtext mb-2"),
            dbc.Row([dbc.Col([dbc.Label(label),dbc.Input(id={"type":"pm-field","field":key},type="number",min=0,step="any")],md=6) for key,label,_ in METRIC_FIELDS],className="g-2")
        ]),dbc.ModalFooter([dbc.Button("Cancel",id="pm-cancel",color="light"),dbc.Button("Save",id="pm-save",color="primary")])],id="pm-modal",is_open=False,size="lg",centered=True),
        dbc.Modal([dbc.ModalHeader(dbc.ModalTitle("Delete property?")),dbc.ModalBody(id="pm-delete-body"),dbc.ModalFooter([dbc.Button("Cancel",id="pm-delete-cancel",color="light"),dbc.Button("Delete property",id="pm-delete-confirm",color="danger")])],id="pm-delete-modal",is_open=False,centered=True)
    ],className="pm-page")

def register_callbacks(app):
    @app.callback(
        Output("pm-comparison-chart","figure"),
        Input("pm-refresh","data"),Input("pm-year","value"),
        Input("pm-business-unit","value"),Input("pm-property-filter","value"),
        Input("pm-comparison-metric","value")
    )
    def refresh_metric_comparison(refresh,year,business_unit,property_filter,metric_key):
        metric_meta=next((item for item in METRIC_FIELDS if item[0]==metric_key),METRIC_FIELDS[0])
        metric_key,label,_=metric_meta
        try:
            rows=get_rows(year)
            if business_unit and business_unit!="All":
                rows=[r for r in rows if r.get("business_unit")==business_unit]
            valid=[]
            for row in rows:
                value=row.get(metric_key)
                if value is None:
                    continue
                try:
                    numeric=float(value)
                except (TypeError,ValueError):
                    continue
                valid.append((str(row.get("property_name") or "Unnamed property"),numeric))
            # Keep the comparison at portfolio level: the property selector is a
            # table/detail filter, while this chart compares every property in the
            # selected business unit. Do not manufacture values for missing metrics.
            if not valid:
                fig=go.Figure()
                fig.add_annotation(
                    text=f"No {label.lower()} values are available for this selection. "
                         "Run notebook 04_create_property_metrics_table.py or enter metric values.",
                    xref="paper",yref="paper",x=0.5,y=0.5,showarrow=False,
                    font={"size":13,"color":"#64748b"}
                )
                fig.update_xaxes(visible=False); fig.update_yaxes(visible=False)
            else:
                # Highest value at the top, like the supplied reference chart.
                valid.sort(key=lambda item:item[1], reverse=True)
                names=[item[0] for item in valid]
                values=[item[1] for item in valid]
                fig=go.Figure(go.Bar(
                    x=values,y=names,orientation="h",
                    marker={
                        "color":"#24577b",
                        "line":{"color":"#1b4968","width":0.4}
                    },
                    width=0.62,
                    hovertemplate="<b>%{y}</b><br>"+label+": %{x:,.2f}<extra></extra>"
                ))
                fig.update_xaxes(
                    title=None,showgrid=True,gridcolor="#e9eef3",
                    zeroline=False,tickformat=",.0f",ticks="outside",
                    tickfont={"size":10,"color":"#718096"},
                    automargin=True
                )
                fig.update_yaxes(
                    title=None,showgrid=False,automargin=True,
                    categoryorder="array",categoryarray=list(reversed(names)),
                    tickfont={"size":10,"color":"#536273"},
                    ticks=""
                )
                fig.add_annotation(
                    text=f"{len(valid)} properties with {label.lower()} values",
                    xref="paper",yref="paper",x=0,y=1.12,
                    xanchor="left",showarrow=False,
                    font={"size":10,"color":"#718096"}
                )
            fig.update_layout(
                margin={"l":12,"r":28,"t":42,"b":42},
                height=max(420,min(1800,30*len(valid)+120)) if valid else 380,
                paper_bgcolor="white",plot_bgcolor="white",
                font={"family":"Inter, Arial, sans-serif","size":11,"color":"#536273"},
                showlegend=False,bargap=0.34,
                hoverlabel={"bgcolor":"#172f45","font":{"color":"white"}},
                dragmode=False
            )
            return fig
        except Exception as exc:
            fig=go.Figure()
            fig.add_annotation(text=f"Unable to load metric comparison: {exc}",xref="paper",yref="paper",x=0.5,y=0.5,showarrow=False,font={"size":12,"color":"#b42318"})
            fig.update_xaxes(visible=False);fig.update_yaxes(visible=False)
            fig.update_layout(margin={"l":20,"r":20,"t":15,"b":20},height=360,paper_bgcolor="white",plot_bgcolor="white")
            return fig

    @app.callback(Output("pm-kpis","children"),Input("pm-refresh","data"),Input("pm-year","value"),Input("pm-period","value"),Input("pm-business-unit","value"),Input("pm-property-filter","value"))
    def refresh_kpis(refresh, year, period, business_unit, property_filter):
        try:
            rows = get_rows(year)
        except Exception:
            rows = []
        if business_unit and business_unit != "All":
            rows = [r for r in rows if r.get("business_unit") == business_unit]
        if property_filter and property_filter != "All":
            rows = [r for r in rows if str(r.get("property_id")) == str(property_filter)]
        def sum_metric(key):
            values = [float(r[key]) for r in rows if r.get(key) is not None]
            return _fmt(sum(values)) if values else "—"
        occupancy = [float(r["occupancy_pct"]) for r in rows if r.get("occupancy_pct") is not None]
        return [
            _metric_card("Rentable area", sum_metric("rentable_area_sq_ft"), "sq ft", "bi-box", "#eaf2f8"),
            _metric_card("Units / suites", sum_metric("units_suites"), "units", "bi-speedometer2", "#eaf2f8"),
            _metric_card("Occupancy (avg)", _fmt(sum(occupancy)/len(occupancy), "%") if occupancy else "—", "average", "bi-percent", "#eaf2f8"),
            _metric_card("Energy consumption", sum_metric("energy_consumption_kwh"), "kWh", "bi-lightning-charge", "#eaf2f8"),
            _metric_card("Maintenance requests", sum_metric("maintenance_requests"), "requests", "bi-tools", "#eaf2f8"),
            _metric_card("Lease renewals / new leases", sum_metric("lease_renewals"), "leases", "bi-file-earmark-text", "#eaf2f8"),
            _metric_card("Volume factor vs plan", _fmt(sum(float(r["volume_factor_vs_plan"]) for r in rows if r.get("volume_factor_vs_plan") is not None)/max(1,sum(1 for r in rows if r.get("volume_factor_vs_plan") is not None)),"×") if any(r.get("volume_factor_vs_plan") is not None for r in rows) else "—", "Applied to variable cost forecasts" if any(r.get("volume_factor_vs_plan") is not None for r in rows) else "Not available until driver-to-plan mapping is configured", "bi-arrows-expand", "#edf5ee"),
        ]

    @app.callback(
        Output("pm-table-wrap","children"),
        Output("pm-flow-status","children"),
        Output("pm-property-filter","options"),
        Output("pm-page","data"),
        Output("pm-page-info","children"),
        Output("pm-prev","disabled"),
        Output("pm-next","disabled"),
        Input("pm-search","value"),
        Input("pm-refresh","data"),
        Input("pm-year","value"),
        Input("pm-business-unit","value"),
        Input("pm-period","value"),
        Input("pm-property-filter","value"),
        Input("pm-prev","n_clicks"),
        Input("pm-next","n_clicks"),
        State("pm-page","data"),
    )
    def refresh_table(search, refresh, year, business_unit, period, property_filter, prev_clicks, next_clicks, current_page):
        page_size = 10
        try:
            all_rows = get_rows(year)
        except Exception as exc:
            return dbc.Alert(f"Could not load property portfolio: {exc}",color="danger"),"Unity Catalog query failed",no_update,1,"",True,True
        options=[{"label":"All property","value":"All"}]+[{"label":r["property_name"],"value":str(r["property_id"])} for r in all_rows]
        rows = all_rows
        if business_unit and business_unit != "All":
            rows=[r for r in rows if r.get("business_unit") == business_unit]
        if property_filter and property_filter != "All":
            rows=[r for r in rows if str(r.get("property_id")) == str(property_filter)]
        if search:
            q=search.casefold()
            rows=[r for r in rows if any(q in str(r.get(k) or "").casefold() for k in ("property_name","property_type","city","state","property_manager"))]
        total = len(rows)
        pages = max(1, (total + page_size - 1) // page_size)
        triggered = ctx.triggered_id
        page = int(current_page or 1)
        if triggered in ("pm-search", "pm-refresh", "pm-year", "pm-business-unit", "pm-period", "pm-property-filter"):
            page = 1
        elif triggered == "pm-prev":
            page = max(1, page - 1)
        elif triggered == "pm-next":
            page = min(pages, page + 1)
        page = min(page, pages)
        start = (page - 1) * page_size
        end = min(start + page_size, total)
        count=sum(1 for r in rows if r.get("_metrics_populated"))
        metrics_missing=bool(rows) and not any(r.get("_metrics_populated") for r in rows)
        status = (f"Property list loaded · no FY{year} metric rows found; run notebook 04_create_property_metrics_table.py · {total} properties in portfolio." if metrics_missing else f"Estimator: {count} properties have metric inputs · {total} properties in portfolio.")
        info = f"Showing {start + 1 if total else 0}–{end} of {total} properties · Page {page} of {pages} · 10 per page"
        return _table(rows[start:end]), status, options, page, info, page <= 1, page >= pages

    @app.callback(
        Output("pm-modal","is_open"),Output("pm-modal-title","children"),Output("pm-selected-property","data"),
        Output("pm-name","value"),Output("pm-kind","value"),Output("pm-city","value"),Output("pm-state","value"),Output("pm-manager","value"),
        Output("pm-property-choice","value"),Output("pm-property-choice-wrap","style"),Output("pm-property-fields","style"),
        Output({"type":"pm-field","field":ALL},"value"),
        Input("pm-add-property","n_clicks"),Input({"type":"pm-edit","id":ALL},"n_clicks"),Input("pm-cancel","n_clicks"),
        State("pm-year","value"),prevent_initial_call=True)
    def open_modal(add_click, edit_clicks, cancel_click, year):
        trig=ctx.triggered_id
        triggered_value=ctx.triggered[0].get("value") if ctx.triggered else None
        if not triggered_value:
            raise PreventUpdate
        if trig=="pm-cancel":
            return False,no_update,no_update,no_update,no_update,no_update,no_update,no_update,no_update,no_update,no_update,[no_update]*len(METRIC_FIELDS)
        if trig=="pm-add-property":
            return True,"Add property",None,"","Residential","","","",None,{"display":"none"},{"display":"block"},[None]*len(METRIC_FIELDS)
        if isinstance(trig,dict) and trig.get("type")=="pm-edit":
            pid=int(trig["id"]); row=next((r for r in get_rows(year) if int(r["property_id"])==pid),None)
            if not row: raise PreventUpdate
            return True,"Edit property · FY"+str(year),pid,row.get("property_name"),row.get("property_type"),row.get("city"),row.get("state"),row.get("property_manager"),pid,{"display":"block","marginBottom":"14px"},{"display":"none"},[row.get(c) for c,_,_ in METRIC_FIELDS]
        raise PreventUpdate

    @app.callback(Output("pm-modal","is_open",allow_duplicate=True),Output("pm-message","children"),Output("pm-refresh","data"),Input("pm-save","n_clicks"),State("pm-selected-property","data"),State("pm-year","value"),State("pm-name","value"),State("pm-kind","value"),State("pm-city","value"),State("pm-state","value"),State("pm-manager","value"),State("pm-property-choice","value"),State({"type":"pm-field","field":ALL},"value"),State("pm-refresh","data"),prevent_initial_call=True)
    def persist_metrics(clicks,pid,year,name,kind,city,state,manager,property_choice,field_values,refresh):
        if not clicks: raise PreventUpdate
        values={field[0]:value for field,value in zip(METRIC_FIELDS,field_values)}
        try:
            if pid is None:
                if not name or not name.strip(): return True,dbc.Alert("Property name is required.",color="warning"),no_update
                add_property(name.strip(),kind or "Residential",city or "",state or "",manager or "",values,year)
                message="Property and operating metrics saved."
            else:
                pid = int(property_choice or pid)
                save_metrics(pid,values,year); message="Property metrics updated."
            return False,dbc.Alert(message,color="success",duration=3500),int(refresh or 0)+1
        except Exception as exc:
            return True,dbc.Alert(f"Save failed. Verify MODIFY privileges on properties and property_metrics. Details: {exc}",color="danger"),no_update

    @app.callback(
        Output("pm-delete-modal","is_open"),Output("pm-delete-body","children"),Output("pm-delete-selected","data"),
        Input({"type":"pm-delete","id":ALL},"n_clicks"),Input("pm-delete-cancel","n_clicks"),
        State("pm-year","value"),prevent_initial_call=True)
    def open_delete_modal(delete_clicks,cancel_click,year):
        triggered=ctx.triggered_id
        value=ctx.triggered[0].get("value") if ctx.triggered else None
        if not value: raise PreventUpdate
        if triggered=="pm-delete-cancel": return False,no_update,None
        if isinstance(triggered,dict) and triggered.get("type")=="pm-delete":
            pid=int(triggered["id"])
            row=next((r for r in get_rows(year) if int(r["property_id"])==pid),None)
            if not row: raise PreventUpdate
            return True,html.Div([html.Strong(row.get("property_name") or "This property")," will be removed from the property portfolio. Properties with existing budgets cannot be deleted to protect linked budget records."]),pid
        raise PreventUpdate

    @app.callback(
        Output("pm-selected-property","data",allow_duplicate=True),
        Output({"type":"pm-field","field":ALL},"value",allow_duplicate=True),
        Input("pm-property-choice","value"),State("pm-year","value"),
        prevent_initial_call=True)
    def load_selected_property_metrics(property_id,year):
        if property_id in (None,""): raise PreventUpdate
        row=next((r for r in get_rows(year) if int(r["property_id"])==int(property_id)),None)
        if not row: raise PreventUpdate
        return int(property_id),[row.get(c) for c,_,_ in METRIC_FIELDS]

    @app.callback(
        Output("pm-delete-modal","is_open",allow_duplicate=True),Output("pm-message","children",allow_duplicate=True),Output("pm-refresh","data",allow_duplicate=True),
        Input("pm-delete-confirm","n_clicks"),State("pm-delete-selected","data"),State("pm-refresh","data"),prevent_initial_call=True)
    def delete_property(clicks,pid,refresh):
        if not clicks or pid is None: raise PreventUpdate
        try:
            references=query_rows(f"SELECT COUNT(*) AS row_count FROM {SCHEMA}.budgets WHERE property_id={int(pid)}")
            if references and int(references[0].get("row_count") or 0)>0:
                return False,dbc.Alert("This property has budget records and cannot be deleted. Archive it or remove linked budgets through the approved data process.",color="warning"),no_update
            _execute(f"DELETE FROM {SCHEMA}.property_metrics WHERE property_id={int(pid)}")
            _execute(f"DELETE FROM {SCHEMA}.properties WHERE property_id={int(pid)}")
            return False,dbc.Alert("Property deleted successfully.",color="success",duration=3500),int(refresh or 0)+1
        except Exception as exc:
            return False,dbc.Alert(f"Delete failed. Check table permissions and linked records. Details: {exc}",color="danger"),no_update

    @app.callback(
        Output("pm-csv-download","data"),Input("pm-export","n_clicks"),
        State("pm-year","value"),State("pm-search","value"),
        State("pm-business-unit","value"),State("pm-property-filter","value"),
        prevent_initial_call=True)
    def export_metrics(clicks,year,search,business_unit,property_filter):
        if not clicks: raise PreventUpdate
        rows=get_rows(year)
        if business_unit and business_unit != "All":
            rows=[r for r in rows if r.get("business_unit")==business_unit]
        if property_filter and property_filter != "All":
            rows=[r for r in rows if str(r.get("property_id"))==str(property_filter)]
        if search and search.strip():
            q=search.strip().casefold()
            rows=[r for r in rows if any(q in str(r.get(k) or "").casefold() for k in ("property_name","property_type","city","state","property_manager"))]
        output=io.StringIO()
        fields=["property_id","property_name","property_type","business_unit","city","state","property_manager","budget_linked"]+[f[0] for f in METRIC_FIELDS]
        writer=csv.DictWriter(output,fieldnames=fields); writer.writeheader()
        for row in rows: writer.writerow({k:row.get(k) for k in fields})
        return dcc.send_string(output.getvalue(),f"property_metrics_FY{year}.csv")
