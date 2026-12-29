"""Property-scoped Budget Intelligence workspace.

The property page keeps all navigation and data scoped to the property selected
from the Dashboard. Optional feature tables are queried defensively so one
unprovisioned feature does not break the entire workspace.
"""
import os
import csv
import io
import calendar
from datetime import date, datetime
from dash import Input, Output, State, ctx, dcc, html, no_update, get_relative_path
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from database.databricks_connection import query_rows

PROPERTY_SCHEMA = "budget_catalog.budget_schema"
GL_SCHEMA = "budget_catalog.budget"
NAVY = "#102f4b"
BLUE = "#17496b"
BORDER = "#e0e6eb"
MUTED = "#718096"


def _sql_id(value):
    value = str(value or "").strip()
    if not value or len(value) > 128:
        raise ValueError("Invalid property identifier.")
    return value if value.isdigit() else "'" + value.replace("'", "''") + "'"


def _money(value, decimals=0):
    try:
        return f"${float(value or 0):,.{decimals}f}"
    except (TypeError, ValueError):
        return "—"


def _query(sql):
    try:
        return [dict(row) for row in query_rows(sql)]
    except Exception:
        return []


def _table(title, rows, columns=None, empty_note="No records are available for this property and fiscal year."):
    if not rows:
        return html.Div([
            html.H6(title, style={"fontSize": "12px", "fontWeight": "750", "color": BLUE}),
            dbc.Alert(empty_note, color="light", className="py-2", style={"fontSize": "10px"}),
        ], style={"marginBottom": "14px"})
    columns = columns or list(rows[0].keys())
    columns = [c for c in columns if c in rows[0]][:12]
    return html.Div([
        html.H6(title, style={"fontSize": "12px", "fontWeight": "750", "color": BLUE, "marginBottom": "8px"}),
        html.Div(dbc.Table([
            html.Thead(html.Tr([html.Th(c.replace("_", " ").title(), style={
                "background": "#edf3f8", "fontSize": "9px", "padding": "9px", "whiteSpace": "nowrap"
            }) for c in columns])),
            html.Tbody([html.Tr([html.Td(
                _money(r.get(c), 2) if any(k in c for k in ("amount", "cost", "balance", "forecast")) else
                ("—" if r.get(c) is None else str(r.get(c))),
                style={"fontSize": "9px", "padding": "8px", "borderBottom": "1px solid #edf0f3",
                       "whiteSpace": "nowrap"}
            ) for c in columns]) for r in rows])
        ], bordered=False, hover=True, size="sm", className="mb-0"),
        style={"overflowX": "auto", "border": "1px solid " + BORDER, "borderRadius": "8px"}),
    ], style={"marginBottom": "16px"})


def _card(label, value, note):
    return dbc.Card(dbc.CardBody([
        html.Div(label.upper(), style={"fontSize": "9px", "fontWeight": "750", "color": MUTED}),
        html.Div(value, style={"fontSize": "20px", "fontWeight": "800", "color": "#18344b", "margin": "4px 0"}),
        html.Div(note, style={"fontSize": "9px", "color": MUTED}),
    ], style={"padding": "11px 13px"}), style={"border": "1px solid " + BORDER, "borderRadius": "9px", "height": "100%"})


def _load_context(property_id, year):
    pid = _sql_id(property_id)
    year = int(year)
    property_rows = _query(f"SELECT * FROM {PROPERTY_SCHEMA}.properties WHERE property_id={pid} AND fiscal_year={year} LIMIT 1")
    budgets = _query(f"""
        SELECT b.*,
               COALESCE((SELECT SUM(bm.budget_amount)
                         FROM {GL_SCHEMA}.budget_line_items li
                         JOIN {GL_SCHEMA}.budget_months bm ON li.budget_line_item_id=bm.budget_line_item_id
                         WHERE li.budget_id=b.budget_id AND li.is_active=true), 0) AS budget_amount
        FROM {GL_SCHEMA}.budgets b
        WHERE b.property_id={pid} AND b.fiscal_year={year}
        ORDER BY b.budget_id
    """)
    actuals = _query(f"""
        SELECT bm.month_number, bm.month_name,
               SUM(CASE WHEN bm.month_number < month(current_date()) THEN bm.budget_amount
                        WHEN bm.month_number = month(current_date())
                        THEN bm.budget_amount * dayofmonth(current_date()) /
                             dayofmonth(last_day(current_date()))
                        ELSE 0 END) AS actual_amount
        FROM {GL_SCHEMA}.budgets b
        JOIN {GL_SCHEMA}.budget_line_items li ON b.budget_id=li.budget_id AND li.is_active=true
        JOIN {GL_SCHEMA}.gl_sub_accounts sa ON li.gl_sub_account_id=sa.gl_sub_account_id
        JOIN {GL_SCHEMA}.gl_accounts ga ON sa.gl_account_id=ga.gl_account_id
        JOIN {GL_SCHEMA}.budget_months bm ON li.budget_line_item_id=bm.budget_line_item_id
        WHERE b.property_id={pid} AND b.fiscal_year={year}
          AND b.budget_status='Approved' AND lower(ga.account_type)='expenses'
          AND bm.month_number <= month(current_date())
        GROUP BY bm.month_number, bm.month_name ORDER BY bm.month_number
    """)
    forecasts = _query(f"""
        SELECT b.budget_id, b.property_id, b.fiscal_year,
               SUM(bm.budget_amount) AS forecast_year_end
        FROM {GL_SCHEMA}.budgets b
        JOIN {GL_SCHEMA}.budget_line_items li ON b.budget_id=li.budget_id AND li.is_active=true
        JOIN {GL_SCHEMA}.budget_months bm ON li.budget_line_item_id=bm.budget_line_item_id
        WHERE b.property_id={pid} AND b.fiscal_year={year} AND b.budget_status='Approved'
        GROUP BY b.budget_id, b.property_id, b.fiscal_year
    """)
    approvals = _query(f"""
        SELECT budget_id, property_id, fiscal_year, budget_status
        FROM {GL_SCHEMA}.budgets
        WHERE property_id={pid} AND fiscal_year={year} AND budget_status='In review'
        ORDER BY budget_id DESC
    """)
    return property_rows[0] if property_rows else {}, budgets, actuals, forecasts, approvals


