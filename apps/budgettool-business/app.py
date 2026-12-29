"""Budget Tool - property budget dashboard."""
# Install diagnostics before importing application/framework modules.
import os as _diag_os
import sys as _diag_sys

_diag_dir = _diag_os.path.dirname(_diag_os.path.abspath(__file__))
if _diag_dir not in _diag_sys.path:
    _diag_sys.path.insert(0, _diag_dir)

import app_diagnostics  # noqa: E402
app_diagnostics.install_diagnostics()

import os
from urllib.parse import parse_qs
from datetime import datetime
from zoneinfo import ZoneInfo
from dash import Dash, Input, Output, State, ALL, dcc, html, ctx, get_relative_path, strip_relative_path, no_update, dash_table
from flask import request
import dash_bootstrap_components as dbc

import security

dash_app = Dash(__name__, title="Budget Tool", suppress_callback_exceptions=True, external_stylesheets=[
    dbc.themes.BOOTSTRAP,
    "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css",
    "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;650;700;750;800&display=swap",
])
server = dash_app.server

# Register callbacks for the dedicated Budget Estimator page.
from budget_estimator import register_callbacks as register_budget_estimator_callbacks
register_budget_estimator_callbacks(dash_app)

from property_metrics import register_callbacks as register_property_metrics_callbacks
register_property_metrics_callbacks(dash_app)

from reserves import register_callbacks as register_reserves_callbacks
register_reserves_callbacks(dash_app)

from fee_schedule import register_callbacks as register_fee_schedule_callbacks
register_fee_schedule_callbacks(dash_app)

from property_detail import register_callbacks as register_property_detail_callbacks
register_property_detail_callbacks(dash_app)


from services.property_service import get_properties, get_property_kpis, STATUSES
from services.budget_service import get_previous_property_budget_assistant, get_approved_property_budget

NAV_STYLE = {"color": "#dce8f4", "fontSize": "13px", "fontWeight": "600",
             "padding": "8px 12px", "whiteSpace": "nowrap"}
CARD_STYLE = {"border": "1px solid #e2e8ef", "borderRadius": "12px",
              "boxShadow": "0 2px 7px rgba(20,45,70,.05)", "height": "112px",
              "minHeight": "112px", "width": "100%", "boxSizing": "border-box"}
MUTED = {"color": "#718096", "fontSize": "11px"}
PRIMARY = "#17496b"

def metric_card(label, value, note, icon_class, tint, icon_color):
    return dbc.Card(dbc.CardBody([
        html.Div([
            html.Div(
                html.I(className=icon_class, style={"fontSize": "19px", "lineHeight": "1"}),
                style={"background": tint, "color": icon_color, "borderRadius": "10px",
                       "width": "38px", "height": "38px", "minWidth": "38px",
                       "display": "flex", "alignItems": "center", "justifyContent": "center"},
            ),
            html.Div([
                html.Div(label.upper(), style={"fontSize": "10px", "fontWeight": "700", "color": "#68788a"}),
                html.Div(value, style={"fontSize": "24px", "fontWeight": "750", "color": "#18344b", "lineHeight": "1.25"}),
                html.Div(note, style={"fontSize": "10px", "color": "#788696"}),
            ], style={"minWidth": "0"}),
        ], style={"display": "flex", "justifyContent": "flex-start", "alignItems": "center",
                  "gap": "12px", "width": "100%"}),
    ], style={"padding": "12px 14px", "height": "100%", "display": "flex", "alignItems": "center"}), style={**CARD_STYLE, "height": "100%"})

def status_badge(status):
    palette = {
        "Approved": ("#e5f4e9", "#247443", "●"),
        "In review": ("#e8f2fb", "#28628b", "⌛"),
        "Draft": ("#eef0f3", "#596575", "✎"),
        "Rejected": ("#fde9e7", "#a9322b", "●"),
        "No budget": ("#fff4dc", "#946516", "○"),
    }
    bg, fg, _mark = palette[status]
    return html.Span(status, style={"background": bg, "color": fg, "borderRadius": "20px",
                      "padding": "4px 8px", "fontSize": "10px", "fontWeight": "700", "whiteSpace": "nowrap"})

def property_row(p):
    # Compact, rounded action chips keep the Next Step column visually consistent.
    action_style = {
        "borderRadius": "8px",
        "fontSize": "9px",
        "padding": "3px 8px",
        "lineHeight": "1.1",
        "height": "26px",
        "minHeight": "26px",
        "whiteSpace": "nowrap",
    }
    if p["status"] == "No budget":
        action = dcc.Link(
            "＋ Create budget",
            href=get_relative_path("/new-budget") + f"?property_id={p['property_id']}",

            style={**action_style, "display": "inline-flex", "alignItems": "center",
                   "border": "1px solid #d9a441", "color": "#946516",
                   "background": "white", "textDecoration": "none"},
        )
    elif p["status"] == "In review":
        action = dbc.Button("✓ Review & approve", size="sm", color="primary", style=action_style)
    elif p["status"] == "Rejected":
        action = dbc.Button("✎ Edit & resubmit", size="sm", outline=True, color="danger", style=action_style)
    elif p["status"] == "Draft":
        action = dcc.Link("↗ Continue draft", href=get_relative_path("/new-budget") + "?property_id=" + str(p["property_id"]) + "&fiscal_year=" + str(int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))) + "&view=draft", style={**action_style, "display": "inline-flex", "alignItems": "center", "border": "1px solid #8795a3", "color": "#28577b", "background": "white", "textDecoration": "none"})
    else:
        action = dcc.Link("↗ Open", href=get_relative_path("/new-budget") + f"?property_id={p['property_id']}&view=approved", style={**action_style, "display": "inline-flex", "alignItems": "center", "border": "1px solid #8795a3", "color": "#526273", "background": "white", "textDecoration": "none"})
    utilization = "—" if p["utilization"] is None else html.Div([
        html.Div(style={"height": "5px", "width": "78px", "background": "#e8edf2",
                        "borderRadius": "5px", "overflow": "hidden"},
                 children=html.Div(style={"height": "5px", "width": f'{p["utilization"]}%',
                                          "background": PRIMARY, "borderRadius": "5px"})),
        html.Div(f'{p["utilization"]:.1f}%', style={"fontSize": "9px", "color": "#778494"}),
    ])
    amount = "—" if not p["amount"] else html.Div([
        html.Div(f'${p["amount"]:,.0f}', style={"fontSize": "11px", "color": "#263849"}),
        html.Div("approved" if p["status"] == "Approved" else "requested" if p["status"] == "In review" else "draft total",
                 style={"fontSize": "9px", "color": "#8994a0"}),
    ])
    cells = [
        html.Td(html.Div([html.Div("▦", style={"background": "#eaf1f8", "color": "#37658b",
                    "borderRadius": "7px", "padding": "7px", "marginRight": "9px"}),
                    html.Div([
                        dcc.Link(p["name"], href=get_relative_path(f'/property/{p["property_id"]}'),
                                 style={"fontWeight": "700", "fontSize": "11px", "color": "#17618f",
                                        "textDecoration": "none"}),
                        html.Div(f'{p["kind"]} · {p["city"]}', style=MUTED)
                    ])],
                    style={"display": "flex", "alignItems": "center", "minWidth": "180px"})),
        html.Td(status_badge(p["status"])),
        html.Td(p["detail"], style={"fontSize": "10px", "color": "#667586", "width": "125px", "minWidth": "125px", "maxWidth": "125px", "whiteSpace": "normal", "overflowWrap": "anywhere"}),
        html.Td(str(p["budgets"]) if p["budgets"] else "—", style={"textAlign": "center"}),
        html.Td(p["owner"], style={"fontSize": "10px", "whiteSpace": "nowrap"}),
        html.Td(amount),
        html.Td(utilization),
        html.Td(
            html.Div(
                "—" if not p.get("forecast_year_end") or not p.get("amount")
                else f'{((p["forecast_year_end"] / p["amount"]) - 1) * 100:+.1f}%',
                style={"display": "block", "width": "100%", "textAlign": "center"}
            ),
            style={"fontSize": "10px", "color": "#8794a2", "textAlign": "center",
                   "verticalAlign": "middle"}
        ),
        html.Td(action, style={"textAlign": "right"}),
    ]
    return html.Tr(cells, style={"borderBottom": "1px solid #e8edf1", "height": "54px"})

def _dashboard_budget_assistant_panel():
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    try:
        property_rows = get_properties(fiscal_year=fiscal_year)
        options = [{"label": f"{r.get('name') or 'Property'} · {r.get('city') or ''}",
                    "value": str(r.get("property_id"))}
                   for r in property_rows if r.get("property_id") is not None]
    except Exception:
        options = []
    return html.Div([
        dbc.Button(["✦  ", "Ask"], id="dashboard-assistant-open", color="primary", size="sm",
                   style={"position":"fixed","right":"18px","bottom":"18px","zIndex":1060,
                          "borderRadius":"24px","padding":"10px 17px","fontWeight":"750",
                          "boxShadow":"0 5px 18px rgba(20,45,70,.22)"}),
        dbc.Card([
            dbc.CardHeader(html.Div([
                html.Div(["✦  Budget Assistant",
                          html.Div(f"Portfolio · FY{fiscal_year}",style={"fontSize":"9px","color":"#c6d7e5"})]),
                dbc.Button("×",id="dashboard-assistant-close",color="link",className="text-white p-0")
            ],style={"display":"flex","justifyContent":"space-between","alignItems":"center"}),
            style={"background":"#102f4b","color":"white","padding":"11px 13px"}),
            dbc.CardBody([
                html.Div("Ask about budgets, actual spend, forecasts, approvals, reserves, fee schedules or property metrics.",
                         style={"fontSize":"10px","color":"#718096","marginBottom":"8px"}),
                dcc.Dropdown(id="dashboard-assistant-property",options=options,
                             placeholder="All properties · or select a property",
                             clearable=True,searchable=True,style={"fontSize":"10px","marginBottom":"8px"}),
                html.Div(id="dashboard-assistant-messages",children=[
                    html.Div("Hello! Ask a portfolio-wide question, or select a property for detailed answers.",
                             style={"background":"#f2f6fa","borderRadius":"8px","padding":"10px","fontSize":"10px"})
                ],style={"maxHeight":"310px","overflowY":"auto","marginBottom":"8px"}),
                dbc.Row([
                    dbc.Col(dbc.Button("Portfolio overview",id="dashboard-assistant-overview",size="sm",color="light",outline=True,className="w-100"),md=6),
                    dbc.Col(dbc.Button("Over budget?",id="dashboard-assistant-overbudget",size="sm",color="light",outline=True,className="w-100"),md=6),
                ],className="g-1 mb-2"),
                dbc.InputGroup([
                    dbc.Input(id="dashboard-assistant-question",placeholder="Ask a question and press Enter...",type="text"),
                    dbc.Button("➤",id="dashboard-assistant-send",color="primary")
                ]),
                html.Div("Answers are based on Unity Catalog records for the selected fiscal year; unavailable information is identified rather than guessed.",
                         style={"fontSize":"8px","color":"#718096","marginTop":"6px"})
            ],style={"padding":"11px 13px"})
        ],id="dashboard-assistant-panel",
          style={"position":"fixed","right":"14px","bottom":"68px","width":"min(420px, calc(100vw - 28px))",
                 "zIndex":1055,"boxShadow":"0 8px 28px rgba(20,45,70,.22)","display":"none",
                 "border":"1px solid #e0e6eb","borderRadius":"12px","overflow":"hidden"})
    ])


