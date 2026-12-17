"""Property detail page for the Budget Intelligence app."""
import os
import calendar
from datetime import date, datetime
from dash import dcc, html, get_relative_path
import plotly.graph_objects as go
from database.databricks_connection import query_rows
from services.property_service import get_properties

CATALOG_SCHEMA = "budget_catalog.budget_schema"
PRIMARY = "#17496b"


def _property_id_sql(value):
    value = str(value or "").strip()
    if not value or len(value) > 128:
        raise ValueError("Invalid property identifier.")
    if value.isdigit():
        return value
    return "'" + value.replace("'", "''") + "'"


def _money(value):
    try:
        return f"${float(value or 0):,.2f}"
    except (TypeError, ValueError):
        return "—"


def _pretty(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def _section_table(title, rows, preferred_columns=None):
    if not rows:
        return html.Div([
            html.H6(title, style={"fontSize": "13px", "fontWeight": "700", "color": PRIMARY}),
            html.Div("No records available.", style={"fontSize": "11px", "color": "#788696",
                                                     "padding": "12px 0"})
        ], style={"marginBottom": "16px"})
    columns = preferred_columns or list(rows[0].keys())
    columns = [column for column in columns if column in rows[0]][:8]
    return html.Div([
        html.H6(title, style={"fontSize": "13px", "fontWeight": "700", "color": PRIMARY}),
        html.Div(html.Table([
            html.Thead(html.Tr([
                html.Th(column.replace("_", " ").title(),
                        style={"background": "#edf3f8", "padding": "9px",
                               "fontSize": "10px", "textAlign": "left"})
                for column in columns
            ])),
            html.Tbody([
                html.Tr([
                    html.Td(_pretty(row.get(column)),
                            style={"padding": "9px", "fontSize": "10px",
                                   "borderBottom": "1px solid #edf0f3"})
                    for column in columns
                ]) for row in rows
            ])
        ], style={"width": "100%", "borderCollapse": "collapse", "minWidth": "650px"}),
        style={"overflowX": "auto", "border": "1px solid #e3e9ee", "borderRadius": "8px"}),
    ], style={"marginBottom": "18px"})


def _monthly_actual_chart(actuals, annual_budget, annual_forecast):
    """Show monthly actuals alongside evenly allocated annual budget/forecast references.

    The source tables contain monthly actuals, but budget and forecast tables only
    contain annual totals. Their monthly bars are therefore annual totals / 12,
    clearly identified as evenly allocated monthly reference values.
    """
    monthly_actuals = {month: 0.0 for month in range(1, 13)}
    for row in actuals:
        period = row.get("period_start")
        try:
            if isinstance(period, (date, datetime)):
                month = period.month
            else:
                month = datetime.fromisoformat(str(period)[:10]).month
            monthly_actuals[month] += float(row.get("actual_amount") or 0)
        except (TypeError, ValueError):
            continue

    months = [calendar.month_abbr[month] for month in range(1, 13)]
    monthly_budget = float(annual_budget or 0) / 12
    monthly_forecast = float(annual_forecast or 0) / 12
    monthly_actual_values = [monthly_actuals[month] for month in range(1, 13)]
    monthly_budget_values = [monthly_budget] * 12
    monthly_forecast_values = [monthly_forecast] * 12
    # Repeat the full month's breakdown on every bar so hovering any series
    # reveals Budget, Actual and Forecast together in one table-like tooltip.
    hover_rows = [
        [monthly_budget_values[index], monthly_actual_values[index], monthly_forecast_values[index]]
        for index in range(12)
    ]
    monthly_hover = (
        "<b>%{x} · Monthly values</b><br>"
        "────────────────────<br>"
        "Budget&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; $%{customdata[0]:,.2f}<br>"
        "Actual&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; $%{customdata[1]:,.2f}<br>"
        "Forecast&nbsp;&nbsp;&nbsp; $%{customdata[2]:,.2f}"
        "<extra></extra>"
    )
    figure = go.Figure()
    figure.add_trace(go.Bar(
        x=months, y=monthly_budget_values, name="Budget",
        marker_color="#8aa6bd", customdata=hover_rows,
        hovertemplate=monthly_hover,
    ))
    figure.add_trace(go.Bar(
        x=months, y=monthly_actual_values, name="Actual",
        marker_color="#2878a8", customdata=hover_rows,
        hovertemplate=monthly_hover,
    ))
    figure.add_trace(go.Bar(
        x=months, y=monthly_forecast_values, name="Forecast",
        marker_color="#e0a64b", customdata=hover_rows,
        hovertemplate=monthly_hover,
    ))
    figure.update_layout(
        barmode="group",
        height=310,
        margin={"l": 55, "r": 20, "t": 18, "b": 40},
        paper_bgcolor="white",
        plot_bgcolor="white",
        showlegend=True,
        legend={"orientation": "h", "y": 1.12, "x": 0},
        yaxis={"title": "Expenditure", "tickprefix": "$", "gridcolor": "#edf1f5"},
        xaxis={"title": "", "categoryorder": "array", "categoryarray": months},
        font={"family": "Arial, sans-serif", "color": "#425466", "size": 11},
        hovermode="closest",
    )
    return html.Div([
        html.Div([
            html.Div([
                html.H6("Budget vs actual by month",
                        style={"fontSize": "14px", "fontWeight": "700", "color": PRIMARY,
                               "margin": "0 0 4px"}),
                html.Div("Monthly budget, actual and forecast comparison",
                         style={"fontSize": "10px", "color": "#788696"}),
            ]),
            html.Div([
                html.Div([
                    html.Div("ANNUAL APPROVED BUDGET",
                             style={"fontSize": "8px", "fontWeight": "700", "color": "#788696"}),
                    html.Div(_money(annual_budget),
                             style={"fontSize": "14px", "fontWeight": "700", "color": "#18344b"}),
                ], style={"padding": "8px 11px", "background": "#f2f6fa", "borderRadius": "7px"}),
                html.Div([
                    html.Div("YEAR-END FORECAST",
                             style={"fontSize": "8px", "fontWeight": "700", "color": "#788696"}),
                    html.Div(_money(annual_forecast),
                             style={"fontSize": "14px", "fontWeight": "700", "color": "#18344b"}),
                ], style={"padding": "8px 11px", "background": "#f2f6fa", "borderRadius": "7px"}),
            ], style={"display": "flex", "gap": "8px", "flexWrap": "wrap"}),
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center",
                  "gap": "12px", "flexWrap": "wrap", "marginBottom": "8px"}),
        dcc.Graph(figure=figure, config={"displayModeBar": False}, responsive=True),
        html.Div("Actual bars use recorded monthly spending. The source stores budget and forecast as annual totals, so those two series are shown as evenly allocated monthly reference values (annual total ÷ 12), not as recorded monthly plans.",
                 style={"fontSize": "9px", "color": "#788696", "marginTop": "-8px"}),
    ], style={"background": "white", "border": "1px solid #e0e6eb",
              "borderRadius": "10px", "padding": "16px", "marginBottom": "16px"})

def layout(property_id):
    fiscal_year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    try:
        property_sql = _property_id_sql(property_id)
        summary_rows = get_properties(fiscal_year=fiscal_year)
        property_row = next(
            (row for row in summary_rows if str(row.get("property_id")) == str(property_id)),
            None
        )
        if property_row is None:
            return html.Div([
                dcc.Link("← Back to Properties", href=get_relative_path("/"),
                         style={"color": PRIMARY, "fontSize": "12px"}),
                html.H4("Property not found", style={"marginTop": "20px"}),
                html.Div("This property may no longer exist or may not be available for this fiscal year.",
                         style={"color": "#68788a", "fontSize": "12px"})
            ], style={"padding": "28px", "background": "#f3f6f9", "minHeight": "100vh"})

        property_info = query_rows(
            f"SELECT * FROM {CATALOG_SCHEMA}.properties "
            f"WHERE property_id = {property_sql} AND fiscal_year = {fiscal_year}"
        )
        budgets = query_rows(
            f"SELECT * FROM {CATALOG_SCHEMA}.budgets "
            f"WHERE property_id = {property_sql} AND fiscal_year = {fiscal_year} "
            "ORDER BY budget_id"
        )
        actuals = query_rows(
            f"SELECT a.* FROM {CATALOG_SCHEMA}.budget_actuals a "
            f"INNER JOIN {CATALOG_SCHEMA}.budgets b ON a.budget_id = b.budget_id "
            f"WHERE a.property_id = {property_sql} AND b.fiscal_year = {fiscal_year} "
            "ORDER BY a.period_start"
        )
        forecasts = query_rows(
            f"SELECT * FROM {CATALOG_SCHEMA}.budget_forecasts "
            f"WHERE property_id = {property_sql} AND fiscal_year = {fiscal_year} "
            "ORDER BY budget_id"
        )
        approvals = query_rows(
            f"SELECT a.* FROM {CATALOG_SCHEMA}.budget_approvals a "
            f"INNER JOIN {CATALOG_SCHEMA}.budgets b ON a.budget_id = b.budget_id "
            f"WHERE b.property_id = {property_sql} AND b.fiscal_year = {fiscal_year} "
            "ORDER BY a.updated_date DESC"
        )
    except Exception as exc:
        return html.Div([
            dcc.Link("← Back to Properties", href=get_relative_path("/"),
                     style={"color": PRIMARY, "fontSize": "12px"}),
            html.H4("Unable to load property details", style={"marginTop": "18px"}),
            html.Div(str(exc), style={"color": "#a9322b", "fontSize": "11px",
                                      "background": "#fff0ef", "padding": "12px",
                                      "borderRadius": "8px"})
        ], style={"padding": "28px", "background": "#f3f6f9", "minHeight": "100vh"})

    approved_amount = sum(float(row.get("budget_amount") or 0)
                          for row in budgets if row.get("budget_status") == "Approved")
    total_actuals = sum(float(row.get("actual_amount") or 0) for row in actuals)
    total_forecast = sum(float(row.get("forecast_year_end") or 0) for row in forecasts)
    info = property_info[0] if property_info else {}
    info_items = [(key.replace("_", " ").title(), value)
                  for key, value in info.items()
                  if key not in ("property_id", "fiscal_year") and value is not None]

    def metric(label, value, note):
        return html.Div([
            html.Div(label.upper(), style={"fontSize": "9px", "fontWeight": "700", "color": "#718096"}),
            html.Div(value, style={"fontSize": "20px", "fontWeight": "750", "color": "#18344b",
                                  "margin": "5px 0"}),
            html.Div(note, style={"fontSize": "9px", "color": "#8794a2"})
        ], style={"background": "white", "border": "1px solid #e0e6eb",
                  "borderRadius": "10px", "padding": "14px", "minWidth": "0"})

    return html.Div([
        html.Div([
            html.Div([
                html.Div("BUDGET INTELLIGENCE  /  PROPERTY DETAILS",
                         style={"fontSize": "9px", "letterSpacing": "1px", "color": "#b9d5e8"}),
                html.H4(property_row["name"], style={"fontWeight": "800", "margin": "7px 0 3px"}),
                html.Div(f'{property_row.get("kind", "Property")} · {property_row.get("city", "")}',
                         style={"fontSize": "11px", "opacity": ".85"}),
            ]),
            dcc.Link("← Back to Properties", href=get_relative_path("/"),
                     style={"color": "white", "fontSize": "11px", "textDecoration": "none",
                            "border": "1px solid #7895aa", "borderRadius": "7px", "padding": "8px 11px"})
        ], style={"background": "#102f4b", "color": "white", "padding": "20px 24px",
                  "display": "flex", "justifyContent": "space-between", "alignItems": "center",
                  "gap": "12px", "flexWrap": "wrap", "borderRadius": "12px"}),
        html.Div([
            metric("Current status", property_row["status"], f"Fiscal year {fiscal_year}"),
            metric("Budgets", str(property_row["budgets"]), "Budget records"),
            metric("Approved budget", _money(approved_amount), "Approved budget total"),
            metric("Actual spend", _money(total_actuals), "Recorded actuals"),
            metric("Year-end forecast", _money(total_forecast), "Forecast total"),
        ], style={"display": "grid", "gridTemplateColumns": "repeat(auto-fit, minmax(150px, 1fr))",
                  "gap": "10px", "margin": "14px 0"}),
        _monthly_actual_chart(actuals, approved_amount, total_forecast),
        html.Div([
            html.H6("Property information", style={"fontSize": "13px", "fontWeight": "700",
                                                   "color": PRIMARY}),
            html.Div([
                html.Div([
                    html.Div(label, style={"fontSize": "9px", "color": "#788696",
                                           "textTransform": "uppercase"}),
                    html.Div(_pretty(value), style={"fontSize": "11px", "fontWeight": "600",
                                                    "color": "#263849", "marginTop": "3px"})
                ], style={"padding": "10px", "background": "#f8fafc", "borderRadius": "7px"})
                for label, value in info_items
            ], style={"display": "grid", "gridTemplateColumns": "repeat(auto-fit, minmax(160px, 1fr))",
                      "gap": "8px"})
        ], style={"background": "white", "border": "1px solid #e0e6eb",
                  "borderRadius": "10px", "padding": "16px", "marginBottom": "16px"}),
        html.Div([
            _section_table("Budgets", budgets),
            _section_table("Actual spending", actuals),
            _section_table("Forecasts", forecasts),
            _section_table("Approval history", approvals),
        ], style={"background": "white", "border": "1px solid #e0e6eb",
                  "borderRadius": "10px", "padding": "16px"}),
    ], style={"background": "#f3f6f9", "minHeight": "100vh", "padding": "18px",
              "fontFamily": "Arial, sans-serif"})
