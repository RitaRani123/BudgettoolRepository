"""Control center: product-filtered alerts and recommendations."""
from urllib.parse import unquote
import os
from dash import dcc, html, get_relative_path
import dash_bootstrap_components as dbc
from services.property_service import get_properties

NAVY = "#173f5f"
BLUE = "#2f668b"
MUTED = "#718096"
BORDER = "#dfe6ec"
PANEL = {"background": "white", "border": f"1px solid {BORDER}",
         "borderRadius": "9px", "boxShadow": "0 1px 4px rgba(20,45,70,.04)"}


def _money(value):
    return f"${float(value or 0):,.0f}"


def get_alert_records(fiscal_year=2026, product=None):
    records = get_properties(fiscal_year)
    if product:
        selected = unquote(str(product)).casefold()
        records = [p for p in records
                   if str(p.get("kind") or "").casefold() == selected
                   or (selected == "property" and str(p.get("kind") or "").casefold() == "office")]
    alerts = []
    for p in records:
        budget_source = p.get("approved_amount")
        budget = float(budget_source if budget_source is not None else p.get("amount") or 0)
        forecast = float(p.get("forecast_year_end") or 0)
        actual = float(p.get("actual_amount") or 0)
        delta = forecast - budget
        status = str(p.get("status") or "No budget")
        pid = p.get("property_id")
        base = {
            "property_id": pid,
            "property": p.get("name") or "—",
            "business_unit": (
                "Property" if str(p.get("kind") or "").casefold() == "office"
                else p.get("kind") or "Property"
            ),
            "location": p.get("city") or "—",
            "financial_impact": abs(delta) if delta else max(actual - budget, 0),
            "status": "Open",
        }
        if budget > 0 and delta > budget * .05:
            alerts.append({**base, "id": f"{pid}-forecast", "severity": "Critical",
                "type": "Forecast overrun", "title": f"Forecast overrun: {p.get('name')}",
                "explanation": f"Year-end forecast of {_money(forecast)} exceeds the approved budget of {_money(budget)} by {abs(delta)/budget*100:.1f}%.",
                "action": "Open forecast"})
        elif budget > 0 and delta > 0:
            alerts.append({**base, "id": f"{pid}-variance", "severity": "Warning",
                "type": "Forecast variance", "title": "Forecast risk under the current plan",
                "explanation": f"{p.get('name')} is forecast {_money(delta)} above its approved budget.",
                "action": "Review variance"})
        if status.casefold() == "in review":
            alerts.append({**base, "id": f"{pid}-approval", "severity": "Warning",
                "type": "Pending approval", "title": f"Approval awaiting review: {p.get('name')}",
                "explanation": "This property's budget is awaiting approval review.",
                "action": "Review approval"})
        elif status.casefold() in ("rejected", "no budget"):
            alerts.append({**base, "id": f"{pid}-budget", "severity": "Warning",
                "type": "Budget status", "title": f"{p.get('name')} needs budget attention",
                "explanation": p.get("detail") or f"Current budget status: {status}.",
                "action": "Review budget"})
    return alerts


