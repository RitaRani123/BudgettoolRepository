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
                     debounce=True,
                     style={"width": "100%", "height": "34px", "border": f"1px solid {BORDER}",
                            "borderRadius": "7px", "padding": "7px 10px", "fontSize": "11px"})


def dropdown(id_, options, placeholder="— Select —", value=None):
    return dcc.Dropdown(id=id_, options=options, value=value, placeholder=placeholder,
                        clearable=False, searchable=True,
                        style={"fontSize": "11px", "minWidth": "0"})


def section(title, subtitle, children):
    return dbc.Card([
        dbc.CardHeader([
            html.Div(title, style={"fontSize": "10px", "fontWeight": "800", "color": INK}),
            html.Span(subtitle, style={"fontSize": "9px", "color": MUTED, "marginLeft": "9px"}),
        ], style={"display": "flex", "alignItems": "center", "background": "white", "padding": "6px 12px", "minHeight": "30px", "borderBottom": f"1px solid {BORDER}"}),
        dbc.CardBody(children, style={"padding": "10px 12px"}),
    ], style={"border": f"1px solid {BORDER}", "borderRadius": "9px", "boxShadow": "none"})



def line_row(kind, index, source=None, scenario=None, read_only=False):
    """Render an editable or read-only budget line."""
    row_id = ({"type": "budget-assistant-scenario-row", "kind": kind, "index": index, "scenario": scenario}
              if scenario else {"type": "budget-line-row", "kind": kind, "index": index})
    source = source or {}
    categories = (
        ["Repairs & maintenance", "Utilities", "Insurance", "Property taxes",
         "Landscaping", "Cleaning", "Payroll", "Management fees", "Other"]
        if kind == "expense" else
        ["Rental income", "Parking income", "Late fees", "Other income"]
    )
    options = [{"label": item, "value": item} for item in categories]
    small = {"width": "100%", "minWidth": "70px", "fontSize": "10px"}
    return html.Tr([
        html.Td([
            str(index + 1),
            dcc.Input(id={"type": "budget-line-previous-actual", "kind": kind, "index": index},
                      type="number", value=float(source.get("previous_actual") or 0),
                      style={"display": "none"}, readOnly=True),
        ], style={"fontSize": "9px", "color": MUTED}),
        html.Td(html.Div([
            dcc.Dropdown(
                id={"type": "budget-line-gl-account", "kind": kind, "index": index},
                options=[], value=source.get("gl_account_id"),
                placeholder="GL Account", clearable=False, searchable=True,
                disabled=read_only, style={"fontSize": "10px", "minWidth": "155px", "marginBottom": "3px"}
            ),
            dcc.Dropdown(
                id={"type": "budget-line-gl-sub-account", "kind": kind, "index": index},
                options=[], value=source.get("gl_sub_account_id"),
                placeholder="GL Sub Account", clearable=False, searchable=True,
                disabled=read_only, style={"fontSize": "10px", "minWidth": "155px", "marginBottom": "3px"}
            ),
            dcc.Dropdown(
                id={"type": "budget-line-chart-account", "kind": kind, "index": index},
                options=[], value=source.get("chart_of_accounts_id"),
                placeholder="Property Chart of Accounts", clearable=False, searchable=True,
                disabled=read_only, style={"fontSize": "10px", "minWidth": "155px"}
            ),
        ], style={"minWidth": "165px"})),
        html.Td(dcc.Input(id={"type": "budget-line-description", "kind": kind, "index": index},
                          type="text", value=source.get("description") or "", placeholder="Description", debounce=True, style={**small, "minWidth": "130px"}, disabled=read_only)),
        html.Td(dcc.Input(id={"type": "budget-line-qty", "kind": kind, "index": index},
                          type="number", min=0, step=1, value=source.get("quantity") if source.get("quantity") is not None else 1, debounce=True, style={**small, "maxWidth": "65px", "textAlign": "right"}, disabled=read_only)),
        html.Td(dcc.Input(id={"type": "budget-line-unit-cost", "kind": kind, "index": index},
                          type="number", min=0, step=0.01, value=source.get("unit_cost"), placeholder="0.00", debounce=True, style={**small, "maxWidth": "85px", "textAlign": "right"}, disabled=read_only)),
        html.Td(dcc.Input(id={"type": "budget-line-amount", "kind": kind, "index": index},
                          type="number", min=0, step=0.01, value=source.get("amount"), placeholder="0.00", debounce=True, style={**small, "maxWidth": "90px", "textAlign": "right"}, disabled=read_only)),
        html.Td(dcc.Dropdown(id={"type": "budget-line-phasing", "kind": kind, "index": index}, options=[
            {"label": "Even", "value": "Even"}, {"label": "Monthly", "value": "Monthly"},
            {"label": "Quarterly", "value": "Quarterly"}, {"label": "Annual", "value": "Annual"},
        ], value=source.get("phasing") or "Even", clearable=False, searchable=False, disabled=read_only, style={"fontSize": "11px", "minWidth": "0"})),
        html.Td(
            f"${float(source.get('previous_actual') if source.get('previous_actual') is not None else 0):,.2f}",
            style={"textAlign": "right", "color": MUTED, "fontVariantNumeric": "tabular-nums"}
        ),
        html.Td(
            (
                (("↑ " if (float(source.get("amount") or 0) - float(source.get("previous_actual") or 0)) > 0 else
                  "↓ " if (float(source.get("amount") or 0) - float(source.get("previous_actual") or 0)) < 0 else "") +
                 f"${abs(float(source.get('amount') or 0) - float(source.get('previous_actual') or 0)):,.2f}"
                 if (float(source.get("amount") or 0) - float(source.get("previous_actual") or 0)) == 0
                 else
                 (("↑ +" if (float(source.get("amount") or 0) - float(source.get("previous_actual") or 0)) > 0 else "↓ -") +
                  f"${abs(float(source.get('amount') or 0) - float(source.get('previous_actual') or 0)):,.2f}"))
            ),
            style={"textAlign": "right",
                   "color": "#c0392b" if kind == "expense" else "#21865a",
                   "fontWeight": "700", "fontVariantNumeric": "tabular-nums"}
        ),
        *([] if read_only else [html.Td([dbc.Button(html.I(className="bi bi-copy"), id={"type": "budget-line-duplicate", "kind": kind, "index": index}, color="primary", outline=True, size="sm", title="Duplicate line", style={"fontSize": "11px", "padding": "3px 7px", "width": "30px", "height": "27px", "marginRight": "4px"}), dbc.Button(html.I(className="bi bi-trash"), id={"type": "budget-line-delete", "kind": kind, "index": index}, color="danger", outline=True, size="sm", title="Delete line", style={"fontSize": "11px", "padding": "3px 7px", "width": "30px", "height": "27px"})], style={"whiteSpace": "nowrap"})]),
    ], id=row_id, style={"background": "white", "verticalAlign": "middle"})


