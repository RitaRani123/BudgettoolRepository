"""Property-scoped Budget Intelligence workspace.

The property page keeps all navigation and data scoped to the property selected
from the Dashboard. Optional feature tables are queried defensively so one
unprovisioned feature does not break the entire workspace.
"""
import os
import csv
import io
import calendar
from datetime import date, datetime
from dash import Input, Output, State, ctx, dcc, html, no_update, get_relative_path
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from database.databricks_connection import query_rows

SCHEMA = "budget_catalog.budget_schema"
NAVY = "#102f4b"
BLUE = "#17496b"
BORDER = "#e0e6eb"
MUTED = "#718096"


def _sql_id(value):
    value = str(value or "").strip()
    if not value or len(value) > 128:
        raise ValueError("Invalid property identifier.")
    return value if value.isdigit() else "'" + value.replace("'", "''") + "'"


def _money(value, decimals=0):
    try:
        return f"${float(value or 0):,.{decimals}f}"
    except (TypeError, ValueError):
        return "—"


def _query(sql):
    try:
        return [dict(row) for row in query_rows(sql)]
    except Exception:
        return []


def _table(title, rows, columns=None, empty_note="No records are available for this property and fiscal year."):
    if not rows:
        return html.Div([
            html.H6(title, style={"fontSize": "12px", "fontWeight": "750", "color": BLUE}),
            dbc.Alert(empty_note, color="light", className="py-2", style={"fontSize": "10px"}),
        ], style={"marginBottom": "14px"})
    columns = columns or list(rows[0].keys())
    columns = [c for c in columns if c in rows[0]][:12]
    return html.Div([
        html.H6(title, style={"fontSize": "12px", "fontWeight": "750", "color": BLUE, "marginBottom": "8px"}),
        html.Div(dbc.Table([
            html.Thead(html.Tr([html.Th(c.replace("_", " ").title(), style={
                "background": "#edf3f8", "fontSize": "9px", "padding": "9px", "whiteSpace": "nowrap"
            }) for c in columns])),
            html.Tbody([html.Tr([html.Td(
                _money(r.get(c), 2) if any(k in c for k in ("amount", "cost", "balance", "forecast")) else
                ("—" if r.get(c) is None else str(r.get(c))),
                style={"fontSize": "9px", "padding": "8px", "borderBottom": "1px solid #edf0f3",
                       "whiteSpace": "nowrap"}
            ) for c in columns]) for r in rows])
        ], bordered=False, hover=True, size="sm", className="mb-0"),
        style={"overflowX": "auto", "border": "1px solid " + BORDER, "borderRadius": "8px"}),
    ], style={"marginBottom": "16px"})


def _card(label, value, note):
    return dbc.Card(dbc.CardBody([
        html.Div(label.upper(), style={"fontSize": "9px", "fontWeight": "750", "color": MUTED}),
        html.Div(value, style={"fontSize": "20px", "fontWeight": "800", "color": "#18344b", "margin": "4px 0"}),
        html.Div(note, style={"fontSize": "9px", "color": MUTED}),
    ], style={"padding": "11px 13px"}), style={"border": "1px solid " + BORDER, "borderRadius": "9px", "height": "100%"})


def _load_context(property_id, year):
    pid = _sql_id(property_id)
    year = int(year)
    property_rows = _query(f"SELECT * FROM {SCHEMA}.properties WHERE property_id={pid} AND fiscal_year={year} LIMIT 1")
    budgets = _query(f"SELECT * FROM {SCHEMA}.budgets WHERE property_id={pid} AND fiscal_year={year} ORDER BY budget_id")
    actuals = _query(
        f"SELECT a.* FROM {SCHEMA}.budget_actuals a JOIN {SCHEMA}.budgets b ON a.budget_id=b.budget_id "
        f"WHERE a.property_id={pid} AND b.fiscal_year={year} ORDER BY a.period_start"
    )
    forecasts = _query(f"SELECT * FROM {SCHEMA}.budget_forecasts WHERE property_id={pid} AND fiscal_year={year} ORDER BY budget_id")
    approvals = _query(
        f"SELECT a.* FROM {SCHEMA}.budget_approvals a JOIN {SCHEMA}.budgets b ON a.budget_id=b.budget_id "
        f"WHERE b.property_id={pid} AND b.fiscal_year={year} ORDER BY a.updated_date DESC"
    )
    return property_rows[0] if property_rows else {}, budgets, actuals, forecasts, approvals


