"""Executive dashboard for the property budget portfolio.

All financial values are derived from the existing Unity Catalog budget tables.
The dashboard groups records by property_type because that is the available
business dimension in the current application schema.
"""
import os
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
        segment = prop.get("kind") or "Unclassified"
        row = segments.setdefault(segment, {
            "count": 0, "budget": 0.0, "actual": 0.0, "forecast": 0.0,
            "pending": 0, "alerts": 0,
        })
        budget_value = float(prop.get("amount") or 0)
        actual_value = float(prop.get("actual_amount") or 0)
        forecast_value = float(prop.get("forecast_year_end") or 0)
        row["count"] += 1
        row["budget"] += budget_value
        row["actual"] += actual_value
        row["forecast"] += forecast_value
        if str(prop.get("status") or "").casefold() == "in review":
            row["pending"] += 1
        if forecast_value > budget_value and budget_value > 0:
            row["alerts"] += 1
            risk_properties.append(prop)
        if str(prop.get("status") or "").casefold() in ("in review", "rejected", "no budget") or (
            forecast_value > budget_value and budget_value > 0
        ):
            attention_properties.append(prop)

    risk_budget = sum(float(prop.get("amount") or 0) for prop in risk_properties)
    segment_names = sorted(segments)
    chart = go.Figure()
    chart.add_bar(name="Approved / planned", x=segment_names,
                  y=[segments[x]["budget"] / 1_000_000 for x in segment_names],
                  marker_color="#c8d7e4")
    chart.add_bar(name="Actual spend", x=segment_names,
                  y=[segments[x]["actual"] / 1_000_000 for x in segment_names],
                  marker_color="#285d83")
    chart.add_bar(name="Forecast", x=segment_names,
                  y=[segments[x]["forecast"] / 1_000_000 for x in segment_names],
                  marker_color="#e8a23b")
    chart.update_layout(
        barmode="group", height=230,
        margin={"l": 28, "r": 8, "t": 8, "b": 35},
        paper_bgcolor="white", plot_bgcolor="white",
        font={"family": "Arial, sans-serif", "size": 8, "color": "#617386"},
        yaxis={"title": "USD millions", "gridcolor": "#edf1f4", "tickfont": {"size": 7}},
        xaxis={"tickfont": {"size": 8}, "showgrid": False},
        legend={"orientation": "h", "y": 1.12, "x": 0, "font": {"size": 7}},
        bargap=.28, bargroupgap=.08,
    )

    attention_rows = []
    for prop in attention_properties[:8]:
        status = str(prop.get("status") or "Review")
        status_color = "#b42318" if status in ("Rejected", "No budget") else "#9a6700"
        attention_rows.append(html.Div([
            html.Div([
                html.Div(str(prop.get("name") or "Property"),
                         style={"fontSize": "8px", "fontWeight": "700", "color": "#34495e"}),
                html.Div(f"{status} · {prop.get('detail') or 'Review budget status'}",
                         style={"fontSize": "7px", "color": MUTED}),
            ], style={"minWidth": "0", "display": "flex", "flexDirection": "column", "gap": "2px"}),
            dcc.Link("View", href=get_relative_path(f"/property/{prop.get('property_id')}"),
                     style={"fontSize": "7px", "fontWeight": "700", "color": BLUE,
                            "border": f"1px solid {BORDER}", "borderRadius": "5px",
                            "padding": "3px 8px", "textDecoration": "none"}),
        ], style={"display": "flex", "alignItems": "center", "justifyContent": "space-between",
                  "gap": "8px", "padding": "6px 7px", "marginBottom": "5px",
                  "borderLeft": f"3px solid {status_color}", "background": "#f7f9fb",
                  "borderRadius": "5px"}))

    segment_cards = []
    for name in segment_names:
        item = segments[name]
        variance_pct = ((item["forecast"] / item["budget"] - 1) * 100) if item["budget"] else 0
        variance_color = "#16804a" if variance_pct <= 0 else "#b54708"
        segment_cards.append(dbc.Col(dbc.Card([
            dbc.CardBody([
                html.Div(name, style={"fontSize": "9px", "fontWeight": "800", "color": NAVY}),
                html.Div(f"{item['count']} properties", style={"fontSize": "7px", "color": MUTED}),
                html.Div([
                    html.Div([html.Span("Budget", style={"color": MUTED}),
                              html.Strong(_money(item["budget"], True), style={"float": "right"})],
                             style={"fontSize": "8px", "marginTop": "8px"}),
                    html.Div([html.Span("Actual", style={"color": MUTED}),
                              html.Strong(_money(item["actual"], True), style={"float": "right"})],
                             style={"fontSize": "8px", "marginTop": "4px"}),
                    html.Div([html.Span("Forecast", style={"color": MUTED}),
                              html.Strong(_money(item["forecast"], True), style={"float": "right"})],
                             style={"fontSize": "8px", "marginTop": "4px"}),
                ]),
                dbc.Progress(value=min(max(item["actual"] / item["budget"] * 100, 0), 100) if item["budget"] else 0,
                             color="primary", style={"height": "5px", "marginTop": "8px"}),
                html.Div([
                    html.Span(f"{variance_pct:+.1f}% forecast variance",
                              style={"fontSize": "7px", "fontWeight": "700", "color": variance_color}),
                    html.Span(f"{item['pending']} pending · {item['alerts']} alerts",
                              style={"fontSize": "7px", "color": MUTED, "float": "right"}),
                ], style={"marginTop": "6px"}),
            ], style={"padding": "10px 11px"}),
        ], style={**PANEL, "height": "100%", "borderTop": "3px solid #9bb4c8"}), xs=12, sm=6, lg=4))

    comparison_rows = []
    for prop in properties:
        budget_value = float(prop.get("amount") or 0)
        actual_value = float(prop.get("actual_amount") or 0)
        forecast_value = float(prop.get("forecast_year_end") or 0)
        delta = forecast_value - budget_value
        status = str(prop.get("status") or "No budget")
        comparison_rows.append({
            "property": str(prop.get("name") or "—"),
            "approved_budget": budget_value,
            "spend": actual_value,
            "committed": "—",
            "forecast": forecast_value,
            "forecast_vs_budget": delta,
            "revenue": "—",
            "margin": "—",
            "pending": 1 if status == "In review" else 0,
            "open_alerts": 1 if forecast_value > budget_value and budget_value > 0 else 0,
        })

    return html.Div([
        html.Div([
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
            html.Div("◉  Demo Administrator", style={"fontSize": "9px", "fontWeight": "600", "color": "white"}),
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
                dbc.Col(_panel("Budget, spend and forecast by property type",
                               dcc.Graph(figure=chart, config={"displayModeBar": False},
                                         style={"height": "230px"}),
                               "Approved/planned budget compared with actual and year-end forecast"), xs=12, lg=7),
                dbc.Col(_panel("Needs attention across portfolio",
                               attention_rows or [html.Div("No properties currently require attention.",
                                   style={"fontSize": "8px", "color": MUTED, "padding": "8px"})],
                               f"{len(attention_properties)} properties need review"), xs=12, lg=5),
            ], className="g-2 mb-3"),
            html.Div([
                html.Div("PORTFOLIO SEGMENTS", style={"fontSize": "8px", "fontWeight": "800",
                         "letterSpacing": ".6px", "color": MUTED, "marginBottom": "7px"}),
                dbc.Row(segment_cards, className="g-2"),
            ], style={"marginBottom": "12px"}),
            _panel("Comparison table",
                dash_table.DataTable(
                    id="executive-comparison-table",
                    columns=[
                        {"name": "PROPERTY", "id": "property", "type": "text"},
                        {"name": "APPROVED BUDGET", "id": "approved_budget", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "SPENT", "id": "spend", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "COMMITTED", "id": "committed", "type": "text"},
                        {"name": "FORECAST YE", "id": "forecast", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "FORECAST VS BUDGET", "id": "forecast_vs_budget", "type": "numeric", "format": {"specifier": "$,.0f"}},
                        {"name": "REVENUE", "id": "revenue", "type": "text"},
                        {"name": "MARGIN", "id": "margin", "type": "text"},
                        {"name": "PENDING", "id": "pending", "type": "numeric"},
                        {"name": "OPEN ALERTS", "id": "open_alerts", "type": "numeric"},
                    ],
                    data=comparison_rows,
                    sort_action="native",
                    sort_mode="multi",
                    sort_by=[{"column_id": "approved_budget", "direction": "asc"}],
                    page_action="none",
                    style_table={"overflowX": "auto"},
                    style_header={"backgroundColor": NAVY, "color": "white", "fontSize": "7px",
                                  "fontWeight": "800", "letterSpacing": ".25px", "padding": "8px 7px",
                                  "whiteSpace": "nowrap", "border": "none"},
                    style_cell={"fontSize": "8px", "padding": "7px 8px", "whiteSpace": "nowrap",
                                "border": "none", "borderBottom": "1px solid #edf1f4",
                                "color": "#34495e", "textAlign": "right"},
                    style_cell_conditional=[{"if": {"column_id": "property"},
                                             "textAlign": "left", "fontWeight": "700"}],
                    style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#fbfcfd"}],
                    style_as_list_view=True,
                ),
                f"{len(properties)} properties · FY{fiscal_year} · Select any column heading to sort"),
            html.Div("LIVE UNITY CATALOG DATA · Values unavailable in the current schema are shown as —",
                     style={"fontSize": "7px", "color": "#8a96a2", "textAlign": "center", "padding": "9px"}),
        ], style={"padding": "12px 14px", "maxWidth": "1600px", "margin": "0 auto"}),
    ], style={"background": "#f1f4f8", "minHeight": "100vh", "fontFamily": "Arial, sans-serif"})
