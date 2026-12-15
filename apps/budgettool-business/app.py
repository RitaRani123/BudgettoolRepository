"""Budget Intelligence - synthetic property budget dashboard."""
# Install diagnostics before importing application/framework modules.
import os as _diag_os
import sys as _diag_sys

_diag_dir = _diag_os.path.dirname(_diag_os.path.abspath(__file__))
if _diag_dir not in _diag_sys.path:
    _diag_sys.path.insert(0, _diag_dir)

import app_diagnostics  # noqa: E402
app_diagnostics.install_diagnostics()

import os
from dash import Dash, Input, Output, dcc, html, get_relative_path, strip_relative_path
import dash_bootstrap_components as dbc

import security

dash_app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
server = dash_app.server

# Demo-only synthetic data. Replace with Databricks/Unity Catalog data later.
PROPERTY_NAMES = [
    ("Aspen Meadows", "Residential", "Atlanta, GA"),
    ("Atlas Commerce Tower", "Office", "Fort Myers, FL"),
    ("Bayside Towers", "Residential", "St. Petersburg, FL"),
    ("Beacon Professional Center", "Office", "Sarasota, FL"),
    ("Birchwood Commons", "Residential", "Clearwater, FL"),
    ("Bridgeway Outlets", "Retail", "Sarasota, FL"),
    ("Brookside Cottages", "Residential", "Naples, FL"),
    ("Capital Square Offices", "Office", "St. Petersburg, FL"),
    ("Cedar Heights", "Residential", "Naples, FL"),
    ("Central Plaza Office Tower", "Office", "Miami, FL"),
    ("Cobblestone Retail Row", "Retail", "Raleigh, NC"),
    ("Crescent Tech Hub", "Office", "Boca Raton, FL"),
    ("Crossroads Market", "Retail", "Atlanta, GA"),
    ("Cypress Landing", "Residential", "Clearwater, FL"),
    ("Eastgate Shopping Center", "Retail", "Savannah, GA"),
    ("Evergreen Residences", "Residential", "Orlando, FL"),
    ("Fairview Business Park", "Office", "Tampa, FL"),
    ("Gulfview Apartments", "Residential", "Tampa, FL"),
    ("Harbor Point Mall", "Retail", "Jacksonville, FL"),
    ("Innovation Square", "Office", "Austin, TX"),
    ("Lakewood Estates", "Residential", "Orlando, FL"),
    ("Magnolia Corporate Center", "Office", "Atlanta, GA"),
    ("Market Street Shops", "Retail", "Miami, FL"),
    ("Oak Ridge Apartments", "Residential", "Charlotte, NC"),
    ("Parkside Plaza", "Office", "Raleigh, NC"),
    ("Pinecrest Village", "Residential", "Tampa, FL"),
    ("Riverwalk Center", "Retail", "Jacksonville, FL"),
    ("Seaside Office Campus", "Office", "Clearwater, FL"),
    ("Silverleaf Community", "Residential", "Savannah, GA"),
    ("Southpoint Galleria", "Retail", "Orlando, FL"),
    ("Springfield Commons", "Residential", "Austin, TX"),
    ("Summit Financial Plaza", "Office", "Charlotte, NC"),
    ("The Oaks at Midtown", "Residential", "Atlanta, GA"),
    ("Town Center West", "Retail", "Tampa, FL"),
    ("Trinity Medical Offices", "Office", "Miami, FL"),
    ("University Park Homes", "Residential", "Raleigh, NC"),
    ("Valley View Center", "Retail", "Austin, TX"),
    ("Waterfront Residences", "Residential", "Jacksonville, FL"),
    ("Westlake Business Center", "Office", "Orlando, FL"),
    ("Willow Creek Shops", "Retail", "Savannah, GA"),
    ("Windermere Apartments", "Residential", "Tampa, FL"),
    ("Woodland Corporate Park", "Office", "Atlanta, GA"),
    ("Bay Colony Retail", "Retail", "Naples, FL"),
    ("Blue Heron Residences", "Residential", "Miami, FL"),
    ("Canyon Point Offices", "Office", "Austin, TX"),
    ("Discovery Commerce Park", "Office", "Charlotte, NC"),
    ("Garden District Shops", "Retail", "New Orleans, LA"),
    ("Lakeshore Living", "Residential", "Orlando, FL"),
    ("Marina Bay Center", "Retail", "Jacksonville, FL"),
    ("Northstar Office Plaza", "Office", "Raleigh, NC"),
]
OWNERS = ["Priya Nair", "Marcus Chen", "Daniel Okafor", "Liam Haddad"]
STATUSES = ["Approved", "In review", "Draft", "Rejected", "No budget"]
DETAILS = {
    "Approved": "Approved 136 days ago by Demo AR Specialist",
    "In review": "Waiting on Controller · 4 days",
    "Draft": "Last edited 6 days ago",
    "Rejected": '"Missing occupancy assumptions; resubmit with updated drivers."',
    "No budget": "No FY2026 budget yet",
}
AMOUNTS = [337269, 91800, 53800, 237155, 184600, 125400, 231800, 3285400, 67200, 1256527]