def _overview(property_id, year, profile, budgets, actuals, forecasts):
    approved = sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").lower() == "approved")
    actual = sum(float(r.get("actual_amount") or 0) for r in actuals)
    forecast = sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
    available = approved - actual
    kpis = dbc.Row([
        dbc.Col(_card("Approved budget", _money(approved), f"FY{year} approved"), md=3),
        dbc.Col(_card("Spent to date", _money(actual), f"{(actual / approved * 100):.1f}% used" if approved else "No approved budget"), md=3),
        dbc.Col(_card("Available", _money(available), "Approved less recorded actuals"), md=3),
        dbc.Col(_card("Year-end forecast", _money(forecast), f"{(forecast-approved):+,.0f} vs approved" if approved else "No approved baseline"), md=3),
    ], className="g-2 mb-3")
    monthly = {m: 0.0 for m in range(1, 13)}
    for row in actuals:
        p = row.get("period_start")
        try:
            month = p.month if hasattr(p, "month") else datetime.fromisoformat(str(p)[:10]).month
            monthly[month] += float(row.get("actual_amount") or 0)
        except Exception:
            pass
    fig = go.Figure()
    fig.add_bar(name="Budget", x=[calendar.month_abbr[m] for m in range(1,13)],
                y=[approved/12]*12, marker_color="#8aa6bd")
    fig.add_bar(name="Actual", x=[calendar.month_abbr[m] for m in range(1,13)],
                y=[monthly[m] for m in range(1,13)], marker_color="#2878a8")
    fig.add_bar(name="Forecast", x=[calendar.month_abbr[m] for m in range(1,13)],
                y=[forecast/12]*12, marker_color="#e0a64b")
    fig.update_layout(barmode="group", height=280, margin={"l":45,"r":12,"t":12,"b":35},
        paper_bgcolor="white", plot_bgcolor="white", legend={"orientation":"h","y":1.12,"x":0},
        yaxis={"tickprefix":"$","gridcolor":"#edf1f5"}, font={"size":10,"color":"#425466"})
    info = [{"field": k.replace("_"," ").title(), "value": v} for k,v in profile.items()
            if k not in ("property_id","fiscal_year") and v is not None]
    return html.Div([
        kpis,
        dbc.Card(dbc.CardBody([
            html.Div("Budget vs actual by month", style={"fontWeight":"750","fontSize":"12px","color":BLUE}),
            dcc.Graph(figure=fig, config={"displayModeBar":False}, responsive=True),
            html.Div("Budget and forecast bars are annual totals divided evenly by 12; actuals use recorded monthly transactions.",
                     style={"fontSize":"9px","color":MUTED})
        ]), className="mb-3", style={"border":"1px solid "+BORDER,"borderRadius":"9px"}),
        dbc.Card(dbc.CardBody([
            html.Div("Property information", style={"fontWeight":"750","fontSize":"12px","color":BLUE,"marginBottom":"8px"}),
            dbc.Row([dbc.Col([html.Div(x["field"],style={"fontSize":"8px","color":MUTED,"textTransform":"uppercase"}),
                              html.Div(str(x["value"]),style={"fontSize":"10px","fontWeight":"650","color":"#263849"})],
                             md=3, className="mb-2") for x in info])
        ]), style={"border":"1px solid "+BORDER,"borderRadius":"9px"})
    ])


