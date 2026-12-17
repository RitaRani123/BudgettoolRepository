"""New budget workspace matching the supplied budget creation references."""
import os
from dash import dcc, html, get_relative_path
import dash_bootstrap_components as dbc

PRIMARY = "#17496b"
INK = "#18344b"
MUTED = "#718096"
BORDER = "#dfe6ec"


def field(label, child, hint=None, required=False):
    return html.Div([
        html.Label([label, " *" if required else ""],
                   style={"fontSize": "10px", "fontWeight": "700", "color": "#34495e",
                          "display": "block", "marginBottom": "5px"}),
        child,
        html.Div(hint, style={"fontSize": "9px", "color": MUTED, "marginTop": "4px"}) if hint else None,
    ], style={"minWidth": "0"})


def text_input(id_, placeholder="", value=None):
    return dcc.Input(id=id_, type="text", value=value, placeholder=placeholder,
                     style={"width": "100%", "height": "34px", "border": f"1px solid {BORDER}",
                            "borderRadius": "7px", "padding": "7px 10px", "fontSize": "11px"})


def dropdown(id_, options, placeholder="— Select —", value=None):
    return dcc.Dropdown(id=id_, options=options, value=value, placeholder=placeholder,
                        clearable=False, searchable=True,
                        style={"fontSize": "11px", "minWidth": "0"})


def section(title, subtitle, children):
    return dbc.Card([
        dbc.CardHeader([
            html.Div(title, style={"fontSize": "11px", "fontWeight": "800", "color": INK}),
            html.Span(subtitle, style={"fontSize": "9px", "color": MUTED, "marginLeft": "8px"}),
        ], style={"background": "white", "padding": "10px 13px", "borderBottom": f"1px solid {BORDER}"}),
        dbc.CardBody(children, style={"padding": "12px"}),
    ], style={"border": f"1px solid {BORDER}", "borderRadius": "9px", "boxShadow": "none"})