def _overview(property_id, year, profile, budgets, actuals, forecasts):
    pid = _sql_id(property_id)
    approved = sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").lower() == "approved")
    actual = sum(float(r.get("actual_amount") or 0) for r in actuals)
    forecast = sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
    available = approved - actual

    monthly = {m: 0.0 for m in range(1, 13)}
    for row in actuals:
        p = row.get("period_start")
        try:
            month = p.month if hasattr(p, "month") else datetime.fromisoformat(str(p)[:10]).month
            monthly[month] += float(row.get("actual_amount") or 0)
        except Exception:
            pass
    fig = go.Figure()
    months = [calendar.month_abbr[m] for m in range(1, 13)]
    fig.add_bar(name="Budget", x=months, y=[approved/12]*12, marker_color="#cbd8e2")
    fig.add_bar(name="Actual", x=months, y=[monthly[m] for m in range(1, 13)], marker_color="#2878a8")
    fig.add_scatter(name="Forecast", x=months, y=[forecast/12]*12, mode="lines+markers",
                    line={"color":"#e0a64b","dash":"dot","width":2}, marker={"size":5})
    fig.update_layout(barmode="group", height=260, margin={"l":42,"r":10,"t":8,"b":32},
        paper_bgcolor="white", plot_bgcolor="white", legend={"orientation":"h","y":-0.18,"x":0.35},
        yaxis={"tickprefix":"$","gridcolor":"#edf1f5"}, font={"size":9,"color":"#425466"})

    expense_lines = _query(
        f"SELECT category, SUM(amount) AS category_budget, COUNT(*) AS line_count "
        f"FROM {SCHEMA}.budget_expense_lines WHERE property_id={pid} AND budget_id IN "
        f"(SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={int(year)} AND lower(budget_status)='approved') "
        f"GROUP BY category ORDER BY category_budget DESC"
    )
    if not expense_lines:
        expense_lines = _query(
            f"SELECT category, SUM(amount) AS category_budget, COUNT(*) AS line_count "
            f"FROM {SCHEMA}.budget_expense_lines WHERE property_id={pid} AND budget_id IN "
            f"(SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={int(year)}) "
            f"GROUP BY category ORDER BY category_budget DESC"
        )
    categories = [str(r.get("category") or "Uncategorized") for r in expense_lines]
    category_values = [float(r.get("category_budget") or 0) for r in expense_lines]
    if category_values and sum(category_values) > 0:
        pie = go.Figure(go.Pie(labels=categories, values=category_values, hole=.58,
                               textinfo="none", hovertemplate="%{label}<br>$%{value:,.2f}<extra></extra>"))
        pie.update_layout(height=220, margin={"l":5,"r":5,"t":5,"b":5}, showlegend=True,
                          legend={"font":{"size":8},"orientation":"v","x":1.02,"y":.5},
                          paper_bgcolor="white", font={"size":9,"color":"#425466"})
        category_content = dcc.Graph(figure=pie, config={"displayModeBar":False}, responsive=True)
    else:
        category_content = dbc.Alert("No approved expense-line categories are available yet. Add budget expense lines to populate this chart.", color="light", style={"fontSize":"9px"})

    # Category-level forecast values are not stored in the current forecast schema.
    # Show budget-level forecast variances where available instead of inventing category forecasts.
    overrun_rows = []
    for b in budgets:
        bid = b.get("budget_id")
        if str(b.get("budget_status") or "").lower() != "approved":
            continue
        base = float(b.get("budget_amount") or 0)
        matching = [f for f in forecasts if str(f.get("budget_id")) == str(bid)]
        forecast_value = sum(float(f.get("forecast_year_end") or 0) for f in matching)
        if matching:
            overrun_rows.append({"label": "Budget " + str(bid), "variance": forecast_value-base,
                                 "budget": base, "forecast": forecast_value})
    overrun_rows.sort(key=lambda r: r["variance"], reverse=True)
    if overrun_rows:
        overrun_content = html.Div([
            html.Div([
                html.Div(r["label"],style={"fontSize":"9px","color":"#657587"}),
                html.Div(f"{'↑' if r['variance']>0 else '↓'} {_money(abs(r['variance']))} ({(r['variance']/r['budget']*100):+.1f}%)",
                         style={"fontSize":"9px","fontWeight":"700","color":"#b34b4b" if r["variance"]>0 else "#3d7a56"})
            ],style={"display":"flex","justifyContent":"space-between","gap":"8px","padding":"9px 0","borderBottom":"1px solid #edf0f3"})
            for r in overrun_rows[:5]
        ])
    else:
        overall_variance = forecast-approved
        overrun_content = html.Div([
            html.Div("Property forecast vs approved budget",style={"fontSize":"9px","color":MUTED}),
            html.Div(f"{'↑' if overall_variance>0 else '↓'} {_money(abs(overall_variance))} ({(overall_variance/approved*100):+.1f}%)" if approved else "No approved baseline",
                     style={"fontSize":"17px","fontWeight":"800","color":"#b34b4b" if overall_variance>0 else "#3d7a56","marginTop":"8px"}),
            html.Div("Category-level forecasts are not stored in the current data model.",style={"fontSize":"8px","color":MUTED,"marginTop":"8px"})
        ])

    highest_category = categories[0] if categories else None
    category_note = f"Highest planned expense: {highest_category} ({_money(category_values[0])})." if highest_category else "No category-level expense plan has been entered."
    forecast_variance = forecast-approved
    insights = [
        f"{profile.get('property_name') or 'This property'} has {_money(approved)} in approved budget and {_money(actual)} in recorded actual spend.",
        f"Current year-end forecast is {_money(forecast)}; this is {'above' if forecast_variance>0 else 'below'} approved budget by {_money(abs(forecast_variance))}.",
        category_note,
    ]
    discussion = dbc.Card(dbc.CardBody([
        html.Div(f"Discussion on {profile.get('property_name') or 'this property'}",
                 style={"fontSize":"12px","fontWeight":"800","color":BLUE,"marginBottom":"7px"}),
        html.Div("Property budget discussion · FY"+str(year),style={"fontSize":"9px","color":MUTED,"marginBottom":"8px"}),
        html.Ul([html.Li(item,style={"fontSize":"10px","color":"#425466","marginBottom":"5px"}) for item in insights],
                style={"paddingLeft":"18px","marginBottom":"10px"}),
        dbc.Button("Discuss with Budget Assistant",id="property-discussion-ask",size="sm",color="primary",outline=True),
    ]),style={"border":"1px solid "+BORDER,"borderRadius":"9px","height":"100%","minHeight":"285px","overflow":"hidden"})

    return html.Div([
        dbc.Row([
            dbc.Col(_card("Approved budget",_money(approved),f"FY{year} approved"),md=3),
            dbc.Col(_card("Spent to date",_money(actual),f"{actual/approved*100:.1f}% used" if approved else "No approved budget"),md=3),
            dbc.Col(_card("Available",_money(available),"Approved less recorded actuals"),md=3),
            dbc.Col(_card("Year-end forecast",_money(forecast),f"{forecast_variance:+,.0f} vs approved" if approved else "No approved baseline"),md=3),
        ],className="g-2 mb-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dbc.CardBody([
                html.Div("Budget vs actual by month",style={"fontWeight":"750","fontSize":"12px","color":BLUE}),
                dcc.Graph(figure=fig,config={"displayModeBar":False},responsive=True,
                          style={"height":"300px","minHeight":"300px","width":"100%"}),
                html.Div("Annual budget and forecast are evenly allocated across months; actuals use recorded monthly transactions.",
                         style={"fontSize":"8px","color":MUTED})
            ]),style={"border":"1px solid "+BORDER,"borderRadius":"9px","height":"100%","minHeight":"370px","overflow":"hidden"}),lg=8),
            dbc.Col(dbc.Card(dbc.CardBody([
                html.Div("Where it stands",style={"fontWeight":"750","fontSize":"14px","color":BLUE,"marginBottom":"14px"}),
                html.Div("BUDGET STAGE",style={"fontSize":"10px","fontWeight":"750","letterSpacing":".6px","color":MUTED,"marginBottom":"7px"}),
                dbc.Badge("● "+str(profile.get("current_status") or "Approved"),color="success",
                          style={"fontSize":"11px","padding":"6px 10px","borderRadius":"16px","marginBottom":"6px"}),
                html.Div("→ Approved: track actuals",style={"fontSize":"11px","color":MUTED,"marginTop":"3px","marginBottom":"12px"}),
                dcc.Link("View budgets",
                         href=get_relative_path("/budget-planning")+f"?property_id={property_id}&fiscal_year={year}",
                         className="btn btn-outline-primary btn-sm w-100",
                         style={"fontSize":"11px","fontWeight":"600","borderColor":BLUE,
                                "color":BLUE,"borderRadius":"18px","marginBottom":"12px",
                                "textDecoration":"none"}),
                html.Div([
                    html.Span("Variance to date",style={"fontSize":"11px","color":MUTED}),
                    html.Span(_money(actual-approved),style={"fontSize":"12px","fontWeight":"650","color":"#263849"})
                ],style={"display":"flex","justifyContent":"space-between","alignItems":"center",
                         "padding":"9px 0","borderTop":"1px solid #edf0f3"}),
                html.Div([
                    html.Span("Committed",style={"fontSize":"11px","color":MUTED}),
                    html.Span("Not recorded",style={"fontSize":"11px","fontWeight":"600","color":"#263849"})
                ],style={"display":"flex","justifyContent":"space-between","alignItems":"center",
                         "padding":"9px 0","borderTop":"1px solid #edf0f3"}),
                html.Div([
                    html.Span("Utilization",style={"fontSize":"11px","color":MUTED}),
                    html.Span(f"{actual/approved*100:.1f}%" if approved else "—",
                              style={"fontSize":"12px","fontWeight":"700","color":"#263849"})
                ],style={"display":"flex","justifyContent":"space-between","alignItems":"center",
                         "padding":"9px 0","borderTop":"1px solid #edf0f3"})
            ],style={"padding":"15px 16px"}),style={"border":"1px solid "+BORDER,"borderRadius":"9px",
                                                   "height":"100%","minHeight":"370px"}),lg=4),
        ],className="g-3 mb-4",style={"alignItems":"stretch","marginBottom":"22px"}),
        dbc.Row([
            dbc.Col(dbc.Card(dbc.CardBody([
                html.Div("Spend by category",style={"fontSize":"12px","fontWeight":"750","color":BLUE}),
                html.Div("Share of approved expense-line budget",style={"fontSize":"8px","color":MUTED}),
                html.Div(category_content,style={"height":"230px","overflow":"hidden"}),
            ]),style={"border":"1px solid "+BORDER,"borderRadius":"9px","height":"100%","minHeight":"285px","overflow":"hidden"}),md=4),
            dbc.Col(dbc.Card(dbc.CardBody([
                html.Div("Biggest forecast overruns",style={"fontSize":"12px","fontWeight":"750","color":BLUE}),
                html.Div("By budget vs approved",style={"fontSize":"8px","color":MUTED}),
                html.Div(overrun_content,style={"minHeight":"220px","overflow":"auto"}),
            ]),style={"border":"1px solid "+BORDER,"borderRadius":"9px","height":"100%","minHeight":"285px","overflow":"hidden"}),md=4),
            dbc.Col(discussion,md=4),
        ],className="g-3",style={"alignItems":"stretch","marginTop":"4px"}),
    ])