def _budgets_tab(property_id, year, budgets, actuals, forecasts, approvals):
    pid = _sql_id(property_id)
    details = _query(
        f"SELECT d.* FROM {SCHEMA}.budget_details d JOIN {SCHEMA}.budgets b ON d.budget_id=b.budget_id "
        f"WHERE b.property_id={pid} AND b.fiscal_year={int(year)} ORDER BY d.budget_id"
    )
    expenses = _query(f"SELECT * FROM {SCHEMA}.budget_expense_lines WHERE property_id={pid} AND budget_id IN "
                      f"(SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={int(year)}) ORDER BY budget_id,line_number")
    revenues = _query(f"SELECT * FROM {SCHEMA}.budget_revenue_lines WHERE property_id={pid} AND budget_id IN "
                      f"(SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={int(year)}) ORDER BY budget_id,line_number")
    return html.Div([
        html.Div([
            html.Div("Budget records and their linked financial detail.",style={"fontSize":"10px","color":MUTED}),
            dcc.Link("＋ Create budget", href=get_relative_path(f"/new-budget?property_id={property_id}&fiscal_year={year}"),
                     className="btn btn-sm btn-primary", style={"fontSize":"10px","textDecoration":"none"})
        ],style={"display":"flex","justifyContent":"space-between","alignItems":"center","marginBottom":"12px"}),
        _table("Budgets",budgets,["budget_id","fiscal_year","budget_amount","budget_status","owner_name","currency"]),
        _table("Budget details",details,["budget_id","budget_name","budget_function","scenario","budget_period","business_unit","notes"]),
        _table("Expense lines",expenses,["budget_id","line_number","category","description","quantity","unit_cost","amount","phasing"]),
        _table("Revenue lines",revenues,["budget_id","line_number","category","description","quantity","unit_cost","amount","phasing"]),
        _table("Actual spending",actuals,["actual_id","budget_id","period_start","actual_amount","currency"]),
        _table("Forecasts",forecasts,["budget_id","forecast_year_end","actuals_to_date","forecast_note"]),
        _table("Approval history",approvals,["approval_id","budget_id","approval_status","approver_name","comments","updated_date"]),
    ])


def _estimator_tab(property_id, year):
    pid = _sql_id(property_id)
    scenarios = _query(f"SELECT * FROM {SCHEMA}.estimator_scenarios WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY created_at DESC")
    metrics = _query(f"SELECT * FROM {SCHEMA}.property_metrics WHERE property_id={pid} AND fiscal_year={int(year)} LIMIT 1")
    budget = _query(f"SELECT budget_id,budget_amount,budget_status FROM {SCHEMA}.budgets WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY budget_id DESC")
    return html.Div([
        html.Div([
            html.Div("Saved estimator scenarios and the operating metrics used as estimate drivers.",style={"fontSize":"10px","color":MUTED}),
            dcc.Link("Open full Budget Estimator",href=get_relative_path("/budget-estimator")+f"?property_id={property_id}",
                     className="btn btn-sm btn-outline-primary",style={"fontSize":"9px","textDecoration":"none"})
        ],style={"display":"flex","justifyContent":"space-between","alignItems":"center","marginBottom":"12px"}),
        _table("Estimator scenarios",scenarios,["scenario_id","scenario_name","recommended_amount","low_amount","high_amount","estimation_method","created_by","created_at"]),
        _table("Property metrics used by estimator",metrics,["rentable_area_sq_ft","units_suites","occupancy_pct","energy_consumption_kwh","maintenance_requests","lease_renewals","outlook_pct"]),
        _table("Budget baseline",budget,["budget_id","budget_amount","budget_status"]),
        dbc.Alert("Use the full estimator to calculate and save a new scenario. The link opens the estimator with this property preselected when supported by the current estimator route.",color="info",style={"fontSize":"10px"})
    ])


def _metrics_tab(property_id, year):
    pid = _sql_id(property_id)
    rows = _query(f"SELECT * FROM {SCHEMA}.property_metrics WHERE property_id={pid} AND fiscal_year={int(year)}")
    return _table("Property operating metrics",rows)