def layout(approved_view=False):
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    # Property data is loaded once by the page callback and cached in this store.
    # Avoid querying Unity Catalog during layout construction and again on every
    # business-unit/property filter change.
    property_options = []
    # Use only real Unity Catalog properties; a hard-coded example ID can collide
    # with a real property ID and make the dropdown selection ambiguous.
    select_style = {"fontSize": "11px"}
    step = lambda n, name, sub, target, status_id: html.A([
        html.Span(str(n), style={"background": "#e8f0f7", "color": PRIMARY, "borderRadius": "50%",
                                 "width": "22px", "height": "22px", "display": "inline-flex",
                                 "alignItems": "center", "justifyContent": "center", "fontWeight": "800",
                                 "marginRight": "7px"}),
        html.Span([html.B(name), html.Div(sub, id=status_id, style={"fontSize": "8px", "color": MUTED})]),
    ], href=f"#{target}", style={"display": "flex", "alignItems": "center", "padding": "7px 11px",
              "border": f"1px solid {BORDER}", "borderRadius": "20px", "background": "white",
              "fontSize": "10px", "minWidth": "120px", "textDecoration": "none", "color": INK, "cursor": "pointer"})
    card_style = {"border": f"1px solid {BORDER}", "borderRadius": "9px", "background": "white"}
    return html.Div([
        html.Div(id="welcome-greeting", style={"display": "none"}),
        html.Div(id="authenticated-user-name", style={"display": "none"}),
        dcc.Store(id="new-budget-properties-store", data=[]),
        dcc.Store(id="approved-budget-view-store", data=None),
        dcc.Store(id="new-budget-draft-store", data=None),
        html.Div(id="approved-budget-view-banner", style={"padding": "0 14px"}),
        html.Div(id="new-budget-message", style={"padding": "8px 14px 0"}),
        # Compact horizontal scope filters matching the supplied reference.
        html.Div([
            html.Div([
                html.Div([
                    html.Span("Fiscal year:", style={"fontSize": "9px", "color": "#667586", "whiteSpace": "nowrap"}),
                    dbc.Select(id="new-budget-filter-fiscal-year", options=[
                        {"label": "FY2025", "value": 2025},
                        {"label": "FY2026", "value": 2026},
                        {"label": "FY2027", "value": 2027},
                    ], value=fiscal_year,
                       style={"width": "88px", "fontSize": "10px", "fontWeight": "700", "border": "0", "boxShadow": "none", "background": "transparent", "padding": "0 18px 0 0", "height": "22px", "minHeight": "22px", "color": "#243b50"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "5px",
                          "height": "29px", "padding": "0 10px", "background": "white",
                          "border": f"1px solid {BORDER}", "borderRadius": "18px"}),
                html.Div([
                    html.Span("Budget period:", style={"fontSize": "9px", "color": "#667586", "whiteSpace": "nowrap"}),
                    dbc.Select(id="new-budget-filter-period", options=[
                        {"label": "Q1", "value": "Q1"},
                        {"label": "Q2", "value": "Q2"},
                        {"label": "Q3", "value": "Q3"},
                        {"label": "Q4", "value": "Q4"},
                        {"label": "H1", "value": "H1"},
                        {"label": "H2", "value": "H2"},
                        {"label": "Full year", "value": "Full year"},
                    ], value="Full year",
                       style={"width": "100px", "fontSize": "10px", "fontWeight": "700", "border": "0", "boxShadow": "none", "background": "transparent", "padding": "0 18px 0 0", "height": "22px", "minHeight": "22px", "color": "#243b50"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "5px",
                          "height": "29px", "padding": "0 10px", "background": "white",
                          "border": f"1px solid {BORDER}", "borderRadius": "18px"}),
                html.Div([
                    html.Span("Business unit:", style={"fontSize": "9px", "color": "#667586", "whiteSpace": "nowrap"}),
                    dbc.Select(id="new-budget-filter-business-unit", options=[
                        {"label": "Residential Portfolio", "value": "Residential Portfolio"},
                        {"label": "Commercial Portfolio", "value": "Commercial Portfolio"},
                        {"label": "Corporate", "value": "Corporate"},
                        {"label": "All business units", "value": "All business units"},
                    ], value="All business units",
                       style={"width": "145px", "fontSize": "10px", "fontWeight": "700", "border": "0", "boxShadow": "none", "background": "transparent", "padding": "0 18px 0 0", "height": "22px", "minHeight": "22px", "color": "#243b50"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "5px",
                          "height": "29px", "padding": "0 10px", "background": "white",
                          "border": f"1px solid {BORDER}", "borderRadius": "18px"}),
                html.Div([
                    html.Span("Property:", style={"fontSize": "9px", "color": "#667586", "whiteSpace": "nowrap"}),
                    dbc.Select(id="new-budget-filter-property", options=[
                        {"label": "All property", "value": "ALL"},
                    ], value="ALL",
                       style={"width": "115px", "fontSize": "10px", "fontWeight": "700", "border": "0", "boxShadow": "none", "background": "transparent", "padding": "0 18px 0 0", "height": "22px", "minHeight": "22px", "color": "#243b50"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "5px",
                          "height": "29px", "padding": "0 10px", "background": "white",
                          "border": f"1px solid {BORDER}", "borderRadius": "18px"}),
            ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                      "flexWrap": "wrap", "minWidth": "0"}),
            dbc.Button([html.I(className="bi bi-bookmark me-1"), "Views"],
                       color="light", outline=True, size="sm",
                       style={"fontSize": "9px", "height": "28px", "padding": "3px 10px",
                              "border": f"1px solid {BORDER}", "borderRadius": "16px",
                              "background": "white", "color": "#40566b", "whiteSpace": "nowrap"}),
        ], style={"display": "flex", "alignItems": "center", "justifyContent": "space-between",
                  "gap": "10px", "padding": "14px 10px 10px", "background": "#f2f5f9",
                  "flexWrap": "wrap"}),
        # Page title and description.
        html.Div([
            html.Div("PLAN", style={"fontSize": "9px", "fontWeight": "800",
                                     "letterSpacing": ".7px", "color": PRIMARY}),
            html.Div("Budget Planning", style={"fontSize": "18px", "fontWeight": "800",
                                                "lineHeight": "1.2", "color": INK}),
            html.Div("Create, version and submit budgets. Approved budgets are never overwritten.",
                     style={"fontSize": "10px", "color": MUTED, "marginTop": "3px"}),
        ], style={"padding": "5px 14px 9px", "background": "#f4f7fa"}),
        # Sticky budget identity/actions and workflow progress.
        html.Div([
        # Budget identity and action buttons.
        html.Div([
            html.Div([
                dcc.Link("‹  All budgets", href=get_relative_path("/"),
                         style={"fontSize": "10px", "color": "#536a7e", "textDecoration": "none",
                                "border": f"1px solid {BORDER}", "borderRadius": "18px",
                                "padding": "5px 10px", "background": "white"}),
                html.Span("New budget", id="budget-header-id", style={"fontSize": "12px", "fontWeight": "800", "color": INK}),
                html.Span("", id="budget-header-version", style={"fontSize": "9px", "color": MUTED}),
                html.Span("Draft", id="budget-header-status",
                          style={"fontSize": "9px", "fontWeight": "700", "color": "#9a7624",
                                 "background": "#fff8e7", "borderRadius": "12px", "padding": "3px 7px"}),
            ], style={"display": "flex", "alignItems": "center", "gap": "9px", "flexWrap": "wrap"}),
            html.Div([
                dbc.Button([html.I(className="bi bi-tools me-1"), "Tools"], color="light", outline=True, size="sm",
                           style={"fontSize": "9px", "borderRadius": "7px"}),
                dbc.Button([html.I(className="bi bi-copy me-1"), "Duplicate"], color="light", outline=True, size="sm",
                           style={"fontSize": "9px", "borderRadius": "7px"}),
                dbc.Button([html.I(className="bi bi-clock-history me-1"), "Change history"], color="light", outline=True, size="sm",
                           style={"fontSize": "9px", "borderRadius": "7px"}),
                dbc.Button([html.I(className="bi bi-columns-gap me-1"), "Compare versions"], color="light", outline=True, size="sm",
                           style={"fontSize": "9px", "borderRadius": "7px"}),
                dcc.Link(dbc.Button([html.I(className="bi bi-layers me-1"), "New version"], color="light", outline=True, size="sm",
                                    style={"fontSize": "9px", "borderRadius": "7px"}),
                         id="approved-budget-new-version-link", href=get_relative_path("/new-budget"),
                         style={"textDecoration": "none"}),
            ], id="approved-budget-header-actions",
               style={"display": "none", "alignItems": "center", "gap": "7px", "flexWrap": "wrap"}),
            html.Div([
                dbc.Button([html.I(className="bi bi-tools me-1"), "Tools"], color="light",
                           outline=True, size="sm", style={"fontSize": "9px", "borderRadius": "7px"}),
                dcc.Link("Cancel", href=get_relative_path("/"),
                         style={"fontSize": "9px", "fontWeight": "600", "color": "#40566b",
                                "width": "112px", "height": "34px", "padding": "0",
                                "display": "inline-flex", "alignItems": "center", "justifyContent": "center",
                                "boxSizing": "border-box", "border": f"1px solid {BORDER}",
                                "borderRadius": "7px", "textDecoration": "none", "background": "white"}),
                dbc.Button("Save draft", id="save-new-budget-draft-top", color="light", outline=True, size="sm",
                           style={"fontSize": "9px", "fontWeight": "600", "width": "112px", "height": "34px",
                                  "padding": "0", "borderRadius": "7px", "color": "#40566b",
                                  "backgroundColor": "#ffffff", "border": f"1px solid {BORDER}",
                                  "opacity": "1", "visibility": "visible", "display": "inline-flex",
                                  "alignItems": "center", "justifyContent": "center", "boxSizing": "border-box"}),
                dbc.Button([html.I(className="bi bi-send-fill me-1"), "Save & submit"],
                           id="save-new-budget", color="primary", size="sm",
                           style={"fontSize": "9px", "fontWeight": "600", "width": "112px", "height": "34px",
                                  "padding": "0", "background": PRIMARY, "borderRadius": "7px",
                                  "display": "inline-flex", "alignItems": "center",
                                  "justifyContent": "center", "boxSizing": "border-box"}),
            ], id="new-budget-header-actions",
               style={"display": "flex", "alignItems": "center", "gap": "7px", "flexWrap": "wrap"}),
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
                  "padding": "9px 14px", "background": "white",
                  "borderTop": f"1px solid {BORDER}", "borderBottom": f"1px solid {BORDER}",
                  "flexWrap": "wrap", "gap": "8px"}),
        html.Div([
            step(1, "Details", "2/5 required", "budget-details-section", "top-details-status"),
            step(2, "Assumptions", "Empty", "budget-assumptions-section", "top-assumptions-status"),
            step(3, "Line items", "0 with amounts", "budget-line-items-section", "top-line-items-status"),
            step(4, "Review", "Pending", "budget-review-section", "top-review-status"),
            html.Div("0%", id="top-budget-progress", style={"marginLeft": "auto", "background": "#e9edf1", "color": MUTED,
                                  "borderRadius": "20px", "padding": "6px 25px", "fontSize": "9px"}),
        ], style={"display": "flex", "alignItems": "center", "gap": "7px", "padding": "10px 14px",
                  "background": "#f7f9fb", "flexWrap": "wrap", "display": "none"}),
        ], style={"position": "sticky", "top": "0", "zIndex": "1000",
                  "background": "white", "boxShadow": "0 3px 8px rgba(20,45,70,.10)"}),
        html.Div([
            html.Div([
                html.Div([
                    html.B("Budget details", style={"fontSize": "11px", "color": INK}),
                    html.Span(f" FY{fiscal_year} · Property", id="budget-details-fiscal-year", style={"fontSize": "9px", "color": MUTED}),
                    dbc.Button("⌃ Hide details", color="light", outline=True, size="sm",
                               style={"fontSize": "9px", "marginLeft": "auto"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "5px", "padding": "11px 14px",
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
                            html.Div(id="selected-property-context", children="Select a property to load its profile and budget history.",
                                     style={"fontSize": "9px", "color": MUTED, "padding": "8px 4px 10px", "lineHeight": "1.7"}),
                        ]),
                    ], style={"minWidth": "0"}),
                ], style={"display": "grid", "gridTemplateColumns": "minmax(0, 2fr) minmax(260px, 1fr)",
                          "gap": "14px", "padding": "12px 14px"}),
                html.Div([
                    html.Div(id="budget-assumptions-section"),
                    dcc.Tabs(id="new-budget-detail-tabs", value="ownership", children=[
                        dcc.Tab(style={"width": "auto", "flex": "0 0 auto", "padding": "5px 11px", "fontSize": "10px", "whiteSpace": "nowrap"},
                                selected_style={"width": "auto", "flex": "0 0 auto", "padding": "5px 11px", "fontSize": "10px", "whiteSpace": "nowrap", "borderTop": f"2px solid {PRIMARY}", "backgroundColor": "#f4f7fa"},
                                label=html.Div([
                            html.Span("♙  Ownership", style={"fontWeight": "700"}),
                            html.Span("0/3", id="ownership-completion-count", style={"marginLeft": "7px", "fontSize": "9px", "fontWeight": "700", "color": "#64748b", "background": "#edf1f5", "borderRadius": "10px", "padding": "2px 6px"}),
                        ], style={"display": "flex", "alignItems": "center", "gap": "2px"}), value="ownership", children=html.Div([
                            field("Cost Center (default)", dropdown("new-budget-cost-center", [
                                {"label": "Property Operations", "value": "Property Operations"},
                                {"label": "Corporate", "value": "Corporate"},
                                {"label": "Maintenance", "value": "Maintenance"},
                                {"label": "Leasing", "value": "Leasing"},
                                {"label": "Asset Management", "value": "Asset Management"},
                            ])),
                            field("Budget owner", dropdown("new-budget-owner", [
                                {"label": "Priya Nair", "value": "Priya Nair"},
                                {"label": "Marcus Chen", "value": "Marcus Chen"},
                                {"label": "Daniel Okafor", "value": "Daniel Okafor"},
                                {"label": "Liam Haddad", "value": "Liam Haddad"},
                                {"label": "Demo Administrator", "value": "Demo Administrator"},
                            ])),
                            field("Tier (consolidated entity)", dropdown("new-budget-tier", [
                                {"label": "Tier 1", "value": "Tier 1"}, {"label": "Tier 2", "value": "Tier 2"},
                                {"label": "Tier 3", "value": "Tier 3"},
                            ]), "Only for tiered properties."),
                        ], style={"display": "grid", "gridTemplateColumns": "repeat(3, minmax(0, 1fr))", "gap": "14px", "padding": "14px 13px 16px", "alignItems": "start"})),
                        dcc.Tab(style={"width": "auto", "flex": "0 0 auto", "padding": "5px 11px", "fontSize": "10px", "whiteSpace": "nowrap"},
                                selected_style={"width": "auto", "flex": "0 0 auto", "padding": "5px 11px", "fontSize": "10px", "whiteSpace": "nowrap", "borderTop": f"2px solid {PRIMARY}", "backgroundColor": "#f4f7fa"},
                                label=html.Div([
                            html.Span("⚙  Property details", style={"fontWeight": "700"}),
                            html.Span("0/3", id="property-completion-count", style={"marginLeft": "7px", "fontSize": "9px", "fontWeight": "700", "color": "#64748b", "background": "#edf1f5", "borderRadius": "10px", "padding": "2px 6px"}),
                        ], style={"display": "flex", "alignItems": "center", "gap": "2px"}), value="property", children=html.Div([
                            field("Property Type", text_input("new-budget-property-type", "Auto-filled from selected property")),
                            field("Management Contract Ref", text_input("new-budget-management-contract-ref", "From selected property")),
                            field("Owning Entity", text_input("new-budget-owning-entity", "From selected property")),
                        ], style={"display": "grid", "gridTemplateColumns": "repeat(3, minmax(0, 1fr))", "gap": "14px", "padding": "14px 13px 16px", "alignItems": "start"})),
                        dcc.Tab(style={"width": "auto", "flex": "0 0 auto", "padding": "5px 11px", "fontSize": "10px", "whiteSpace": "nowrap"},
                                selected_style={"width": "auto", "flex": "0 0 auto", "padding": "5px 11px", "fontSize": "10px", "whiteSpace": "nowrap", "borderTop": f"2px solid {PRIMARY}", "backgroundColor": "#f4f7fa"},
                                label=html.Div([
                            html.Span("▤  Assumptions & notes", style={"fontWeight": "700"}),
                            html.Span("0/2", id="notes-completion-count", style={"marginLeft": "7px", "fontSize": "9px", "fontWeight": "700", "color": "#64748b", "background": "#edf1f5", "borderRadius": "10px", "padding": "2px 6px"}),
                        ], style={"display": "flex", "alignItems": "center", "gap": "2px"}), value="notes", children=html.Div([
                            field("Budget assumptions", dcc.Textarea(id="new-budget-assumptions", placeholder="Describe key assumptions…",
                                  style={"width": "100%", "minHeight": "65px", "fontSize": "11px", "border": f"1px solid {BORDER}", "borderRadius": "7px", "padding": "8px"})),
                            field("Notes", dcc.Textarea(id="new-budget-notes", placeholder="Add notes for reviewers…",
                                  style={"width": "100%", "minHeight": "65px", "fontSize": "11px", "border": f"1px solid {BORDER}", "borderRadius": "7px", "padding": "8px"})),
                        ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "14px", "padding": "14px 13px 16px"})),
                    ], style={"display": "flex", "justifyContent": "flex-start", "alignItems": "stretch", "height": "34px", "fontSize": "10px"},
                       parent_style={"border": f"1px solid {BORDER}", "borderRadius": "9px", "overflow": "hidden"},
                       colors={"border": BORDER, "primary": PRIMARY, "background": "white", "background": "#f4f7fa"}),
                ], style={"margin": "0 14px 14px", **card_style}),
            ], id="budget-details-section", style={**card_style, "marginBottom": "12px"}),
            # Budget assistant and quick-start panel
            html.Div([
                html.Div([
                    html.Div("♧  Budget assistant", style={"fontSize": "11px", "fontWeight": "800", "color": INK}),
                    html.Div("Quick start, suggestions and checks · rule-based, runs in your browser (no AI service)",
                             style={"fontSize": "9px", "color": MUTED}),
                ], style={"padding": "10px 12px", "borderBottom": f"1px solid {BORDER}"}),
                dcc.Store(id="budget-assistant-history-store", data=None),
                dcc.Store(id="budget-assistant-added-store", data=None),
                dcc.Store(id="budget-assistant-pending-scenario-store", data=None),
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle("Replace current amounts?"), close_button=True),
                    dbc.ModalBody(
                        "Lines that also exist in the previous approved budget will be overwritten with the new amounts. Lines you added yourself will be kept.",
                        style={"fontSize": "13px", "color": "#425466", "lineHeight": "1.5"}
                    ),
                    dbc.ModalFooter([
                        dbc.Button("Cancel", id="budget-assistant-scenario-cancel", color="light",
                                   outline=True, style={"backgroundColor": "#ffffff", "color": "#263746",
                                   "border": "1px solid #9aa9b6", "minWidth": "78px",
                                   "fontWeight": "600", "opacity": "1", "boxShadow": "none"}),
                        dbc.Button("Confirm", id="budget-assistant-scenario-confirm", color="primary",
                                   style={"background": "#20577d", "borderColor": "#20577d", "minWidth": "78px"})
                    ])
                ], id="budget-assistant-scenario-modal", is_open=False, centered=True,
                   backdrop="static", keyboard=False, size="sm"),
                html.Div([
                    html.Div([
                        html.Div("QUICK START", style={"fontSize": "9px", "fontWeight": "800", "color": MUTED, "marginBottom": "7px"}),
                        dbc.Button("▧  Copy previous approved budget", id="budget-assistant-copy-approved", color="primary", outline=True, disabled=True,
                                   className="budget-assistant-quick-button w-100 text-start mb-1",
                                   style={"fontSize": "9px", "fontWeight": "650", "color": "#17496b",
                                          "backgroundColor": "#ffffff", "border": "1px solid #cbd8e3",
                                          "opacity": "1", "boxShadow": "none"}),
                        dbc.Button("↗  Previous approved + 4% increase", id="budget-assistant-copy-increase", color="primary", outline=True, disabled=True,
                                   className="budget-assistant-quick-button w-100 text-start mb-1",
                                   style={"fontSize": "9px", "fontWeight": "650", "color": "#17496b",
                                          "backgroundColor": "#ffffff", "border": "1px solid #cbd8e3",
                                          "opacity": "1", "boxShadow": "none"}),
                        dbc.Button("▤  Previous-year actuals + 4%", id="budget-assistant-copy-actuals", color="primary", outline=True, disabled=True,
                                   className="budget-assistant-quick-button w-100 text-start",
                                   style={"fontSize": "9px", "fontWeight": "650", "color": "#17496b",
                                          "backgroundColor": "#ffffff", "border": "1px solid #cbd8e3",
                                          "opacity": "1", "boxShadow": "none"}),
                        html.Div("Select a property to load its previous-year budget.", id="budget-assistant-property-hint", style={"fontSize": "8px", "color": MUTED, "marginTop": "5px"}),
                    ], id="budget-assistant-quick-start", style={"minWidth": "0"}),
                    html.Div([
                        html.Div("SMART CHECKS  ✓", style={"fontSize": "9px", "fontWeight": "800", "color": "#39815a"}),
                        html.Div(id="budget-assistant-smart-checks", children=html.Div([
                            html.Div("Previous approved budget", style={"fontSize": "9px", "fontWeight": "700", "color": "#718096"}),
                            html.Div("—", style={"fontSize": "13px", "fontWeight": "800", "color": "#9aa5b1", "padding": "7px 9px", "marginTop": "4px", "border": "1px solid #e5e9ee", "borderRadius": "6px", "background": "#f7f9fb"}),
                            html.Div([
                                html.Div([html.Div("Expense lines", style={"fontSize": "8px", "color": "#718096"}), html.Div("—", style={"fontSize": "11px", "fontWeight": "700", "color": "#9aa5b1"})], style={"padding": "7px 9px", "border": "1px solid #e5e9ee", "borderRadius": "6px", "background": "#f7f9fb", "flex": "1"}),
                                html.Div([html.Div("Revenue lines", style={"fontSize": "8px", "color": "#718096"}), html.Div("—", style={"fontSize": "11px", "fontWeight": "700", "color": "#9aa5b1"})], style={"padding": "7px 9px", "border": "1px solid #e5e9ee", "borderRadius": "6px", "background": "#f7f9fb", "flex": "1"}),
                            ], style={"display": "flex", "gap": "7px", "marginTop": "7px"}),
                            html.Div("Select a property to load its previous-year figures.", style={"fontSize": "8px", "color": "#8a96a3", "marginTop": "7px"}),
                        ])),
                    ], style={"minWidth": "0"}),
                ], id="budget-assistant-body", style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "14px", "padding": "12px"}),
             ], id="budget-review-section", style={**card_style, "marginBottom": "12px", **({"display": "none"} if approved_view else {})}),
            # Summary strip — each KPI is a distinct cell, matching the supplied reference.
            html.Div([
                html.Div([
                    html.Div("PROPOSED EXPENDITURE", style={"fontSize": "8px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".25px"}),
                    html.Div("$0.00", id="summary-proposed-expenditure", style={"fontSize": "15px", "fontWeight": "800", "color": INK, "marginTop": "3px"}),
                    html.Div("0 expense lines", id="summary-proposed-expenditure-note", style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
                ], style={"background": "white", "padding": "9px 11px", "minWidth": "0"}),
                html.Div([
                    html.Div("VS PREVIOUS APPROVED", style={"fontSize": "8px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".25px"}),
                    html.Div("—", style={"fontSize": "15px", "fontWeight": "800", "color": INK, "marginTop": "3px"}),
                    html.Div("Previous approved budget comparison not available", style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
                ], style={"background": "white", "padding": "9px 11px", "minWidth": "0"}),
                html.Div([
                    html.Div("REVENUE PLANNED", style={"fontSize": "8px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".25px"}),
                    html.Div("$0.00", id="summary-revenue-planned", style={"fontSize": "15px", "fontWeight": "800", "color": INK, "marginTop": "3px"}),
                    html.Div("0 revenue lines", id="summary-revenue-planned-note", style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
                ], style={"background": "white", "padding": "9px 11px", "minWidth": "0"}),
                html.Div([
                    html.Div("STAFFING COST", style={"fontSize": "8px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".25px"}),
                    html.Div("$0.00", id="summary-staffing-cost", style={"fontSize": "15px", "fontWeight": "800", "color": INK, "marginTop": "3px"}),
                    html.Div("0.0% of expenditure · Payroll", id="summary-staffing-cost-note", style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
                ], style={"background": "white", "padding": "9px 11px", "minWidth": "0"}),
                html.Div([
                    html.Div("FIXED COST", style={"fontSize": "8px", "fontWeight": "800", "color": MUTED, "letterSpacing": ".25px"}),
                    html.Div("$0.00", id="summary-fixed-cost", style={"fontSize": "15px", "fontWeight": "800", "color": INK, "marginTop": "3px"}),
                    html.Div("Insurance · Property taxes · Management fees", id="summary-fixed-cost-note", style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
                ], style={"background": "white", "padding": "9px 11px", "minWidth": "0"}),
            ], style={"display": "grid", "gridTemplateColumns": "repeat(5, minmax(130px, 1fr))",
                      "gap": "1px", "background": BORDER, "border": f"1px solid {BORDER}",
                      "borderRadius": "8px", "overflowX": "auto", "marginBottom": "12px"}),
            # Dynamic line items and live financial totals
            html.Div(id="line-item-action-debug", style={"fontSize": "9px", "color": "#247443", "padding": "0 10px 5px"}),
            dcc.Store(id="expense-add-last-click", data=0),
            dcc.Store(id="revenue-add-last-click", data=0),
            html.Div([
                html.Div([
                    html.Div([
                        html.Div("Line items", style={"fontSize": "11px", "fontWeight": "800", "color": INK}),
                        html.Div("Quantity × unit cost or direct amount · phased monthly · prior-year comparison by line",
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
                        html.Colgroup([
                            html.Col(style={"width": "3.3%" if approved_view else "3%"}),
                            html.Col(style={"width": "20%" if approved_view else "18%"}),
                            html.Col(style={"width": "18.9%" if approved_view else "17%"}),
                            html.Col(style={"width": "6.7%" if approved_view else "6%"}),
                            html.Col(style={"width": "7.8%" if approved_view else "7%"}),
                            html.Col(style={"width": "7.8%" if approved_view else "7%"}),
                            html.Col(style={"width": "15.5%" if approved_view else "14%"}),
                            html.Col(style={"width": "10%" if approved_view else "9%"}),
                            html.Col(style={"width": "10%" if approved_view else "9%"}),
                            html.Col(id="budget-actions-column", style={"display": "none"} if approved_view else {"width": "10%"}),
                        ]),
                        html.Thead(html.Tr([
                            html.Th(x, **({"id": "budget-actions-header"} if x == "ACTIONS" else {}), style={"background": PRIMARY, "color": "white", "fontSize": "8px",
                                              "fontWeight": "800", "letterSpacing": ".25px",
                                              "padding": "10px 8px", "whiteSpace": "nowrap",
                                              "textAlign": "right" if x in {"QTY", "UNIT COST", "AMOUNT", "PREV. ACTUAL", "PROPOSED Δ"} else "left",
                                              "border": "0",
                                              "borderRadius": "8px 0 0 8px" if x == "#" else
                                                              "0 8px 8px 0" if x == "ACTIONS" else "0", **({"display": "none"} if approved_view and x == "ACTIONS" else {})})
                            for x in (["#", "CATEGORY", "DESCRIPTION", "QTY", "UNIT COST", "AMOUNT", "PHASING", "PREV. ACTUAL", "PROPOSED Δ"] if approved_view else ["#", "CATEGORY", "DESCRIPTION", "QTY", "UNIT COST", "AMOUNT", "PHASING", "PREV. ACTUAL", "PROPOSED Δ", "ACTIONS"])
                        ])),
                        html.Tbody([html.Tr([html.Td([
                            html.B("☑  EXPENSES", style={"fontSize": "9px"}),
                            dbc.Button("+ Add expense line", id="add-expense-line", color="light", outline=True, size="sm",
                                       style={"fontSize": "9px", "marginLeft": "8px", "backgroundColor": "white", "color": PRIMARY, "border": f"1px solid {PRIMARY}", "fontWeight": "700", "opacity": "1", "display": "inline-block", "visibility": "visible"}),
                        ], colSpan=10, style={"background": "#eaf1f8", "padding": "7px"})])]),
                        html.Tbody(id="expense-lines-container", children=[
                            html.Tr(html.Td("No expense lines yet.", colSpan=10,
                                style={"fontSize": "9px", "fontStyle": "italic", "color": MUTED,
                                       "padding": "12px 10px", "background": "white"}),
                                id="expense-empty-state")
                        ]),
                        html.Tbody([html.Tr([
                            html.Td(html.B("Total expenses", style={"fontSize": "9px"}),
                                    colSpan=5, style={"background": "#f3f6f9", "padding": "9px 10px", "textAlign": "right"}),
                            html.Td(html.Strong("$0.00", id="total-expenses-value",
                                                style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums"}),
                                    style={"background": "#f3f6f9", "padding": "9px 7px"}),
                            html.Td("", style={"background": "#f3f6f9", "padding": "9px 7px"}),
                            html.Td(html.Strong("$0.00", id="total-expenses-previous-value",
                                                style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums"}),
                                    style={"background": "#f3f6f9", "padding": "9px 7px"}),
                            html.Td(html.Strong("$0.00", id="total-expenses-delta-value",
                                                style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums", "color": "#c0392b"}),
                                    style={"background": "#f3f6f9", "padding": "9px 7px"}),
                            html.Td("", style={"background": "#f3f6f9", "padding": "9px 10px"}),
                        ])]),
                        html.Tbody([html.Tr([html.Td([
                            html.B("☑  REVENUE", style={"fontSize": "9px"}),
                            dbc.Button("+ Add revenue line", id="add-revenue-line", color="light", outline=True, size="sm",
                                       style={"fontSize": "9px", "marginLeft": "8px", "backgroundColor": "white", "color": "#247443", "border": "1px solid #247443", "fontWeight": "700", "opacity": "1", "display": "inline-block", "visibility": "visible"}),
                        ], colSpan=10, style={"background": "#f8fafb", "padding": "7px"})])]),
                        html.Tbody(id="revenue-lines-container", children=[]),
                        html.Tbody([
                            html.Tr([
                                html.Td(html.B("Total revenue", style={"fontSize": "9px"}),
                                        colSpan=5, style={"background": "#f3f6f9", "padding": "9px 10px", "textAlign": "right"}),
                                html.Td(html.Strong("$0.00", id="total-revenue-value",
                                                    style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums"}),
                                        style={"background": "#f3f6f9", "padding": "9px 7px"}),
                                html.Td("", style={"background": "#f3f6f9", "padding": "9px 7px"}),
                                html.Td(html.Strong("$0.00", id="total-revenue-previous-value",
                                                    style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums"}),
                                        style={"background": "#f3f6f9", "padding": "9px 7px"}),
                                html.Td(html.Strong("$0.00", id="total-revenue-delta-value",
                                                    style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums", "color": "#21865a"}),
                                        style={"background": "#f3f6f9", "padding": "9px 7px"}),
                                html.Td("", style={"background": "#f3f6f9", "padding": "9px 10px"}),
                            ]),
                            html.Tr([
                                html.Td(html.B("Net (revenue − expenses)", style={"fontSize": "9px"}),
                                        colSpan=5, style={"background": "white", "padding": "9px 10px", "textAlign": "right"}),
                                html.Td(html.Strong("$0.00", id="net-budget-value",
                                                    style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums", "color": "#247443"}),
                                        style={"background": "white", "padding": "9px 7px"}),
                                html.Td("", style={"background": "white", "padding": "9px 7px"}),
                                html.Td(html.Strong("$0.00", id="net-previous-value",
                                                    style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums"}),
                                        style={"background": "white", "padding": "9px 7px"}),
                                html.Td(html.Strong("$0.00", id="net-delta-value",
                                                    style={"display": "block", "textAlign": "right", "fontVariantNumeric": "tabular-nums", "color": "#247443"}),
                                        style={"background": "white", "padding": "9px 7px"}),
                                html.Td("", style={"background": "white", "padding": "9px 10px"}),
                            ]),
                        ]),
                    ], style={"width": "100%", "borderCollapse": "collapse", "borderSpacing": "0", "fontSize": "9px", "minWidth": "1180px", "tableLayout": "fixed", "background": "white"}),
                ], style={"padding": "0 10px 10px", "overflowX": "auto"}),
            ], id="budget-line-items-section", style={**card_style, "padding": "0", "marginBottom": "12px"}),
            html.Div([
                html.Div([
                    html.Div([html.Div(html.B("Category rollup", style={"fontSize": "11px", "color": "#263746"}),
                                               style={"padding": "2px 4px 10px", "borderBottom": f"1px solid {BORDER}"}),
                              html.Div(id="category-rollup-content", children="Add line items to see category totals.",
                                       style={"fontSize": "9px", "color": MUTED, "paddingTop": "10px"})],
                             id="category-rollup-card",
                             style={"display": "none", "background": "white", "border": f"1px solid {BORDER}", "borderRadius": "12px", "padding": "12px", "boxShadow": "0 2px 8px rgba(20,45,65,0.06)", "minWidth": "0", "overflow": "hidden"}),
                    html.Div([html.Div([html.B("Monthly rollup", style={"fontSize": "11px", "color": "#263746"}),
                                        html.Span("Monthly view", style={"fontSize": "9px", "color": MUTED, "marginLeft": "10px"})],
                                       style={"padding": "2px 4px 10px", "borderBottom": f"1px solid {BORDER}"}),
                              html.Div(id="monthly-rollup-content", children="Monthly allocation will appear here.",
                                       style={"fontSize": "9px", "color": MUTED, "paddingTop": "10px"})],
                             id="monthly-rollup-card",
                             style={"display": "none", "background": "white", "border": f"1px solid {BORDER}", "borderRadius": "12px", "padding": "12px", "boxShadow": "0 2px 8px rgba(20,45,65,0.06)", "minWidth": "0", "overflow": "hidden"}),
                ], style={"display": "grid", "gridTemplateColumns": "minmax(0, 0.82fr) minmax(0, 1.18fr)", "gap": "20px", "alignItems": "start"}),
            ], style={"marginBottom": "12px"}),
            dcc.Input(id="new-budget-owner-fallback", type="text", value="", style={"display": "none"}),

        ], style={"padding": "12px 14px", "maxWidth": "1600px", "margin": "0 auto"}),
    ], style={"background": "#f4f7fa", "minHeight": "100vh", "fontFamily": "Arial, sans-serif",
              "color": INK})