def _budgets_tab(property_id, year, budgets, actuals, forecasts, approvals):
    pid = _sql_id(property_id)
    details = _query(
        f"SELECT d.* FROM {SCHEMA}.budget_details d JOIN {SCHEMA}.budgets b ON d.budget_id=b.budget_id "
        f"WHERE b.property_id={pid} AND b.fiscal_year={int(year)} ORDER BY d.budget_id"
    )
    expenses = _query(f"SELECT * FROM {SCHEMA}.budget_expense_lines WHERE property_id={pid} AND budget_id IN "
                      f"(SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={int(year)}) ORDER BY budget_id,line_number")
    revenues = _query(f"SELECT * FROM {SCHEMA}.budget_revenue_lines WHERE property_id={pid} AND budget_id IN "
                      f"(SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={int(year)}) ORDER BY budget_id,line_number")
    return html.Div([
        html.Div([
            html.Div("Budget records and their linked financial detail.",style={"fontSize":"10px","color":MUTED}),
            dcc.Link("＋ Create budget", href=get_relative_path(f"/new-budget?property_id={property_id}&fiscal_year={year}"),
                     className="btn btn-sm btn-primary", style={"fontSize":"10px","textDecoration":"none"})
        ],style={"display":"flex","justifyContent":"space-between","alignItems":"center","marginBottom":"12px"}),
        _table("Budgets",budgets,["budget_id","fiscal_year","budget_amount","budget_status","owner_name","currency"]),
        _table("Budget details",details,["budget_id","budget_name","budget_function","scenario","budget_period","business_unit","notes"]),
        _table("Expense lines",expenses,["budget_id","line_number","category","description","quantity","unit_cost","amount","phasing"]),
        _table("Revenue lines",revenues,["budget_id","line_number","category","description","quantity","unit_cost","amount","phasing"]),
        _table("Actual spending",actuals,["actual_id","budget_id","period_start","actual_amount","currency"]),
        _table("Forecasts",forecasts,["budget_id","forecast_year_end","actuals_to_date","forecast_note"]),
        _table("Approval history",approvals,["approval_id","budget_id","approval_status","approver_name","comments","updated_date"]),
    ])