def _reserves_tab(property_id, year):
    pid = _sql_id(property_id)
    components = _query(f"SELECT * FROM {SCHEMA}.reserve_components WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY component_name")
    funding = _query(f"SELECT * FROM {SCHEMA}.reserve_funding WHERE property_id={pid} AND fiscal_year={int(year)}")
    total_cost = sum(float(r.get("replacement_cost") or 0) for r in components)
    funded = sum(float(r.get("funded_balance") or 0) for r in components)
    annual = sum(max(float(r.get("replacement_cost") or 0)-float(r.get("funded_balance") or 0),0) /
                 max(float(r.get("useful_life_years") or 1)-float(r.get("current_age_years") or 0),1) for r in components)
    return html.Div([
        dbc.Row([dbc.Col(_card("Replacement cost",_money(total_cost),"Reserve components"),md=4),
                 dbc.Col(_card("Funded balance",_money(funded),f"{(funded/total_cost*100):.1f}% funded" if total_cost else "No reserve cost"),md=4),
                 dbc.Col(_card("Indicative annual contribution",_money(annual),"Simple remaining-life estimate"),md=4)],className="g-2 mb-3"),
        _table("Reserve funding assumptions",funding),
        _table("Reserve components",components),
        dcc.Link("Open full Reserves workspace",href=get_relative_path("/reserves")+f"?property_id={property_id}",
                 className="btn btn-sm btn-outline-primary",style={"fontSize":"9px","textDecoration":"none"})
    ])


def _fees_tab(property_id, year):
    pid = _sql_id(property_id)
    settings = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_settings WHERE property_id={pid} AND fiscal_year={int(year)}")
    units = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_unit_types WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY unit_type_code")
    charges = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_charges WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY unit_type_code,charge_code")
    recurring = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_recurring_charges WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY charge_code")
    return html.Div([
        _table("Fee schedule settings",settings),
        _table("Per-unit fee schedule",units),
        _table("Unit-type charges",charges),
        _table("Recurring charges",recurring),
        dcc.Link("Open full Fee Schedule workspace",href=get_relative_path("/fee-schedule")+f"?property_id={property_id}",
                 className="btn btn-sm btn-outline-primary",style={"fontSize":"9px","textDecoration":"none"})
    ])


def _variances_tab(property_id, year, budgets, actuals, forecasts):
    rows=[]
    actual_by_budget={}
    for a in actuals:
        key=a.get("budget_id")
        actual_by_budget[key]=actual_by_budget.get(key,0)+float(a.get("actual_amount") or 0)
    forecast_by_budget={r.get("budget_id"):float(r.get("forecast_year_end") or 0) for r in forecasts}
    for b in budgets:
        amount=float(b.get("budget_amount") or 0)
        actual=actual_by_budget.get(b.get("budget_id"),0)
        forecast=forecast_by_budget.get(b.get("budget_id"),0)
        rows.append({"budget_id":b.get("budget_id"),"status":b.get("budget_status"),
                     "approved_budget":amount,"actual_to_date":actual,"actual_variance":actual-amount,
                     "year_end_forecast":forecast,"forecast_variance":forecast-amount})
    return _table("Budget variance analysis",rows,["budget_id","status","approved_budget","actual_to_date","actual_variance","year_end_forecast","forecast_variance"])


def _reports_tab(property_id, year):
    return html.Div([
        html.Div("Download a property-scoped report for the selected fiscal year.",style={"fontSize":"10px","color":MUTED,"marginBottom":"10px"}),
        dbc.Button("Export property report (CSV)",id="property-report-export",color="primary",size="sm"),
        html.Div(id="property-report-message",style={"fontSize":"10px","marginTop":"8px"}),
        dcc.Download(id="property-report-download"),
        dbc.Alert("The export includes the property profile, budgets, actuals, forecasts and approvals. Other report types can be added as the reporting definitions are finalized.",color="info",style={"fontSize":"10px","marginTop":"12px"})
    ])