property_layout = html.Div([
    dcc.Interval(id="dashboard-date-refresh", interval=60 * 1000, n_intervals=0),
    dcc.Store(id="property-sort-state", data={"column": "name", "direction": "asc"}),
    dcc.Store(id="selected-property-status", data="All"),
    dcc.Download(id="property-csv-download"),
    # Top application navigation
    html.Div([
        html.Div([html.Span("▣", style={"fontSize": "25px", "marginRight": "9px", "color": "#8cc5e9"}),
                  html.Div([html.Div("Budget Tool", style={"fontSize": "14px", "fontWeight": "800"}),
                            html.Div("Property edition", style={"fontSize": "9px", "opacity": ".75"})])],
                 style={"display": "flex", "alignItems": "center", "minWidth": "230px"}),
        html.Div([
            html.Div([
                html.Div([
                    html.Span("◉  Dashboard"),
                    html.Span("⌄", className="dashboard-nav-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"}),
                ], className="dashboard-nav-trigger", role="button", tabIndex=0),
                html.Div([
                    html.Div("DASHBOARD", className="plan-nav-heading"),
                    dcc.Link("◉  Dashboard", href=get_relative_path("/"), className="plan-nav-link"),
                    dcc.Link("◎  Executive Dashboard", href=get_relative_path("/executive-summary"), className="plan-nav-link"),
                ], className="dashboard-nav-menu"),
            ], className="dashboard-nav-dropdown nav-current-dashboard"),
            html.Div([
                html.Div([html.Span("▤  Plan"), html.Span("⌄", className="plan-nav-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"})], className="plan-nav-trigger", role="button", tabIndex=0),
                html.Div([
                    html.Div("PLAN", className="plan-nav-heading"),
                    dcc.Link("▣  Budget Planning", href=get_relative_path("/budget-planning"), refresh=True, className="plan-nav-link plan-nav-active"),
                    dcc.Link("▦  Budget Estimator", href=get_relative_path("/budget-estimator"), className="plan-nav-link"),
                    dcc.Link("▤  Property Metrics", href=get_relative_path("/resource-usage-drivers"), className="plan-nav-link"),
                    dcc.Link("▧  Reserves", href=get_relative_path("/reserves"), className="plan-nav-link"),
                    dcc.Link("▦  Fee Schedule", href=get_relative_path("/fee-schedule"), className="plan-nav-link"),
                ], className="plan-nav-menu"),
            ], className="plan-nav-dropdown"),
            html.Span(["◩  Analyze ", html.Span("⌄", className="nav-static-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"})], className="nav-pill-item"),
            html.Span(["◇  Control ", html.Span("15", className="nav-count"), html.Span("⌄", className="nav-static-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"})], className="nav-pill-item"),
        ], className="nav-pill-container"),
        html.Div("◉  Workspace user", id="authenticated-user-name", style={"fontSize": "11px", "fontWeight": "600", "whiteSpace": "nowrap"}),
    ], style={"height": "54px", "background": "#102f4b", "color": "white", "display": "flex",
              "alignItems": "center", "padding": "0 20px", "gap": "15px"}),
    html.Div([
        html.Div(id="budget-created-message"),
        # Welcome banner
        html.Div([
            html.Div("▣  " + datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%A, %d %B"), id="dashboard-current-date", style={"fontSize": "10px", "color": "#526d83",
                     "background": "#fff", "borderRadius": "15px", "padding": "5px 9px", "display": "inline-block"}),
            html.H4("Good morning, Workspace user!", id="welcome-greeting", style={"fontWeight": "800", "margin": "8px 0 3px", "color": "#173c59"}),
            html.Div("Welcome to Cornerstone Property Group · Property Budget Tool. Here is your FY2026",
                     style={"fontSize": "11px", "color": "#526579"}),
            html.Div("workspace: every property and where its budget stands.", style={"fontSize": "11px", "color": "#526579"}),
            html.Div([
                dcc.Link(
                    [html.Span("＋", style={"fontSize": "15px", "lineHeight": "1"}), " New budget"],
                    href=get_relative_path("/new-budget"),
                    style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center",
                           "gap": "6px", "height": "35px", "padding": "0 14px",
                           "background": "#20577d", "color": "#ffffff", "border": "1px solid #20577d",
                           "borderRadius": "11px", "fontSize": "12px", "fontWeight": "700",
                           "fontFamily": "Inter, Segoe UI, sans-serif", "textDecoration": "none",
                           "boxShadow": "0 3px 7px rgba(24, 68, 100, .16)", "whiteSpace": "nowrap"}),
                dbc.Button(
                    [html.I(className="bi bi-folder2-open", style={"fontSize": "12px"}), " Open existing"],
                    id="open-existing-budgets-button", color="light", size="sm",
                    style={"height": "35px", "padding": "0 13px", "background": "#eaf5ef",
                           "border": "1px solid #eaf5ef", "color": "#397653", "borderRadius": "11px",
                           "fontSize": "12px", "fontWeight": "650", "fontFamily": "Inter, Segoe UI, sans-serif",
                           "whiteSpace": "nowrap"}),
                dbc.Button(
                    [html.I(className="bi bi-send", style={"fontSize": "12px"}), " Submitted",
                     html.Span("11", style={"display": "inline-flex", "alignItems": "center",
                         "justifyContent": "center", "minWidth": "19px", "height": "19px",
                         "marginLeft": "3px", "padding": "0 5px", "background": "#28577b",
                         "color": "#ffffff", "borderRadius": "10px", "fontSize": "10px", "fontWeight": "700"})],
                    color="light", size="sm",
                    style={"height": "35px", "padding": "0 12px", "background": "#fff2d8",
                           "border": "1px solid #fff2d8", "color": "#986c19", "borderRadius": "11px",
                           "fontSize": "12px", "fontWeight": "650", "fontFamily": "Inter, Segoe UI, sans-serif",
                           "whiteSpace": "nowrap"}),
                dbc.Button(
                    [html.I(className="bi bi-arrow-repeat", style={"fontSize": "13px"}), " Rollover"],
                    color="light", size="sm",
                    style={"height": "35px", "padding": "0 13px", "background": "#f0edfb",
                           "border": "1px solid #f0edfb", "color": "#7257a8", "borderRadius": "11px",
                           "fontSize": "12px", "fontWeight": "650", "fontFamily": "Inter, Segoe UI, sans-serif",
                           "whiteSpace": "nowrap"}),
                dbc.Button(
                    [html.I(className="bi bi-graph-up-arrow", style={"fontSize": "12px"}), " Forecast"],
                    color="light", size="sm",
                    style={"height": "35px", "padding": "0 13px", "background": "#eaf2fb",
                           "border": "1px solid #eaf2fb", "color": "#47769c", "borderRadius": "11px",
                           "fontSize": "12px", "fontWeight": "650", "fontFamily": "Inter, Segoe UI, sans-serif",
                           "whiteSpace": "nowrap"}),
                dbc.Button(
                    [html.I(className="bi bi-bar-chart-line", style={"fontSize": "12px"}), " Variances"],
                    color="light", size="sm",
                    style={"height": "35px", "padding": "0 13px", "background": "#e8f5f0",
                           "border": "1px solid #e8f5f0", "color": "#398477", "borderRadius": "11px",
                           "fontSize": "12px", "fontWeight": "650", "fontFamily": "Inter, Segoe UI, sans-serif",
                           "whiteSpace": "nowrap"}),
            ], style={"marginTop": "12px", "display": "flex", "alignItems": "center",
                      "gap": "8px", "flexWrap": "wrap"}),
        ], style={"background": "linear-gradient(105deg,#f5f9fd,#edf5f2)", "border": "1px solid #dce7ed",
                  "borderRadius": "14px", "padding": "16px 20px", "marginBottom": "12px"}),
        # Summary KPI cards
        html.Div([
            html.Div(id="kpi-approved", style={"minWidth": "0"}),
            html.Div(id="kpi-spent", style={"minWidth": "0"}),
            html.Div(id="kpi-available", style={"minWidth": "0"}),
            html.Div(id="kpi-forecast", style={"minWidth": "0"}),
            html.Div(id="kpi-approvals", style={"minWidth": "0"}),
            html.Div(id="kpi-alerts", style={"minWidth": "0"}),
        ], style={"display": "grid", "gridTemplateColumns": "repeat(6, minmax(170px, 1fr))",
                  "gap": "8px", "width": "100%", "overflowX": "auto",
                  "paddingBottom": "4px", "marginBottom": "12px"}),
        # Properties table and controls
        html.Div([
            html.Div([html.Div("Properties", style={"fontWeight": "750", "fontSize": "13px"}),
                      html.Div("One row per property, showing its most advanced budget · FY2026 · Budget Planning lists every budget, so its counts can be higher",
                               style={"fontSize": "10px", "color": "#778493"})],
                     style={"padding": "13px 16px", "borderBottom": "1px solid #e3e9ee"}),
            html.Div([
                dbc.Row([
                    dbc.Col(dbc.InputGroup([
                        dbc.InputGroupText("⌕", style={"background": "white", "borderColor": "#d6dfe7",
                                                       "color": "#718096", "fontSize": "15px"}),
                        dbc.Input(id="property-search", type="search",
                                  placeholder="Search properties…", debounce=False,
                                  style={"minWidth": "210px", "fontSize": "11px",
                                         "borderColor": "#d6dfe7"}),
                    ], size="sm"), width="auto"),
                    dbc.Col(html.Div(id="property-status-pills",
                                     style={"display": "flex", "justifyContent": "flex-end",
                                            "alignItems": "center", "gap": "7px", "flexWrap": "wrap"}), width=True),
                    dbc.Col(dbc.Button("⇩ CSV", id="property-csv-button", color="light", outline=True,
                                       size="sm", style={"fontSize": "10px", "whiteSpace": "nowrap"}),
                            width="auto"),
                ], className="g-2 align-items-center mb-2"),
                html.Div(id="property-table-wrap"),
                html.Div([
                    html.Div(id="page-summary", style={"fontSize": "10px", "color": "#7c8793"}),
                    dbc.Pagination(id="property-pagination", max_value=5, active_page=1, fully_expanded=False,
                                   first_last=True, previous_next=True, size="sm"),
                ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
                          "paddingTop": "10px"}),
            ], style={"padding": "13px 15px"}),
        ], style={"background": "white", "border": "1px solid #e0e6eb", "borderRadius": "12px",
                  "boxShadow": "0 2px 7px rgba(20,45,70,.04)"}),
        html.Div("LIVE DATA · Property and budget information is read from Databricks Unity Catalog.",
                 style={"fontSize": "9px", "color": "#8a96a2", "textAlign": "center", "padding": "14px"}),
    ], style={"padding": "14px 18px", "maxWidth": "1600px", "margin": "0 auto"}),
    _dashboard_budget_assistant_panel(),
], style={"background": "#f4f7fa", "minHeight": "100vh", "fontFamily": "Inter, Segoe UI, sans-serif"})


@dash_app.callback(
    Output("dashboard-assistant-panel", "style"),
    Input("dashboard-assistant-open", "n_clicks"),
    Input("dashboard-assistant-close", "n_clicks"),
    State("dashboard-assistant-panel", "style"),
    prevent_initial_call=True,
)
def toggle_dashboard_assistant(_open, _close, current_style):
    style = dict(current_style or {})
    style["display"] = "none" if ctx.triggered_id == "dashboard-assistant-close" else "block"
    return style


@dash_app.callback(
    Output("dashboard-assistant-messages", "children"),
    Output("dashboard-assistant-question", "value"),
    Input("dashboard-assistant-send", "n_clicks"),
    Input("dashboard-assistant-question", "n_submit"),
    Input("dashboard-assistant-overview", "n_clicks"),
    Input("dashboard-assistant-overbudget", "n_clicks"),
    State("dashboard-assistant-question", "value"),
    State("dashboard-assistant-property", "value"),
    State("dashboard-assistant-messages", "children"),
    prevent_initial_call=True,
)
def answer_dashboard_assistant(_send, _submit, _overview, _overbudget, question, property_id, history):
    from property_detail import _load_context, _query, _money, SCHEMA
    year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    messages = list(history) if isinstance(history, list) else []
    trigger = ctx.triggered_id
    q = {"dashboard-assistant-overview":"Give me a portfolio overview",
         "dashboard-assistant-overbudget":"Which properties are over budget?"}.get(trigger, str(question or "").strip())
    if not q:
        return messages + [html.Div("Please enter a question before sending.",
            style={"background":"#fff4dc","color":"#805d16","borderRadius":"8px","padding":"8px 10px","fontSize":"10px"})], ""
    try:
        properties = get_properties(fiscal_year=year)
        selected = next((r for r in properties if str(r.get("property_id")) == str(property_id)), None) if property_id else None
        if not selected and not property_id:
            term = q.casefold()
            selected = next((r for r in properties if str(r.get("name") or "").casefold() in term), None)
        term = q.casefold()
        if any(x in term for x in ("portfolio","all properties","which properties","across properties","overall")) or not selected:
            if any(x in term for x in ("over budget","overrun","overspend","above budget")):
                over = [r for r in properties if float(r.get("approved_amount") or 0)>0 and
                        (float(r.get("forecast_year_end") or 0)>float(r.get("approved_amount") or 0) or
                         float(r.get("actual_amount") or 0)>float(r.get("approved_amount") or 0))]
                over.sort(key=lambda r:float(r.get("forecast_year_end") or 0)-float(r.get("approved_amount") or 0),reverse=True)
                answer = f"{len(over)} property/properties are above approved budget based on actual spend or forecast. " + (
                    "; ".join(f"{r.get('name')}: approved {_money(r.get('approved_amount'))}, actual {_money(r.get('actual_amount'))}, forecast {_money(r.get('forecast_year_end'))}" for r in over[:10])
                    if over else "No property is above approved budget in the available FY records.")
            elif any(x in term for x in ("approval","pending","waiting","approver")):
                pending_rows = _query(
                    f"SELECT a.property_id, p.property_name, a.budget_id, a.approval_status, a.approver_name "
                    f"FROM {SCHEMA}.budget_approvals a JOIN {SCHEMA}.budgets b ON a.budget_id=b.budget_id "
                    f"LEFT JOIN {SCHEMA}.properties p ON p.property_id=a.property_id AND p.fiscal_year=b.fiscal_year "
                    f"WHERE b.fiscal_year={year} AND lower(a.approval_status) IN ('in review','pending','submitted') "
                    "ORDER BY a.updated_date DESC"
                )
                answer = f"{len(pending_rows)} pending approval record(s) across the portfolio in FY{year}. " + (
                    "; ".join(f"{r.get('property_name') or ('Property '+str(r.get('property_id')))} · budget {r.get('budget_id')} · {r.get('approval_status')} · approver {r.get('approver_name') or 'not assigned'}" for r in pending_rows[:10])
                    if pending_rows else "No pending approvals were found.")
            else:
                approved = sum(float(r.get("approved_amount") or 0) for r in properties)
                actual = sum(float(r.get("actual_amount") or 0) for r in properties)
                forecast = sum(float(r.get("forecast_year_end") or 0) for r in properties)
                answer = f"FY{year} portfolio overview: {len(properties)} properties; approved budget {_money(approved)}; actual spend {_money(actual)}; year-end forecast {_money(forecast)}; forecast variance {_money(forecast-approved)}. Select a property in the dropdown for detailed answers."
            scope = f"Portfolio · FY{year}"
        else:
            pid = str(selected.get("property_id"))
            profile,budgets,actuals,forecasts,approvals = _load_context(pid,year)
            if not profile:
                raise RuntimeError(f"No property record found for {selected.get('name')} in FY{year}.")
            name = profile.get("property_name") or selected.get("name") or "Selected property"
            approved = sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").casefold()=="approved")
            spent = sum(float(r.get("actual_amount") or 0) for r in actuals)
            forecast = sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
            pending = [r for r in approvals if str(r.get("approval_status") or "").casefold() in ("in review","pending","submitted")]
            if any(x in term for x in ("approval","pending","waiting","approver")):
                answer = f"{len(pending)} pending approval record(s) for {name} in FY{year}. " + (
                    "; ".join(f"Budget {r.get('budget_id')}: {r.get('approval_status')} · approver {r.get('approver_name') or 'not assigned'}" for r in pending[:8])
                    if pending else "No pending approvals were found.")
            elif any(x in term for x in ("forecast","year end","year-end","projection")):
                answer = f"{name} FY{year}: year-end forecast {_money(forecast)} vs approved budget {_money(approved)}; variance {_money(forecast-approved)}. " + ("Forecast is above approved budget." if approved and forecast>approved else "Forecast is within approved budget." if approved else "No approved baseline is available.")
            elif any(x in term for x in ("over budget","variance","overspend","overrun","actual spend","spent","utilization")):
                answer = f"{name} FY{year}: actual spend {_money(spent)} vs approved budget {_money(approved)}. " + (f"Actuals exceed approved by {_money(spent-approved)}." if approved and spent>approved else f"Remaining against approved budget: {_money(approved-spent)}." if approved else "No approved baseline is available.")
            elif any(x in term for x in ("category","categories","spend by","expense type")):
                rows = _query(f"SELECT category,SUM(amount) AS planned_amount FROM {SCHEMA}.budget_expense_lines WHERE property_id={pid} AND budget_id IN (SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={year}) GROUP BY category ORDER BY planned_amount DESC")
                answer = "Planned expense by category: " + ("; ".join(f"{r.get('category')}: {_money(r.get('planned_amount'))}" for r in rows[:10]) if rows else "no expense categories are recorded.") + " Actuals are not category-tagged in the current actuals schema."
            elif any(x in term for x in ("reserve","replacement","funded balance")):
                rows = _query(f"SELECT component_name,replacement_cost,funded_balance FROM {SCHEMA}.reserve_components WHERE property_id={pid} AND fiscal_year={year}")
                answer = f"{len(rows)} reserve component(s); replacement cost {_money(sum(float(r.get('replacement_cost') or 0) for r in rows))}; funded balance {_money(sum(float(r.get('funded_balance') or 0) for r in rows))}."
            elif any(x in term for x in ("fee","maintenance charge","unit type","recurring charge")):
                rows = _query(f"SELECT unit_type_name,unit_type_code,proposed_monthly_without_reserves,proposed_monthly_reserves FROM {SCHEMA}.fee_schedule_unit_types WHERE property_id={pid} AND fiscal_year={year}")
                answer = f"{len(rows)} fee schedule unit type(s) for {name}. " + ("; ".join(f"{r.get('unit_type_name') or r.get('unit_type_code')}: {_money(r.get('proposed_monthly_without_reserves'))} monthly plus {_money(r.get('proposed_monthly_reserves'))} reserves" for r in rows[:8]) if rows else "No fee schedule unit types are recorded.")
            elif any(x in term for x in ("metric","occupancy","area","energy","maintenance request","lease renewal")):
                rows = _query(f"SELECT * FROM {SCHEMA}.property_metrics WHERE property_id={pid} AND fiscal_year={year} LIMIT 1")
                answer = ("Property metrics: " + ", ".join(f"{k.replace('_',' ')} = {v}" for k,v in rows[0].items() if k not in ("property_id","fiscal_year","updated_at") and v is not None) + ".") if rows else "No property metrics record was found for this property and fiscal year."
            elif any(x in term for x in ("manager","city","state","property detail","property info")):
                answer = f"{name}: type {profile.get('property_type') or 'not recorded'}, location {profile.get('city') or ''}, {profile.get('state') or ''}, manager {profile.get('property_manager') or 'not recorded'}, status {profile.get('current_status') or 'not recorded'}."
            else:
                answer = f"{name} · FY{year}: {len(budgets)} budget(s), approved {_money(approved)}, actual spend {_money(spent)}, forecast {_money(forecast)}, forecast variance {_money(forecast-approved)}. I can also answer about approvals, categories, reserves, fee schedules and property metrics."
            scope = f"{name} · FY{year}"
    except Exception as exc:
        scope = f"Budget Assistant · FY{year}"
        answer = f"I couldn't retrieve the requested budget information. Please try again. Details: {str(exc)[:300]}"
    messages.extend([
        html.Div("You: " + q,style={"background":"#eaf1f8","borderRadius":"8px","padding":"8px 10px","fontSize":"10px","marginBottom":"6px"}),
        html.Div([html.Div(scope,style={"fontSize":"8px","fontWeight":"750","color":"#55738a","marginBottom":"3px"}),
                  html.Div("Budget Assistant: " + answer,style={"fontSize":"10px","whiteSpace":"pre-wrap"})],
                 style={"background":"#f2f6fa","borderRadius":"8px","padding":"9px 10px","marginBottom":"8px"})
    ])
    return messages[-16:], ""


