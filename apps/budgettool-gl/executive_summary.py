"""Executive dashboard for the property budget portfolio.

All financial values are derived from the existing Unity Catalog budget tables.
The dashboard groups records by property_type because that is the available
business dimension in the current application schema.
"""
import os
from urllib.parse import quote
import plotly.graph_objects as go
from dash import dcc, html, dash_table, get_relative_path
import dash_bootstrap_components as dbc
from services.property_service import get_properties, get_property_kpis

NAVY = "#173f5f"
BLUE = "#2f668b"
PALE = "#eaf1f7"
BORDER = "#dfe6ec"
MUTED = "#718096"
PANEL = {"background": "white", "border": f"1px solid {BORDER}",
         "borderRadius": "9px", "boxShadow": "0 1px 4px rgba(20,45,70,.04)"}


def _money(value, compact=False):
    value = float(value or 0)
    if compact and abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    if compact and abs(value) >= 1_000:
        return f"${value / 1_000:.0f}K"
    return f"${value:,.0f}"


def _metric(label, value, note, accent=BLUE, icon="▣"):
    return dbc.Card(dbc.CardBody([
        html.Div(icon, style={"width": "34px", "height": "34px", "minWidth": "34px",
                 "display": "flex", "alignItems": "center", "justifyContent": "center",
                 "borderRadius": "8px", "background": f"{accent}18", "color": accent,
                 "fontSize": "17px", "fontWeight": "700", "marginRight": "10px"}),
        html.Div([
            html.Div(label.upper(), style={"fontSize": "8px", "fontWeight": "800",
                     "letterSpacing": ".35px", "color": MUTED}),
            html.Div(value, style={"fontSize": "19px", "fontWeight": "800",
                     "color": NAVY, "marginTop": "2px"}),
            html.Div(note, style={"fontSize": "8px", "color": MUTED, "marginTop": "2px"}),
        ], style={"minWidth": "0", "flex": "1"}),
    ], style={"padding": "10px 10px", "display": "flex", "alignItems": "center"}),
        style={**PANEL, "height": "100%", "borderTop": f"3px solid {accent}"})


def _panel(title, body, subtitle=None):
    heading = [html.Div(title, style={"fontSize": "10px", "fontWeight": "800", "color": NAVY})]
    if subtitle:
        heading.append(html.Div(subtitle, style={"fontSize": "8px", "color": MUTED}))
    return dbc.Card([
        dbc.CardHeader(heading, style={"background": "white", "borderBottom": f"1px solid {BORDER}",
                                      "padding": "9px 12px"}),
        dbc.CardBody(body, style={"padding": "9px 12px"}),
    ], style={**PANEL, "height": "100%"})


def _table_cell(value, bold=False, color=None, align=None):
    return html.Td(value, style={"fontSize": "8px", "padding": "7px 8px",
        "whiteSpace": "nowrap", "fontWeight": "700" if bold else "500",
        "color": color or "#34495e", "textAlign": align or "left",
        "borderBottom": f"1px solid #edf1f4"})


def _header_cell(value):
    return html.Th(value, style={"fontSize": "7px", "fontWeight": "800",
        "letterSpacing": ".25px", "color": "white", "background": NAVY,
        "padding": "8px 7px", "whiteSpace": "nowrap"})