def _settings_tab(property_id, year, profile):
    fields=["property_name","property_type","city","state","property_manager","current_status","fiscal_year"]
    rows=[{"setting":key.replace("_"," ").title(),"value":profile.get(key)} for key in fields if key in profile]
    return html.Div([
        _table("Property configuration",rows,["setting","value"]),
        dbc.Alert("Property settings are read-only here. Editing master property attributes needs an approved write workflow and permissions on the properties table.",color="warning",style={"fontSize":"10px"}),
    ])


def _assistant_panel(property_id, property_name, year):
    return dbc.Card([
        dbc.CardHeader(html.Div([
            html.Div([html.Span("✦",style={"background":"#e9e8ff","color":"#6557bf","borderRadius":"8px","padding":"6px 9px","marginRight":"8px"}),
                      html.Span("Budget Assistant",style={"fontSize":"12px","fontWeight":"800"}),
                      html.Div(f"Property · FY{year} · {property_name}",style={"fontSize":"9px","color":"#c6d7e5"})]),
            html.Span("PROPERTY CONTEXT",style={"fontSize":"8px","color":"#d7e6f0","fontWeight":"700"})
        ],style={"display":"flex","justifyContent":"space-between","alignItems":"center"}),style={"background":NAVY,"color":"white","padding":"10px 12px"}),
        dbc.CardBody([
            html.Div("Ask about this property's budget, actual spend, forecast, approvals or variance.",style={"fontSize":"10px","color":MUTED,"marginBottom":"8px"}),
            html.Div(id="property-assistant-messages",children=[
                html.Div(f"Hello! I can summarize {property_name} for FY{year}. Choose a question or type your own.",style={"background":"#f2f6fa","borderRadius":"8px","padding":"10px","fontSize":"10px"})
            ],style={"maxHeight":"250px","overflowY":"auto","marginBottom":"8px"}),
            dbc.Row([
                dbc.Col(dbc.Button("Overview",id="property-assistant-overview",size="sm",color="light",outline=True,className="w-100"),md=3),
                dbc.Col(dbc.Button("Over budget?",id="property-assistant-overbudget",size="sm",color="light",outline=True,className="w-100"),md=3),
                dbc.Col(dbc.Button("Approvals",id="property-assistant-approvals",size="sm",color="light",outline=True,className="w-100"),md=3),
                dbc.Col(dbc.Button("Forecast",id="property-assistant-forecast",size="sm",color="light",outline=True,className="w-100"),md=3),
            ],className="g-1 mb-2"),
            dbc.InputGroup([
                dbc.Input(id="property-assistant-question",placeholder="Ask about property data...",type="text"),
                dbc.Button("➤",id="property-assistant-send",color="primary")
            ]),
            html.Div("Answers use live property-scoped Unity Catalog records. This rule-based assistant is not connected to a generative AI/Genie endpoint yet.",
                     style={"fontSize":"8px","color":MUTED,"marginTop":"6px"})
        ],style={"padding":"10px 12px"})
    ],style={"border":"1px solid "+BORDER,"borderRadius":"10px","overflow":"hidden"})