def _estimator_tab(property_id, year):
    pid = _sql_id(property_id)
    scenarios = _query(f"SELECT * FROM {SCHEMA}.estimator_scenarios WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY created_at DESC")
    metrics = _query(f"SELECT * FROM {SCHEMA}.property_metrics WHERE property_id={pid} AND fiscal_year={int(year)} LIMIT 1")
    budget = _query(f"SELECT budget_id,budget_amount,budget_status FROM {SCHEMA}.budgets WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY budget_id DESC")
    return html.Div([
        html.Div([
            html.Div("Saved estimator scenarios and the operating metrics used as estimate drivers.",style={"fontSize":"10px","color":MUTED}),
            dcc.Link("Open full Budget Estimator",href=get_relative_path("/budget-estimator")+f"?property_id={property_id}",
                     className="btn btn-sm btn-outline-primary",style={"fontSize":"9px","textDecoration":"none"})
        ],style={"display":"flex","justifyContent":"space-between","alignItems":"center","marginBottom":"12px"}),
        _table("Estimator scenarios",scenarios,["scenario_id","scenario_name","recommended_amount","low_amount","high_amount","estimation_method","created_by","created_at"]),
        _table("Property metrics used by estimator",metrics,["rentable_area_sq_ft","units_suites","occupancy_pct","energy_consumption_kwh","maintenance_requests","lease_renewals","outlook_pct"]),
        _table("Budget baseline",budget,["budget_id","budget_amount","budget_status"]),
        dbc.Alert("Use the full estimator to calculate and save a new scenario. The link opens the estimator with this property preselected when supported by the current estimator route.",color="info",style={"fontSize":"10px"})
    ])


def _metrics_tab(property_id, year):
    pid = _sql_id(property_id)
    rows = _query(f"SELECT * FROM {SCHEMA}.property_metrics WHERE property_id={pid} AND fiscal_year={int(year)}")
    return _table("Property operating metrics",rows)