PROPERTIES = []
for i, (name, kind, city) in enumerate(PROPERTY_NAMES):
    status = STATUSES[[0, 4, 1, 2, 0, 4, 3, 4, 4, 0, 1, 3, 3, 2, 0][i % 15]]
    amount = AMOUNTS[i % len(AMOUNTS)] if status != "No budget" else 0
    utilization = [75.6, 77.5, 68.2, 0, 77.1, 0, 0, 0, 0, 76.1][i % 10]
    PROPERTIES.append({
        "name": name, "kind": kind, "city": city, "status": status,
        "detail": DETAILS[status], "budgets": 1 if amount else 0,
        "owner": OWNERS[i % len(OWNERS)] if amount else "—",
        "amount": amount, "utilization": utilization if amount else None,
    })

NAV_STYLE = {"color": "#dce8f4", "fontSize": "13px", "fontWeight": "600",
             "padding": "8px 12px", "whiteSpace": "nowrap"}
CARD_STYLE = {"border": "1px solid #e2e8ef", "borderRadius": "12px",
              "boxShadow": "0 2px 7px rgba(20,45,70,.05)", "height": "100%"}
MUTED = {"color": "#718096", "fontSize": "11px"}
PRIMARY = "#17496b"

def metric_card(label, value, note, symbol, tint):
    return dbc.Card(dbc.CardBody([
        html.Div([
            html.Div([
                html.Div(label.upper(), style={"fontSize": "10px", "fontWeight": "700", "color": "#68788a"}),
                html.Div(value, style={"fontSize": "24px", "fontWeight": "750", "color": "#18344b", "lineHeight": "1.25"}),
                html.Div(note, style={"fontSize": "10px", "color": "#788696"}),
            ]),
            html.Div(symbol, style={"background": tint, "color": PRIMARY, "borderRadius": "10px",
                                    "padding": "9px 11px", "fontSize": "18px"}),
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"}),
    ], style={"padding": "12px 14px"}), style=CARD_STYLE)

def status_badge(status):
    palette = {
        "Approved": ("#e5f4e9", "#247443", "●"),
        "In review": ("#e8f2fb", "#28628b", "⌛"),
        "Draft": ("#eef0f3", "#596575", "✎"),
        "Rejected": ("#fde9e7", "#a9322b", "●"),
        "No budget": ("#fff4dc", "#946516", "○"),
    }
    bg, fg, mark = palette[status]
    return html.Span(f"{mark} {status}", style={"background": bg, "color": fg, "borderRadius": "20px",
                      "padding": "4px 8px", "fontSize": "10px", "fontWeight": "700", "whiteSpace": "nowrap"})

def property_row(p):
    if p["status"] == "No budget":
        action = dbc.Button("＋ Create budget", size="sm", outline=True, color="warning")
    elif p["status"] == "In review":
        action = dbc.Button("✓ Review & approve", size="sm", color="primary")
    elif p["status"] == "Rejected":
        action = dbc.Button("✎ Edit & resubmit", size="sm", outline=True, color="danger")
    elif p["status"] == "Draft":
        action = dbc.Button("↗ Continue draft", size="sm", outline=True, color="primary")
    else:
        action = dbc.Button("↗ Open", size="sm", outline=True, color="secondary")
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
                    html.Div([html.Div(p["name"], style={"fontWeight": "700", "fontSize": "11px"}),
                              html.Div(f'{p["kind"]} · {p["city"]}', style=MUTED)])],
                    style={"display": "flex", "alignItems": "center", "minWidth": "180px"})),
        html.Td(status_badge(p["status"])),
        html.Td(p["detail"], style={"fontSize": "10px", "color": "#667586", "minWidth": "190px"}),
        html.Td(str(p["budgets"]) if p["budgets"] else "—", style={"textAlign": "center"}),
        html.Td(p["owner"], style={"fontSize": "10px", "whiteSpace": "nowrap"}),
        html.Td(amount),
        html.Td(utilization),
        html.Td("—", style={"color": "#8794a2"}),
        html.Td(action, style={"textAlign": "right"}),
    ]
    return html.Tr(cells, style={"borderBottom": "1px solid #e8edf1", "height": "54px"})