def layout(property_id):
    year=int(os.environ.get("BUDGET_FISCAL_YEAR","2026"))
    try:
        profile,budgets,actuals,forecasts,approvals=_load_context(property_id,year)
        if not profile:
            return html.Div([dcc.Link("← Back to Properties",href=get_relative_path("/")),
                dbc.Alert("Property not found for the selected fiscal year.",color="warning")],
                style={"padding":"24px","background":"#f4f7fa","minHeight":"100vh"})
        name=profile.get("property_name") or "Property"
        location=", ".join(str(x) for x in (profile.get("city"),profile.get("state")) if x)
        approved=sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").lower()=="approved")
        actual=sum(float(r.get("actual_amount") or 0) for r in actuals)
        forecast=sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
    except Exception as exc:
        return html.Div([dcc.Link("← Back to Properties",href=get_relative_path("/")),
                         dbc.Alert(f"Unable to load property workspace: {exc}",color="danger")],
                        style={"padding":"24px","background":"#f4f7fa","minHeight":"100vh"})
    return html.Div([
        dcc.Store(id="property-workspace-context",data={"property_id":str(property_id),"fiscal_year":year,"property_name":name}),
        html.Div([
            html.Div([html.Div("BUDGET INTELLIGENCE  /  PROPERTY WORKSPACE",style={"fontSize":"8px","letterSpacing":"1px","color":"#b9d5e8"}),
                      html.Div([html.H4(name,style={"fontSize":"20px","fontWeight":"800","margin":"4px 0"}),
                                dbc.Badge("● "+str(profile.get("current_status") or "Active"),color="success",className="ms-2")],
                               style={"display":"flex","alignItems":"center","gap":"8px","flexWrap":"wrap"}),
                      html.Div(f'{profile.get("property_type") or "Property"} · {location} · FY{year} · {len(budgets)} budget(s)',
                               style={"fontSize":"9px","color":"#d3e2ec"})]),
            dcc.Link("← Back to Properties",href=get_relative_path("/"),style={"color":"white","fontSize":"10px","textDecoration":"none","border":"1px solid #7895aa","borderRadius":"7px","padding":"7px 10px"})
        ],style={"background":"linear-gradient(105deg,#102f4b,#17496b)","color":"white","padding":"14px 18px","borderRadius":"10px","display":"flex","justifyContent":"space-between","alignItems":"center","gap":"10px","flexWrap":"wrap"}),
        dbc.Row([
            dbc.Col(_card("Approved budget",_money(approved),"Approved FY budget"),md=4),
            dbc.Col(_card("Spent to date",_money(actual),f"{actual/approved*100:.1f}% used" if approved else "No approved budget"),md=4),
            dbc.Col(_card("Year-end forecast",_money(forecast),"Current forecast total"),md=4),
        ],className="g-2 my-2"),
        dbc.Tabs(id="property-workspace-tabs",active_tab="property-tab-overview",className="mb-3",children=[
            dbc.Tab(label="Overview",tab_id="property-tab-overview"),
            dbc.Tab(label="Budgets",tab_id="property-tab-budgets"),
            dbc.Tab(label="Estimator",tab_id="property-tab-estimator"),
            dbc.Tab(label="Property Metrics",tab_id="property-tab-metrics"),
            dbc.Tab(label="Reserves",tab_id="property-tab-reserves"),
            dbc.Tab(label="Fee Schedule",tab_id="property-tab-fees"),
            dbc.Tab(label="Variances",tab_id="property-tab-variances"),
            dbc.Tab(label="Reports",tab_id="property-tab-reports"),
            dbc.Tab(label="Settings",tab_id="property-tab-settings"),
        ]),
        html.Div(id="property-workspace-tab-content",children=_overview(property_id,year,profile,budgets,actuals,forecasts)),
        html.Div(_assistant_panel(property_id,name,year),style={"position":"fixed","right":"14px","bottom":"14px","width":"min(390px, calc(100vw - 28px))","zIndex":1050,"boxShadow":"0 8px 28px rgba(20,45,70,.2)"}),
    ],style={"background":"#f4f7fa","minHeight":"100vh","padding":"10px 14px 100px","fontFamily":"Inter,Arial,sans-serif"})