def existing_budgets_layout(search_query=""):
    """Budget Planning workspace with live filters, sorting, paging and CSV export."""
    from services.budget_service import get_budget_planning_records
    from urllib.parse import parse_qs, urlencode
    params = parse_qs((search_query or "").lstrip("?"))
    fiscal_year = int(params.get("fiscal_year", [os.environ.get("BUDGET_FISCAL_YEAR", "2026")])[0])
    initial_status = params.get("status", ["All"])[0]
    initial_property_id = params.get("property_id", [None])[0]
    try:
        records = get_budget_planning_records(fiscal_year)
        counts = {"All": len(records)}
        for status in ("Approved", "In review", "Draft", "Rejected", "Archived"):
            counts[status] = sum(1 for row in records if str(row.get("budget_status") or "").casefold() == status.casefold())

        def status_pill(label, color, background):
            amount = sum(float(r.get("budget_amount") or 0) for r in records
                         if str(r.get("budget_status") or "").casefold() == label.casefold())
            suffix = " " + format(amount / 1000000, ".1f") + "M" if label in ("Approved", "Draft") else ""
            return dcc.Link([
                html.Span(str(counts.get(label, 0)), style={"background": "white", "border": "1px solid #dce4eb",
                    "borderRadius": "50%", "padding": "3px 7px", "marginRight": "6px", "fontWeight": "800"}),
                label + suffix
            ], href=get_relative_path("/budget-planning") + "?" + urlencode({
                **({"property_id": initial_property_id} if initial_property_id else {}),
                "fiscal_year": fiscal_year,
                **({"status": label} if label != "All" else {}),
            }),
                style={"display": "inline-flex", "alignItems": "center", "padding": "5px 9px",
                       "borderRadius": "18px", "background": background, "color": color, "fontSize": "10px",
                       "fontWeight": "700", "textDecoration": "none", "border": "1px solid #edf0f3"})

        columns = [
            {"name": "BUDGET ID", "id": "budget_id_label"},
            {"name": "NAME", "id": "budget_name"},
            {"name": "PROPERTY / FUNCTION", "id": "property_function_label"},
            {"name": "DELIVERY CENTRE", "id": "delivery_centre"},
            {"name": "OWNER", "id": "owner_name"},
            {"name": "LOCK", "id": "locked"},
            {"name": "CREATED BY", "id": "created_by"},
            {"name": "MODIFIED BY", "id": "modified_by"},
            {"name": "SCENARIO", "id": "scenario"},
            {"name": "VER.", "id": "version"},
            {"name": "STATUS", "id": "budget_status"},
            {"name": "EXPENDITURE", "id": "expenditure", "type": "numeric", "format": {"specifier": "$,.0f"}},
            {"name": "REVENUE", "id": "revenue", "type": "numeric", "format": {"specifier": "$,.0f"}},
            {"name": "UPDATED", "id": "updated"},
            {"name": "ACTIONS", "id": "actions", "presentation": "markdown"},
        ]
        return html.Div([
            html.Div([
                html.Div([
                    html.Span("▣", style={"fontSize": "24px", "marginRight": "9px", "color": "#8cc5e9"}),
                    html.Div([
                        html.Div("Budget Tool", style={"fontSize": "13px", "fontWeight": "800"}),
                        html.Div("Property edition", style={"fontSize": "9px", "opacity": ".75"}),
                    ]),
                ], style={"display": "flex", "alignItems": "center", "minWidth": "230px"}),
                html.Div([
                    html.Div([
                        html.Div([
                            html.Span("◉  Dashboard"),
                            html.Span("⌄", className="dashboard-nav-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"}),
                        ], className="dashboard-nav-trigger", role="button", tabIndex=0),
                        html.Div([
                            html.Div("DASHBOARD", className="plan-nav-heading"),
                            dcc.Link("◉  Dashboard", href=get_relative_path("/"), className="plan-nav-link"),
                            dcc.Link("◎  Executive Dashboard", href=get_relative_path("/executive-summary"), className="plan-nav-link"),
                        ], className="dashboard-nav-menu"),
                    ], className="dashboard-nav-dropdown nav-current-dashboard"),
                    html.Div([
                        html.Div([html.Span("▤  Plan"), html.Span("⌄", className="plan-nav-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"})], className="plan-nav-trigger", role="button", tabIndex=0),
                        html.Div([
                            html.Div("PLAN", className="plan-nav-heading"),
                            dcc.Link("▣  Budget Planning", href=get_relative_path("/budget-planning"), refresh=True, className="plan-nav-link plan-nav-active"),
                            dcc.Link("▦  Budget Estimator", href=get_relative_path("/budget-estimator"), className="plan-nav-link"),
                            dcc.Link("▤  Property Metrics", href=get_relative_path("/resource-usage-drivers"), className="plan-nav-link"),
                            dcc.Link("▧  Reserves", href=get_relative_path("/reserves"), className="plan-nav-link"),
                            dcc.Link("▦  Fee Schedule", href=get_relative_path("/fee-schedule"), className="plan-nav-link"),
                        ], className="plan-nav-menu"),
                    ], className="plan-nav-dropdown"),
                    html.Span(["◩  Analyze ", html.Span("⌄", className="nav-static-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"})], className="nav-pill-item"),
                    html.Span(["◇  Control ", html.Span("15", className="nav-count"), html.Span("⌄", className="nav-static-arrow", style={"display": "inline-flex", "alignItems": "center", "justifyContent": "center", "lineHeight": "1", "verticalAlign": "middle", "marginLeft": "2px"})], className="nav-pill-item"),
                ], className="nav-pill-container"),
                html.Div("◉  " + _get_logged_in_username(), id="authenticated-user-name",
                    style={"fontSize": "11px", "fontWeight": "600", "whiteSpace": "nowrap"}),
                html.Div(id="welcome-greeting", style={"display": "none"}),
            ], style={"height": "54px", "background": "#102f4b", "color": "white", "display": "flex",
                "alignItems": "center", "padding": "0 20px", "gap": "15px", "margin": "-14px -14px 14px"}),
            dcc.Store(id="budget-planning-records", data=records),
            dcc.Store(id="budget-planning-status", data=initial_status),
            html.Div([
                dcc.Dropdown(id="budget-fiscal-year-filter",
                    options=[{"label": "FY" + str(fiscal_year), "value": fiscal_year}],
                    value=fiscal_year, clearable=False, searchable=False,
                    style={"width": "140px", "fontSize": "10px"}),
                dcc.Dropdown(id="budget-period-top-filter",
                    options=[{"label": x, "value": x} for x in sorted({str(r.get("budget_period") or "Full year") for r in records})],
                    placeholder="Budget period: Full year", clearable=True, style={"width": "175px", "fontSize": "10px"}),
                dcc.Dropdown(id="budget-business-unit-filter",
                    options=[{"label": x, "value": x} for x in sorted({str(r.get("business_unit") or "All business units") for r in records})],
                    placeholder="Business unit: All business units", clearable=True, style={"width": "205px", "fontSize": "10px"}),
                dcc.Dropdown(id="budget-property-filter",
                    options=[{"label": str(r.get("property_name") or "—"), "value": str(r.get("property_id"))} for r in records],
                    value=str(initial_property_id) if initial_property_id and any(str(r.get("property_id")) == str(initial_property_id) for r in records) else None,
                    placeholder="Property: All property", clearable=True, searchable=True, style={"width": "190px", "fontSize": "10px"}),
                dbc.Button("▤ Views", color="light", outline=True, size="sm", className="ms-auto"),
            ], style={"display": "flex", "gap": "9px", "flexWrap": "wrap", "alignItems": "center", "marginBottom": "14px"}),
            html.Div([
                html.Div("PLAN", style={"fontSize": "9px", "fontWeight": "800", "color": "#56738a"}),
                html.H3("Budget Planning", style={"fontSize": "21px", "fontWeight": "800", "color": "#183b56", "margin": "0 0 3px"}),
                html.Div("Create, version and submit budgets. Approved budgets are never overwritten.",
                         style={"fontSize": "10px", "color": "#718096"}),
            ], style={"margin": "4px 0 14px"}),
            html.Div([
                html.Div([
                    html.Div([
                        html.Div("Budgets · FY" + str(fiscal_year), style={"fontSize": "13px", "fontWeight": "800", "color": "#18344b"}),
                        html.Div("Official approved budget $" + format(sum(float(r.get("budget_amount") or 0) for r in records if r.get("budget_status") == "Approved"), ",.0f") + " · only Approved budgets with the Base scenario feed dashboards, variance and forecasts.",
                                 style={"fontSize": "9px", "color": "#718096"}),
                    ]),
                    html.Div([
                        dbc.Button("↻ Roll forward from FY2025", id="budget-roll-forward", color="light", outline=True, size="sm", className="me-2"),
                        dbc.Button("▤ Start from an estimate", id="budget-start-estimate", color="light", outline=True, size="sm", className="me-2"),
                        dcc.Link("+ New budget", href=get_relative_path("/new-budget"), className="btn btn-primary btn-sm", style={"fontSize": "10px", "fontWeight": "700"}),
                    ], style={"display": "flex", "alignItems": "center", "flexWrap": "wrap"}),
                ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "gap": "12px",
                          "padding": "14px 16px", "borderBottom": "1px solid #e5eaf0"}),
                html.Div([
                    html.Div([
                        status_pill("All", "#526579", "#f2f5f8"),
                        status_pill("Approved", "#28744b", "#e9f5ed"),
                        status_pill("In review", "#28628b", "#eaf3fa"),
                        status_pill("Draft", "#536171", "#edf1f5"),
                        status_pill("Rejected", "#aa3932", "#fceeed"),
                        status_pill("Archived", "#596579", "#eef1f6"),
                    ], style={"display": "flex", "gap": "7px", "flexWrap": "wrap", "marginBottom": "12px"}),
                    html.Div([
                        dcc.Input(id="budget-planning-search", type="search", placeholder="⌕  Search...",
                            debounce=True, style={"height": "34px", "width": "175px", "fontSize": "10px",
                                "border": "1px solid #d6dfe7", "borderRadius": "7px", "padding": "6px 9px"}),
                        dcc.Dropdown(id="budget-practice-filter",
                            options=[{"label": "Property / Function: All", "value": "__ALL__"}] + [
                                {"label": value, "value": value} for value in sorted({
                                    str(candidate).strip()
                                    for row in records
                                    for candidate in (row.get("property_name"), row.get("budget_function"))
                                    if candidate and str(candidate).strip()
                                }, key=str.casefold)
                            ],
                            value="__ALL__", clearable=False, searchable=True,
                            placeholder="Property / Function: All",
                            style={"width": "265px", "fontSize": "10px"}),
                        dcc.Dropdown(id="budget-scenario-filter",
                            options=[
                                {"label": "Scenario: All", "value": "__ALL__"},
                                {"label": "Base", "value": "Base"},
                                {"label": "Conservative", "value": "Conservative"},
                                {"label": "Optimistic", "value": "Optimistic"},
                                {"label": "Stretch", "value": "Stretch"},
                            ],
                            value="__ALL__", clearable=False, searchable=False,
                            style={"width": "165px", "fontSize": "10px"}),
                        dcc.Dropdown(id="budget-delivery-filter",
                            options=[{"label": x, "value": x} for x in sorted({str(r.get("delivery_centre") or "—") for r in records})],
                            placeholder="Delivery Centre: All", clearable=True, searchable=True, style={"width": "160px", "fontSize": "10px"}),
                        html.Button([html.Span("⇩", style={"marginRight": "5px"}), "CSV"],
                            id="budget-planning-csv", n_clicks=0,
                            style={"marginLeft": "auto", "height": "34px", "padding": "5px 12px",
                                "border": "1px solid #d6dfe7", "borderRadius": "7px", "background": "white",
                                "color": "#173f5f", "fontSize": "10px", "fontWeight": "700"}),
                        dcc.Download(id="budget-planning-download"),
                    ], style={"display": "flex", "alignItems": "center", "gap": "8px", "flexWrap": "wrap"}),
                    html.Div(id="budget-planning-count", style={"fontSize": "9px", "color": "#718096", "marginTop": "10px"}),
                    dash_table.DataTable(
                        id="budget-planning-table", data=records, columns=columns,
                        page_action="native", page_current=0, page_size=10,
                        sort_action="native", sort_mode="single",
                        markdown_options={"link_target": "_self"},
                        style_table={"overflowX": "auto", "width": "100%"},
                        style_header={"backgroundColor": "#17496b", "color": "white", "fontSize": "9px",
                            "fontWeight": "800", "padding": "12px 9px", "textAlign": "left",
                            "whiteSpace": "nowrap", "border": "0"},
                        style_cell={"fontSize": "10px", "padding": "11px 9px", "color": "#253746",
                            "borderBottom": "1px solid #e8edf1", "whiteSpace": "normal", "height": "auto",
                            "minWidth": "75px", "maxWidth": "190px"},
                        style_data_conditional=[
                            {"if": {"row_index": "odd"}, "backgroundColor": "#fbfcfd"},
                            {"if": {"column_id": "budget_id_label"}, "fontWeight": "700", "color": "#315b78"},
                            {"if": {"column_id": "budget_status", "filter_query": '{budget_status} = "Approved"'},
                             "color": "#28744b", "fontWeight": "700"},
                            {"if": {"column_id": "budget_status", "filter_query": '{budget_status} = "Rejected"'},
                             "color": "#b33b35", "fontWeight": "700"},
                        ],
                    ),
                ], style={"padding": "14px 16px"}),
            ], style={"background": "white", "border": "1px solid #e0e6eb", "borderRadius": "12px",
                      "boxShadow": "0 2px 7px rgba(20,45,70,.04)", "overflow": "hidden"}),
            html.Div(id="budget-planning-action-message", style={"fontSize": "10px", "color": "#718096", "marginTop": "8px"}),
        ], style={"background": "#f4f7fa", "minHeight": "100vh", "fontFamily": "Arial, sans-serif",
                  "padding": "14px", "maxWidth": "1600px", "margin": "0 auto"})
    except Exception as exc:
        return html.Div([
            html.H3("Budget Planning", style={"color": "#173c59"}),
            dbc.Alert(["Unable to load budgets from Unity Catalog. Check app table permissions. ", html.Code(str(exc))], color="danger"),
        ], style={"padding": "22px", "background": "#f4f7fa", "minHeight": "100vh"})




# Keep the original property dashboard as-is and route the new page separately.
dash_app.layout = html.Div([
    dcc.Location(id="app-url", refresh=False),
    html.Div(id="app-page-content"),
])

@dash_app.callback(
    Output("app-page-content", "children"),
    Input("app-url", "pathname"),
    Input("app-url", "search"),
)
def display_app_page(pathname, search):
    normalized_path = (pathname or "").split("?", 1)[0].rstrip("/")
    if normalized_path in ("/new-budget", "new-budget") or normalized_path.endswith("/new-budget"):
        from new_budget import layout as new_budget_layout
        params = parse_qs((search or "").lstrip("?"))
        approved_view = params.get("view", [""])[0].casefold() == "approved"
        return new_budget_layout(approved_view=approved_view)
    if normalized_path in ("/existing-budgets", "existing-budgets", "/budget-planning", "budget-planning") or normalized_path.endswith(("/existing-budgets", "/budget-planning")):
        return existing_budgets_layout(search or "")
    if normalized_path == "/budget-estimator" or normalized_path.endswith("/budget-estimator"):
        from budget_estimator import layout as budget_estimator_layout
        params = parse_qs((search or "").lstrip("?"))
        return budget_estimator_layout(property_id=params.get("property_id", [None])[0])
    if normalized_path == "/reserves" or normalized_path.endswith("/reserves"):
        from reserves import layout as reserves_layout, register_callbacks as register_reserves_callbacks
        register_reserves_callbacks(dash_app)
        return reserves_layout()
    if normalized_path == "/fee-schedule" or normalized_path.endswith("/fee-schedule"):
        from fee_schedule import layout as fee_schedule_layout
        return fee_schedule_layout()
    if normalized_path == "/resource-usage-drivers" or normalized_path.endswith("/resource-usage-drivers"):
        from property_metrics import layout as property_metrics_layout
        return property_metrics_layout()
    if normalized_path == "/executive-summary" or normalized_path.endswith("/executive-summary") or normalized_path == "executive-summary":
        from executive_summary import layout as executive_summary_layout
        return executive_summary_layout()
    if normalized_path == "/alerts" or normalized_path.endswith("/alerts"):
        from alerts_recommendations import layout as alerts_layout
        query = parse_qs((search or "").lstrip("?"))
        product = query.get("product", [None])[0]
        return alerts_layout(product=product)
    route_parts = normalized_path.split("/")
    if len(route_parts) >= 3 and route_parts[-2] == "property" and route_parts[-1]:
        from property_detail import layout as property_detail_layout
        return property_detail_layout(route_parts[-1])
    return property_layout