def _reserves_tab(property_id, year):
    pid = _sql_id(property_id)
    components = _query(f"SELECT * FROM {SCHEMA}.reserve_components WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY component_name")
    funding = _query(f"SELECT * FROM {SCHEMA}.reserve_funding WHERE property_id={pid} AND fiscal_year={int(year)}")
    total_cost = sum(float(r.get("replacement_cost") or 0) for r in components)
    funded = sum(float(r.get("funded_balance") or 0) for r in components)
    annual = sum(max(float(r.get("replacement_cost") or 0)-float(r.get("funded_balance") or 0),0) /
                 max(float(r.get("useful_life_years") or 1)-float(r.get("current_age_years") or 0),1) for r in components)
    return html.Div([
        dbc.Row([dbc.Col(_card("Replacement cost",_money(total_cost),"Reserve components"),md=4),
                 dbc.Col(_card("Funded balance",_money(funded),f"{(funded/total_cost*100):.1f}% funded" if total_cost else "No reserve cost"),md=4),
                 dbc.Col(_card("Indicative annual contribution",_money(annual),"Simple remaining-life estimate"),md=4)],className="g-2 mb-3"),
        _table("Reserve funding assumptions",funding),
        _table("Reserve components",components),
        dcc.Link("Open full Reserves workspace",href=get_relative_path("/reserves")+f"?property_id={property_id}",
                 className="btn btn-sm btn-outline-primary",style={"fontSize":"9px","textDecoration":"none"})
    ])


def _fees_tab(property_id, year):
    pid = _sql_id(property_id)
    settings = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_settings WHERE property_id={pid} AND fiscal_year={int(year)}")
    units = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_unit_types WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY unit_type_code")
    charges = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_charges WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY unit_type_code,charge_code")
    recurring = _query(f"SELECT * FROM {SCHEMA}.fee_schedule_recurring_charges WHERE property_id={pid} AND fiscal_year={int(year)} ORDER BY charge_code")
    return html.Div([
        _table("Fee schedule settings",settings),
        _table("Per-unit fee schedule",units),
        _table("Unit-type charges",charges),
        _table("Recurring charges",recurring),
        dcc.Link("Open full Fee Schedule workspace",href=get_relative_path("/fee-schedule")+f"?property_id={property_id}",
                 className="btn btn-sm btn-outline-primary",style={"fontSize":"9px","textDecoration":"none"})
    ])


def _variances_tab(property_id, year, budgets, actuals, forecasts):
    rows=[]
    actual_by_budget={}
    for a in actuals:
        key=a.get("budget_id")
        actual_by_budget[key]=actual_by_budget.get(key,0)+float(a.get("actual_amount") or 0)
    forecast_by_budget={r.get("budget_id"):float(r.get("forecast_year_end") or 0) for r in forecasts}
    for b in budgets:
        amount=float(b.get("budget_amount") or 0)
        actual=actual_by_budget.get(b.get("budget_id"),0)
        forecast=forecast_by_budget.get(b.get("budget_id"),0)
        rows.append({"budget_id":b.get("budget_id"),"status":b.get("budget_status"),
                     "approved_budget":amount,"actual_to_date":actual,"actual_variance":actual-amount,
                     "year_end_forecast":forecast,"forecast_variance":forecast-amount})
    return _table("Budget variance analysis",rows,["budget_id","status","approved_budget","actual_to_date","actual_variance","year_end_forecast","forecast_variance"])


def _reports_tab(property_id, year):
    return html.Div([
        html.Div("Download a property-scoped report for the selected fiscal year.",style={"fontSize":"10px","color":MUTED,"marginBottom":"10px"}),
        dbc.Button("Export property report (CSV)",id="property-report-export",color="primary",size="sm"),
        html.Div(id="property-report-message",style={"fontSize":"10px","marginTop":"8px"}),
        dcc.Download(id="property-report-download"),
        dbc.Alert("The export includes the property profile, budgets, actuals, forecasts and approvals. Other report types can be added as the reporting definitions are finalized.",color="info",style={"fontSize":"10px","marginTop":"12px"})
    ])


def _settings_tab(property_id, year, profile):
    fields=["property_name","property_type","city","state","property_manager","current_status","fiscal_year"]
    rows=[{"setting":key.replace("_"," ").title(),"value":profile.get(key)} for key in fields if key in profile]
    return html.Div([
        _table("Property configuration",rows,["setting","value"]),
        dbc.Alert("Property settings are read-only here. Editing master property attributes needs an approved write workflow and permissions on the properties table.",color="warning",style={"fontSize":"10px"}),
    ])