def register_callbacks(app):
    @app.callback(
        Output("property-workspace-tab-content","children"),
        Input("property-workspace-tabs","active_tab"),
        State("property-workspace-context","data"),
    )
    def render_property_workspace_tab(tab, context):
        if not context:
            raise PreventUpdate
        pid=context["property_id"]; year=int(context["fiscal_year"])
        profile,budgets,actuals,forecasts,approvals=_load_context(pid,year)
        if tab=="property-tab-budgets":
            return _budgets_tab(pid,year,budgets,actuals,forecasts,approvals)
        if tab=="property-tab-estimator":
            return _estimator_tab(pid,year)
        if tab=="property-tab-metrics":
            return _metrics_tab(pid,year)
        if tab=="property-tab-reserves":
            return _reserves_tab(pid,year)
        if tab=="property-tab-fees":
            return _fees_tab(pid,year)
        if tab=="property-tab-variances":
            return _variances_tab(pid,year,budgets,actuals,forecasts)
        if tab=="property-tab-reports":
            return _reports_tab(pid,year)
        if tab=="property-tab-settings":
            return _settings_tab(pid,year,profile)
        return _overview(pid,year,profile,budgets,actuals,forecasts)

    @app.callback(
        Output("property-report-download","data"),
        Input("property-report-export","n_clicks"),
        State("property-workspace-context","data"),
        prevent_initial_call=True,
    )
    def export_property_report(clicks,context):
        if not clicks or not context:
            raise PreventUpdate
        pid=_sql_id(context["property_id"]); year=int(context["fiscal_year"])
        profile,budgets,actuals,forecasts,approvals=_load_context(pid,year)
        stream=io.StringIO()
        writer=csv.writer(stream)
        writer.writerow(["Section","Record"])
        for section,rows in (("Property",[profile]),("Budgets",budgets),("Actuals",actuals),("Forecasts",forecasts),("Approvals",approvals)):
            for row in rows:
                writer.writerow([section,str(row)])
        return dcc.send_string(stream.getvalue(),f"property_{context['property_id']}_FY{year}_report.csv")

    @app.callback(
        Output("property-assistant-messages","children"),
        Input("property-assistant-send","n_clicks"),
        Input("property-assistant-overview","n_clicks"),
        Input("property-assistant-overbudget","n_clicks"),
        Input("property-assistant-approvals","n_clicks"),
        Input("property-assistant-forecast","n_clicks"),
        State("property-assistant-question","value"),
        State("property-assistant-messages","children"),
        State("property-workspace-context","data"),
        prevent_initial_call=True,
    )
    def answer_property_assistant(_send,_overview,_over,_approvals,_forecast,question,history,context):
        if not context:
            raise PreventUpdate
        pid=_sql_id(context["property_id"]); year=int(context["fiscal_year"])
        profile,budgets,actuals,forecasts,approvals=_load_context(pid,year)
        approved=sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").lower()=="approved")
        spent=sum(float(r.get("actual_amount") or 0) for r in actuals)
        forecast=sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
        pending=sum(1 for r in approvals if str(r.get("approval_status") or "").lower() in ("in review","pending"))
        trigger=ctx.triggered_id
        q={"property-assistant-overview":"Give me an overview","property-assistant-overbudget":"Which properties are over budget?",
           "property-assistant-approvals":"What is waiting for approval?","property-assistant-forecast":"What is the forecast?"}.get(trigger,question or "")
        text=q.casefold()
        if "approval" in text or "waiting" in text:
            answer=f"{pending} approval record(s) are pending for {profile.get('property_name','this property')} in FY{year}. "+("Review the Budgets tab for approval history." if pending else "There are no pending approvals in the records returned.")
        elif "forecast" in text:
            answer=f"Year-end forecast is {_money(forecast)} against an approved budget of {_money(approved)}. Forecast variance: {_money(forecast-approved)}."
        elif "over budget" in text or "variance" in text:
            answer=(f"Recorded actual spend is {_money(spent)} against approved budget {_money(approved)}. "
                    + (f"Actuals are {_money(spent-approved)} above approved." if approved and spent>approved else
                       f"{_money(approved-spent)} remains before recorded actuals reach the approved budget." if approved else "No approved budget exists to compare."))
        else:
            answer=f"{profile.get('property_name','This property')} · FY{year}: {len(budgets)} budget record(s), approved budget {_money(approved)}, actual spend {_money(spent)}, and year-end forecast {_money(forecast)}."
        messages=list(history) if isinstance(history,list) else []
        messages.extend([
            html.Div("You: "+str(q),style={"background":"#eaf1f8","borderRadius":"8px","padding":"8px 10px","fontSize":"9px","marginBottom":"6px"}),
            html.Div("Budget Assistant: "+answer,style={"background":"#f2f6fa","borderRadius":"8px","padding":"8px 10px","fontSize":"9px","marginBottom":"8px"})
        ])
        return messages[-12:]