def _get_logged_in_username():
    """Read the authenticated user's display name from Databricks Apps proxy headers."""
    preferred_username = request.headers.get("X-Forwarded-Preferred-Username", "").strip()
    email = request.headers.get("X-Forwarded-Email", "").strip()

    # Prefer the IdP-provided display username; fall back to the email local part.
    identity = preferred_username or email
    if identity:
        username = identity.split("@", 1)[0].strip()
        return username or "Workspace user"

    # X-Forwarded-User is normally a workspace-scoped numeric identifier,
    # not a human-readable username, so don't display it as a person's name.
    return "Workspace user"


@dash_app.callback(
    Output("budget-planning-table", "data"),
    Output("budget-planning-table", "page_current"),
    Output("budget-planning-count", "children"),
    Input("budget-planning-records", "data"),
    Input("budget-planning-status", "data"),
    Input("budget-planning-search", "value"),
    Input("budget-practice-filter", "value"),
    Input("budget-scenario-filter", "value"),
    Input("budget-delivery-filter", "value"),
    Input("budget-period-top-filter", "value"),
    Input("budget-business-unit-filter", "value"),
    Input("budget-property-filter", "value"),
)
def filter_budget_planning(records, selected_status, search, practice, scenario, delivery, top_period, business_unit, property_id):
    rows = list(records or [])
    if selected_status and selected_status != "All":
        rows = [r for r in rows if str(r.get("budget_status") or "").casefold() == str(selected_status).casefold()]
    if practice and practice != "__ALL__":
        rows = [r for r in rows if
            str(r.get("property_name") or "").casefold() == str(practice).casefold()
            or str(r.get("budget_function") or "").casefold() == str(practice).casefold()]
    if scenario and scenario != "__ALL__":
        rows = [r for r in rows if str(r.get("scenario") or "Base").casefold() == str(scenario).casefold()]
    if delivery:
        rows = [r for r in rows if str(r.get("delivery_centre") or "") == delivery]
    if top_period:
        rows = [r for r in rows if str(r.get("budget_period") or "") == top_period]
    if business_unit:
        rows = [r for r in rows if str(r.get("business_unit") or "") == business_unit]
    if property_id:
        rows = [r for r in rows if str(r.get("property_id")) == str(property_id)]
    if search:
        term = str(search).strip().casefold()
        rows = [r for r in rows if term in " ".join(str(r.get(k) or "") for k in
            ("budget_id_label", "budget_name", "property_name", "budget_function", "delivery_centre", "owner_name",
             "created_by", "modified_by", "scenario", "budget_status")).casefold()]
    return rows, 0, "Showing " + str(len(rows)) + " budget record(s)"