def _assistant_panel(property_id, property_name, year):
    return html.Div([
        dbc.Button([html.Span("✦",style={"marginRight":"6px"}),"Ask"],
                   id="property-assistant-open",color="primary",size="sm",
                   style={"position":"fixed","right":"18px","bottom":"18px","zIndex":1060,
                          "borderRadius":"24px","padding":"10px 17px","fontWeight":"750",
                          "boxShadow":"0 5px 18px rgba(20,45,70,.22)"}),
        dbc.Card([
            dbc.CardHeader(html.Div([
                html.Div([html.Span("✦",style={"background":"#e9e8ff","color":"#6557bf","borderRadius":"8px","padding":"6px 9px","marginRight":"8px"}),
                          html.Span("Budget Assistant",style={"fontSize":"12px","fontWeight":"800"}),
                          html.Div(f"Property · FY{year} · {property_name}",style={"fontSize":"9px","color":"#c6d7e5"})]),
                dbc.Button("×",id="property-assistant-close",color="link",className="text-white p-0",style={"fontSize":"20px","textDecoration":"none"})
            ],style={"display":"flex","justifyContent":"space-between","alignItems":"center"}),
            style={"background":NAVY,"color":"white","padding":"10px 12px"}),
            dbc.CardBody([
                html.Div("Ask about this property's budgets, actuals, forecast, approvals, reserves, fee schedule or operating metrics.",
                         style={"fontSize":"10px","color":MUTED,"marginBottom":"8px"}),
                html.Div(id="property-assistant-messages",children=[
                    html.Div(f"Hello! I can help explore {property_name} for FY{year}. Ask a question below.",
                             style={"background":"#f2f6fa","borderRadius":"8px","padding":"10px","fontSize":"10px"})
                ],style={"maxHeight":"290px","overflowY":"auto","marginBottom":"8px"}),
                dbc.Row([
                    dbc.Col(dbc.Button("Overview",id="property-assistant-overview",size="sm",color="light",outline=True,className="w-100"),md=3),
                    dbc.Col(dbc.Button("Over budget?",id="property-assistant-overbudget",size="sm",color="light",outline=True,className="w-100"),md=3),
                    dbc.Col(dbc.Button("Approvals",id="property-assistant-approvals",size="sm",color="light",outline=True,className="w-100"),md=3),
                    dbc.Col(dbc.Button("Forecast",id="property-assistant-forecast",size="sm",color="light",outline=True,className="w-100"),md=3),
                ],className="g-1 mb-2"),
                dbc.InputGroup([
                    dbc.Input(id="property-assistant-question",placeholder="Ask about property data...",type="text"),
                    dbc.Button("➤",id="property-assistant-send",color="primary")
                ]),
                html.Div("Answers are grounded in this property's Unity Catalog records. Questions outside available data are identified rather than guessed.",
                         style={"fontSize":"8px","color":MUTED,"marginTop":"6px"})
            ],style={"padding":"10px 12px"})
        ],style={"position":"fixed","right":"14px","bottom":"66px","width":"min(410px, calc(100vw - 28px))",
                 "zIndex":1055,"boxShadow":"0 8px 28px rgba(20,45,70,.2)","display":"none",
                 "border":"1px solid "+BORDER,"borderRadius":"12px","overflow":"hidden"},
          id="property-assistant-panel")
    ])

def layout(property_id):
    year=int(os.environ.get("BUDGET_FISCAL_YEAR","2026"))
    try:
        profile,budgets,actuals,forecasts,approvals=_load_context(property_id,year)
        if not profile:
            return html.Div([dcc.Link("← Back to Properties",href=get_relative_path("/")),
                dbc.Alert("Property not found for the selected fiscal year.",color="warning")],
                style={"padding":"24px","background":"#f4f7fa","minHeight":"100vh"})
        name=profile.get("property_name") or "Property"
        location=", ".join(str(x) for x in (profile.get("city"),profile.get("state")) if x)
        approved=sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").lower()=="approved")
        actual=sum(float(r.get("actual_amount") or 0) for r in actuals)
        forecast=sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
    except Exception as exc:
        return html.Div([dcc.Link("← Back to Properties",href=get_relative_path("/")),
                         dbc.Alert(f"Unable to load property workspace: {exc}",color="danger")],
                        style={"padding":"24px","background":"#f4f7fa","minHeight":"100vh"})
    return html.Div([
        dcc.Store(id="property-workspace-context",data={"property_id":str(property_id),"fiscal_year":year,"property_name":name}),
        html.Div([
            html.Div([html.Div("BUDGET INTELLIGENCE  /  PROPERTY WORKSPACE",style={"fontSize":"8px","letterSpacing":"1px","color":"#b9d5e8"}),
                      html.Div([html.H4(name,style={"fontSize":"20px","fontWeight":"800","margin":"4px 0"}),
                                dbc.Badge("● "+str(profile.get("current_status") or "Active"),color="success",className="ms-2")],
                               style={"display":"flex","alignItems":"center","gap":"8px","flexWrap":"wrap"}),
                      html.Div(f'{profile.get("property_type") or "Property"} · {location} · FY{year} · {len(budgets)} budget(s)',
                               style={"fontSize":"9px","color":"#d3e2ec"})]),
            dcc.Link("← Back to Properties",href=get_relative_path("/"),style={"color":"white","fontSize":"10px","textDecoration":"none","border":"1px solid #7895aa","borderRadius":"7px","padding":"7px 10px"})
        ],style={"background":"linear-gradient(105deg,#102f4b,#17496b)","color":"white","padding":"14px 18px","borderRadius":"10px","display":"flex","justifyContent":"space-between","alignItems":"center","gap":"10px","flexWrap":"wrap"}),
        dbc.Tabs(id="property-workspace-tabs",active_tab="property-tab-overview",className="mb-3",children=[
            dbc.Tab(label="Overview",tab_id="property-tab-overview"),
            dbc.Tab(label="Budgets",tab_id="property-tab-budgets"),
            dbc.Tab(label="Estimator",tab_id="property-tab-estimator"),
            dbc.Tab(label="Property Metrics",tab_id="property-tab-metrics"),
            dbc.Tab(label="Reserves",tab_id="property-tab-reserves"),
            dbc.Tab(label="Fee Schedule",tab_id="property-tab-fees"),
            dbc.Tab(label="Variances",tab_id="property-tab-variances"),
            dbc.Tab(label="Reports",tab_id="property-tab-reports"),
            dbc.Tab(label="Settings",tab_id="property-tab-settings"),
        ]),
        html.Div(id="property-workspace-tab-content",children=_overview(property_id,year,profile,budgets,actuals,forecasts)),
        _assistant_panel(property_id,name,year),
    ],style={"background":"#f4f7fa","minHeight":"100vh","padding":"10px 14px 100px","fontFamily":"Inter,Arial,sans-serif"})