def layout():
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    kpis = get_property_kpis(fiscal_year)
    properties = get_properties(fiscal_year)
    revenue_by_property = {}
    revenue_available = False
    try:
        from database.databricks_connection import query_rows
        revenue_rows = query_rows(
            "SELECT b.property_id, SUM(bm.budget_amount) AS revenue "
            "FROM budget_catalog.budget.budgets b "
            "JOIN budget_catalog.budget.budget_line_items li ON b.budget_id=li.budget_id AND li.is_active=true "
            "JOIN budget_catalog.budget.gl_sub_accounts sa ON li.gl_sub_account_id=sa.gl_sub_account_id "
            "JOIN budget_catalog.budget.gl_accounts ga ON sa.gl_account_id=ga.gl_account_id "
            "JOIN budget_catalog.budget.budget_months bm ON li.budget_line_item_id=bm.budget_line_item_id "
            "WHERE b.fiscal_year = " + str(int(fiscal_year)) + " "
            "AND b.budget_status = 'Approved' AND lower(ga.account_type) = 'revenue' "
            "GROUP BY b.property_id"
        )
        revenue_by_property = {
            int(row["property_id"]): float(row.get("revenue") or 0)
            for row in revenue_rows if row.get("property_id") is not None
        }
        revenue_available = True
    except Exception:
        # Revenue line items are provisioned by the optional New Budget setup.
        # Keep the Executive Summary available when that setup has not run yet.
        revenue_by_property = {}

    approved = float(kpis.get("approved_budget") or 0)
    actual = float(kpis.get("actual_spend") or 0)
    forecast = float(kpis.get("forecast_year_end") or 0)
    variance = forecast - approved
    utilization = (actual / approved * 100) if approved else 0
    pending = int(kpis.get("pending_approvals") or 0)
    open_alerts = int(kpis.get("open_alerts") or 0)

    segments = {}
    attention_properties = []
    risk_properties = []
    for prop in properties:
        source_segment = str(prop.get("kind") or "Unclassified").strip()
        # Present Office-type properties under the business-facing Product name.
        segment = "Property" if source_segment.casefold() == "office" else source_segment
        row = segments.setdefault(segment, {
            "count": 0, "budget": 0.0, "actual": 0.0, "forecast": 0.0,
            "pending": 0, "alerts": 0, "revenue": 0.0, "properties": [],
        })
        row["properties"].append(prop)
        budget_value = float(prop.get("approved_amount") or 0)
        actual_value = float(prop.get("actual_amount") or 0)
        forecast_value = float(prop.get("forecast_year_end") or 0)
        row["count"] += 1
        row["budget"] += budget_value
        row["actual"] += actual_value
        row["forecast"] += forecast_value
        row["revenue"] += revenue_by_property.get(int(prop.get("property_id") or 0), 0.0)
        if str(prop.get("status") or "").casefold() == "in review":
            row["pending"] += 1
        if forecast_value > budget_value and budget_value > 0:
            row["alerts"] += 1
            risk_properties.append(prop)
        if str(prop.get("status") or "").casefold() in ("in review", "rejected", "no budget") or (
            forecast_value > budget_value and budget_value > 0
        ):
            attention_properties.append(prop)

    risk_budget = sum(float(prop.get("approved_amount") or 0) for prop in risk_properties)
    segment_names = sorted(segments)
    chart = go.Figure()
    # Carry all three measures on every bar so a single hover shows one
    # consolidated product tooltip without Plotly's vertical unified-hover guide.
    chart_hover_data = [
        [segments[x]["budget"], segments[x]["actual"], segments[x]["forecast"]]
        for x in segment_names
    ]
    consolidated_hover = (
        "<b>%{x}</b><br>"
        "<span style='color:#a9c4dc'>■</span> Approved budget: $%{customdata[0]:,.0f}<br>"
        "<span style='color:#285d83'>■</span> Spent to date: $%{customdata[1]:,.0f}<br>"
        "<span style='color:#e8a23b'>■</span> Forecast year-end: $%{customdata[2]:,.0f}"
        "<extra></extra>"
    )
    chart.add_bar(name="Approved budget", x=segment_names,
                  y=[segments[x]["budget"] / 1_000_000 for x in segment_names],
                  customdata=chart_hover_data, hovertemplate=consolidated_hover,
                  marker_color="#a9c4dc")
    chart.add_bar(name="Spent to date", x=segment_names,
                  y=[segments[x]["actual"] / 1_000_000 for x in segment_names],
                  customdata=chart_hover_data, hovertemplate=consolidated_hover,
                  marker_color="#285d83")
    chart.add_bar(name="Forecast year-end", x=segment_names,
                  y=[segments[x]["forecast"] / 1_000_000 for x in segment_names],
                  customdata=chart_hover_data, hovertemplate=consolidated_hover,
                  marker_color="#e8a23b")
    chart.update_layout(
        barmode="group", hovermode="closest", height=230,
        hoverlabel={"bgcolor": "#17212b", "font": {"color": "white", "size": 10}},
        margin={"l": 28, "r": 8, "t": 8, "b": 48},
        paper_bgcolor="white", plot_bgcolor="white",
        font={"family": "Arial, sans-serif", "size": 8, "color": "#617386"},
        yaxis={"title": None, "gridcolor": "#edf1f4", "tickfont": {"size": 7},
               "tickprefix": "$", "ticksuffix": "M", "dtick": 5, "rangemode": "tozero"},
        xaxis={"tickfont": {"size": 8}, "showgrid": False, "showspikes": False},
        yaxis_showspikes=False,
        legend={"orientation": "h", "y": -0.24, "x": 0.5, "xanchor": "center", "font": {"size": 8}},
        bargap=.28, bargroupgap=.08,
    )

    # Build the attention panel at product level, not as a property review list.
    # Each item is based on the current Unity Catalog-backed segment aggregates.
    attention_rows = []
    for name in segment_names:
        item = segments[name]
        first_property = item["properties"][0] if item["properties"] else {}
        property_id = first_property.get("property_id")
        view_link = (
            dcc.Link("View →", href=get_relative_path("/alerts") + "?product=" + quote(name),
                     style={"fontSize": "8px", "fontWeight": "700", "color": BLUE,
                            "border": f"1px solid {BORDER}", "borderRadius": "6px",
                            "padding": "4px 9px", "textDecoration": "none",
                            "whiteSpace": "nowrap"})
            if property_id else html.Span("View", style={"fontSize": "8px", "color": MUTED})
        )

        def add_attention(message, kind="warning", icon="↗"):
            critical = kind == "critical"
            accent = "#c62828" if critical else "#d99a36"
            background = "#fff3f2" if critical else "#fff9ed"
            attention_rows.append(html.Div([
                html.Div([
                    html.Span(icon, style={"fontSize": "11px", "fontWeight": "800",
                                           "color": accent, "width": "16px",
                                           "minWidth": "16px", "textAlign": "center"}),
                    html.Span(message, style={"fontSize": "8px", "fontWeight": "600",
                                              "color": "#34495e", "lineHeight": "1.25"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "7px",
                          "minWidth": "0", "flex": "1"}),
                view_link,
            ], style={"display": "flex", "alignItems": "center", "justifyContent": "space-between",
                      "gap": "8px", "minHeight": "32px", "padding": "5px 7px",
                      "marginBottom": "5px", "borderLeft": f"3px solid {accent}",
                      "background": background, "borderRadius": "6px"}))

        if item["alerts"] > 0:
            add_attention(
                f"{name} has {item['alerts']} critical alert"
                f"{'s' if item['alerts'] != 1 else ''}: Forecast overrun",
                "critical", "✖",
            )

        if item["pending"] > 0:
            add_attention(
                f"{name} has {item['pending']} approval"
                f"{'s' if item['pending'] != 1 else ''} awaiting review",
                "warning", "⌛",
            )

        delta = item["forecast"] - item["budget"]
        variance_pct = (delta / item["budget"] * 100) if item["budget"] else 0
        if delta > 0 and item["budget"] > 0:
            add_attention(
                f"{name} is forecast +{variance_pct:.1f}% vs approved "
                f"(+{_money(delta, True)})",
                "warning", "↗",
            )

    segment_cards = []
    product_icons = {
        "property": "⌂", "manufacturing": "⚙", "it": "▣",
        "retail": "▤", "logistics": "▣", "health": "✚",
    }
    product_descriptions = {
        "property": "Property portfolio budgets, rental income, operating costs and maintenance.",
        "manufacturing": "Production, materials, labour, machinery and operating costs.",
        "it": "Technology projects, cloud services, licences and operating costs.",
        "retail": "Store budgets, inventory, sales forecasts and operating costs.",
        "logistics": "Fleet, transport, warehouse operations and delivery costs.",
        "health": "Healthcare facilities, staffing, supplies and operating costs.",
    }
    for name in segment_names:
        item = segments[name]
        variance_pct = ((item["forecast"] / item["budget"] - 1) * 100) if item["budget"] else 0
        variance_color = "#16804a" if variance_pct <= 0 else "#b54708"
        name_key = name.casefold()
        icon = next((v for k, v in product_icons.items() if k in name_key), "▦")
        description = next((v for k, v in product_descriptions.items() if k in name_key),
                           f"{name} budgets, actual spend and year-end forecast.")
        first_property = item["properties"][0] if item["properties"] else {}
        property_id = first_property.get("property_id")
        open_control = (dcc.Link(f"↗ Open {name}",
            href=get_relative_path(f"/property/{property_id}"),
            style={"display": "inline-block", "fontSize": "8px", "fontWeight": "700",
                   "color": NAVY, "border": f"1px solid {BLUE}", "borderRadius": "5px",
                   "padding": "3px 7px", "textDecoration": "none", "marginTop": "7px"})
            if property_id else html.Span(f"{item['count']} properties",
                style={"fontSize": "7px", "color": MUTED, "marginTop": "7px"}))
        segment_cards.append(dbc.Col(dbc.Card([
            dbc.CardBody([
                html.Div([
                    html.Div(icon, style={"width": "27px", "height": "27px", "minWidth": "27px",
                        "borderRadius": "6px", "background": PALE, "color": BLUE,
                        "display": "flex", "alignItems": "center", "justifyContent": "center",
                        "fontSize": "15px", "marginRight": "8px"}),
                    html.Div([
                        html.Div(name, style={"fontSize": "9px", "fontWeight": "800", "color": NAVY}),
                        html.Div(description, style={"fontSize": "7px", "color": MUTED,
                            "overflow": "hidden", "textOverflow": "ellipsis", "whiteSpace": "nowrap"}),
                    ], style={"minWidth": "0", "flex": "1"}),
                    html.Span(f"{variance_pct:+.1f}% over" if variance_pct > 0 else f"{abs(variance_pct):.1f}% under",
                        style={"fontSize": "7px", "fontWeight": "700",
                               "color": variance_color, "background": "#f3f7f4",
                               "borderRadius": "10px", "padding": "3px 6px"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "2px"}),
                html.Div([
                    html.Div([html.Div("Budget", style={"fontSize": "7px", "color": MUTED}),
                              html.Strong(_money(item["budget"], True), style={"fontSize": "10px", "color": NAVY})],
                             style={"flex": "1"}),
                    html.Div([html.Div("Spent", style={"fontSize": "7px", "color": MUTED}),
                              html.Strong(_money(item["actual"], True), style={"fontSize": "10px", "color": NAVY})],
                             style={"flex": "1"}),
                    html.Div([html.Div("Forecast", style={"fontSize": "7px", "color": MUTED}),
                              html.Strong(_money(item["forecast"], True), style={"fontSize": "10px", "color": NAVY})],
                             style={"flex": "1"}),
                ], style={"display": "flex", "gap": "8px", "marginTop": "8px"}),
                dbc.Progress(value=min(max(item["actual"] / item["budget"] * 100, 0), 100) if item["budget"] else 0,
                             color="primary", style={"height": "4px", "marginTop": "7px"}),
                html.Div(f"{(item['actual'] / item['budget'] * 100):.1f}% spent · {item['pending']} pending approvals · {item['alerts']} open alerts"
                         if item["budget"] else f"{item['count']} properties",
                         style={"fontSize": "7px", "color": MUTED, "marginTop": "5px"}),
                open_control,
            ], style={"padding": "9px 10px"}),
        ], style={**PANEL, "height": "100%", "borderLeft": f"3px solid {variance_color}"}), xs=12, sm=6, lg=4))

    # Comparison is aggregated at the same product grain as the chart above.
    comparison_rows = []
    for product_name in segment_names:
        item = segments[product_name]
        budget_value = item["budget"]
        actual_value = item["actual"]
        forecast_value = item["forecast"]
        revenue_value = item["revenue"]
        delta = forecast_value - budget_value
        comparison_rows.append({
            "product": product_name,
            "approved_budget": budget_value,
            "spend": actual_value,
            "committed": None,
            "forecast": forecast_value,
            "forecast_vs_budget": delta,
            "revenue": revenue_value if revenue_available else None,
            "margin": (revenue_value - actual_value) if revenue_available else None,
            "pending": item["pending"],
            "open_alerts": item["alerts"],
        })

    return html.Div([
        html.Div([
            html.Div(id="welcome-greeting", style={"display": "none"}),
            html.Div([
                html.Span("▣", style={"fontSize": "21px", "color": "#8cc5e9", "marginRight": "8px"}),
                html.Div([
                    html.Div("Budget Intelligence", style={"fontSize": "12px", "fontWeight": "800", "color": "white"}),
                    html.Div("Property edition", style={"fontSize": "8px", "color": "#dce8f4"}),
                ]),
            ], style={"display": "flex", "alignItems": "center"}),
            html.Div([
                dcc.Link("Dashboard", href=get_relative_path("/"), className="executive-nav-link"),
                html.Span("Executive Dashboard", className="executive-nav-active"),
                dcc.Link("Plan", href=get_relative_path("/new-budget"), className="executive-nav-link"),
            ], style={"display": "flex", "alignItems": "center", "gap": "15px"}),
            html.Div("◉  Workspace user", id="authenticated-user-name", style={"fontSize": "9px", "fontWeight": "600", "color": "white"}),
        ], style={"height": "43px", "background": "#102f4b", "display": "flex",
                  "alignItems": "center", "justifyContent": "space-between", "padding": "0 16px",
                  "gap": "12px", "flexWrap": "wrap"}),
        html.Div([
            html.Div([
                html.Div("OVERVIEW", style={"fontSize": "8px", "fontWeight": "800", "color": MUTED,
                                             "letterSpacing": ".7px"}),
                html.H3(f"Executive Summary · FY{fiscal_year}",
                        style={"fontSize": "17px", "fontWeight": "800", "color": NAVY, "margin": "2px 0"}),
                html.Div("Portfolio budget, spend, forecast and approval performance.",
                         style={"fontSize": "8px", "color": MUTED}),
            ], style={"marginBottom": "9px"}),
            dbc.Row([
                dbc.Col(_metric("Approved budget", _money(approved, True),
                                f"{len(segments)} product types · {len(properties)} properties · FY{fiscal_year}",
                                "#6c8eaa", "▱"), xs=6, md=4, xl=2),
                dbc.Col(_metric("Spend to date", _money(actual, True),
                                f"{utilization:.1f}% of approved budget",
                                "#2f668b", "▤"), xs=6, md=4, xl=2),
                dbc.Col(_metric("Committed", "—",
                                "Commitment data is not available in the current Unity Catalog tables",
                                "#7b8fa3", "☑"), xs=6, md=4, xl=2),
                dbc.Col(_metric("Forecast year-end", _money(forecast, True),
                                f"{(variance / approved * 100):+.1f}% vs approved" if approved else "No approved budget",
                                "#d99a36", "↗"), xs=6, md=4, xl=2),
                dbc.Col(_metric("Budget at risk", _money(risk_budget, True),
                                f"{len(risk_properties)} properties forecast above approved budget",
                                "#c47b36", "◉"), xs=6, md=4, xl=2),
                dbc.Col(_metric("Pending approvals", f"{pending:,}",
                                "Awaiting review · aging is not available",
                                "#7b8fa3", "➤"), xs=6, md=4, xl=2),
            ], className="g-2 mb-2"),
            dbc.Row([
                dbc.Col(_panel("Budget, actual and forecast by product",
                               dcc.Graph(figure=chart, config={"displayModeBar": False},
                                         style={"height": "260px"}),
                               "Approved/planned budget compared with actual and year-end forecast"), xs=12, lg=7),
                dbc.Col(_panel("Needs attention across products",
                               attention_rows or [html.Div("No products currently require attention.",
                                   style={"fontSize": "8px", "color": MUTED, "padding": "8px"})],
                               f"{len(attention_rows)} items"), xs=12, lg=5),
            ], className="g-2 mb-3 align-items-stretch"),
            html.Div([
                html.Div("PRODUCTS", style={"fontSize": "8px", "fontWeight": "800",
                         "letterSpacing": ".6px", "color": MUTED, "marginBottom": "7px"}),
                dbc.Row(segment_cards, className="g-2"),
            ], style={"marginBottom": "12px"}),
            _panel("Comparison table",
                dash_table.DataTable(
                    id="executive-comparison-table",
                    columns=[
                        {"name": "PRODUCT", "id": "product", "type": "text"},
                        {"name": "APPROVED BUDGET", "id": "approved_budget", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "SPENT", "id": "spend", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "COMMITTED", "id": "committed", "type": "text"},
                        {"name": "FORECAST YE", "id": "forecast", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "FORECAST VS BUDGET", "id": "forecast_vs_budget", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "REVENUE", "id": "revenue", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "MARGIN", "id": "margin", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "PENDING", "id": "pending", "type": "numeric"},
                        {"name": "OPEN ALERTS", "id": "open_alerts", "type": "numeric"},
                    ],
                    data=comparison_rows,
                    sort_action="native",
                    sort_mode="multi",
                    sort_by=[{"column_id": "approved_budget", "direction": "asc"}],
                    page_action="native",
                    page_size=6,
                    export_format="csv",
                    export_headers="display",
                    css=[
                        {"selector": ".export",
                         "rule": "position: absolute; top: 8px; right: 10px; z-index: 5; "
                                 "display: inline-flex; align-items: center; gap: 5px; "
                                 "font-size: 0; padding: 5px 10px; "
                                 "border: 1px solid #dfe6ec; border-radius: 7px; "
                                 "background: #fff; color: #173f5f; cursor: pointer;"},
                        {"selector": ".export::before",
                         "rule": "content: '↓'; font-size: 12px; font-weight: 700;"},
                        {"selector": ".export::after",
                         "rule": "content: 'CSV'; font-size: 10px; font-weight: 700; "
                                 "letter-spacing: .2px;"},
                        {"selector": ".dash-spreadsheet-container",
                         "rule": "position: relative; padding-top: 38px;"},
                    ],
                    style_table={"overflowX": "auto", "minWidth": "100%"},
                    style_header={"backgroundColor": NAVY, "color": "white", "fontSize": "8px",
                                  "fontWeight": "800", "letterSpacing": ".2px", "padding": "8px 7px",
                                  "whiteSpace": "nowrap", "border": "none"},
                    style_cell={"fontSize": "8px", "padding": "7px 7px", "whiteSpace": "nowrap",
                                "border": "none", "borderBottom": "1px solid #edf1f4",
                                "color": "#34495e", "textAlign": "right"},
                    style_cell_conditional=[{"if": {"column_id": "product"},
                                             "textAlign": "left", "fontWeight": "700"}],
                    style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#fbfcfd"}],
                    style_as_list_view=True,
                ),
                "Sort any column or export to CSV"),
            html.Div("LIVE UNITY CATALOG DATA · Values unavailable in the current schema are shown as —",
                     style={"fontSize": "7px", "color": "#8a96a2", "textAlign": "center", "padding": "9px"}),
        ], style={"padding": "12px 14px", "maxWidth": "1600px", "margin": "0 auto"}),
    ], style={"background": "#f4f7fa", "minHeight": "100vh", "fontFamily": "Arial, sans-serif"})
