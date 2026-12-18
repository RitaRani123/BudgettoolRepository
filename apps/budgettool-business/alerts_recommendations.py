"""Control center: product-filtered alerts and recommendations."""
from urllib.parse import unquote
from dash import dcc, html, dash_table, get_relative_path
import dash_bootstrap_components as dbc
from services.property_service import get_properties, get_property_kpis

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
        budget = float(p.get("amount") or 0)
        forecast = float(p.get("forecast_year_end") or 0)
        actual = float(p.get("actual_amount") or 0)
        delta = forecast - budget
        status = str(p.get("status") or "No budget")
        pid = p.get("property_id")
        base = {"property_id": pid, "property": p.get("name") or "—",
                "business_unit": p.get("kind") or "Property",
                "financial_impact": abs(delta) if delta else max(actual-budget, 0),
                "status": "Open"}
        if budget > 0 and delta > budget * .05:
            alerts.append({**base, "id": f"{pid}-forecast", "severity": "Critical",
                "type": "Forecast overrun", "title": f"Forecast overrun: {p.get('name')}",
                "explanation": f"Year-end forecast is {_money(forecast)}, exceeding the approved budget of {_money(budget)} by {abs(delta)/budget*100:.1f}%.",
                "action": "Open forecast"})
        elif budget > 0 and delta > 0:
            alerts.append({**base, "id": f"{pid}-variance", "severity": "Warning",
                "type": "Forecast variance", "title": f"Forecast risk under the current plan",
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


def layout(product=None):
    fiscal_year = int(__import__("os").environ.get("BUDGET_FISCAL_YEAR", "2026"))
    alerts = get_alert_records(fiscal_year, product)
    critical = sum(a["severity"] == "Critical" for a in alerts)
    warnings = sum(a["severity"] == "Warning" for a in alerts)
    impact = sum(float(a["financial_impact"] or 0) for a in alerts)
    product_label = f" · {product}" if product else ""
    header = html.Div([
        html.Div("CONTROL", style={"fontSize":"8px","fontWeight":"800","color":MUTED,"letterSpacing":".7px"}),
        html.H3("Alerts & Recommendations", style={"fontSize":"18px","fontWeight":"800","color":NAVY,"margin":"2px 0"}),
        html.Div("Risks and savings opportunities, each with its impact and a link to act.",
                 style={"fontSize":"9px","color":MUTED}),
    ], style={"marginBottom":"12px"})
    def metric(label, value, note, icon, color, tint):
        return dbc.Card(dbc.CardBody([
            html.Div(icon, style={"width":"30px","height":"30px","borderRadius":"8px",
                "display":"flex","alignItems":"center","justifyContent":"center",
                "background":tint,"color":color,"fontSize":"15px","fontWeight":"800"}),
            html.Div([html.Div(label.upper(),style={"fontSize":"7px","fontWeight":"800","color":MUTED}),
                      html.Div(value,style={"fontSize":"17px","fontWeight":"800","color":NAVY}),
                      html.Div(note,style={"fontSize":"7px","color":MUTED})],style={"flex":"1"}),
        ],style={"display":"flex","alignItems":"center","gap":"10px","padding":"9px 11px"}),
        style={**PANEL,"height":"100%","borderTop":f"3px solid {color}"})
    kpis = dbc.Row([
        dbc.Col(metric("Critical", f"{critical:,}", "Needs action now", "✖", "#c62828", "#fff0ef"),xs=6,lg=3),
        dbc.Col(metric("Warnings", f"{warnings:,}", "Monitor closely", "⚠", "#d99a36", "#fff7e8"),xs=6,lg=3),
        dbc.Col(metric("Opportunities & info", "0", "Savings, approvals, driver changes", "♧", "#3983ad", "#edf6fb"),xs=6,lg=3),
        dbc.Col(metric("Financial impact at risk", _money(impact), "Critical + warning alerts", "▣", "#2f668b", "#edf3f8"),xs=6,lg=3),
    ],className="g-2 mb-2")
    table_rows = []
    for a in alerts:
        critical_row = a["severity"] == "Critical"
        color = "#c62828" if critical_row else "#b88622"
        tint = "#fff3f2" if critical_row else "#fff9ed"
        link = dcc.Link(a["action"]+" ↗", href=get_relative_path(f"/property/{a['property_id']}"),
            style={"fontSize":"8px","fontWeight":"700","color":NAVY,"border":f"1px solid {BLUE}",
                   "borderRadius":"5px","padding":"4px 7px","textDecoration":"none","whiteSpace":"nowrap"})
        table_rows.append(html.Tr([
            html.Td([html.Div(("✖ " if critical_row else "⚠ ")+a["severity"],
                style={"fontSize":"8px","fontWeight":"800","color":color}),
                html.Div(a["type"],style={"fontSize":"7px","color":MUTED})]),
            html.Td([html.Div(a["title"],style={"fontWeight":"700","fontSize":"8px","color":"#34495e"}),
                     html.Div(a["explanation"],style={"fontSize":"7px","color":MUTED,"whiteSpace":"normal","maxWidth":"560px"})]),
            html.Td([html.Div(a["business_unit"],style={"fontSize":"8px","fontWeight":"600"}),
                     html.Div(a["property"],style={"fontSize":"7px","color":MUTED})]),
            html.Td(_money(a["financial_impact"]),style={"textAlign":"right","fontWeight":"700","fontSize":"8px"}),
            html.Td(html.Span("Open",style={"fontSize":"7px","fontWeight":"700","color":BLUE,
                "background":"#eaf3fa","borderRadius":"10px","padding":"3px 6px"})),
            html.Td([link,
                html.Button("Acknowledge", id={"type":"alert-ack","id":a["id"]}, n_clicks=0,
                    style={"fontSize":"7px","marginLeft":"4px","padding":"4px 6px","border":f"1px solid {BORDER}","borderRadius":"5px","background":"white","color":NAVY}),
                html.Button("Dismiss", id={"type":"alert-dismiss","id":a["id"]}, n_clicks=0,
                    style={"fontSize":"7px","marginLeft":"4px","padding":"4px 6px","border":f"1px solid {BORDER}","borderRadius":"5px","background":"white","color":MUTED}),
                html.Span("", id={"type":"alert-action-status","id":a["id"]},
                    style={"display":"block","fontSize":"7px","color":BLUE,"marginTop":"3px"})
            ],style={"textAlign":"right","whiteSpace":"nowrap"}),
        ],style={"background":tint if critical_row else "white","borderBottom":f"1px solid {BORDER}"}))
    table = html.Div([
        html.Div([html.Div("Alerts",style={"fontSize":"10px","fontWeight":"800","color":NAVY}),
                  html.Div(f"{len(alerts)} total · {len(alerts)} open{product_label}",style={"fontSize":"7px","color":MUTED})]),
        html.Div([
            dcc.Input(id="alerts-search", type="text", placeholder="Search alerts...",
                      style={"fontSize":"8px","padding":"6px 8px","border":f"1px solid {BORDER}","borderRadius":"6px","width":"180px"}),
            dcc.Dropdown(id="alerts-severity-filter", options=[{"label":x,"value":x} for x in ["Critical","Warning"]],
                         placeholder="Severity: All", clearable=True, style={"fontSize":"8px","width":"125px"}),
            dcc.Dropdown(id="alerts-status-filter", options=[{"label":"Open","value":"Open"},{"label":"Acknowledged","value":"Acknowledged"},{"label":"Dismissed","value":"Dismissed"}],
                         placeholder="Status: All", clearable=True, style={"fontSize":"8px","width":"125px"}),
            dcc.Dropdown(id="alerts-type-filter", options=[{"label":x,"value":x} for x in sorted({a["type"] for a in alerts})],
                         placeholder="Type: All", clearable=True, style={"fontSize":"8px","width":"150px"}),
        ],style={"display":"flex","gap":"7px","flexWrap":"wrap","marginTop":"10px","marginBottom":"9px"}),
        html.Div(id="alerts-list", children=html.Table([
            html.Thead(html.Tr([html.Th(x,style={"background":NAVY,"color":"white","fontSize":"7px","padding":"8px","textAlign":"left"}) for x in ["SEVERITY","ALERT & EXPLANATION","BUSINESS UNIT","FINANCIAL IMPACT","STATUS / ACTION"]])),
            html.Tbody(table_rows)
        ]),style={"overflowX":"auto"}),
        html.Div("Use the controls above to narrow the alerts. Acknowledge and Dismiss update the current app session.",
                 style={"fontSize":"7px","color":MUTED,"marginTop":"7px"}),
    ],style={**PANEL,"padding":"12px","marginTop":"10px"})
    return html.Div([
        dcc.Store(id="alerts-action-state", data={}),
        html.Div([
            html.Div("Budget Intelligence",style={"fontSize":"11px","fontWeight":"800","color":"white"}),
            html.Div("CONTROL  /  ALERTS & RECOMMENDATIONS",style={"fontSize":"7px","color":"#dce8f4"}),
            dcc.Link("← Executive Summary",href=get_relative_path("/executive-summary"),
                     style={"color":"white","fontSize":"8px","textDecoration":"none"}),
        ],style={"background":"#102f4b","padding":"10px 16px","display":"flex",
                 "justifyContent":"space-between","alignItems":"center"}),
        html.Div([header,kpis,table],style={"padding":"12px 14px","maxWidth":"1600px","margin":"0 auto"}),
    ],style={"background":"#f1f4f8","minHeight":"100vh","fontFamily":"Arial,sans-serif"})
