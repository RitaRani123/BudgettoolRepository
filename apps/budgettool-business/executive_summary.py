"""Data-driven executive summary for the property budget portfolio."""
import plotly.graph_objects as go
from dash import dcc, html, get_relative_path
import dash_bootstrap_components as dbc
from services.property_service import get_properties, get_property_kpis

PANEL = {"background": "white", "border": "1px solid #e1e7ed",
         "borderRadius": "11px", "boxShadow": "0 2px 7px rgba(20,45,70,.04)"}


def _metric(label, value, note):
    return dbc.Card(dbc.CardBody([
        html.Div(label.upper(), style={"fontSize": "9px", "fontWeight": "700", "color": "#718096"}),
        html.Div(value, style={"fontSize": "21px", "fontWeight": "800", "color": "#18364f"}),
        html.Div(note, style={"fontSize": "9px", "color": "#83909d"}),
    ], style={"padding": "12px"}), style={**PANEL, "height": "100%"})


def layout():
    """Build the executive page from live Unity Catalog records."""
    fiscal_year = int(__import__("os").environ.get("BUDGET_FISCAL_YEAR", "2026"))
    k = get_property_kpis(fiscal_year)
    properties = get_properties(fiscal_year)
    approved = k["approved_budget"]
    actual = k["actual_spend"]
    forecast = k["forecast_year_end"]
    pct = actual / approved * 100 if approved else 0

    type_totals = {}
    for p in properties:
        key = p.get("kind") or "Unclassified"
        item = type_totals.setdefault(key, {"budget": 0.0, "actual": 0.0, "forecast": 0.0})
        item["budget"] += float(p.get("amount") or 0)
        item["actual"] += float(p.get("actual_amount") or 0)
        item["forecast"] += float(p.get("forecast_year_end") or 0)

    categories = sorted(type_totals)
    fig = go.Figure()
    fig.add_bar(name="Budget", x=categories, y=[type_totals[x]["budget"] / 1_000_000 for x in categories])
    fig.add_bar(name="Actual", x=categories, y=[type_totals[x]["actual"] / 1_000_000 for x in categories])
    fig.add_bar(name="Forecast", x=categories, y=[type_totals[x]["forecast"] / 1_000_000 for x in categories])
    fig.update_layout(barmode="group", height=300, margin={"l": 35, "r": 12, "t": 10, "b": 45},
                      paper_bgcolor="white", plot_bgcolor="white",
                      font={"family": "Arial, sans-serif", "size": 9, "color": "#647486"},
                      yaxis={"title": "USD millions", "gridcolor": "#edf1f4"},
                      legend={"orientation": "h", "y": 1.12, "x": 0})

    attention = [
        html.Div([
            html.Span(f"{p['name']} · {p['status']}", style={"fontSize": "10px", "color": "#49596a"}),
            html.Span(p.get("detail") or "", style={"fontSize": "9px", "color": "#83909d"}),
        ], style={"display": "flex", "flexDirection": "column", "gap": "2px",
                  "background": "#f7f9fb", "borderRadius": "7px", "padding": "8px", "marginBottom": "6px"})
        for p in properties if p.get("status") in ("In review", "Rejected", "No budget")
    ][:10]

    return html.Div([
        html.Div([
            dcc.Link("← Property dashboard", href=get_relative_path("/"),
                     style={"color": "#dce8f4", "textDecoration": "none", "fontSize": "11px"}),
            html.Span("  /  Executive Summary", style={"color": "white", "fontSize": "11px"}),
        ], style={"background": "#102f4b", "padding": "17px 20px"}),
        html.Div([
            html.Div("PORTFOLIO OVERVIEW", style={"fontSize": "9px", "fontWeight": "800",
                     "color": "#607487", "letterSpacing": ".7px"}),
            html.H3(f"FY{fiscal_year} Executive Summary",
                    style={"fontSize": "21px", "fontWeight": "800", "color": "#18364f", "margin": "3px 0"}),
            html.Div("Property portfolio performance sourced from Unity Catalog Delta tables.",
                     style={"fontSize": "10px", "color": "#718092", "marginBottom": "13px"}),
            dbc.Row([
                dbc.Col(_metric("Approved budget", f"${approved:,.0f}", "Approved property budgets"), xs=6, md=3),
                dbc.Col(_metric("Actual spend", f"${actual:,.0f}", f"{pct:.1f}% of approved"), xs=6, md=3),
                dbc.Col(_metric("Year-end forecast", f"${forecast:,.0f}",
                                f"{((forecast / approved - 1) * 100):+.1f}% vs approved" if approved else "No approved budget"), xs=6, md=3),
                dbc.Col(_metric("Pending approvals", f"{k['pending_approvals']:,}", "Budgets awaiting review"), xs=6, md=3),
            ], className="g-2 mb-3"),
            dbc.Row([
                dbc.Col(dbc.Card([
                    dbc.CardHeader("Budget, actual and forecast by property type",
                                   style={"fontSize": "11px", "fontWeight": "800", "background": "white"}),
                    dbc.CardBody(dcc.Graph(figure=fig, config={"displayModeBar": False}))
                ], style={**PANEL, "height": "100%"}), xs=12, lg=7),
                dbc.Col(dbc.Card([
                    dbc.CardHeader("Properties requiring attention",
                                   style={"fontSize": "11px", "fontWeight": "800", "background": "white"}),
                    dbc.CardBody(attention or [html.Div("No properties currently require attention.",
                        style={"fontSize": "10px", "color": "#718096"})])
                ], style={**PANEL, "height": "100%"}), xs=12, lg=5),
            ], className="g-3"),
            html.Div(f"LIVE UNITY CATALOG DATA · {len(properties)} properties · FY{fiscal_year}",
                     style={"fontSize": "9px", "color": "#8a96a2", "textAlign": "center", "padding": "14px"})
        ], style={"padding": "16px", "maxWidth": "1500px", "margin": "0 auto"})
    ], style={"background": "#f3f6f9", "minHeight": "100vh", "fontFamily": "Arial, sans-serif"})
