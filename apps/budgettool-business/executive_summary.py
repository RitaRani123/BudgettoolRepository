"""Executive Summary page for the Budget Intelligence app.

This page is intentionally isolated from the existing property dashboard.
Figures mirror the supplied visual reference and are demo/sample values.
"""
import plotly.graph_objects as go
from dash import dcc, html, get_relative_path
import dash_bootstrap_components as dbc


NAV = {
    "color": "#dce8f4",
    "fontSize": "12px",
    "fontWeight": "600",
    "padding": "8px 11px",
    "textDecoration": "none",
    "whiteSpace": "nowrap",
}
PANEL = {
    "background": "#ffffff",
    "border": "1px solid #e1e7ed",
    "borderRadius": "11px",
    "boxShadow": "0 2px 7px rgba(20,45,70,.04)",
}


def _metric(title, value, note, icon, tint):
    return dbc.Card(
        dbc.CardBody(
            html.Div(
                [
                    html.Div(
                        [
                            html.Div(title.upper(), style={"fontSize": "9px", "fontWeight": "700", "color": "#718096", "letterSpacing": ".35px"}),
                            html.Div(value, style={"fontSize": "21px", "fontWeight": "800", "color": "#18364f", "lineHeight": "1.35"}),
                            html.Div(note, style={"fontSize": "9px", "color": "#83909d"}),
                        ]
                    ),
                    html.Div(icon, style={"background": tint, "color": "#285d7e", "borderRadius": "9px", "padding": "9px 11px", "fontSize": "17px"}),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "gap": "8px"},
            ),
            style={"padding": "10px 12px"},
        ),
        style={**PANEL, "height": "100%"},
    )


def _attention(text, tone="danger"):
    palettes = {
        "danger": ("#fff0ef", "#a8332c", "●"),
        "warning": ("#fff7e8", "#946b22", "⌛"),
        "info": ("#eef5fb", "#376b8e", "↗"),
    }
    bg, fg, mark = palettes[tone]
    return html.Div(
        [
            html.Span(mark, style={"color": fg, "fontSize": "11px", "marginRight": "7px"}),
            html.Span(text, style={"fontSize": "10px", "color": "#49596a", "flex": "1"}),
            dbc.Button("View  ›", size="sm", color="light", outline=True, style={"fontSize": "9px", "padding": "1px 7px", "borderColor": "#dce3e9"}),
        ],
        style={"display": "flex", "alignItems": "center", "gap": "5px", "background": bg, "borderRadius": "7px", "padding": "6px 8px", "marginBottom": "6px"},
    )


def _product(name, description, budget, spent, forecast, variance, tone="good"):
    color = "#2f8052" if tone == "good" else "#c58a2b"
    pct = min(100, round((spent / budget) * 100)) if budget else 0
    return dbc.Card(
        dbc.CardBody(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.Span("▦", style={"background": "#edf3f8", "color": "#37658b", "borderRadius": "7px", "padding": "6px 8px", "marginRight": "8px"}),
                                html.Div(
                                    [
                                        html.Div(name, style={"fontSize": "11px", "fontWeight": "800", "color": "#233b50"}),
                                        html.Div(description, style={"fontSize": "8px", "color": "#8793a0"}),
                                    ]
                                ),
                            ],
                            style={"display": "flex", "alignItems": "center", "minWidth": "0"},
                        ),
                        html.Span(variance, style={"fontSize": "8px", "fontWeight": "700", "color": color, "background": "#edf7ef" if tone == "good" else "#fff5e6", "padding": "4px 6px", "borderRadius": "12px", "whiteSpace": "nowrap"}),
                    ],
                    style={"display": "flex", "justifyContent": "space-between", "alignItems": "flex-start", "gap": "6px", "marginBottom": "11px"},
                ),
                dbc.Row(
                    [
                        dbc.Col([html.Div("Budget", style={"fontSize": "8px", "color": "#84909c"}), html.Div(budget, style={"fontSize": "12px", "fontWeight": "800", "color": "#253c50"})]),
                        dbc.Col([html.Div("Spent", style={"fontSize": "8px", "color": "#84909c"}), html.Div(spent, style={"fontSize": "12px", "fontWeight": "800", "color": "#253c50"})]),
                        dbc.Col([html.Div("Forecast", style={"fontSize": "8px", "color": "#84909c"}), html.Div(forecast, style={"fontSize": "12px", "fontWeight": "800", "color": "#253c50"})]),
                    ],
                    className="g-1",
                ),
                html.Div(style={"height": "5px", "background": "#e8edf2", "borderRadius": "5px", "marginTop": "9px", "overflow": "hidden"}, children=html.Div(style={"height": "5px", "width": f"{pct}%", "background": "#285b7e", "borderRadius": "5px"})),
                html.Div(f"{pct:.1f}% spent · Open product summary", style={"fontSize": "8px", "color": "#84909c", "marginTop": "5px"}),
            ],
            style={"padding": "11px 12px"},
        ),
        style={**PANEL, "height": "100%", "borderLeft": f"3px solid {color}"},
    )