def build_alert_table(alerts, action_state=None, sort_state=None):
    action_state = action_state or {}
    # The initial page render has no user-selected sort yet; always provide a safe default.
    sort_state = sort_state or {"column": "severity", "direction": "asc"}
    col_widths = ["10%", "39%", "17%", "10%", "7%", "17%"]
    headers = [("SEVERITY", "severity"), ("ALERT & EXPLANATION", "title"), ("BUSINESS UNIT", "business_unit"), ("FINANCIAL IMPACT", "financial_impact"), ("STATUS", "status"), ("ACTIONS", None)]
    header_style = {
        "background": NAVY, "color": "white", "fontSize": "9px",
        "fontWeight": "800", "letterSpacing": ".25px", "padding": "11px 10px",
        "textAlign": "left", "whiteSpace": "nowrap", "border": "0",
    }
    rows = []
    for alert in alerts:
        state = action_state.get(str(alert["id"]), alert.get("status", "Open"))
        critical = alert["severity"] == "Critical"
        severity_color = "#c62828" if critical else "#a87516"
        severity_bg = "#fdebea" if critical else "#fff3d9"
        action_href = get_relative_path(f'/property/{alert["property_id"]}')
        action_label = alert.get("action") or "Open forecast"
        action_link = dcc.Link(
            action_label + " →", href=action_href,
            style={"display": "inline-block", "fontSize": "9px", "fontWeight": "700",
                   "color": NAVY, "border": f"1px solid {BLUE}", "borderRadius": "6px",
                   "padding": "5px 9px", "textDecoration": "none", "whiteSpace": "nowrap",
                   "background": "white"},
        )
        status_bg = "#eaf3fa" if state == "Open" else "#eef5ef"
        cells = [
            html.Td([
                html.Span(("✖ " if critical else "⚠ ") + alert["severity"],
                          style={"display": "inline-block", "fontSize": "9px", "fontWeight": "800",
                                 "color": severity_color, "background": severity_bg,
                                 "borderRadius": "12px", "padding": "4px 7px"}),
                html.Div(alert["type"], style={"fontSize": "8px", "color": MUTED, "marginTop": "4px"}),
            ], style={"padding": "10px", "verticalAlign": "middle"}),
            html.Td([
                html.Div(alert["title"], style={"fontSize": "9px", "fontWeight": "700", "color": "#263746"}),
                html.Div(alert["explanation"], style={"fontSize": "8px", "color": MUTED,
                    "whiteSpace": "normal", "lineHeight": "1.35", "marginTop": "3px"}),
            ], style={"padding": "10px", "whiteSpace": "normal", "verticalAlign": "middle"}),
            html.Td([
                html.Div(alert["business_unit"], style={"fontSize": "9px", "fontWeight": "700", "color": "#34495e"}),
                html.Div(alert["property"], style={"fontSize": "8px", "color": MUTED, "marginTop": "3px"}),
            ], style={"padding": "10px", "verticalAlign": "middle", "whiteSpace": "normal"}),
            html.Td(_money(alert["financial_impact"]), style={"padding": "10px", "fontSize": "9px",
                "fontWeight": "700", "textAlign": "right", "whiteSpace": "nowrap", "verticalAlign": "middle"}),
            html.Td(html.Span(state, style={"fontSize": "8px", "fontWeight": "700", "color": BLUE,
                "background": status_bg, "borderRadius": "12px", "padding": "4px 7px"}),
                style={"padding": "10px", "textAlign": "center", "verticalAlign": "middle"}),
            html.Td([
                html.Div([
                    action_link,
                    html.Button("Acknowledge", id={"type": "alert-ack", "id": alert["id"]}, n_clicks=0,
                        style={"fontSize": "8px", "padding": "5px 7px", "border": f"1px solid {BORDER}",
                               "borderRadius": "6px", "background": "white", "color": NAVY, "whiteSpace": "nowrap"}),
                    html.Button("Dismiss", id={"type": "alert-dismiss", "id": alert["id"]}, n_clicks=0,
                        style={"fontSize": "8px", "padding": "5px 7px", "border": f"1px solid {BORDER}",
                               "borderRadius": "6px", "background": "white", "color": MUTED, "whiteSpace": "nowrap"}),
                ], style={"display": "flex", "alignItems": "center", "justifyContent": "flex-end",
                          "gap": "5px", "flexWrap": "nowrap"}),
            ], style={"padding": "8px 9px", "verticalAlign": "middle"}),
        ]
        rows.append(html.Tr(cells, style={"background": "white", "borderBottom": f"1px solid {BORDER}",
                                         "minHeight": "54px"}))

    if not rows:
        rows = [html.Tr(html.Td("No alerts match the selected filters.", colSpan=6,
            style={"padding": "28px", "textAlign": "center", "color": MUTED, "fontSize": "10px"}))]
    return html.Table([
        html.Colgroup([html.Col(style={"width": width}) for width in col_widths]),
        html.Thead(html.Tr([
            html.Th(
                html.Button(
                    label + (" ▲" if sort_state.get("column") == key and sort_state.get("direction") == "asc"
                             else " ▼" if sort_state.get("column") == key else " ↕"),
                    id={"type": "alert-sort", "column": key}, n_clicks=0, disabled=(key is None),
                    style={"background": "transparent", "border": "0", "color": "white",
                           "fontSize": "9px", "fontWeight": "800", "padding": "0",
                           "whiteSpace": "nowrap", "cursor": "pointer"} if key else
                           {"background": "transparent", "border": "0", "color": "white",
                            "fontSize": "9px", "fontWeight": "800", "padding": "0"},
                ) if key else label,
                style=header_style
            ) for label, key in headers
        ])),
        html.Tbody(rows),
    ], style={"width": "100%", "minWidth": "1080px", "tableLayout": "fixed",
              "borderCollapse": "separate", "borderSpacing": "0", "background": "white"})