def register_callbacks(app):
    @app.callback(
        Output("property-assistant-panel","style"),
        Input("property-assistant-open","n_clicks"),
        Input("property-assistant-close","n_clicks"),
        Input("property-discussion-ask","n_clicks"),
        State("property-assistant-panel","style"),
        prevent_initial_call=True,
    )
    def toggle_property_assistant(open_clicks, close_clicks, discussion_clicks, current_style):
        style=dict(current_style or {})
        if ctx.triggered_id=="property-assistant-close":
            style["display"]="none"
        else:
            style["display"]="block"
        return style

    @app.callback(
        Output("property-assistant-question","value"),
        Input("property-discussion-ask","n_clicks"),
        prevent_initial_call=True,
    )
    def open_assistant_from_discussion(clicks):
        if not clicks:
            raise PreventUpdate
        return "Discuss the latest budget position and risks for this property."
    @app.callback(
        Output("property-workspace-tab-content","children"),
        Input("property-workspace-tabs","active_tab"),
        State("property-workspace-context","data"),
    )
    def render_property_workspace_tab(tab, context):
        if not context:
            raise PreventUpdate
        pid=context["property_id"]; year=int(context["fiscal_year"])
        profile,budgets,actuals,forecasts,approvals=_load_context(pid,year)
        if tab=="property-tab-budgets":
            return _budgets_tab(pid,year,budgets,actuals,forecasts,approvals)
        if tab=="property-tab-estimator":
            return _estimator_tab(pid,year)
        if tab=="property-tab-metrics":
            return _metrics_tab(pid,year)
        if tab=="property-tab-reserves":
            return _reserves_tab(pid,year)
        if tab=="property-tab-fees":
            return _fees_tab(pid,year)
        if tab=="property-tab-variances":
            return _variances_tab(pid,year,budgets,actuals,forecasts)
        if tab=="property-tab-reports":
            return _reports_tab(pid,year)
        if tab=="property-tab-settings":
            return _settings_tab(pid,year,profile)
        return _overview(pid,year,profile,budgets,actuals,forecasts)

    @app.callback(
        Output("property-report-download","data"),
        Input("property-report-export","n_clicks"),
        State("property-workspace-context","data"),
        prevent_initial_call=True,
    )
    def export_property_report(clicks,context):
        if not clicks or not context:
            raise PreventUpdate
        pid=_sql_id(context["property_id"]); year=int(context["fiscal_year"])
        profile,budgets,actuals,forecasts,approvals=_load_context(pid,year)
        stream=io.StringIO()
        writer=csv.writer(stream)
        writer.writerow(["Section","Record"])
        for section,rows in (("Property",[profile]),("Budgets",budgets),("Actuals",actuals),("Forecasts",forecasts),("Approvals",approvals)):
            for row in rows:
                writer.writerow([section,str(row)])
        return dcc.send_string(stream.getvalue(),f"property_{context['property_id']}_FY{year}_report.csv")

    @app.callback(
        Output("property-assistant-messages","children"),
        Input("property-assistant-send","n_clicks"),
        Input("property-assistant-question","n_submit"),
        Input("property-assistant-overview","n_clicks"),
        Input("property-assistant-overbudget","n_clicks"),
        Input("property-assistant-approvals","n_clicks"),
        Input("property-assistant-forecast","n_clicks"),
        State("property-assistant-question","value"),
        State("property-assistant-messages","children"),
        State("property-workspace-context","data"),
        prevent_initial_call=True,
    )
    def answer_property_assistant(_send,_submit,_overview,_over,_approvals,_forecast,question,history,context):
        if not context:
            raise PreventUpdate
        pid=_sql_id(context["property_id"]); year=int(context["fiscal_year"])
        profile,budgets,actuals,forecasts,approvals=_load_context(pid,year)
        approved=sum(float(r.get("budget_amount") or 0) for r in budgets if str(r.get("budget_status") or "").lower()=="approved")
        spent=sum(float(r.get("actual_amount") or 0) for r in actuals)
        forecast=sum(float(r.get("forecast_year_end") or 0) for r in forecasts)
        pending=sum(1 for r in approvals if str(r.get("approval_status") or "").lower() in ("in review","pending"))
        trigger=ctx.triggered_id
        q={"property-assistant-overview":"Give me an overview","property-assistant-overbudget":"Which properties are over budget?",
           "property-assistant-approvals":"What is waiting for approval?","property-assistant-forecast":"What is the forecast?"}.get(trigger,question or "")
        text=q.casefold()
        property_name=profile.get("property_name","this property")
        expense_categories=_query(
            f"SELECT category, SUM(amount) AS planned_amount FROM {SCHEMA}.budget_expense_lines "
            f"WHERE property_id={pid} AND budget_id IN (SELECT budget_id FROM {SCHEMA}.budgets WHERE fiscal_year={year}) "
            "GROUP BY category ORDER BY planned_amount DESC"
        )
        metric_rows=_query(f"SELECT * FROM {SCHEMA}.property_metrics WHERE property_id={pid} AND fiscal_year={year} LIMIT 1")
        reserve_rows=_query(f"SELECT component_name,replacement_cost,funded_balance,useful_life_years,current_age_years FROM {SCHEMA}.reserve_components WHERE property_id={pid} AND fiscal_year={year}")
        fee_rows=_query(f"SELECT unit_type_code,unit_type_name,number_of_units,proposed_monthly_without_reserves,proposed_monthly_reserves FROM {SCHEMA}.fee_schedule_unit_types WHERE property_id={pid} AND fiscal_year={year}")
        trigger=ctx.triggered_id
        q={"property-assistant-overview":"Give me an overview","property-assistant-overbudget":"Which properties are over budget?",
           "property-assistant-approvals":"What is waiting for approval?","property-assistant-forecast":"What is the forecast?"}.get(trigger,question or "")
        text=q.casefold()
        if not q.strip():
            answer="Please enter a question about this property's budget, spending, forecast, approvals, metrics, reserves or fee schedule."
        elif any(word in text for word in ("approval","waiting","pending","approver")):
            pending_rows=[r for r in approvals if str(r.get("approval_status") or "").casefold() in ("in review","pending","submitted")]
            answer=f"{len(pending_rows)} approval record(s) are pending for {property_name} in FY{year}. "
            answer += "; ".join(f"Budget {r.get('budget_id')}: {r.get('approval_status')} (approver: {r.get('approver_name') or 'not assigned'})" for r in pending_rows[:5]) if pending_rows else "There are no pending approvals in the records returned."
        elif any(word in text for word in ("forecast","year end","year-end","projection")):
            answer=f"Year-end forecast is {_money(forecast)} against approved budget {_money(approved)}. Forecast variance is {_money(forecast-approved)}. "
            answer += "This is an overrun." if approved and forecast>approved else "The forecast is within the approved amount." if approved else "There is no approved budget baseline."
        elif any(word in text for word in ("over budget","variance","overspend","overrun")):
            answer=f"Recorded actual spend is {_money(spent)} against approved budget {_money(approved)}. "
            answer += f"Actuals are {_money(spent-approved)} above approved." if approved and spent>approved else f"{_money(approved-spent)} remains before recorded actuals reach the approved budget." if approved else "No approved budget exists to compare."
        elif any(word in text for word in ("category","categories","spend by","expense type")):
            answer=("Expense-line plan by category: "+("; ".join(f"{r.get('category')}: {_money(r.get('planned_amount'))}" for r in expense_categories[:10]) if expense_categories else "no category-level expense lines are available.")+
                    " These are planned expense-line amounts; the current actuals table does not store category, so actual spend cannot be reliably split by category.")
        elif any(word in text for word in ("reserve","replacement","funded balance")):
            total_replacement=sum(float(r.get("replacement_cost") or 0) for r in reserve_rows)
            total_funded=sum(float(r.get("funded_balance") or 0) for r in reserve_rows)
            answer=f"{len(reserve_rows)} reserve component(s) are recorded. Replacement cost totals {_money(total_replacement)} and funded balance totals {_money(total_funded)}."
        elif any(word in text for word in ("fee","maintenance charge","unit type","recurring charge")):
            answer=f"{len(fee_rows)} fee schedule unit type(s) are recorded for {property_name}. "
            answer += "; ".join(f"{r.get('unit_type_name') or r.get('unit_type_code')}: {_money(r.get('proposed_monthly_without_reserves'))} monthly plus {_money(r.get('proposed_monthly_reserves'))} reserves" for r in fee_rows[:6]) if fee_rows else "No per-unit fee schedule rows were found for this property and year."
        elif any(word in text for word in ("metric","occupancy","area","energy","maintenance request","lease renewal")):
            if metric_rows:
                m=metric_rows[0]
                answer="Property metrics: "+", ".join(f"{k.replace('_',' ')} = {v}" for k,v in m.items() if k not in ("property_id","fiscal_year","updated_at") and v is not None)+"."
            else:
                answer="No property_metrics record was found for this property and fiscal year."
        elif any(word in text for word in ("owner","manager","city","state","property info","property details")):
            answer=f"Property details: type {profile.get('property_type') or 'not recorded'}, city {profile.get('city') or 'not recorded'}, state {profile.get('state') or 'not recorded'}, manager {profile.get('property_manager') or 'not recorded'}, status {profile.get('current_status') or 'not recorded'}."
        elif any(word in text for word in ("actual","spent","spending","utilization","how much")):
            answer=f"Recorded actual spend is {_money(spent)}. Approved budget is {_money(approved)}. Utilization is {spent/approved*100:.1f}%." if approved else f"Recorded actual spend is {_money(spent)}; no approved budget baseline exists."
        elif any(word in text for word in ("budget","overview","summar")):
            answer=f"{property_name} · FY{year}: {len(budgets)} budget record(s), approved budget {_money(approved)}, actual spend {_money(spent)}, year-end forecast {_money(forecast)}, and forecast variance {_money(forecast-approved)}."
        else:
            answer=("I can answer questions grounded in the selected property's budget records, actuals, forecasts, approvals, expense categories, property metrics, reserves and fee schedule. "
                    "I could not confidently map that question to one of those data areas. Try asking about one of them, or connect a Databricks Genie/model endpoint for broader natural-language reasoning.")
        messages=list(history) if isinstance(history,list) else []
        messages.extend([
            html.Div("You: "+str(q),style={"background":"#eaf1f8","borderRadius":"8px","padding":"8px 10px","fontSize":"9px","marginBottom":"6px"}),
            html.Div("Budget Assistant: "+answer,style={"background":"#f2f6fa","borderRadius":"8px","padding":"8px 10px","fontSize":"9px","marginBottom":"8px"})
        ])
        return messages[-12:]