def layout():
    products = [
        ("Property", "Property portfolio budgets: rental income, operating costs, maintenance, utilities, leases and capital projects", "$19.2M", "$14.9M", "$19.7M", "+2.5% over", "good"),
        ("Manufacturing", "Production costs, raw materials, labour, machinery, overheads and cost centres", "$6.8M", "$5.4M", "$7.2M", "+4.9% over", "good"),
        ("IT Services", "Project budgets, utilization, cloud costs, licences and project profitability", "$10.7M", "$8.4M", "$11.3M", "+5.6% over", "warn"),
        ("Retail", "Store budgets, inventory, sales forecasts, staffing, promotions and store profitability", "$15.0M", "$10.7M", "$15.6M", "+3.6% over", "good"),
        ("Logistics", "Fleet, fuel, transport, warehouse operations, route costs and delivery profitability", "$13.1M", "$10.5M", "$14.1M", "+7.1% over", "warn"),
        ("Healthcare", "Hospital and clinic budgets, departmental spend, staffing, supplies and multi-facility reporting", "$20.4M", "$16.1M", "$21.4M", "+5.2% over", "warn"),
    ]
    categories = ["Property", "Manufacturing", "IT Services", "Retail", "Logistics", "Healthcare"]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Approved budget", x=categories, y=[19.2, 6.8, 10.7, 15.0, 13.1, 20.4], marker_color="#c6d4e1"))
    fig.add_trace(go.Bar(name="Spent to date", x=categories, y=[14.9, 5.4, 8.4, 10.7, 10.5, 16.1], marker_color="#24577c"))
    fig.add_trace(go.Bar(name="Forecast year-end", x=categories, y=[19.7, 7.2, 11.3, 15.6, 14.1, 21.4], marker_color="#e5a23b"))
    fig.update_layout(
        barmode="group",
        margin={"l": 42, "r": 12, "t": 12, "b": 48},
        height=270,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font={"family": "Arial, sans-serif", "size": 9, "color": "#647486"},
        legend={"orientation": "h", "y": -0.28, "x": 0.22, "font": {"size": 8}},
        yaxis={"title": None, "ticksuffix": "M", "gridcolor": "#edf1f4", "zeroline": False},
        xaxis={"tickfont": {"size": 8}, "showgrid": False},
        bargap=0.22,
        bargroupgap=0.08,
    )

    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Span("▣", style={"fontSize": "24px", "color": "#8cc5e9", "marginRight": "8px"}),
                            html.Div([html.Div("Budget Intelligence", style={"fontSize": "13px", "fontWeight": "800"}), html.Div("Property edition", style={"fontSize": "8px", "opacity": ".75"})]),
                        ],
                        style={"display": "flex", "alignItems": "center", "minWidth": "220px"},
                    ),
                    html.Div(
                        [
                            dcc.Link("◉  Dashboard", href=get_relative_path("/"), style=NAV),
                            dcc.Link("▤  Plan", href="/", style=NAV),
                            dcc.Link("◩  Analyze", href="/", style=NAV),
                            dcc.Link("◇  Control", href="/", style=NAV),
                            dcc.Link("▦  Executive Summary", href=get_relative_path("/executive-summary"), style={**NAV, "background": "#244e6d", "borderRadius": "8px", "color": "#ffffff"}),
                        ],
                        style={"display": "flex", "alignItems": "center", "justifyContent": "center", "flex": "1", "gap": "4px", "overflowX": "auto"},
                    ),
                    html.Div("🔔  34     ◉  Demo Administrator", style={"fontSize": "10px", "fontWeight": "600", "whiteSpace": "nowrap"}),
                ],
                style={"minHeight": "52px", "background": "#102f4b", "color": "white", "display": "flex", "alignItems": "center", "padding": "0 18px", "gap": "12px"},
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Div("OVERVIEW", style={"fontSize": "9px", "fontWeight": "800", "color": "#5c7184", "letterSpacing": ".7px"}),
                            html.H4("Executive Summary", style={"fontSize": "20px", "fontWeight": "800", "color": "#18364f", "margin": "2px 0"}),
                            html.Div("All six products in one view: budget, spend, forecast, margin and what needs attention.", style={"fontSize": "10px", "color": "#718092"}),
                        ],
                        style={"marginBottom": "12px"},
                    ),
                    dbc.Row(
                        [
                            dbc.Col(_metric("Approved budget", "$85.3M", "6 of 6 products · FY2026", "▣", "#eaf2fb"), xs=6, md=2),
                            dbc.Col(_metric("Spent to date", "$65.9M", "77.2% of budget", "▤", "#e8f5f0"), xs=6, md=2),
                            dbc.Col(_metric("Open purchase orders", "$1.0M", "Committed spend", "▧", "#edf3f8"), xs=6, md=2),
                            dbc.Col(_metric("Forecast year-end", "$89.2M", "+4.6% vs approved", "⌁", "#fff3df"), xs=6, md=2),
                            dbc.Col(_metric("Revenue · margin", "$98.1M", "Forecast margin $8.8M", "♧", "#eaf5ed"), xs=6, md=2),
                            dbc.Col(_metric("Pending approvals", "15", "8 waiting more than 7 days", "⌛", "#fff4e2"), xs=6, md=2),
                        ],
                        className="g-2 mb-3",
                    ),
                    dbc.Row(
                        [
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader([html.Div("Budget, actual and forecast by product", style={"fontSize": "11px", "fontWeight": "800", "color": "#263e53"}), html.Div("FY2026 expenditure · approved budget units", style={"fontSize": "8px", "color": "#8793a0"})], style={"background": "white", "padding": "10px 13px"}),
                                        dbc.CardBody(dcc.Graph(figure=fig, config={"displayModeBar": False}, style={"height": "270px"}), style={"padding": "0 8px 4px"}),
                                    ],
                                    style={**PANEL, "height": "100%"},
                                ),
                                xs=12,
                                lg=7,
                            ),
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader([html.Div("Needs attention across products", style={"fontSize": "11px", "fontWeight": "800", "color": "#263e53"}), html.Div("7 items", style={"fontSize": "8px", "color": "#8793a0"})], style={"background": "white", "padding": "10px 13px"}),
                                        dbc.CardBody(
                                            [
                                                _attention("IT Services has 1 critical alert: Forecast overrun. Cloud & Infrastructure", "danger"),
                                                _attention("Logistics has 2 critical alerts: Forecast overrun. Fleet Maintenance", "danger"),
                                                _attention("Healthcare has 1 critical alert: Emergency & Critical Care is over budget", "danger"),
                                                _attention("Property has 8 approvals waiting more than 7 days", "warning"),
                                                _attention("IT Services is forecast +5.6% vs approved ($588K)", "warning"),
                                                _attention("Logistics is forecast +7.1% vs approved ($927.2K)", "warning"),
                                                _attention("Healthcare is forecast +5.2% vs approved ($1.1M)", "warning"),
                                            ],
                                            style={"padding": "10px"},
                                        ),
                                    ],
                                    style={**PANEL, "height": "100%"},
                                ),
                                xs=12,
                                lg=5,
                            ),
                        ],
                        className="g-3 mb-3",
                    ),
                    html.Div("PRODUCTS", style={"fontSize": "9px", "fontWeight": "800", "color": "#607487", "letterSpacing": ".7px", "margin": "2px 0 8px"}),
                    dbc.Row([dbc.Col(_product(*item), xs=12, md=6, lg=4) for item in products], className="g-3"),
                    html.Div("DEMO ENVIRONMENT · Figures shown are illustrative sample values based on the supplied design reference.", style={"fontSize": "8px", "color": "#8a96a2", "textAlign": "center", "padding": "14px"}),
                ],
                style={"padding": "14px 16px", "maxWidth": "1600px", "margin": "0 auto"},
            ),
        ],
        style={"background": "#f3f6f9", "minHeight": "100vh", "fontFamily": "Arial, sans-serif"},
    )