def layout(product=None):
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    alerts = get_alert_records(fiscal_year, product)
    critical = sum(a["severity"] == "Critical" for a in alerts)
    warnings = sum(a["severity"] == "Warning" for a in alerts)
    impact = sum(float(a["financial_impact"] or 0) for a in alerts)
    product_label = f" · {product}" if product else ""

    header = html.Div([
        html.Div("CONTROL", style={"fontSize": "9px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".7px"}),
        html.H3("Alerts & Recommendations", style={"fontSize": "20px", "fontWeight": "800", "color": NAVY, "margin": "2px 0"}),
        html.Div("Risks and savings opportunities, each with its impact and a link to act.",
                 style={"fontSize": "10px", "color": MUTED}),
    ], style={"marginBottom": "12px"})

    def metric(label, value, note, icon, color, tint):
        return dbc.Card(dbc.CardBody([
            html.Div(icon, style={"width": "34px", "height": "34px", "minWidth": "34px",
                "borderRadius": "9px", "display": "flex", "alignItems": "center",
                "justifyContent": "center", "background": tint, "color": color,
                "fontSize": "16px", "fontWeight": "800"}),
            html.Div([
                html.Div(label.upper(), style={"fontSize": "8px", "fontWeight": "800", "color": MUTED}),
                html.Div(value, style={"fontSize": "20px", "fontWeight": "800", "color": NAVY}),
                html.Div(note, style={"fontSize": "8px", "color": MUTED}),
            ], style={"flex": "1", "minWidth": "0"}),
        ], style={"display": "flex", "alignItems": "center", "gap": "11px", "padding": "11px 13px"}),
        style={**PANEL, "height": "100%", "borderTop": f"3px solid {color}"})

    kpis = dbc.Row([
        dbc.Col(metric("Critical", f"{critical:,}", "Needs action now", "✖", "#c62828", "#fff0ef"), xs=6, lg=3),
        dbc.Col(metric("Warnings", f"{warnings:,}", "Monitor closely", "⚠", "#d99a36", "#fff7e8"), xs=6, lg=3),
        dbc.Col(metric("Opportunities & info", "0", "Savings, approvals, driver changes", "♧", "#3983ad", "#edf6fb"), xs=6, lg=3),
        dbc.Col(metric("Financial impact at risk", _money(impact), "Critical + warning alerts", "▣", "#2f668b", "#edf3f8"), xs=6, lg=3),
    ], className="g-2 mb-2")

    table = html.Div([
        html.Div([
            html.Div("Alerts", style={"fontSize": "12px", "fontWeight": "800", "color": NAVY}),
            html.Div(f"{len(alerts)} total · {len(alerts)} open{product_label}",
                     style={"fontSize": "9px", "color": MUTED}),
        ]),
        html.Div([
            html.Div([
                dcc.Input(id="alerts-search", type="search", placeholder="Search...",
                    debounce=True, style={"fontSize": "10px", "padding": "7px 9px",
                    "border": f"1px solid {BORDER}", "borderRadius": "7px", "width": "190px", "height": "34px"}),
                dcc.Dropdown(id="alerts-severity-filter",
                    options=[{"label": x, "value": x} for x in ["Critical", "Warning"]],
                    placeholder="Severity: All", clearable=True,
                    style={"fontSize": "10px", "width": "145px"}),
                dcc.Dropdown(id="alerts-status-filter",
                    options=[{"label": x, "value": x} for x in ["Open", "Acknowledged", "Dismissed"]],
                    value="Open", clearable=True, placeholder="Status: All",
                    style={"fontSize": "10px", "width": "145px"}),
                dcc.Dropdown(id="alerts-type-filter",
                    options=(
                        [{"label": "Type: All", "value": "__all__"}]
                        + [{"label": x, "value": x} for x in sorted({a["type"] for a in alerts})]
                    ),
                    value="__all__", searchable=True, clearable=False,
                    optionHeight=34, maxHeight=260,
                    style={"fontSize": "10px", "width": "165px",
                           "backgroundColor": "white", "borderRadius": "7px"}),
            ], style={"display": "flex", "alignItems": "center", "gap": "8px", "flexWrap": "wrap"}),
            html.Div([
                html.Button([html.Span("⇩", style={"fontSize": "12px", "marginRight": "5px"}), "CSV"],
                    id="alerts-csv-button", n_clicks=0,
                    style={"fontSize": "10px", "fontWeight": "700", "padding": "7px 12px",
                           "border": f"1px solid {BORDER}", "borderRadius": "7px",
                           "background": "white", "color": NAVY, "whiteSpace": "nowrap"}),
                dcc.Download(id="alerts-csv-download"),
            ], style={"marginLeft": "auto"}),
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
                  "gap": "10px", "flexWrap": "wrap", "marginTop": "14px", "marginBottom": "10px"}),
        html.Div(id="alerts-list", children=build_alert_table(alerts[:6]),
                 style={"width": "100%", "overflowX": "auto"}),
        html.Div(id="alerts-pagination", style={"display": "flex", "justifyContent": "flex-end",
                 "alignItems": "center", "gap": "8px", "marginTop": "10px"}),
        html.Div("Filter the alert list, open the relevant budget action, or acknowledge/dismiss an alert.",
                 style={"fontSize": "8px", "color": MUTED, "marginTop": "8px"}),
    ], style={**PANEL, "padding": "14px 16px", "marginTop": "10px", "width": "100%",
              "boxSizing": "border-box"})

    return html.Div([
        dcc.Store(id="alerts-records-store", data=alerts),
        dcc.Store(id="alerts-action-state", data={}),
        dcc.Store(id="alerts-sort-state", data={"column": "severity", "direction": "asc"}),
        dcc.Store(id="alerts-page-store", data={"page": 0}),
        html.Div(id="welcome-greeting", style={"display": "none"}),
        html.Div([
            html.Div([
                html.Span("▣", style={"fontSize": "24px", "marginRight": "9px", "color": "#8cc5e9"}),
                html.Div([
                    html.Div("Budget Intelligence", style={"fontSize": "13px", "fontWeight": "800"}),
                    html.Div("Property edition", style={"fontSize": "8px", "opacity": ".75"}),
                ]),
            ], style={"display": "flex", "alignItems": "center", "minWidth": "220px"}),
            html.Div([
                dcc.Link("◉  Dashboard", href=get_relative_path("/"),
                    style={"color": "#dce8f4", "fontSize": "11px", "fontWeight": "600", "padding": "8px 10px", "textDecoration": "none", "whiteSpace": "nowrap"}),
                html.Span("▤  Plan ⌄", style={"color": "#dce8f4", "fontSize": "11px", "fontWeight": "600", "padding": "8px 10px", "whiteSpace": "nowrap"}),
                html.Span("◩  Analyze ⌄", style={"color": "#dce8f4", "fontSize": "11px", "fontWeight": "600", "padding": "8px 10px", "whiteSpace": "nowrap"}),
                html.Span("◇  Control  ●", style={"color": "#18344b", "fontSize": "11px", "fontWeight": "700", "padding": "8px 13px", "background": "white", "borderRadius": "18px", "whiteSpace": "nowrap"}),
                html.Span("⌕  Jump to…   Ctrl K", style={"color": "#dce8f4", "fontSize": "11px", "fontWeight": "600", "padding": "8px 10px", "whiteSpace": "nowrap"}),
            ], style={"display": "flex", "alignItems": "center", "justifyContent": "center", "flex": "1", "minWidth": "0", "overflow": "hidden"}),
            html.Div("◉  Workspace user", id="authenticated-user-name",
                style={"fontSize": "10px", "fontWeight": "600", "whiteSpace": "nowrap"}),
        ], style={"height": "52px", "background": "#102f4b", "color": "white", "display": "flex",
                  "alignItems": "center", "padding": "0 18px", "gap": "12px", "width": "100%",
                  "boxSizing": "border-box"}),
        html.Div([header, kpis, table], style={"padding": "14px 16px", "width": "100%",
            "maxWidth": "none", "margin": "0", "boxSizing": "border-box"}),
    ], style={"background": "#f1f4f8", "minHeight": "100vh", "width": "100%",
              "fontFamily": "Arial,sans-serif", "boxSizing": "border-box"})