def layout():
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    try:
        from services.property_service import get_properties
        properties = get_properties(fiscal_year=fiscal_year)
    except Exception:
        properties = []
    property_options = [
        {"label": f'{row["name"]} · {row.get("city", "")}', "value": str(row["property_id"])}
        for row in properties
    ]
    property_options.insert(0, {"label": "Central Plaza · Example property", "value": "1"})
    select_style = {"fontSize": "11px"}
    step = lambda n, name, sub: html.Div([
        html.Span(str(n), style={"background": "#e8f0f7", "color": PRIMARY, "borderRadius": "50%",
                                 "width": "22px", "height": "22px", "display": "inline-flex",
                                 "alignItems": "center", "justifyContent": "center", "fontWeight": "800",
                                 "marginRight": "7px"}),
        html.Span([html.B(name), html.Div(sub, style={"fontSize": "8px", "color": MUTED})]),
    ], style={"display": "flex", "alignItems": "center", "padding": "7px 11px",
              "border": f"1px solid {BORDER}", "borderRadius": "20px", "background": "white",
              "fontSize": "10px", "minWidth": "120px"})
    card_style = {"border": f"1px solid {BORDER}", "borderRadius": "9px", "background": "white"}
    return html.Div([
        # Header and workflow navigation
        html.Div([
            html.Div([
                dcc.Link("‹ All budgets", href=get_relative_path("/"),
                         style={"fontSize": "10px", "color": "#536a7e", "textDecoration": "none",
                                "border": f"1px solid {BORDER}", "borderRadius": "18px", "padding": "5px 10px"}),
                html.Span("BUD-PRP-26-065", style={"fontSize": "12px", "fontWeight": "800", "color": INK}),
                html.Span("v1", style={"fontSize": "9px", "color": MUTED}),
                html.Span("✦ Not saved yet", style={"fontSize": "9px", "color": "#9a7624"}),
            ], style={"display": "flex", "alignItems": "center", "gap": "10px"}),
            html.Div([
                dbc.Button("Tools", color="light", outline=True, size="sm", style={"fontSize": "9px"}),
                dcc.Link("Cancel", href=get_relative_path("/"),
                         style={"fontSize": "10px", "color": "#4d6071", "padding": "7px 12px",
                                "border": f"1px solid {BORDER}", "borderRadius": "6px", "textDecoration": "none"}),
                dbc.Button("Save draft", color="light", outline=True, size="sm", style={"fontSize": "9px"}),
                dbc.Button("➤ Save & submit", id="save-new-budget", color="primary", size="sm",
                           style={"fontSize": "9px", "background": PRIMARY}),
            ], style={"display": "flex", "alignItems": "center", "gap": "7px"}),
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
                  "padding": "10px 14px", "background": "white", "borderBottom": f"1px solid {BORDER}",
                  "flexWrap": "wrap", "gap": "8px"}),
        html.Div([
            step(1, "Details", "2/5 required"),
            step(2, "Assumptions", "Empty"),
            step(3, "Line items", "0 with amounts"),
            step(4, "Review", "All clear"),
            html.Div("0%", style={"marginLeft": "auto", "background": "#e9edf1", "color": MUTED,
                                  "borderRadius": "20px", "padding": "6px 25px", "fontSize": "9px"}),
        ], style={"display": "flex", "alignItems": "center", "gap": "7px", "padding": "10px 14px",
                  "background": "#f7f9fb", "flexWrap": "wrap"}),
        html.Div([
            html.Div([
                html.Div([
                    html.B("Budget details", style={"fontSize": "11px", "color": INK}),
                    html.Span(f" FY{fiscal_year} · Property", style={"fontSize": "9px", "color": MUTED}),
                    dbc.Button("⌃ Hide details", color="light", outline=True, size="sm",
                               style={"fontSize": "9px", "marginLeft": "auto"}),
                ], style={"display": "flex", "alignItems": "center", "padding": "11px 14px",
                          "borderBottom": f"1px solid {BORDER}"}),
                html.Div([
                    html.Div([
                        section("▤  Essentials", "what this budget covers", [
                            field("Budget name", text_input("new-budget-name", "e.g. Central Plaza – FY2026 operating budget"), required=True),
                            html.Div([
                                field("Property", dropdown("new-budget-property", property_options, "— Select property —"), "Default for all lines; change per line for multi-property budgets.", True),
                                field("Property / Function", dropdown("new-budget-function", [
                                    {"label": "Property operations", "value": "Property operations"},
                                    {"label": "Maintenance", "value": "Maintenance"},
                                    {"label": "Administration", "value": "Administration"},
                                    {"label": "Capital improvements", "value": "Capital improvements"},
                                ], "— Select property / function —"), required=True),
                            ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px", "marginTop": "10px"}),
                            html.Div([
                                field("Scenario", dropdown("new-budget-scenario", [
                                    {"label": "Base", "value": "Base"}, {"label": "Upside", "value": "Upside"},
                                    {"label": "Downside", "value": "Downside"},
                                ], value="Base"), "Only Base counts as official.", True),
                                field("Budget period", dropdown("new-budget-period", [
                                    {"label": "Annual", "value": "Annual"}, {"label": "Quarterly", "value": "Quarterly"},
                                    {"label": "Monthly", "value": "Monthly"},
                                ], value="Annual"), required=True),
                            ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px", "marginTop": "10px"}),
                            dcc.Input(id="new-budget-fiscal-year", type="number", min=2000, max=2100,
                                      value=fiscal_year, style={"display": "none"}),
                        ]),
                    ], style={"minWidth": "0"}),
                    html.Div([
                        section("♧  Context", "from your data", [
                            html.Div("▧", style={"fontSize": "25px", "color": "#b3c4d2", "textAlign": "center", "marginTop": "24px"}),
                            html.Div("Pick a property to see its size, last year's budget and any other budgets already open for it.",
                                     style={"fontSize": "9px", "color": MUTED, "textAlign": "center", "padding": "4px 12px 22px"}),
                        ]),
                    ], style={"minWidth": "0"}),
                ], style={"display": "grid", "gridTemplateColumns": "minmax(0, 2fr) minmax(260px, 1fr)",
                          "gap": "14px", "padding": "12px 14px"}),
                html.Div([
                    dcc.Tabs(id="new-budget-detail-tabs", value="ownership", children=[
                        dcc.Tab(label="♙  Ownership  0/3", value="ownership", children=html.Div([
                            field("Cost Center (default)", dropdown("new-budget-cost-center", [
                                {"label": "Property Operations", "value": "Property Operations"},
                                {"label": "Corporate", "value": "Corporate"},
                                {"label": "Maintenance", "value": "Maintenance"},
                            ])),
                            field("Budget owner", text_input("new-budget-owner", "Enter budget owner"), required=True),
                            field("Tier (consolidated entity)", dropdown("new-budget-tier", [
                                {"label": "Tier 1", "value": "Tier 1"}, {"label": "Tier 2", "value": "Tier 2"},
                            ]), "Only for tiered properties."),
                        ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr 1fr", "gap": "12px", "padding": "12px"})),
                        dcc.Tab(label="⚙  Property details  0/3", value="property", children=html.Div([
                            field("Fiscal year", html.Div(f"FY{fiscal_year}", style={"fontSize": "11px", "padding": "8px"})),
                            field("Currency", dropdown("new-budget-currency", [{"label": "USD — US Dollar", "value": "USD"}], value="USD")),
                            field("Department", dropdown("new-budget-department", [
                                {"label": "Operations", "value": "Operations"}, {"label": "Finance", "value": "Finance"},
                            ])),
                        ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr 1fr", "gap": "12px", "padding": "12px"})),
                        dcc.Tab(label="▤  Assumptions & notes  0/2", value="notes", children=html.Div([
                            field("Budget assumptions", dcc.Textarea(id="new-budget-assumptions", placeholder="Describe key assumptions…",
                                  style={"width": "100%", "minHeight": "65px", "fontSize": "11px", "border": f"1px solid {BORDER}", "borderRadius": "7px"})),
                            field("Notes", dcc.Textarea(id="new-budget-notes", placeholder="Add notes for reviewers…",
                                  style={"width": "100%", "minHeight": "65px", "fontSize": "11px", "border": f"1px solid {BORDER}", "borderRadius": "7px"})),
                        ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px", "padding": "12px"})),
                    ]),
                ], style={"margin": "0 14px 14px", **card_style}),
            ], style={**card_style, "marginBottom": "12px"}),
            # Budget assistant and quick-start panel
            html.Div([
                html.Div([
                    html.Div("♧  Budget assistant", style={"fontSize": "11px", "fontWeight": "800", "color": INK}),
                    html.Div("Quick start, suggestions and checks · rule-based, runs in your browser (no AI service)",
                             style={"fontSize": "9px", "color": MUTED}),
                ], style={"padding": "10px 12px", "borderBottom": f"1px solid {BORDER}"}),
                html.Div([
                    html.Div([
                        html.Div("QUICK START", style={"fontSize": "9px", "fontWeight": "800", "color": MUTED, "marginBottom": "7px"}),
                        dbc.Button("▧  Copy FY2025 approved budget", color="light", outline=True, disabled=True,
                                   className="w-100 text-start mb-1", style={"fontSize": "9px"}),
                        dbc.Button("↗  Copy FY2025 + 4% increase", color="light", outline=True, disabled=True,
                                   className="w-100 text-start mb-1", style={"fontSize": "9px"}),
                        dbc.Button("▤  FY2025 actuals + 4%", color="light", outline=True, disabled=True,
                                   className="w-100 text-start", style={"fontSize": "9px"}),
                        html.Div("Choose a property / function above to unlock these.", style={"fontSize": "8px", "color": MUTED, "marginTop": "5px"}),
                    ], style={"minWidth": "0"}),
                    html.Div([
                        html.Div("SMART CHECKS  ✓", style={"fontSize": "9px", "fontWeight": "800", "color": "#39815a"}),
                        dbc.Alert("No line items yet. Use Quick start to fill from last year, or add lines yourself.",
                                  color="info", className="py-2 mt-2 mb-0", style={"fontSize": "9px"}),
                    ], style={"minWidth": "0"}),
                ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "14px", "padding": "12px"}),
            ], style={**card_style, "marginBottom": "12px"}),
            # Summary strip — each KPI is a distinct cell, matching the supplied reference.
            html.Div([
                html.Div([
                    html.Div(label, style={"fontSize": "8px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".25px"}),
                    html.Div(value, style={"fontSize": "15px", "fontWeight": "800", "color": INK, "marginTop": "3px"}),
                    html.Div(note, style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
                ], style={"background": "white", "padding": "9px 11px", "minWidth": "0"})
                for label, value, note in [
                    ("PROPOSED EXPENDITURE", "$0", "0 expense lines"),
                    ("VS PREVIOUS APPROVED", "—", "No matching prior-year lines"),
                    ("REVENUE PLANNED", "$0", "No revenue lines"),
                    ("STAFFING COST", "$0", "0% of expenditure"),
                    ("FIXED COST", "$0", "Variable $0 · one-time $0"),
                ]
            ], style={"display": "grid", "gridTemplateColumns": "repeat(5, minmax(130px, 1fr))",
                      "gap": "1px", "background": BORDER, "border": f"1px solid {BORDER}",
                      "borderRadius": "8px", "overflowX": "auto", "marginBottom": "12px"}),
            # Line items
            html.Div([
                html.Div([
                    html.Div([
                        html.Div("Line items", style={"fontSize": "11px", "fontWeight": "800", "color": INK}),
                        html.Div("Quantity × unit cost or a direct amount · phased monthly · prior-year comparison by line",
                                 style={"fontSize": "9px", "color": MUTED}),
                    ]),
                    html.Div([
                        dbc.Button("▥ All columns", color="light", outline=True, size="sm", style={"fontSize": "8px"}),
                        dbc.Button("↗ Auto-populate proposed budget", color="light", outline=True, size="sm", style={"fontSize": "8px"}),
                        dbc.Button("▤ Balance assessments", color="light", outline=True, size="sm", style={"fontSize": "8px"}),
                    ], style={"display": "flex", "gap": "5px", "flexWrap": "wrap"}),
                ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
                          "padding": "10px 12px", "gap": "8px", "flexWrap": "wrap"}),
                html.Div([
                    html.Table([
                        html.Thead(html.Tr([html.Th(x) for x in ["CATEGORY", "DESCRIPTION", "QTY", "UNIT COST", "AMOUNT", "PHASING", "PREV. ACTUAL", "PROPOSED Δ"]],
                            style={"background": PRIMARY, "color": "white"})),
                        html.Tbody([
                            html.Tr([html.Td([
                                html.B("▱  EXPENSES", style={"fontSize": "9px"}),
                                dbc.Button("+ Add expense line", id="add-expense-line", color="light", outline=True, size="sm",
                                           style={"fontSize": "8px", "marginLeft": "8px"}),
                            ], colSpan=8, style={"background": "#eaf1f8", "padding": "7px"})]),
                            html.Tr([
                                html.Td(dropdown("new-budget-expense-category", [
                                    {"label": "Repairs & maintenance", "value": "Repairs & maintenance"},
                                    {"label": "Utilities", "value": "Utilities"},
                                    {"label": "Insurance", "value": "Insurance"},
                                    {"label": "Property taxes", "value": "Property taxes"},
                                ], "Select category")),
                                html.Td(text_input("new-budget-expense-description", "Description")),
                                html.Td(dcc.Input(id="new-budget-qty", type="number", min=0, value=1, style={"width": "55px", "fontSize": "10px"})),
                                html.Td(dcc.Input(id="new-budget-unit-cost", type="number", min=0, step=0.01, placeholder="0.00", style={"width": "85px", "fontSize": "10px"})),
                                html.Td(dcc.Input(id="new-budget-amount", type="number", min=0.01, step=0.01, placeholder="0.00", style={"width": "85px", "fontSize": "10px"})),
                                html.Td(dropdown("new-budget-phasing", [{"label": "Monthly", "value": "Monthly"}, {"label": "Quarterly", "value": "Quarterly"}, {"label": "Annual", "value": "Annual"}], "Phasing")),
                                html.Td("—"), html.Td("—"),
                            ], style={"background": "white"}),
                            html.Tr([html.Td("No additional expense lines yet.", colSpan=8,
                                             style={"textAlign": "center", "fontSize": "9px", "color": MUTED, "padding": "9px"})]),
                            html.Tr([html.Td([html.B("TOTAL EXPENSES", style={"fontSize": "9px"}), html.Span("$0", style={"float": "right", "fontWeight": "700"})],
                                             colSpan=8, style={"background": "#f3f6f9", "padding": "8px"})]),
                            html.Tr([html.Td([html.B("▧  REVENUE", style={"fontSize": "9px"}),
                                             dbc.Button("+ Add revenue line", id="add-revenue-line", color="light", outline=True, size="sm",
                                                        style={"fontSize": "8px", "marginLeft": "8px"})],
                                             colSpan=8, style={"background": "#f8fafb", "padding": "7px"})]),
                            html.Tr([html.Td("No revenue lines yet.", colSpan=8,
                                             style={"textAlign": "center", "fontSize": "9px", "color": MUTED, "padding": "9px"})]),
                            html.Tr([html.Td([html.B("TOTAL REVENUE", style={"fontSize": "9px"}), html.Span("$0", style={"float": "right", "fontWeight": "700"})],
                                             colSpan=8, style={"background": "#f3f6f9", "padding": "8px"})]),
                            html.Tr([html.Td([html.B("NET (REVENUE − EXPENSES)", style={"fontSize": "9px"}), html.Span("$0", style={"float": "right", "fontWeight": "800", "color": "#39815a"})],
                                             colSpan=8, style={"padding": "8px"})]),
                        ]),
                    ], style={"width": "100%", "borderCollapse": "collapse", "fontSize": "9px"}),
                ], style={"overflowX": "auto"}),
            ], style={**card_style, "padding": "0"}),
            html.Div(id="new-budget-message"),
            dcc.Input(id="new-budget-owner-fallback", type="text", value="", style={"display": "none"}),
            html.Div([
                dcc.Link("Cancel", href=get_relative_path("/"),
                         style={"fontSize": "10px", "color": "#526579", "textDecoration": "none",
                                "padding": "8px 14px", "border": f"1px solid {BORDER}", "borderRadius": "6px"}),
                dbc.Button("Save draft", color="light", outline=True, size="sm", style={"fontSize": "9px"}),
                dbc.Button("Save & submit", id="save-new-budget-bottom", color="primary", size="sm",
                           style={"fontSize": "9px", "background": PRIMARY}),
            ], style={"display": "flex", "justifyContent": "flex-end", "gap": "8px", "padding": "12px 0"}),
        ], style={"padding": "12px 14px", "maxWidth": "1600px", "margin": "0 auto"}),
    ], style={"background": "#f4f7fa", "minHeight": "100vh", "fontFamily": "Arial, sans-serif",
              "color": INK})