@dash_app.callback(
    Output("budget-planning-download", "data"),
    Input("budget-planning-csv", "n_clicks"),
    State("budget-planning-table", "derived_virtual_data"),
    State("budget-planning-table", "data"),
    prevent_initial_call=True,
)
def download_budget_planning_csv(_clicks, rows, table_rows):
    import csv
    import io
    output = io.StringIO()
    fields = ["budget_id_label", "budget_name", "practice", "delivery_centre", "owner_name",
              "locked", "created_by", "modified_by", "scenario", "version", "budget_status",
              "expenditure", "revenue", "updated"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in (rows if rows is not None else (table_rows or [])):
        writer.writerow(row)
    return dcc.send_string(output.getvalue(), "budget_planning_fy2026.csv")

@dash_app.callback(
    Output("app-url", "pathname", allow_duplicate=True),
    Input("budget-start-estimate", "n_clicks"),
    Input("budget-roll-forward", "n_clicks"),
    prevent_initial_call=True,
)
def budget_planning_actions(_estimate, _roll_forward):
    return get_relative_path("/new-budget")

@dash_app.callback(
    Output("alerts-action-state", "data"),
    Input({"type": "alert-ack", "id": ALL}, "n_clicks"),
    Input({"type": "alert-dismiss", "id": ALL}, "n_clicks"),
    State("alerts-action-state", "data"),
    prevent_initial_call=True,
)
def update_alert_action_state(_ack_clicks, _dismiss_clicks, current_state):
    triggered = ctx.triggered_id
    if not isinstance(triggered, dict):
        return no_update
    state = dict(current_state or {})
    state[str(triggered.get("id"))] = (
        "Acknowledged" if triggered.get("type") == "alert-ack" else "Dismissed"
    )
    return state


@dash_app.callback(
    Output({"type": "alert-action-status", "id": ALL}, "children"),
    Input("alerts-action-state", "data"),
    State({"type": "alert-action-status", "id": ALL}, "id"),
)
def show_alert_action_status(action_state, status_ids):
    state = action_state or {}
    return [state.get(str(item.get("id")), "") for item in (status_ids or [])]


@dash_app.callback(
    Output("alerts-list", "children"),
    Output("alerts-pagination", "children"),
    Input("alerts-records-store", "data"),
    Input("alerts-search", "value"),
    Input("alerts-severity-filter", "value"),
    Input("alerts-status-filter", "value"),
    Input("alerts-type-filter", "value"),
    Input("alerts-action-state", "data"),
    Input("alerts-sort-state", "data"),
    Input("alerts-page-store", "data"),
)
def filter_alerts_table(records, search, severity, status, alert_type, action_state, sort_state, page_state):
    from alerts_recommendations import build_alert_table
    visible = []
    action_state = action_state or {}
    for record in (records or []):
        current_status = action_state.get(str(record.get("id")), record.get("status", "Open"))
        if status and current_status != status:
            continue
        if severity and record.get("severity") != severity:
            continue
        if alert_type and alert_type != "__all__" and record.get("type") != alert_type:
            continue
        if search:
            term = search.strip().casefold()
            searchable = " ".join(str(record.get(key) or "") for key in
                ("severity", "type", "title", "explanation", "business_unit", "location", "property"))
            if term not in searchable.casefold():
                continue
        visible.append(record)
    sort_state = sort_state or {"column": "severity", "direction": "asc"}
    sort_column = sort_state.get("column", "severity")
    visible.sort(
        key=lambda row: (
            action_state.get(str(row.get("id")), row.get("status", "Open")).casefold()
            if sort_column == "status" else
            float(row.get("financial_impact") or 0)
            if sort_column == "financial_impact" else
            str(row.get(sort_column) or "").casefold()
        ),
        reverse=(sort_state.get("direction") == "desc"),
    )
    page_size = 6
    total_pages = max(1, (len(visible) + page_size - 1) // page_size)
    page = min(max(int((page_state or {}).get("page", 0)), 0), total_pages - 1)
    page_rows = visible[page * page_size:(page + 1) * page_size]

    button_style = {
        "border": "1px solid #dfe6ec", "borderRadius": "5px", "background": "white",
        "color": "#173f5f", "padding": "5px 9px", "fontSize": "12px",
        "fontWeight": "700", "cursor": "pointer",
    }
    disabled_style = {**button_style, "color": "#b8c2cc", "background": "#f7f9fb"}
    pagination = [
        html.Button("«", id="alerts-page-first", n_clicks=0,
                    disabled=page == 0, style=disabled_style if page == 0 else button_style),
        html.Button("‹", id="alerts-page-prev", n_clicks=0,
                    disabled=page == 0, style=disabled_style if page == 0 else button_style),
        html.Span(f"{page + 1} / {total_pages}",
                  style={"fontSize": "11px", "fontWeight": "700", "color": "#34495e",
                         "minWidth": "48px", "textAlign": "center"}),
        html.Button("›", id="alerts-page-next", n_clicks=0,
                    disabled=page >= total_pages - 1,
                    style=disabled_style if page >= total_pages - 1 else button_style),
        html.Button("»", id="alerts-page-last", n_clicks=0,
                    disabled=page >= total_pages - 1,
                    style=disabled_style if page >= total_pages - 1 else button_style),
    ]
    return build_alert_table(page_rows, action_state, sort_state), pagination


@dash_app.callback(
    Output("alerts-page-store", "data"),
    Input("alerts-page-first", "n_clicks"),
    Input("alerts-page-prev", "n_clicks"),
    Input("alerts-page-next", "n_clicks"),
    Input("alerts-page-last", "n_clicks"),
    Input("alerts-search", "value"),
    Input("alerts-severity-filter", "value"),
    Input("alerts-status-filter", "value"),
    Input("alerts-type-filter", "value"),
    State("alerts-page-store", "data"),
    State("alerts-records-store", "data"),
    State("alerts-action-state", "data"),
    prevent_initial_call=True,
)
def change_alerts_page(_first, _prev, _next, _last, search, severity, status, alert_type,
                       page_state, records, action_state):
    triggered = ctx.triggered_id
    page = int((page_state or {}).get("page", 0))
    if triggered in ("alerts-search", "alerts-severity-filter", "alerts-status-filter", "alerts-type-filter"):
        return {"page": 0}

    visible_count = 0
    action_state = action_state or {}
    for record in (records or []):
        current_status = action_state.get(str(record.get("id")), record.get("status", "Open"))
        if status and current_status != status:
            continue
        if severity and record.get("severity") != severity:
            continue
        if alert_type and alert_type != "__all__" and record.get("type") != alert_type:
            continue
        if search:
            term = search.strip().casefold()
            searchable = " ".join(str(record.get(key) or "") for key in
                ("severity", "type", "title", "explanation", "business_unit", "location", "property"))
            if term not in searchable.casefold():
                continue
        visible_count += 1

    last_page = max(0, (visible_count - 1) // 6)
    if triggered == "alerts-page-first":
        page = 0
    elif triggered == "alerts-page-prev":
        page -= 1
    elif triggered == "alerts-page-next":
        page += 1
    elif triggered == "alerts-page-last":
        page = last_page
    return {"page": min(max(page, 0), last_page)}


@dash_app.callback(
    Output("alerts-sort-state", "data"),
    Input({"type": "alert-sort", "column": ALL}, "n_clicks"),
    State("alerts-sort-state", "data"),
    prevent_initial_call=True,
)
def update_alert_sort(_clicks, current_sort):
    triggered = ctx.triggered_id
    if not isinstance(triggered, dict) or not ctx.triggered:
        return no_update
    click_value = ctx.triggered[0].get("value")
    if not isinstance(click_value, (int, float)) or click_value < 1:
        return no_update
    column = triggered.get("column")
    current_sort = current_sort or {"column": "severity", "direction": "asc"}
    direction = "desc" if current_sort.get("column") == column and current_sort.get("direction") == "asc" else "asc"
    return {"column": column, "direction": direction}


@dash_app.callback(
    Output("alerts-csv-download", "data"),
    Input("alerts-csv-button", "n_clicks"),
    State("alerts-records-store", "data"),
    State("alerts-search", "value"),
    State("alerts-severity-filter", "value"),
    State("alerts-status-filter", "value"),
    State("alerts-type-filter", "value"),
    State("alerts-action-state", "data"),
    prevent_initial_call=True,
)
def download_alerts_csv(_clicks, records, search, severity, status, alert_type, action_state):
    import csv
    import io
    action_state = action_state or {}
    output = io.StringIO()
    fields = ["severity", "type", "title", "explanation", "business_unit",
              "location", "property", "financial_impact", "status", "action"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for record in (records or []):
        current_status = action_state.get(str(record.get("id")), record.get("status", "Open"))
        if status and current_status != status:
            continue
        if severity and record.get("severity") != severity:
            continue
        if alert_type and alert_type != "__all__" and record.get("type") != alert_type:
            continue
        if search:
            term = search.strip().casefold()
            searchable = " ".join(str(record.get(key) or "") for key in
                ("severity", "type", "title", "explanation", "business_unit", "location", "property"))
            if term not in searchable.casefold():
                continue
        row = dict(record)
        row["status"] = current_status
        writer.writerow(row)
    return dcc.send_string(output.getvalue(), "alerts.csv")


@dash_app.callback(
    Output("welcome-greeting", "children"),
    Output("authenticated-user-name", "children"),
    Input("app-url", "pathname"),
)
def display_authenticated_user(_pathname):
    username = _get_logged_in_username().title()
    return f"Good Morning, {username}!", f"◉  {username}"


@dash_app.callback(
    Output("app-url", "pathname"),
    Input("open-existing-budgets-button", "n_clicks"),
    prevent_initial_call=True,
)
def open_budget_page(_existing_clicks):
    if ctx.triggered_id == "open-existing-budgets-button":
        return get_relative_path("/existing-budgets")
    return get_relative_path("/new-budget")


@dash_app.callback(
    Output("ownership-completion-count", "children"),
    Output("property-completion-count", "children"),
    Output("notes-completion-count", "children"),
    Input("new-budget-cost-center", "value"),
    Input("new-budget-owner", "value"),
    Input("new-budget-tier", "value"),
    Input("new-budget-property-type", "value"),
    Input("new-budget-management-contract-ref", "value"),
    Input("new-budget-owning-entity", "value"),
    Input("new-budget-assumptions", "value"),
    Input("new-budget-notes", "value"),
)
def update_budget_detail_completion(cost_center, owner, tier, property_type, contract_ref, owning_entity, assumptions, notes):
    ownership_count = sum(bool(value) for value in (cost_center, owner, tier))
    property_count = sum(bool((value or "").strip()) for value in (property_type, contract_ref, owning_entity))
    notes_count = sum(bool((value or "").strip()) for value in (assumptions, notes))
    return f"{ownership_count}/3", f"{property_count}/3", f"{notes_count}/2"


@dash_app.callback(
    Output('top-details-status', 'children'),
    Output('top-assumptions-status', 'children'),
    Output('top-line-items-status', 'children'),
    Output('top-review-status', 'children'),
    Output('top-budget-progress', 'children'),
    Input('new-budget-name', 'value'),
    Input('new-budget-property', 'value'),
    Input('new-budget-function', 'value'),
    Input('new-budget-scenario', 'value'),
    Input('new-budget-period', 'value'),
    Input('new-budget-property-type', 'value'),
    Input('new-budget-management-contract-ref', 'value'),
    Input('new-budget-owning-entity', 'value'),
    Input('new-budget-assumptions', 'value'),
    Input('new-budget-notes', 'value'),
    Input({'type': 'budget-line-amount', 'kind': ALL, 'index': ALL}, 'value'),
    Input({'type': 'budget-line-qty', 'kind': ALL, 'index': ALL}, 'value'),
    Input({'type': 'budget-line-unit-cost', 'kind': ALL, 'index': ALL}, 'value'),
)
def update_top_budget_workflow(name, property_id, function_name, scenario, period, property_type, contract_ref, owning_entity, assumptions, notes, amounts, quantities, unit_costs):
    required_values = (name, property_id, function_name, scenario, period)
    details_count = sum(value not in (None, '') and (not isinstance(value, str) or value.strip() != '') for value in required_values)
    property_count = sum(bool((value or '').strip()) for value in (property_type, contract_ref, owning_entity))
    assumptions_count = sum(bool((value or '').strip()) for value in (assumptions, notes))
    line_count = 0
    for i, amount in enumerate(amounts or []):
        qty = (quantities or [])[i] if i < len(quantities or []) else 1
        unit = (unit_costs or [])[i] if i < len(unit_costs or []) else None
        try:
            has_amount = amount not in (None, '') and float(amount) > 0
            if not has_amount:
                has_amount = float(qty or 0) * float(unit or 0) > 0
        except (TypeError, ValueError):
            has_amount = False
        if has_amount:
            line_count += 1
    review_ready = details_count == 5 and line_count > 0
    progress = round(((details_count + assumptions_count + (1 if line_count else 0)) / 8) * 100)
    return (
        f'{details_count}/5 required · Property {property_count}/3',
        f'{assumptions_count}/2 completed' if assumptions_count else 'Empty',
        f'{line_count} with amounts',
        'Ready to review' if review_ready else 'Pending',
        f'{progress}%',
    )


@dash_app.callback(
    Output("new-budget-cost-center", "value"),
    Output("new-budget-owner", "value"),
    Output("new-budget-property-type", "value"),
    Output("new-budget-management-contract-ref", "value"),
    Output("new-budget-owning-entity", "value"),
    Output("selected-property-context", "children"),
    Input("new-budget-property", "value"),
    State("new-budget-fiscal-year", "value"),
    State("approved-budget-view-store", "data"),
    prevent_initial_call=True,
)
def populate_selected_property_details(property_id, selected_fiscal_year, approved_view):
    if approved_view and approved_view.get("mode") == "approved":
        return (no_update, no_update, no_update, no_update, no_update, no_update)
    if property_id in (None, ""):
        return None, None, None, None, None, "Select a property to load its profile and budget history."

    try:
        from services.property_service import get_property_budget_context
        context = get_property_budget_context(
            property_id, int(selected_fiscal_year or 2026)
        )
        if not context:
            return "Property Operations", "Demo Administrator", None, None, None, dbc.Alert(
                "Property details were not found for the selected fiscal year.",
                color="warning", className="mb-0"
            )

        profile = context["profile"]
        budgets = context["current_budgets"]
        latest_owner = next(
            (row.get("owner_name") for row in context["budgets"] if row.get("owner_name")),
            None,
        )
        owner_options = {
            "Priya Nair", "Marcus Chen", "Daniel Okafor",
            "Liam Haddad", "Demo Administrator",
        }
        selected_owner = latest_owner if latest_owner in owner_options else "Demo Administrator"

        def first_value(keys):
            for key in keys:
                value = next((v for k, v in profile.items() if k.casefold() == key.casefold()), None)
                if value not in (None, ""):
                    return value
            return None

        name = first_value(["property_name", "name"]) or "Selected property"
        kind = first_value(["property_type", "kind", "asset_type"])
        contract_ref = first_value(["management_contract_ref", "management_contract_reference",
                                    "management_contract_id", "contract_ref", "management_contract"])
        owning_entity = first_value(["owning_entity", "owner_entity", "ownership_entity",
                                     "legal_entity", "entity_name"])
        city = first_value(["city"])
        state = first_value(["state"])
        location = ", ".join(str(v) for v in (city, state) if v)
        address_line = " · ".join(str(v) for v in (kind, location) if v)
        units = first_value(["unit_count", "units", "number_of_units", "total_units"])
        area = first_value(["square_feet", "sq_ft", "building_area_sqft", "total_square_feet"])
        occupancy = first_value(["occupancy_rate", "occupancy_pct", "occupancy_percentage"])
        size_parts = []
        if units is not None:
            size_parts.append(f"{units} units")
        if area is not None:
            try:
                size_parts.append(f"{float(area):,.0f} sq ft")
            except (TypeError, ValueError):
                size_parts.append(f"{area} sq ft")
        if occupancy is not None:
            try:
                occupancy_number = float(occupancy)
                if occupancy_number <= 1:
                    occupancy_number *= 100
                size_parts.append(f"{occupancy_number:.0f}% occupied")
            except (TypeError, ValueError):
                size_parts.append(f"{occupancy} occupied")

        previous_amount = context["approved_previous"]
        current_statuses = {}
        for row in budgets:
            status = str(row.get("budget_status") or "Unspecified")
            current_statuses[status] = current_statuses.get(status, 0) + 1
        status_text = ", ".join(
            f"{count} {status}" for status, count in sorted(current_statuses.items())
        ) or "None"

        money = lambda amount: f"${amount:,.0f}"
        context_children = html.Div([
            html.Div(name, style={"fontSize": "11px", "fontWeight": "800", "color": "#18344b"}),
            html.Div(address_line or "Property profile", style={"fontSize": "9px", "color": "#718096"}),
            html.Div([
                html.Div("SIZE", style={"fontSize": "8px", "fontWeight": "700", "color": "#718096"}),
                html.Div(" · ".join(size_parts) if size_parts else "Not available in property record",
                         style={"fontSize": "9px", "color": "#34495e"}),
            ], style={"marginTop": "9px"}),
            html.Div([
                html.Div(f"FY{int(os.environ.get('BUDGET_FISCAL_YEAR', '2026'))-1} APPROVED",
                         style={"fontSize": "8px", "fontWeight": "700", "color": "#718096"}),
                html.Div(money(previous_amount) if previous_amount else "No approved budget found",
                         style={"fontSize": "10px", "fontWeight": "700", "color": "#18344b"}),
            ], style={"marginTop": "9px"}),
            html.Div([
                html.Div(f"OTHER FY{int(os.environ.get('BUDGET_FISCAL_YEAR', '2026'))} BUDGETS",
                         style={"fontSize": "8px", "fontWeight": "700", "color": "#718096"}),
                html.Div(f"{len(budgets)} · {status_text}",
                         style={"fontSize": "9px", "color": "#34495e"}),
            ], style={"marginTop": "9px"}),
        ])
        return ("Property Operations", selected_owner, str(kind or ""),
                str(contract_ref or ""), str(owning_entity or ""), context_children)
    except Exception as exc:
        return "Property Operations", "Demo Administrator", None, None, None, dbc.Alert(
            f"Unable to load property context: {exc}", color="warning", className="mb-0"
        )


@dash_app.callback(
    Output("budget-details-fiscal-year", "children"),
    Input("new-budget-filter-fiscal-year", "value"),
)
def update_budget_details_fiscal_year(fiscal_year):
    return f" FY{int(fiscal_year or 2026)} · Property"


@dash_app.callback(
    Output("new-budget-properties-store", "data"),
    Input("new-budget-filter-fiscal-year", "value"),
    prevent_initial_call=False,
)
def load_new_budget_properties(fiscal_year):
    """Load the property directory independently of budget-year activity."""
    from services.property_service import get_property_directory
    try:
        return get_property_directory()
    except Exception as exc:
        print(f"Unable to load New Budget property options: {exc}")
        return []


@dash_app.callback(
    Output("new-budget-property", "options"),
    Output("new-budget-property", "value"),
    Output("new-budget-filter-property", "options"),
    Output("new-budget-filter-property", "value"),
    Output("new-budget-fiscal-year", "value"),
    Input("new-budget-properties-store", "data"),
    Input("new-budget-filter-fiscal-year", "value"),
    Input("new-budget-filter-business-unit", "value"),
    Input("new-budget-filter-property", "value"),
    State("new-budget-property", "value"),
    State("app-url", "search"),
    prevent_initial_call=False,
)
def apply_new_budget_scope_filters(properties, fiscal_year, business_unit, scoped_property, selected_property, search):
    """Filter cached property rows in memory; avoid repeated warehouse queries."""
    properties = properties or []
    params = parse_qs((search or "").lstrip("?"))
    requested_year = params.get("fiscal_year", [None])[0]
    try:
        year = int(requested_year) if requested_year else int(fiscal_year or 2026)
    except (TypeError, ValueError):
        year = int(fiscal_year or 2026)

    def in_business_unit(row):
        kind = str(row.get("kind") or "").strip().casefold()
        name = str(row.get("name") or "").strip().casefold()
        if business_unit == "Residential Portfolio":
            return kind == "residential"
        if business_unit == "Commercial Portfolio":
            return kind in ("office", "retail")
        if business_unit == "Corporate":
            return name == "head office"
        return True

    filtered = [row for row in properties if in_business_unit(row)]
    options = [
        {"label": f'{row["name"]} · {row.get("city", "")}', "value": str(row["property_id"])}
        for row in filtered
    ]
    filter_options = [{"label": "All property", "value": "ALL"}] + options
    valid_ids = {option["value"] for option in options}

    actual_value = str(selected_property) if selected_property not in (None, "") else None
    if actual_value not in valid_ids:
        actual_value = None

    # A dashboard Create budget link passes the chosen property in the URL.
    # Apply it only when no property is already selected, so later user changes
    # in the New Budget screen are not overwritten by the original URL.
    requested_property_id = parse_qs((search or "").lstrip("?")).get("property_id", [None])[0]
    if actual_value is None and requested_property_id and requested_property_id in valid_ids:
        actual_value = requested_property_id

    scope_value = str(scoped_property or "ALL")
    if scope_value not in valid_ids and scope_value != "ALL":
        scope_value = "ALL"
    if scope_value != "ALL":
        actual_value = scope_value

    return options, actual_value, filter_options, scope_value, year


@dash_app.callback(
    Output("approved-budget-view-store", "data"),
    Output("approved-budget-view-banner", "children"),
    Output("new-budget-name", "value", allow_duplicate=True),
    Output("new-budget-function", "value", allow_duplicate=True),
    Output("new-budget-scenario", "value", allow_duplicate=True),
    Output("new-budget-period", "value", allow_duplicate=True),
    Output("new-budget-assumptions", "value", allow_duplicate=True),
    Output("new-budget-notes", "value", allow_duplicate=True),
    Output("new-budget-cost-center", "value", allow_duplicate=True),
    Output("new-budget-owner", "value", allow_duplicate=True),
    Output("new-budget-tier", "value", allow_duplicate=True),
    Output("new-budget-property-type", "value", allow_duplicate=True),
    Output("new-budget-management-contract-ref", "value", allow_duplicate=True),
    Output("new-budget-owning-entity", "value", allow_duplicate=True),
    Input("app-url", "search"),
    Input("new-budget-property", "value"),
    Input("new-budget-filter-fiscal-year", "value"),
    prevent_initial_call=True,
)
def load_approved_budget_view(search, property_id, fiscal_year):
    params = parse_qs((search or "").lstrip("?"))
    if params.get("view", [""])[0].casefold() != "approved":
        return (None, "", *(no_update for _ in range(12)))
    if not property_id:
        return ({"mode": "approved", "not_found": True}, dbc.Alert("Select a property to view its approved budget.", color="warning"), *(no_update for _ in range(12)))
    try:
        record = get_approved_property_budget(property_id, int(fiscal_year or 2026))
        if not record:
            return ({"mode": "approved", "property_id": str(property_id), "not_found": True}, dbc.Alert("No approved budget was found for this property and fiscal year.", color="warning"), *(no_update for _ in range(12)))
        budget = record.get("budget") or {}
        details = record.get("details") or {}
        banner = html.Div([
            html.I(className="bi bi-lock-fill me-2"),
            "This budget is Approved and read-only. Use ",
            html.Em("New version"),
            " to revise it without overwriting the approved figures.",
        ], style={"background": "#d8f5fb", "border": "1px solid #9ee6f2",
                  "color": "#315c69", "borderRadius": "10px", "padding": "12px 16px",
                  "fontSize": "10px", "margin": "0 0 10px"})
        data = {"mode": "approved", "property_id": str(property_id), "budget_id": budget.get("budget_id"), "expenses": record.get("expenses") or [], "revenues": record.get("revenues") or []}
        return (data, banner, details.get("budget_name") or "", details.get("budget_function") or "Property operations", details.get("scenario") or "Base", details.get("budget_period") or "Annual", details.get("assumptions") or "", details.get("notes") or "", details.get("cost_center") or "", budget.get("owner_name") or "", details.get("tier") or "", details.get("property_type") or "", details.get("management_contract_ref") or "", details.get("owning_entity") or "")
    except Exception as exc:
        return ({"mode": "approved", "not_found": True}, dbc.Alert("Unable to load approved budget: " + str(exc), color="danger"), *(no_update for _ in range(12)))

@dash_app.callback(
    Output('new-budget-draft-store', 'data'),
    Output('new-budget-name', 'value', allow_duplicate=True),
    Output('new-budget-function', 'value', allow_duplicate=True),
    Output('new-budget-scenario', 'value', allow_duplicate=True),
    Output('new-budget-period', 'value', allow_duplicate=True),
    Output('new-budget-assumptions', 'value', allow_duplicate=True),
    Output('new-budget-notes', 'value', allow_duplicate=True),
    Output('new-budget-cost-center', 'value', allow_duplicate=True),
    Output('new-budget-owner', 'value', allow_duplicate=True),
    Output('new-budget-tier', 'value', allow_duplicate=True),
    Output('new-budget-property-type', 'value', allow_duplicate=True),
    Output('new-budget-management-contract-ref', 'value', allow_duplicate=True),
    Output('new-budget-owning-entity', 'value', allow_duplicate=True),
    Output('expense-lines-container', 'children', allow_duplicate=True),
    Output('revenue-lines-container', 'children', allow_duplicate=True),
    Output('approved-budget-view-banner', 'children', allow_duplicate=True),
    Input('app-url', 'search'), Input('new-budget-property', 'value'),
    Input('new-budget-filter-fiscal-year', 'value'), prevent_initial_call=True,
)
def load_saved_draft(search, property_id, fiscal_year):
    params = parse_qs((search or '').lstrip('?'))
    if params.get('view', [''])[0].casefold() != 'draft' or not property_id:
        return (None, *(no_update for _ in range(15)))
    try:
        from services.budget_service import get_draft_property_budget
        from new_budget import line_row
        record = get_draft_property_budget(property_id, int(fiscal_year or 2026))
        if not record:
            return (None, *(no_update for _ in range(15)))
        budget = record.get('budget') or {}
        details = record.get('details') or {}
        data = {'mode': 'draft', 'budget_id': budget.get('budget_id'), 'property_id': str(property_id), 'fiscal_year': int(fiscal_year or 2026)}
        expenses = record.get('expenses') or []
        revenues = record.get('revenues') or []
        banner = dbc.Alert('Saved draft loaded. Complete the remaining fields and save again to update this draft.', color='info', className='mb-2')
        return (data, details.get('budget_name') or '', details.get('budget_function') or '', details.get('scenario') or 'Base', details.get('budget_period') or 'Annual', details.get('assumptions') or '', details.get('notes') or '', details.get('cost_center') or '', budget.get('owner_name') or '', details.get('tier') or '', details.get('property_type') or '', details.get('management_contract_ref') or '', details.get('owning_entity') or '', [line_row('expense', i, row) for i, row in enumerate(expenses)], [line_row('revenue', i, row) for i, row in enumerate(revenues)], banner)
    except Exception as exc:
        return ({'mode': 'draft', 'error': str(exc)}, *(no_update for _ in range(15)))

@dash_app.callback(
    Output("budget-header-id", "children"),
    Output("budget-header-version", "children"),
    Output("budget-header-status", "children"),
    Output("budget-header-status", "style"),
    Output("approved-budget-header-actions", "style"),
    Output("new-budget-header-actions", "style"),
    Output("approved-budget-new-version-link", "href"),
    Input("approved-budget-view-store", "data"),
    Input("new-budget-draft-store", "data"),
    State("new-budget-property", "value"),
    State("new-budget-filter-fiscal-year", "value"),
)
def render_budget_header(approved_data, draft_data, property_id, fiscal_year):
    approved_style = {"display": "flex", "alignItems": "center", "gap": "7px", "flexWrap": "wrap"}
    normal_style = {"display": "flex", "alignItems": "center", "gap": "7px", "flexWrap": "wrap"}

    if approved_data and approved_data.get("mode") == "approved":
        budget_id = approved_data.get("budget_id")
        status_style = {
            "fontSize": "9px", "fontWeight": "700", "color": "#247443",
            "background": "#e5f4e9", "borderRadius": "12px", "padding": "3px 7px",
        }
        new_version_href = get_relative_path(
            f"/new-budget?property_id={property_id or ''}&fiscal_year={fiscal_year or 2026}"
        )
        return ("BUD-" + str(budget_id or ""), "v1", "Approved", status_style,
                approved_style, {"display": "none"}, new_version_href)

    if (draft_data and draft_data.get("mode") == "draft"
            and draft_data.get("budget_id") is not None):
        draft_style = {
            "fontSize": "9px", "fontWeight": "700", "color": "#9a7624",
            "background": "#fff8e7", "borderRadius": "12px", "padding": "3px 7px",
        }
        return ("New budget", "", "Draft", draft_style, {"display": "none"},
                normal_style, get_relative_path("/new-budget"))

    # A newly opened blank budget is not a saved draft.
    return ("New budget", "", "", {"display": "none"}, {"display": "none"},
            normal_style, get_relative_path("/new-budget"))


@dash_app.callback(
    Output("save-new-budget", "disabled"), Output("save-new-budget-draft-top", "disabled"),
    Output("add-expense-line", "disabled"), Output("add-revenue-line", "disabled"),
    Output("budget-assistant-copy-approved", "disabled"), Output("budget-assistant-copy-increase", "disabled"),
    Output("budget-assistant-copy-actuals", "disabled"),
    Output("budget-assistant-add-previous-lines", "disabled"),
    Output("new-budget-filter-fiscal-year", "disabled"),
    Output("new-budget-filter-period", "disabled"),
    Output("new-budget-filter-business-unit", "disabled"),
    Output("new-budget-filter-property", "disabled"),
    Output("budget-workflow-progress", "style"),
    Output("budget-review-section", "style"),
    Output("budget-actions-column", "style"),
    Input("approved-budget-view-store", "data"),
    Input("app-url", "search"),
)
def lock_approved_budget_actions(data, search):
    params = parse_qs((search or "").lstrip("?"))
    locked = bool((data and data.get("mode") == "approved") or params.get("view", [""])[0].casefold() == "approved")
    return (locked,) * 12 + ({"display": "none"} if locked else {"display": "flex", "alignItems": "center", "gap": "7px", "padding": "10px 14px", "background": "#f7f9fb", "flexWrap": "wrap"}, {"display": "none"} if locked else {}, {"display": "none"} if locked else {"width": "10%"})

@dash_app.callback(
    Output("new-budget-property", "disabled"),
    Output("new-budget-name", "disabled"),
    Output("new-budget-function", "disabled"),
    Output("new-budget-scenario", "disabled"),
    Output("new-budget-period", "disabled"),
    Output("new-budget-cost-center", "disabled"),
    Output("new-budget-owner", "disabled"),
    Output("new-budget-tier", "disabled"),
    Output("new-budget-assumptions", "disabled"),
    Output("new-budget-notes", "disabled"),
    Output("new-budget-property-type", "disabled"),
    Output("new-budget-management-contract-ref", "disabled"),
    Output("new-budget-owning-entity", "disabled"),
    Input("approved-budget-view-store", "data"),
)
def lock_approved_budget_fields(data):
    locked = bool(data and data.get("mode") == "approved")
    return (locked,) * 13

@dash_app.callback(
    Output("app-url", "href"),
    Output("new-budget-message", "children"),
    Input("save-new-budget", "n_clicks"),
    Input("save-new-budget-draft-top", "n_clicks"),
    State("new-budget-property", "value"),
    State("new-budget-fiscal-year", "value"),
    State("new-budget-owner", "value"),
    State("new-budget-name", "value"),
    State("new-budget-function", "value"),
    State("new-budget-scenario", "value"),
    State("new-budget-period", "value"),
    State("new-budget-assumptions", "value"),
    State("new-budget-notes", "value"),
    State("new-budget-cost-center", "value"),
    State("new-budget-tier", "value"),
    State("new-budget-property-type", "value"),
    State("new-budget-management-contract-ref", "value"),
    State("new-budget-owning-entity", "value"),
    State("new-budget-filter-fiscal-year", "value"),
    State("new-budget-filter-period", "value"),
    State("new-budget-filter-business-unit", "value"),
    State("new-budget-filter-property", "value"),
    State({"type": "budget-line-category", "kind": "expense", "index": ALL}, "value"),
    State({"type": "budget-line-description", "kind": "expense", "index": ALL}, "value"),
    State({"type": "budget-line-qty", "kind": "expense", "index": ALL}, "value"),
    State({"type": "budget-line-unit-cost", "kind": "expense", "index": ALL}, "value"),
    State({"type": "budget-line-amount", "kind": "expense", "index": ALL}, "value"),
    State({"type": "budget-line-phasing", "kind": "expense", "index": ALL}, "value"),
    State({"type": "budget-line-category", "kind": "revenue", "index": ALL}, "value"),
    State({"type": "budget-line-description", "kind": "revenue", "index": ALL}, "value"),
    State({"type": "budget-line-qty", "kind": "revenue", "index": ALL}, "value"),
    State({"type": "budget-line-unit-cost", "kind": "revenue", "index": ALL}, "value"),
    State({"type": "budget-line-amount", "kind": "revenue", "index": ALL}, "value"),
    State({"type": "budget-line-phasing", "kind": "revenue", "index": ALL}, "value"),
    State("approved-budget-view-store", "data"),
    prevent_initial_call=True,
)
def save_new_budget(
    _save_submit, _save_draft,
    property_id, fiscal_year, owner, budget_name, budget_function, scenario,
    budget_period, assumptions, notes, cost_center, tier, property_type,
    management_contract_ref, owning_entity, scope_fiscal_year, scope_period,
    business_unit, scope_property,
    exp_categories, exp_descriptions, exp_qty, exp_unit_costs, exp_amounts, exp_phasing,
    rev_categories, rev_descriptions, rev_qty, rev_unit_costs, rev_amounts, rev_phasing,
    approved_view,
):
    from services.budget_service import save_budget
    if approved_view and approved_view.get("mode") == "approved":
        return no_update, dbc.Alert("Approved budgets are read-only.", color="warning")

    def collect_lines(categories, descriptions, quantities, unit_costs, amounts, phasings):
        result = []
        count = max(len(categories or []), len(descriptions or []), len(quantities or []),
                    len(unit_costs or []), len(amounts or []), len(phasings or []))
        for i in range(count):
            get = lambda values, default=None: values[i] if values and i < len(values) else default
            category = get(categories)
            description = get(descriptions)
            quantity = get(quantities, 1)
            unit_cost = get(unit_costs)
            amount = get(amounts)
            phasing = get(phasings, "Even")
            if all(value in (None, "") for value in (category, description, unit_cost, amount)):
                continue
            qty_value = float(quantity or 0)
            unit_value = float(unit_cost or 0)
            amount_value = float(amount) if amount not in (None, "") else qty_value * unit_value
            result.append({
                "category": category, "description": description,
                "quantity": qty_value, "unit_cost": unit_value,
                "amount": amount_value, "phasing": phasing or "Even",
            })
        return result

    try:
        triggered = ctx.triggered_id
        is_draft = triggered == "save-new-budget-draft-top"
        expense_lines = collect_lines(exp_categories, exp_descriptions, exp_qty, exp_unit_costs, exp_amounts, exp_phasing)
        revenue_lines = collect_lines(rev_categories, rev_descriptions, rev_qty, rev_unit_costs, rev_amounts, rev_phasing)
        saved_id = save_budget(
            property_id=property_id,
            fiscal_year=scope_fiscal_year or fiscal_year,
            owner_name=owner,
            budget_name=budget_name,
            amount=sum(line["amount"] for line in expense_lines),
            status="Draft" if is_draft else "In review",
            currency="USD",
            budget_function=budget_function,
            scenario=scenario,
            budget_period=budget_period,
            assumptions=assumptions,
            notes=notes,
            cost_center=cost_center,
            tier=tier,
            property_type=property_type,
            management_contract_ref=management_contract_ref,
            owning_entity=owning_entity,
            scope_period=scope_period,
            business_unit=business_unit,
            scope_property=scope_property,
            expense_lines=expense_lines,
            revenue_lines=revenue_lines,
        )
        return no_update, dbc.Alert(
            "Your new budget was successfully created.",
            color="success", dismissable=True, className="mt-3",
            style={"fontSize": "12px", "fontWeight": "600"}
        )
    except Exception as exc:
        # Keep the NewBudget page clear when no property has been selected.
        # Saving is still blocked by validation; suppress only this specific alert.
        if "select a property before saving" in str(exc).casefold():
            return no_update, ""
        return no_update, dbc.Alert(
            f"Unable to save budget: {exc}", color="danger", className="mt-3"
        )



# Quick Start clicks stage a scenario and ask for confirmation before applying it.
@dash_app.callback(
    Output("budget-assistant-scenario-modal", "is_open"),
    Output("budget-assistant-pending-scenario-store", "data"),
    Input("budget-assistant-copy-approved", "n_clicks"),
    Input("budget-assistant-copy-increase", "n_clicks"),
    Input("budget-assistant-copy-actuals", "n_clicks"),
    State("budget-assistant-added-store", "data"),
    State("budget-assistant-history-store", "data"),
    prevent_initial_call=True,
)
def request_budget_assistant_scenario(_approved, _increase, _actuals, added_history, previous_history):
    selected = {
        "budget-assistant-copy-approved": "approved",
        "budget-assistant-copy-increase": "increase",
        "budget-assistant-copy-actuals": "actuals",
    }.get(ctx.triggered_id)
    if not selected:
        return no_update, no_update
    if not ctx.triggered or not isinstance(ctx.triggered[0].get("value"), (int, float)) or ctx.triggered[0]["value"] < 1:
        return no_update, no_update
    current_property = str((previous_history or {}).get("property_id") or "")
    applied_property = str((added_history or {}).get("property_id") or "")
    switching = bool(added_history and current_property and current_property == applied_property and
                     added_history.get("scenario") and added_history.get("scenario") != selected)
    return switching, {"scenario": selected}


# New Budget line items: one callback owns both table containers.
# This avoids competing callbacks writing to the same children properties.
@dash_app.callback(
    Output("expense-lines-container", "children"),
    Output("revenue-lines-container", "children"),
    Output("line-item-action-debug", "children"),
    Output("budget-assistant-added-store", "data"),
    Output("budget-assistant-scenario-modal", "is_open"),
    Input("add-expense-line", "n_clicks"),
    Input("add-revenue-line", "n_clicks"),
    Input("budget-assistant-add-previous-lines", "n_clicks"),
    Input("budget-assistant-scenario-confirm", "n_clicks"),
    Input("budget-assistant-scenario-cancel", "n_clicks"),
    Input("budget-assistant-pending-scenario-store", "data"),
    Input({"type": "budget-line-duplicate", "kind": ALL, "index": ALL}, "n_clicks"),
    Input({"type": "budget-line-delete", "kind": ALL, "index": ALL}, "n_clicks"),
    Input("approved-budget-view-store", "data"),
    State("expense-lines-container", "children"),
    State("revenue-lines-container", "children"),
    State("budget-assistant-history-store", "data"),
    State("budget-assistant-added-store", "data"),
    State("budget-assistant-pending-scenario-store", "data"),
    prevent_initial_call=True,
)
def manage_budget_line_rows(_expense_add, _revenue_add, _assistant_add, _scenario_confirm, _scenario_cancel,
                            pending_scenario, _duplicate_clicks, _delete_clicks, approved_view, expense_rows, revenue_rows,
                            previous_history, added_history, _pending_scenario_state):
    import copy
    from new_budget import line_row

    import traceback

    try:
        # Dash may serialize a single html.Tbody child as one component dict
        # instead of a list. Normalize both shapes before appending/removing rows.
        def normalize_children(value):
            if value is None:
                return []
            if isinstance(value, list):
                return list(value)
            if isinstance(value, tuple):
                return list(value)
            return [value]

        expense_rows = normalize_children(expense_rows)
        revenue_rows = normalize_children(revenue_rows)
        action = ctx.triggered_id

        if approved_view and approved_view.get("mode") == "approved":
            if action == "approved-budget-view-store":
                expenses = approved_view.get("expenses") or []
                revenues = approved_view.get("revenues") or []
                return ([line_row("expense", i, line, read_only=True) for i, line in enumerate(expenses)], [line_row("revenue", i, line, read_only=True) for i, line in enumerate(revenues)], "Approved budget loaded in read-only mode.", no_update, False)
            return no_update, no_update, no_update, no_update, no_update

        if action == "budget-assistant-scenario-cancel":
            return no_update, no_update, no_update, no_update, False

        # Quick Start applies immediately on first selection, and waits for modal confirmation when switching.
        if action in ("budget-assistant-scenario-confirm", "budget-assistant-pending-scenario-store") and pending_scenario:
            scenario = pending_scenario.get("scenario")
            same_property = bool(added_history and previous_history and
                                 str(added_history.get("property_id") or "") == str(previous_history.get("property_id") or ""))
            switching = bool(same_property and added_history.get("scenario") and added_history.get("scenario") != scenario)
            if action == "budget-assistant-pending-scenario-store" and switching:
                return no_update, no_update, no_update, no_update, no_update
            if action == "budget-assistant-scenario-confirm" and not switching:
                return no_update, no_update, no_update, no_update, False
            multiplier = 1.04 if scenario in ("increase", "actuals") else 1.0
            if scenario not in ("approved", "increase", "actuals"):
                return no_update, no_update, no_update, no_update, no_update
            if not previous_history or not previous_history.get("property_id"):
                return no_update, no_update, "Select a property with previous-year data first.", no_update, False
            property_key = str(previous_history.get("property_id"))
            expenses = [
                {**line, "previous_actual": float(line.get("amount") or 0)}
                for line in (previous_history.get("expenses") or [])
            ]
            revenues = [
                {**line, "previous_actual": float(line.get("amount") or 0)}
                for line in (previous_history.get("revenues") or [])
            ]
            if scenario == "actuals":
                from database.databricks_connection import query_rows
                year = int(previous_history.get("fiscal_year") or 0)
                actual_rows = query_rows(
                    "SELECT COALESCE(SUM(actual_amount), 0) AS actual_total "
                    "FROM budget_catalog.budget_schema.budget_actuals "
                    f"WHERE property_id = {int(property_key)} AND year(period_start) = {year}"
                )
                actual_total = float(dict(actual_rows[0]).get("actual_total") or 0) if actual_rows else 0.0
                if actual_total <= 0:
                    return no_update, no_update, f"No stored actuals were found for FY{year}.", no_update, False
                expenses = [{"category": "Other", "description": "Previous-year actuals +4%",
                             "quantity": 1, "unit_cost": round(actual_total * 1.04, 2),
                             "amount": round(actual_total * 1.04, 2),
                             "previous_actual": round(actual_total, 2), "phasing": "Even"}]
                revenues = []
            elif multiplier != 1.0:
                # Use the exact same previous-approved amount as the comparison baseline.
                # This keeps Amount = Prev. Actual * 1.04 and Proposed Δ = Amount - Prev. Actual.
                expenses = [{
                    **line,
                    "unit_cost": round(float(line.get("unit_cost") or 0) * multiplier, 2),
                    "amount": round(float(line.get("previous_actual") or 0) * multiplier, 2),
                } for line in expenses]
                revenues = [{
                    **line,
                    "unit_cost": round(float(line.get("unit_cost") or 0) * multiplier, 2),
                    "amount": round(float(line.get("previous_actual") or 0) * multiplier, 2),
                } for line in revenues]
            # Keep manually-created rows; replace only rows tagged as scenario-generated.
            def is_scenario_row(row):
                rid = row.get("props", {}).get("id") if isinstance(row, dict) else None
                return isinstance(rid, dict) and rid.get("type") == "budget-assistant-scenario-row"
            expense_rows = [row for row in expense_rows if not is_scenario_row(row) and
                            not (isinstance(row, dict) and row.get("props", {}).get("id") == "expense-empty-state")]
            revenue_rows = [row for row in revenue_rows if not is_scenario_row(row)]
            def next_index(rows):
                found = []
                def walk(node):
                    if isinstance(node, dict):
                        cid = node.get("props", {}).get("id")
                        if isinstance(cid, dict) and cid.get("type") == "budget-line-category":
                            found.append(cid.get("index"))
                        for child in (node.get("props", {}).get("children") if isinstance(node.get("props", {}).get("children"), list) else [node.get("props", {}).get("children")]):
                            walk(child)
                    elif isinstance(node, list):
                        for child in node: walk(child)
                walk(rows)
                vals = [x for x in found if isinstance(x, int)]
                return max(vals, default=-1) + 1
            expense_start, revenue_start = next_index(expense_rows), next_index(revenue_rows)
            expense_rows += [line_row("expense", expense_start+i, line, scenario=scenario) for i, line in enumerate(expenses)]
            revenue_rows += [line_row("revenue", revenue_start+i, line, scenario=scenario) for i, line in enumerate(revenues)]
            return expense_rows, revenue_rows, f"Applied Quick Start scenario: {scenario}. Manual lines were preserved.", {
                "property_id": property_key, "scenario": scenario, "added": True
            }, False

        # Smart Checks "Add them" explicitly appends previous approved lines.
        # It is intentionally independent of Quick Start scenario state, so it
        # remains usable even after another scenario has been selected.
        if action == "budget-assistant-add-previous-lines":
            if not isinstance(_assistant_add, (int, float)) or _assistant_add < 1:
                return no_update, no_update, no_update, no_update, no_update
            if not previous_history or not previous_history.get("property_id"):
                return no_update, no_update, "Select a property to load previous-year lines first.", no_update, no_update
            property_key = str(previous_history.get("property_id"))
            expenses = [
                {**line, "previous_actual": float(line.get("amount") or 0)}
                for line in (previous_history.get("expenses") or [])
            ]
            revenues = [
                {**line, "previous_actual": float(line.get("amount") or 0)}
                for line in (previous_history.get("revenues") or [])
            ]
            if not expenses and not revenues:
                return no_update, no_update, "No previous-year expense or revenue lines are available to add.", no_update, no_update

            def is_scenario_row(row):
                rid = row.get("props", {}).get("id") if isinstance(row, dict) else None
                return isinstance(rid, dict) and rid.get("type") == "budget-assistant-scenario-row"

            def next_index(rows):
                indexes = []
                def walk(node):
                    if isinstance(node, dict):
                        cid = node.get("props", {}).get("id")
                        if isinstance(cid, dict) and cid.get("type") == "budget-line-category":
                            value = cid.get("index")
                            if isinstance(value, int):
                                indexes.append(value)
                        children = node.get("props", {}).get("children")
                        if isinstance(children, list):
                            for child in children:
                                walk(child)
                        elif children is not None:
                            walk(children)
                    elif isinstance(node, list):
                        for child in node:
                            walk(child)
                walk(rows)
                return max(indexes, default=-1) + 1

            # Remove any previously applied Quick Start-generated rows, but
            # preserve every manually created expense/revenue row.
            expense_rows = [row for row in expense_rows if not is_scenario_row(row) and
                            not (isinstance(row, dict) and row.get("props", {}).get("id") == "expense-empty-state")]
            revenue_rows = [row for row in revenue_rows if not is_scenario_row(row)]
            expense_start = next_index(expense_rows)
            revenue_start = next_index(revenue_rows)
            expense_rows.extend([
                line_row("expense", expense_start + i, source, scenario="approved")
                for i, source in enumerate(expenses)
            ])
            revenue_rows.extend([
                line_row("revenue", revenue_start + i, source, scenario="approved")
                for i, source in enumerate(revenues)
            ])
            return expense_rows, revenue_rows, (
                f"Added {len(expenses)} previous-year expense and {len(revenues)} revenue lines."
            ), {"property_id": property_key, "scenario": "approved", "added": True}, no_update

        # Add buttons are handled directly; exactly one row is appended per click.
        # Remove the initial empty-state placeholder regardless of whether Dash
        # returns it as a component or a serialized component dictionary.
        def is_empty_expense_row(row):
            if isinstance(row, dict):
                return row.get("props", {}).get("id") == "expense-empty-state"
            return getattr(row, "id", None) == "expense-empty-state"

        if action == "add-expense-line":
            expense_rows = [row for row in expense_rows if not is_empty_expense_row(row)]
            existing_indexes = []
            def collect_expense_indexes(node):
                if isinstance(node, dict):
                    component_id = node.get("props", {}).get("id")
                    if isinstance(component_id, dict) and component_id.get("type") == "budget-line-category" and component_id.get("kind") == "expense":
                        if isinstance(component_id.get("index"), int):
                            existing_indexes.append(component_id["index"])
                    children = node.get("props", {}).get("children")
                    if isinstance(children, (list, tuple)):
                        for child in children:
                            collect_expense_indexes(child)
                    elif children is not None:
                        collect_expense_indexes(children)
                elif isinstance(node, (list, tuple)):
                    for child in node:
                        collect_expense_indexes(child)
                else:
                    component_id = getattr(node, "id", None)
                    if isinstance(component_id, dict) and component_id.get("type") == "budget-line-category" and component_id.get("kind") == "expense":
                        if isinstance(component_id.get("index"), int):
                            existing_indexes.append(component_id["index"])
                    children = getattr(node, "children", None)
                    if children is not None:
                        collect_expense_indexes(children)

            collect_expense_indexes(expense_rows)
            next_index = max(existing_indexes, default=-1) + 1
            expense_rows.append(line_row("expense", next_index))
            return expense_rows, no_update, f"Added expense line {next_index + 1}.", no_update, no_update

        if action == "add-revenue-line":
            return no_update, revenue_rows + [line_row("revenue", len(revenue_rows))], "Added one revenue row.", no_update, no_update

        # Ignore structural pattern-input changes caused by mounting newly added rows.
        if not isinstance(action, dict):
            return no_update, no_update, no_update, no_update, no_update
        if not ctx.triggered or not ctx.triggered[0].get("value"):
            return no_update, no_update, no_update, no_update, no_update

        kind = action.get("kind")
        target_index = action.get("index")
        if kind not in ("expense", "revenue"):
            return no_update, no_update, no_update, no_update, no_update
        rows = expense_rows if kind == "expense" else revenue_rows

        def find_line_index(node):
            if isinstance(node, dict):
                props = node.get("props", {})
                component_id = props.get("id")
                if isinstance(component_id, dict) and component_id.get("type") == "budget-line-category":
                    return component_id.get("index")
                children = props.get("children")
                children = children if isinstance(children, list) else [children]
                for child in children:
                    found = find_line_index(child)
                    if found is not None:
                        return found
            elif isinstance(node, list):
                for child in node:
                    found = find_line_index(child)
                    if found is not None:
                        return found
            return None

        if action.get("type") == "budget-line-delete":
            rows = [row for row in rows if find_line_index(row) != target_index]
            if kind == "expense" and not rows:
                rows = [html.Tr(html.Td("No expense lines yet.", colSpan=10,
                    style={"fontSize": "9px", "fontStyle": "italic", "color": "#718096",
                           "padding": "12px 10px", "background": "white"}), id="expense-empty-state")]

        elif action.get("type") == "budget-line-duplicate":
            source = next((row for row in rows if find_line_index(row) == target_index), None)
            if source is not None:
                cloned = copy.deepcopy(source)
                indexes = [find_line_index(row) for row in rows]
                indexes = [value for value in indexes if isinstance(value, int)]
                new_index = max(indexes, default=-1) + 1

                def replace_index(node):
                    if isinstance(node, dict):
                        props = node.get("props", {})
                        component_id = props.get("id")
                        if isinstance(component_id, dict) and component_id.get("kind") == kind and "index" in component_id:
                            component_id["index"] = new_index
                        children = props.get("children")
                        if isinstance(children, list):
                            for child in children:
                                replace_index(child)
                        elif isinstance(children, dict):
                            replace_index(children)

                replace_index(cloned)
                try:
                    cloned["props"]["children"][0]["props"]["children"] = str(len(rows) + 1)
                except (KeyError, IndexError, TypeError):
                    pass
                rows.append(cloned)

        if kind == "expense":
            return rows, no_update, "Updated expense rows.", no_update, no_update
        return no_update, rows, "Updated revenue rows.", no_update, no_update
    except Exception as exc:
        traceback.print_exc()
        return no_update, no_update, f"Line-item callback error: {type(exc).__name__}: {exc}", no_update, no_update


@dash_app.callback(
    Output("total-expenses-value", "children"),
    Output("total-revenue-value", "children"),
    Output("net-budget-value", "children"),
    Output("total-expenses-previous-value", "children"),
    Output("total-expenses-delta-value", "children"),
    Output("total-revenue-previous-value", "children"),
    Output("total-revenue-delta-value", "children"),
    Output("net-previous-value", "children"),
    Output("net-delta-value", "children"),
    Output("category-rollup-content", "children"),
    Output("monthly-rollup-content", "children"),
    Output("category-rollup-card", "style"),
    Output("monthly-rollup-card", "style"),
    Output("summary-proposed-expenditure", "children"),
    Output("summary-proposed-expenditure-note", "children"),
    Output("summary-revenue-planned", "children"),
    Output("summary-revenue-planned-note", "children"),
    Output("summary-staffing-cost", "children"),
    Output("summary-staffing-cost-note", "children"),
    Output("summary-fixed-cost", "children"),
    Output("summary-fixed-cost-note", "children"),
    Input({"type": "budget-line-previous-actual", "kind": "expense", "index": ALL}, "value"),
    Input({"type": "budget-line-previous-actual", "kind": "revenue", "index": ALL}, "value"),
    Input({"type": "budget-line-amount", "kind": "expense", "index": ALL}, "value"),
    Input({"type": "budget-line-qty", "kind": "expense", "index": ALL}, "value"),
    Input({"type": "budget-line-unit-cost", "kind": "expense", "index": ALL}, "value"),
    Input({"type": "budget-line-category", "kind": "expense", "index": ALL}, "value"),
    Input({"type": "budget-line-phasing", "kind": "expense", "index": ALL}, "value"),
    Input({"type": "budget-line-amount", "kind": "revenue", "index": ALL}, "value"),
    Input({"type": "budget-line-qty", "kind": "revenue", "index": ALL}, "value"),
    Input({"type": "budget-line-unit-cost", "kind": "revenue", "index": ALL}, "value"),
    Input({"type": "budget-line-category", "kind": "revenue", "index": ALL}, "value"),
    Input({"type": "budget-line-phasing", "kind": "revenue", "index": ALL}, "value"),
    Input("new-budget-filter-period", "value"),
    prevent_initial_call=False,
)
def recalculate_budget_totals(exp_previous, rev_previous, exp_amounts, exp_qty, exp_unit, exp_categories, exp_phasing,
                              rev_amounts, rev_qty, rev_unit, rev_categories, rev_phasing,
                              selected_period):
    def build_lines(amounts, quantities, unit_costs, categories, phasings, kind):
        lines = []
        for i, amount in enumerate(amounts or []):
            qty = (quantities or [])[i] if i < len(quantities or []) else 1
            unit = (unit_costs or [])[i] if i < len(unit_costs or []) else None
            explicit = float(amount) if amount not in (None, "") else None
            calculated = explicit if explicit is not None else (float(qty or 0) * float(unit or 0))
            category = (categories or [])[i] if i < len(categories or []) else None
            phasing = (phasings or [])[i] if i < len(phasings or []) else "Even"
            lines.append({"kind": kind, "category": category or "(none)",
                          "amount": calculated, "phasing": phasing or "Even"})
        return lines

    expenses = build_lines(exp_amounts, exp_qty, exp_unit, exp_categories, exp_phasing, "Expense")
    revenues = build_lines(rev_amounts, rev_qty, rev_unit, rev_categories, rev_phasing, "Revenue")
    expense_total = sum(x["amount"] for x in expenses)
    revenue_total = sum(x["amount"] for x in revenues)
    expense_previous_total = sum(float(x or 0) for x in (exp_previous or []))
    revenue_previous_total = sum(float(x or 0) for x in (rev_previous or []))
    expense_delta_total = expense_total - expense_previous_total
    revenue_delta_total = revenue_total - revenue_previous_total
    net_total = revenue_total - expense_total
    net_previous_total = revenue_previous_total - expense_previous_total
    net_delta_total = net_total - net_previous_total
    money = lambda value: f"${value:,.2f}"
    staffing_categories = {"payroll"}
    fixed_categories = {"insurance", "property taxes", "management fees"}
    staffing_total = sum(line["amount"] for line in expenses if line["category"].casefold() in staffing_categories)
    fixed_total = sum(line["amount"] for line in expenses if line["category"].casefold() in fixed_categories)
    staffing_share = (staffing_total / expense_total * 100) if expense_total else 0.0
    fixed_categories_present = sum(1 for line in expenses if line["category"].casefold() in fixed_categories)

    category_totals = {}
    for line in expenses:
        category = line['category']
        bucket = category_totals.setdefault(category, {'count': 0, 'amount': 0.0})
        bucket['count'] += 1
        bucket['amount'] += line['amount']

    header_cell = {'background': '#1d4965', 'color': 'white', 'fontWeight': '700', 'fontSize': '8px', 'letterSpacing': '0.3px', 'padding': '12px 10px', 'textAlign': 'left', 'whiteSpace': 'nowrap', 'border': '0'}
    header_number = {**header_cell, 'textAlign': 'right'}
    body_cell = {'padding': '10px', 'borderBottom': '1px solid #e7edf2', 'fontSize': '9px', 'color': '#263746', 'background': 'white'}
    body_number = {**body_cell, 'textAlign': 'right', 'fontVariantNumeric': 'tabular-nums', 'whiteSpace': 'nowrap'}
    total_cell = {'padding': '11px 10px', 'fontSize': '9px', 'fontWeight': '700', 'background': '#f3f6f9', 'borderTop': '1px solid #e7edf2'}
    total_number = {**total_cell, 'textAlign': 'right', 'fontVariantNumeric': 'tabular-nums', 'whiteSpace': 'nowrap'}

    category_rows = [
        html.Tr([
            html.Td(category, style=body_cell),
            html.Td(str(values['count']), style=body_number),
            html.Td(money(values['amount']), style=body_number),
            html.Td(f"{(values['amount'] / expense_total * 100):.1f}%" if expense_total else '—', style=body_number),
        ]) for category, values in sorted(category_totals.items())
    ]
    category_rows.append(html.Tr([
        html.Th('Total expenditure', style={**total_cell, 'textAlign': 'left'}),
        html.Th(str(len(expenses)), style=total_number),
        html.Th(money(expense_total), style=total_number),
        html.Th('100%' if expenses else '—', style=total_number),
    ]))
    category_table = html.Table([
        html.Thead(html.Tr([
            html.Th('CATEGORY', style=header_cell),
            html.Th('LINES', style=header_number),
            html.Th('AMOUNT', style=header_number),
            html.Th('SHARE', style=header_number),
        ])),
        html.Tbody(category_rows),
    ], style={'width': '100%', 'fontSize': '9px', 'borderCollapse': 'separate', 'borderSpacing': '0 7px', 'tableLayout': 'auto'})

    all_months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
    period_month_indexes = {
        "Q1": [0, 1, 2], "Q2": [3, 4, 5], "Q3": [6, 7, 8], "Q4": [9, 10, 11],
        "H1": [0, 1, 2, 3, 4, 5], "H2": [6, 7, 8, 9, 10, 11],
    }.get(selected_period, list(range(12)))
    months = [all_months[i] for i in period_month_indexes]
    monthly_by_category = {}
    for line in expenses:
        values = monthly_by_category.setdefault(line['category'], [0.0] * 12)
        if line['phasing'] == 'Annual':
            values[0] += line['amount']
        else:
            share = line['amount'] / 12.0
            values[:] = [value + share for value in values]
    monthly_totals = [sum(values[i] for values in monthly_by_category.values()) for i in period_month_indexes]
    monthly_rows = []
    for category, values in sorted(monthly_by_category.items()):
        selected_values = [values[i] for i in period_month_indexes]
        monthly_rows.append(html.Tr([html.Td(category, style=body_cell)] +
            [html.Td(money(value), style=body_number) for value in selected_values] +
            [html.Td(money(sum(selected_values)), style=body_number)]))
    monthly_rows.append(html.Tr([html.Th('Total', style={**total_cell, 'textAlign': 'left'})] +
        [html.Th(money(value), style=total_number) for value in monthly_totals] +
        [html.Th(money(sum(monthly_totals)), style=total_number)]))
    monthly_table = html.Table([
        html.Thead(html.Tr([html.Th('CATEGORY', style=header_cell)] +
            [html.Th(month, style=header_number) for month in months] +
            [html.Th('TOTAL', style=header_number)])),
        html.Tbody(monthly_rows),
    ], style={'width': '100%', 'fontSize': '8px', 'borderCollapse': 'separate', 'borderSpacing': '0 7px', 'tableLayout': 'auto', 'whiteSpace': 'nowrap'})
    category_style = {"display": "block"} if (expenses or revenues) else {"display": "none"}
    monthly_style = {"display": "block"} if expenses else {"display": "none"}
    return (money(expense_total), money(revenue_total), money(net_total),
            money(expense_previous_total), money(expense_delta_total),
            money(revenue_previous_total), money(revenue_delta_total),
            money(net_previous_total), money(net_delta_total),
            category_table, monthly_table, category_style, monthly_style,
            money(expense_total), f"{len(expenses)} expense lines",
            money(revenue_total), f"{len(revenues)} revenue lines",
            money(staffing_total), f"{staffing_share:.1f}% of expenditure · Payroll",
            money(fixed_total), f"{fixed_categories_present} fixed-cost lines · Insurance, Property taxes, Management fees")


@dash_app.callback(
    Output("budget-created-message", "children"),
    Input("app-url", "search"),
)
def show_budget_created_message(search):
    from urllib.parse import parse_qs
    if "budget_created" in parse_qs((search or "").lstrip("?")):
        return dbc.Alert(
            "New budget saved successfully. Budget summary, table and KPIs have been refreshed.",
            color="success", dismissable=True, className="mb-3"
        )
    return ""


@dash_app.callback(
    Output("property-sort-state", "data"),
    Input({"type": "property-sort", "column": ALL}, "n_clicks"),
    State("property-sort-state", "data"),
    prevent_initial_call=True,
)
def update_property_sort(_clicks, current_sort):
    # Dynamic page rendering can register the pattern-matched header buttons
    # with n_clicks=0. Ignore that initial registration; sort only on a real click.
    current_sort = current_sort or {"column": "name", "direction": "asc"}
    triggered = ctx.triggered_id
    if not isinstance(triggered, dict) or not ctx.triggered:
        return current_sort
    click_value = ctx.triggered[0].get("value")
    if not isinstance(click_value, (int, float)) or click_value < 1:
        return current_sort
    column = triggered.get("column")
    direction = "desc" if current_sort.get("column") == column and current_sort.get("direction") == "asc" else "asc"
    return {"column": column, "direction": direction}


@dash_app.callback(
    Output("dashboard-current-date", "children"),
    Input("dashboard-date-refresh", "n_intervals"),
)
def update_dashboard_current_date(_n_intervals):
    current_date = datetime.now(ZoneInfo("Asia/Kolkata"))
    return "▣  " + current_date.strftime("%A, %d %B")


@dash_app.callback(
    Output("property-table-wrap", "children"),
    Output("page-summary", "children"),
    Output("property-pagination", "max_value"),
    Output("property-pagination", "active_page"),
    Input("property-search", "value"),
    Input("selected-property-status", "data"),
    Input("property-pagination", "active_page"),
    Input("property-sort-state", "data"),
)
def update_property_table(search, selected_status, active_page, sort_state):
    # Start from the first page whenever the user changes a filter or sort order.
    if ctx.triggered_id in ("property-search", "selected-property-status", "property-sort-state"):
        active_page = 1
    try:
        rows = get_properties(fiscal_year=int(os.environ.get("BUDGET_FISCAL_YEAR", "2026")))
    except Exception as exc:
        error = html.Div(
            ["Unable to load properties from Unity Catalog. Check Databricks App configuration and table permissions. ",
             html.Code(str(exc))],
            style={"padding": "20px", "color": "#a9322b", "background": "#fff0ef", "borderRadius": "8px"}
        )
        return error, "Database connection error", 1, 1

    if selected_status and selected_status != "All":
        rows = [p for p in rows if p.get("status") == selected_status]
    if search and search.strip():
        term = search.strip().casefold()
        searchable_fields = ("name", "kind", "city", "status", "detail", "owner", "property_id")
        rows = [
            p for p in rows
            if any(term in str(p.get(field) or "").casefold() for field in searchable_fields)
        ]

    sort_state = sort_state or {"column": "name", "direction": "asc"}
    sort_column = sort_state.get("column", "name")
    sort_direction = sort_state.get("direction", "asc")
    sortable_columns = {"name": "name", "status": "status", "detail": "detail", "budgets": "budgets", "owner": "owner", "amount": "amount", "utilization": "utilization", "forecast": "forecast_year_end"}
    if sort_column in sortable_columns:
        field = sortable_columns[sort_column]
        rows.sort(
            key=lambda row: (
                row.get(field) is None,
                str(row.get(field) if row.get(field) is not None else "").casefold()
                if field == "name" else
                row.get(field) if row.get(field) is not None else ""
            ),
            reverse=(sort_direction == "desc"),
        )

    page_size = 10
    page_count = max(1, (len(rows) + page_size - 1) // page_size)
    page = min(max(active_page or 1, 1), page_count)
    start = (page - 1) * page_size
    visible = rows[start:start + page_size]
    headers = [("PROPERTY", "name"), ("CURRENT STATUS", "status"), ("DETAIL", "detail"),
               ("BUDGETS", "budgets"), ("OWNER", "owner"), ("AMOUNT", "amount"),
               ("UTILIZATION", "utilization"), ("FORECAST VS APPROVED", "forecast"), ("NEXT STEP", None)]
    table = html.Div(html.Table([
        html.Colgroup([
            html.Col(style={"width": "210px"}),  # PROPERTY
            html.Col(style={"width": "115px"}),  # CURRENT STATUS
            html.Col(style={"width": "125px"}),  # DETAIL (reduced from 190px)
            html.Col(style={"width": "90px"}),   # BUDGETS
            html.Col(style={"width": "130px"}),  # OWNER
            html.Col(style={"width": "140px"}),  # AMOUNT
            html.Col(style={"width": "130px"}),  # UTILIZATION
            html.Col(style={"width": "135px"}),  # FORECAST VS APPROVED
            html.Col(style={"width": "150px"}),  # NEXT STEP
        ]),
        html.Thead(html.Tr([
            html.Th(
                html.Button(
                    label + (" ▲" if sort_column == key and sort_direction == "asc" else " ▼" if sort_column == key else " ↕"),
                    id={"type": "property-sort", "column": key}, n_clicks=0, disabled=(key is None),
                    style={"background": "transparent", "border": "0", "color": "white",
                           "fontSize": "9px", "fontWeight": "700", "padding": "0",
                           "whiteSpace": "nowrap", "cursor": "pointer"},
                ) if key else label,
                style={"background": "#17496b", "color": "white", "fontSize": "9px",
                       "padding": "11px 9px", "whiteSpace": "nowrap", "textAlign": "center" if key == "forecast" else "left", "verticalAlign": "middle"}
            ) for label, key in headers
        ])),
        html.Tbody([property_row(p) for p in visible] if visible else [
            html.Tr(html.Td("No properties match your search.", colSpan=9,
                            style={"padding": "25px", "textAlign": "center", "color": "#718096"}))
        ]),
    ], style={"width": "100%", "borderCollapse": "separate", "borderSpacing": "0 3px",
              "minWidth": "1050px"}), style={"overflowX": "auto"})
    summary = f"Showing {start + 1 if rows else 0}–{min(start + page_size, len(rows))} of {len(rows)} properties"
    return table, summary, page_count, page



@dash_app.callback(
    Output("selected-property-status", "data"),
    Input({"type": "property-status-pill", "status": ALL}, "n_clicks"),
    State("selected-property-status", "data"),
    prevent_initial_call=True,
)
def select_property_status(_clicks, current_status):
    triggered = ctx.triggered_id
    if isinstance(triggered, dict):
        return triggered.get("status", "All")
    return current_status or "All"


@dash_app.callback(
    Output("property-status-pills", "children"),
    Input("app-url", "pathname"),
    Input("selected-property-status", "data"),
)
def render_property_status_pills(_pathname, selected_status):
    try:
        rows = get_properties(fiscal_year=int(os.environ.get("BUDGET_FISCAL_YEAR", "2026")))
        counts = {status: sum(1 for row in rows if row.get("status") == status) for status in STATUSES}
        items = [("All", len(rows), "#eaf1f8", "#315b7d")]
        items.extend([
            ("Approved", counts["Approved"], "#e7f5ec", "#247443"),
            ("In review", counts["In review"], "#e9f2fb", "#28628b"),
            ("Draft", counts["Draft"], "#eef0f3", "#596575"),
            ("Rejected", counts["Rejected"], "#fdebea", "#a9322b"),
            ("No budget", counts["No budget"], "#fff4dc", "#946516"),
        ])
        return [
            dbc.Button(
                [html.Span(str(count), style={"background": "white", "borderRadius": "50%",
                                               "padding": "2px 6px", "marginRight": "6px",
                                               "fontWeight": "800"}), label],
                id={"type": "property-status-pill", "status": label},
                color="light", outline=(selected_status != label), size="sm",
                style={"background": bg if selected_status == label else "white",
                       "border": f"1px solid {fg if selected_status == label else bg}",
                       "color": fg, "borderRadius": "18px", "fontSize": "10px",
                       "fontWeight": "700", "padding": "4px 8px", "whiteSpace": "nowrap"},
            ) for label, count, bg, fg in items
        ]
    except Exception:
        return []


@dash_app.callback(
    Output("property-csv-download", "data"),
    Input("property-csv-button", "n_clicks"),
    State("property-search", "value"),
    State("selected-property-status", "data"),
    prevent_initial_call=True,
)
def download_property_csv(_clicks, search, selected_status):
    import csv
    import io
    rows = get_properties(fiscal_year=int(os.environ.get("BUDGET_FISCAL_YEAR", "2026")))
    if selected_status and selected_status != "All":
        rows = [row for row in rows if row.get("status") == selected_status]
    if search and search.strip():
        term = search.strip().casefold()
        searchable_fields = ("name", "kind", "city", "status", "detail", "owner", "property_id")
        rows = [row for row in rows if any(
            term in str(row.get(field) or "").casefold() for field in searchable_fields
        )]
    output = io.StringIO()
    fields = ["property_id", "name", "kind", "city", "status", "detail", "budgets",
              "owner", "amount", "utilization", "forecast_year_end", "actual_amount"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return dcc.send_string(output.getvalue(), "properties.csv")


@dash_app.callback(
    Output("kpi-approved", "children"),
    Output("kpi-spent", "children"),
    Output("kpi-available", "children"),
    Output("kpi-forecast", "children"),
    Output("kpi-approvals", "children"),
    Output("kpi-alerts", "children"),
    Input("app-url", "pathname"),
)
def update_property_kpis(_pathname):
    try:
        k = get_property_kpis(int(os.environ.get("BUDGET_FISCAL_YEAR", "2026")))
        approved = k["approved_budget"]
        spent = k["actual_spend"]
        forecast = k["forecast_year_end"]
        utilization = (spent / approved * 100) if approved else 0
        return (
            metric_card("Approved budget", f"${approved / 1_000_000:,.1f}M", "Approved FY budget", "bi bi-wallet2", "#eaf2fb", "#456d91"),
            metric_card("Spent to date", f"${spent / 1_000_000:,.1f}M", f"{utilization:.1f}% of approved budget", "bi bi-calculator", "#e8f5f0", "#398b7e"),
            metric_card("Available", f"${max(approved-spent, 0) / 1_000_000:,.1f}M", "After actuals; commitments not included in current data", "bi bi-piggy-bank", "#eaf5ed", "#63976a"),
            metric_card("Forecast year-end", f"${forecast / 1_000_000:,.1f}M", f"{((forecast/approved-1)*100):+.1f}% vs approved" if approved else "No approved budget", "bi bi-graph-up-arrow", "#fff3df", "#b58b22"),
            metric_card("Awaiting approval", f"{k['pending_approvals']:,}", "Pending approval records", "bi bi-send", "#f1edfb", "#7055b7"),
            metric_card("Open alerts", f"{k['open_alerts']:,}", "Forecast above approved budget", "bi bi-bell-fill", "#fcebea", "#c44c43"),
        )
    except Exception as exc:
        message = dbc.Alert(f"Unity Catalog KPI query failed: {exc}", color="danger", className="mb-0")
        return (message, message, message, message, message, message)




security.init_app(server, extra_script_sources=dash_app.csp_hashes())


@dash_app.callback(
    Output("budget-assistant-quick-start", "style"),
    Output("budget-assistant-copy-approved", "disabled"),
    Output("budget-assistant-copy-increase", "disabled"),
    Output("budget-assistant-copy-actuals", "disabled"),
    Output("budget-assistant-property-hint", "children"),
    Output("budget-assistant-smart-checks", "children"),
    Output("budget-assistant-history-store", "data"),
    Input("new-budget-property", "value"), Input("new-budget-fiscal-year", "value"),
)
def update_property_budget_assistant(property_id, fiscal_year):
    active = {"minWidth": "0", "opacity": "1", "filter": "none", "pointerEvents": "auto"}
    inactive = {**active, "opacity": "0.42", "filter": "grayscale(1)", "pointerEvents": "none"}
    if property_id in (None, ""):
        return inactive, True, True, True, "Choose a property above to unlock these.", html.Div(
            "No line items yet. Select a property to load previous-year checks.",
            style={"background": "#e8f3fb", "color": "#285b7d", "borderRadius": "7px",
                   "padding": "9px 11px", "fontSize": "10px", "visibility": "visible", "opacity": "1"}
        ), None
    try:
        history = get_previous_property_budget_assistant(property_id, fiscal_year or 2026)
        prior, budget = history["fiscal_year"], history.get("budget")
        expenses, revenues = history.get("expenses") or [], history.get("revenues") or []
        currency = str((budget or {}).get("currency") or "USD")
        amount = float((budget or {}).get("budget_amount") or 0)
        expense_total = sum(float(row.get("amount") or 0) for row in expenses)
        revenue_total = sum(float(row.get("amount") or 0) for row in revenues)
        has_lines = bool(expenses or revenues)
        visible = {"display": "block", "visibility": "visible", "opacity": "1",
                   "color": "#18344b", "WebkitTextFillColor": "#18344b", "fontSize": "10px"}
        checks = [
            html.Div(
                f"FY{prior} approved budget: {currency} {amount:,.2f}" if budget else
                f"No approved FY{prior} budget was found for this property.",
                style={**visible, "background": "#e8f3fb", "borderRadius": "7px",
                       "padding": "9px 11px", "marginBottom": "7px"}
            ),
            html.Div(f"{len(expenses)} expense lines · {currency} {expense_total:,.2f}",
                     style={**visible, "padding": "4px 2px"}),
            html.Div(f"{len(revenues)} revenue lines · {currency} {revenue_total:,.2f}",
                     style={**visible, "padding": "4px 2px"}),
        ]
        if has_lines:
            preview = []
            for line in (expenses + revenues)[:10]:
                preview.append(html.Div(
                    f"{line.get('category') or 'Other'} · {line.get('description') or '—'} · {currency} {float(line.get('amount') or 0):,.2f}",
                    style={"fontSize": "9px", "color": "#526579", "padding": "2px 0"}
                ))
            checks.extend([
                html.Div(preview, style={"marginTop": "5px", "marginBottom": "7px"}),
                dbc.Button("Add them", id="budget-assistant-add-previous-lines", color="light",
                           outline=True, size="sm", style={"fontSize": "9px", "border": "1px solid #17496b",
                           "color": "#17496b", "fontWeight": "700", "float": "right"}),
                html.Div(style={"clear": "both"}),
            ])
        else:
            checks.append(html.Div("No previous-year line items are available to add.",
                                   style={"fontSize": "9px", "color": "#718096", "marginTop": "7px"}))
        data = {"property_id": str(property_id), "fiscal_year": int(prior),
                "expenses": expenses, "revenues": revenues}
        hint = (f"Previous approved budget · FY{prior} · {currency} {amount:,.2f}"
                if budget else f"No approved FY{prior} budget was found for this property.")
        return active, False, False, False, hint, html.Div(checks, style=visible), data
    except Exception as exc:
        return active, False, False, False, "Previous-year data could not be loaded.", dbc.Alert(
            f"Unable to load previous-year budget data: {exc}", color="warning",
            className="py-2 mt-2 mb-0", style={"fontSize": "9px"}), None

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    dash_app.run(host=host, port=port, debug=False)