property_layout = html.Div([
    # Top application navigation
    html.Div([
        html.Div([html.Span("▣", style={"fontSize": "25px", "marginRight": "9px", "color": "#8cc5e9"}),
                  html.Div([html.Div("Budget Intelligence", style={"fontSize": "14px", "fontWeight": "800"}),
                            html.Div("Property edition", style={"fontSize": "9px", "opacity": ".75"})])],
                 style={"display": "flex", "alignItems": "center", "minWidth": "230px"}),
        html.Div([html.Span(x, style=NAV_STYLE) for x in ["◉  Dashboard ⌄", "▤  Plan ⌄", "◩  Analyze ⌄", "◇  Control  15", "⌕  Jump to…   Ctrl K"]],
                 style={"display": "flex", "alignItems": "center", "justifyContent": "center", "flex": "1", "overflow": "hidden"}),
        dcc.Link("▦  Executive Summary", href=get_relative_path("/executive-summary"), style={**NAV_STYLE, "textDecoration": "none", "background": "#244e6d", "borderRadius": "8px"}),
        html.Div("↔     🔔  34     ◉  Demo Administrator", style={"fontSize": "11px", "fontWeight": "600", "whiteSpace": "nowrap"}),
    ], style={"height": "54px", "background": "#102f4b", "color": "white", "display": "flex",
              "alignItems": "center", "padding": "0 20px", "gap": "15px"}),
    html.Div([
        # Welcome banner
        html.Div([
            html.Div("▣  Tuesday, 15 December", style={"fontSize": "10px", "color": "#526d83",
                     "background": "#fff", "borderRadius": "15px", "padding": "5px 9px", "display": "inline-block"}),
            html.H4("Good afternoon, Demo!", style={"fontWeight": "800", "margin": "8px 0 3px", "color": "#173c59"}),
            html.Div("Welcome to Cornerstone Property Group · Property Budget Intelligence. Here is your FY2026",
                     style={"fontSize": "11px", "color": "#526579"}),
            html.Div("workspace: every property and where its budget stands.", style={"fontSize": "11px", "color": "#526579"}),
            html.Div([
                dbc.Button("+ New budget", color="primary", size="sm", className="me-2"),
                dbc.Button("▱ Open existing", color="light", size="sm", className="me-2"),
                dbc.Button("◈ Submitted  11", color="light", size="sm", className="me-2"),
                dbc.Button("↻ Rollover", color="light", size="sm", className="me-2"),
                dbc.Button("⌁ Forecast", color="light", size="sm", className="me-2"),
                dbc.Button("▥ Variances", color="light", size="sm"),
            ], style={"marginTop": "12px"}),
        ], style={"background": "linear-gradient(105deg,#f5f9fd,#edf5f2)", "border": "1px solid #dce7ed",
                  "borderRadius": "14px", "padding": "16px 20px", "marginBottom": "12px"}),
        # Summary KPI cards
        dbc.Row([
            dbc.Col(metric_card("Approved budget", "$19.2M", "128 budget lines", "▣", "#eaf2fb"), xs=6, md=2),
            dbc.Col(metric_card("Spent to date", "$14.9M", "77.4% of budget · 9/12 months", "▤", "#e8f5f0"), xs=6, md=2),
            dbc.Col(metric_card("Available", "$4M", "After actuals and commitments", "♧", "#eaf5ed"), xs=6, md=2),
            dbc.Col(metric_card("Forecast year-end", "$19.7M", "▲ +2.5% vs approved", "⌁", "#fff3df"), xs=6, md=2),
            dbc.Col(metric_card("Awaiting approval", "10", "In the approval queue", "♧", "#f1edfb"), xs=6, md=2),
            dbc.Col(metric_card("Open alerts", "7", "Review and act", "♟", "#fcebea"), xs=6, md=2),
        ], className="g-2 mb-3"),
        # Properties table and controls
        html.Div([
            html.Div([html.Div("prop", style={"fontWeight": "750", "fontSize": "13px"}),
                      html.Div("One row per property, showing its most advanced budget · FY2026 · Budget Planning lists every budget, so its counts can be higher",
                               style={"fontSize": "10px", "color": "#778493"})],
                     style={"padding": "13px 16px", "borderBottom": "1px solid #e3e9ee"}),
            html.Div([
                dbc.Row([
                    dbc.Col(dcc.Input(id="property-search", type="search", placeholder="⌕  Search…",
                                      debounce=True, style={"width": "100%", "maxWidth": "220px", "fontSize": "11px",
                                                            "border": "1px solid #d6dfe7", "borderRadius": "7px", "padding": "7px 9px"}), width="auto"),
                    dbc.Col(dcc.Dropdown(id="status-filter", options=[{"label": s, "value": s} for s in STATUSES],
                                         placeholder="All statuses", clearable=True,
                                         style={"width": "150px", "fontSize": "11px"}), width="auto"),
                    dbc.Col(html.Div(id="filter-count", style={"fontSize": "10px", "color": "#718096", "paddingTop": "9px"}), width=True),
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
        html.Div("DEMO ENVIRONMENT · All property names, budgets and figures shown are synthetic sample data.",
                 style={"fontSize": "9px", "color": "#8a96a2", "textAlign": "center", "padding": "14px"}),
    ], style={"padding": "14px 18px", "maxWidth": "1600px", "margin": "0 auto"}),
], style={"background": "#f3f6f9", "minHeight": "100vh", "fontFamily": "Arial, sans-serif"})


# Keep the original property dashboard as-is and route the new page separately.
dash_app.layout = html.Div([
    dcc.Location(id="app-url", refresh=False),
    html.Div(id="app-page-content"),
])

@dash_app.callback(
    Output("app-page-content", "children"),
    Input("app-url", "pathname"),
)
def display_app_page(pathname):
    normalized_path = (pathname or "").split("?", 1)[0].rstrip("/")
    if normalized_path == "/executive-summary" or normalized_path.endswith("/executive-summary") or normalized_path == "executive-summary":
        from executive_summary import layout as executive_summary_layout
        return executive_summary_layout()
    return property_layout


@dash_app.callback(
    Output("property-table-wrap", "children"),
    Output("page-summary", "children"),
    Output("filter-count", "children"),
    Output("property-pagination", "max_value"),
    Output("property-pagination", "active_page"),
    Input("property-search", "value"),
    Input("status-filter", "value"),
    Input("property-pagination", "active_page"),
)
def update_property_table(search, selected_status, active_page):
    rows = PROPERTIES
    if selected_status:
        rows = [p for p in rows if p["status"] == selected_status]
    if search:
        term = search.strip().lower()
        rows = [p for p in rows if term in " ".join(str(v) for v in p.values()).lower()]
    page_size = 10
    page_count = max(1, (len(rows) + page_size - 1) // page_size)
    page = min(max(active_page or 1, 1), page_count)
    start = (page - 1) * page_size
    visible = rows[start:start + page_size]
    headers = ["PROPERTY ▴", "CURRENT STATUS", "DETAIL", "BUDGETS", "OWNER", "AMOUNT", "UTILIZATION", "FORECAST VS APPROVED", "NEXT STEP"]
    table = html.Div(html.Table([
        html.Thead(html.Tr([html.Th(h, style={"background": "#17496b", "color": "white",
                    "fontSize": "9px", "padding": "11px 9px", "whiteSpace": "nowrap",
                    "textAlign": "left"}) for h in headers])),
        html.Tbody([property_row(p) for p in visible] if visible else [
            html.Tr(html.Td("No properties match your search.", colSpan=9,
                            style={"padding": "25px", "textAlign": "center", "color": "#718096"}))
        ]),
    ], style={"width": "100%", "borderCollapse": "separate", "borderSpacing": "0 3px",
              "minWidth": "1050px"}), style={"overflowX": "auto"})
    summary = f"Showing {start + 1 if rows else 0}–{min(start + page_size, len(rows))} of {len(rows)} properties"
    return table, summary, f"{len(rows)} properties", page_count, page

security.init_app(server, extra_script_sources=dash_app.csp_hashes())

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    dash_app.run(host=host, port=port, debug=False)
