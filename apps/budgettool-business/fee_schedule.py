"""Plan > Fee Schedule page and Dash callbacks."""
import csv
import io
from dash import Input, Output, State, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
from services.fee_schedule_service import (
    get_fee_filter_options, get_fee_schedule, get_fee_kpis,
    get_recurring_charges, get_fee_budget_sources, save_fee_settings, save_unit_type,
)

NAVY = "#17496b"
BORDER = "#e2e8ef"
MUTED = "#718096"


def _money(v):
    return f"${float(v or 0):,.2f}"


def _card(label, value, note, icon):
    return dbc.Card(dbc.CardBody(html.Div([
        html.Div(html.I(className=icon), style={"width":"34px","height":"34px","borderRadius":"8px",
          "background":"#eaf1f8","color":NAVY,"display":"flex","alignItems":"center","justifyContent":"center"}),
        html.Div([html.Div(label.upper(),style={"fontSize":"9px","fontWeight":"700","color":"#68788a"}),
          html.Div(value,style={"fontSize":"20px","fontWeight":"750","color":"#18344b"}),
          html.Div(note,style={"fontSize":"9px","color":MUTED})]),
    ],style={"display":"flex","alignItems":"center","gap":"10px"}),style={"padding":"11px 13px"}),
      style={"border":f"1px solid {BORDER}","borderRadius":"9px","height":"100%"})


def layout():
    return html.Div([
      dcc.Store(id="fee-refresh",data=0), dcc.Download(id="fee-download"), html.Div(id="fee-print-status",style={"display":"none"}),
      html.Div([
        dbc.Select(id="fee-year",options=[{"label":f"FY{y}","value":y} for y in (2025,2026,2027)],value=2026,
          style={"width":"105px","fontSize":"10px"}),
        dbc.Select(id="fee-period",options=[{"label":x,"value":x} for x in ("Full year","Q1","Q2","Q3","Q4","H1","H2")],
          value="Full year",style={"width":"120px","fontSize":"10px"}),
        dbc.Select(id="fee-business-unit",options=[{"label":"All business units","value":"All business units"}],
          value="All business units",style={"width":"175px","fontSize":"10px"}),
        dbc.Select(id="fee-property-global",options=[{"label":"All property","value":"ALL"}],value="ALL",
          style={"width":"160px","fontSize":"10px"}),
        dbc.Button("▤ Views",color="light",outline=True,size="sm",className="ms-auto"),
      ],style={"display":"flex","gap":"8px","alignItems":"center","flexWrap":"wrap","marginBottom":"14px"}),
      html.Div([
        html.Div("PLAN",style={"fontSize":"9px","fontWeight":"800","letterSpacing":".8px","color":NAVY}),
        html.H4("Schedule of Proposed Maintenance",style={"fontSize":"18px","fontWeight":"800","color":"#183b56","margin":"1px 0"}),
        html.Div("Owner fees by unit type, billing frequency and percentage of ownership.",
          style={"fontSize":"10px","color":MUTED}),
      ],style={"marginBottom":"14px"}),
      dbc.Card(dbc.CardBody(dbc.Row([
        dbc.Col([dbc.Label("Property",style={"fontSize":"9px"}),dbc.Select(id="fee-property",
          options=[{"label":"All Properties","value":"ALL"}],value="ALL")],md=3),
        dbc.Col([dbc.Label("Budget source",style={"fontSize":"9px"}),dbc.Select(id="fee-budget-source",
          options=[{"label":"Official approved budgets","value":"official"}],value="official")],md=3),
        dbc.Col([dbc.Label("Billing frequency",style={"fontSize":"9px"}),dbc.Select(id="fee-billing-frequency",
          options=[{"label":x,"value":x} for x in ("Monthly","Quarterly","Annually")],value="Monthly")],md=3),
        dbc.Col(dbc.Checklist(id="fee-same-ownership",options=[{"label":"All units have the same ownership percentage","value":"same"}],
          value=["same"],switch=True,className="mt-4",style={"fontSize":"9px"}),md=3),
      ],className="g-2")),style={"border":f"1px solid {BORDER}","borderRadius":"9px","marginBottom":"13px"}),
      html.Div(id="fee-kpis",className="mb-3"),
      dbc.Card([
        dbc.CardBody([
          dbc.Tabs(id="fee-tabs",active_tab="fee-tab-schedule",children=[
            dbc.Tab(label="Schedule of Proposed Maintenance",tab_id="fee-tab-schedule"),
            dbc.Tab(label="Per-unit fees",tab_id="fee-tab-unit"),
            dbc.Tab(label="Recurring charges listing",tab_id="fee-tab-recurring"),
            dbc.Tab(label="Checks & reconciliation",tab_id="fee-tab-checks"),
          ]),
          html.Div(id="fee-tab-content",style={"paddingTop":"14px"}),
        ]),
      ],style={"border":f"1px solid {BORDER}","borderRadius":"9px"}),
      dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Manage unit types")),
        dbc.ModalBody([
          html.Div(id="fee-manage-summary",style={"fontSize":"10px","color":MUTED,"marginBottom":"10px"}),
          dbc.Row([
            dbc.Col([dbc.Label("Unit type code"),dbc.Input(id="fee-edit-code",placeholder="0000-D")],md=4),
            dbc.Col([dbc.Label("Building / unit type"),dbc.Input(id="fee-edit-name",placeholder="D / 4 bedroom")],md=4),
            dbc.Col([dbc.Label("Unit remarks"),dbc.Input(id="fee-edit-remarks",placeholder="4 bedroom")],md=4),
            dbc.Col([dbc.Label("Ownership % per unit"),dbc.Input(id="fee-edit-ownership",type="number",value=1,step=0.0001)],md=3),
            dbc.Col([dbc.Label("Number of units"),dbc.Input(id="fee-edit-units",type="number",value=1,step=1)],md=3),
            dbc.Col([dbc.Label("Current payment"),dbc.Input(id="fee-edit-current",type="number",value=0,step=0.01)],md=3),
            dbc.Col([dbc.Label("Proposed monthly without reserves"),dbc.Input(id="fee-edit-base",type="number",value=0,step=0.01)],md=3),
            dbc.Col([dbc.Label("Proposed monthly reserves"),dbc.Input(id="fee-edit-reserve",type="number",value=0,step=0.01)],md=3),
            dbc.Col([dbc.Label("Bulk cable TV per unit"),dbc.Input(id="fee-edit-cable",type="number",value=0,step=0.01)],md=3),
            dbc.Col([dbc.Label("Per-unit maintenance"),dbc.Input(id="fee-edit-maintenance",type="number",value=0,step=0.01)],md=3),
          ],className="g-2"),
          dbc.Button("Save unit type",id="fee-save-unit-type",color="primary",size="sm",className="mt-3"),
          html.Div(id="fee-unit-save-message",className="mt-2"),
        ]),
        dbc.ModalFooter(dbc.Button("Close",id="fee-manage-close",color="secondary")),
      ],id="fee-manage-modal",is_open=False,size="lg"),
      html.Div(id="fee-message",className="mt-2"),
    ],style={"background":"#f4f7fa","minHeight":"100vh","padding":"12px 16px","fontFamily":"Inter,Arial,sans-serif"})


def _table(rows, columns):
    if not rows:
        return dbc.Alert("No records match the selected filters.",color="info")
    head=html.Thead(html.Tr([html.Th(c[1],style={"background":NAVY,"color":"white","fontSize":"8px",
      "padding":"9px","whiteSpace":"nowrap"}) for c in columns]))
    body=html.Tbody([html.Tr([html.Td(r.get(c[0]),style={"fontSize":"9px","padding":"8px","whiteSpace":"nowrap"}) for c in columns],
      style={"borderBottom":"1px solid #e8edf2"}) for r in rows])
    return html.Div(dbc.Table([head,body],hover=True,size="sm",className="mb-0"),
      style={"overflowX":"auto","width":"100%"})


def register_callbacks(app):
    @app.callback(
      Output("fee-business-unit","options"),Output("fee-property-global","options"),
      Output("fee-property","options"),
      Input("fee-year","value"),Input("fee-business-unit","value"),Input("fee-property-global","value"),
    )
    def fee_filter_options(year, business_unit, global_property):
        try:
            opts=get_fee_filter_options(year or 2026,business_unit or "All business units")
            units=[{"label":"All business units","value":"All business units"}]+[{"label":u,"value":u} for u in opts["business_units"]]
            props=[{"label":"All property","value":"ALL"}]+[{"label":p["property_name"],"value":p["property_id"]} for p in opts["properties"]]
            selected=global_property if global_property not in (None,"ALL") else None
            return units,props,props
        except Exception:
            default=[{"label":"All business units","value":"All business units"}]
            prop=[{"label":"All property","value":"ALL"}]
            return default,prop,prop

    @app.callback(
      Output("fee-budget-source","options"),
      Input("fee-year","value"),Input("fee-property","value"),
    )
    def fee_budget_source_options(year, property_id):
        selected = property_id if property_id not in (None,"ALL") else None
        sources = get_fee_budget_sources(year or 2026, selected)
        options = [{"label":"Official approved budgets","value":"official"}]
        options += [{"label":f"{r.get('budget_name') or ('BUD-'+str(r['budget_id']))} · {r['property_name']} · {r['budget_status']}",
          "value":r["budget_id"]} for r in sources]
        return options

    @app.callback(
      Output("fee-kpis","children"),Output("fee-tab-content","children"),
      Output("fee-manage-summary","children"),
      Input("fee-year","value"),Input("fee-period","value"),Input("fee-business-unit","value"),
      Input("fee-property-global","value"),Input("fee-property","value"),Input("fee-budget-source","value"),
      Input("fee-billing-frequency","value"),Input("fee-same-ownership","value"),
      Input("fee-tabs","active_tab"),Input("fee-refresh","data"),
    )
    def render_fee(year,period,business_unit,global_property,property_id,budget_source,billing_frequency,
                   same_ownership,active_tab,_refresh):
        try:
            selected_property=property_id if property_id not in (None,"ALL") else global_property
            if selected_property in (None,"ALL"): selected_property=None
            source_id=budget_source
            rows=get_fee_schedule(year or 2026,business_unit,selected_property,source_id)
            k=get_fee_kpis(rows,year or 2026,business_unit,selected_property,billing_frequency or "Monthly")
            period_factor={"Q1":0.25,"Q2":0.25,"Q3":0.25,"Q4":0.25,"H1":0.5,"H2":0.5}.get(period,1.0)
            for metric in ("required_owner_assessments","reserve_contribution","annual_fees_billed"):
                k[metric] *= period_factor
            cards=dbc.Row([
              dbc.Col(_card("Required owner assessments",_money(k["required_owner_assessments"]),"Annual assessments and other income","bi bi-cash-stack"),md=3),
              dbc.Col(_card("Reserve contribution",_money(k["reserve_contribution"]),"Annual reserve allocation","bi bi-piggy-bank"),md=3),
              dbc.Col(_card("Annual fees billed",_money(k["annual_fees_billed"]),"All active fee charges","bi bi-receipt"),md=3),
              dbc.Col(_card("Units",f'{k["units"]:,}',f'{k["unit_types"]} unit types',"bi bi-building"),md=3),
            ],className="g-2")
            propname=rows[0]["property_name"] if rows and len({r["property_id"] for r in rows})==1 else "All Properties"
            title=f"Schedule of Proposed Maintenance - {propname}, FY{year}"
            buttons=html.Div([
              dbc.Button("Manage unit types",id="fee-manage-open",size="sm",color="light",outline=True,className="me-1"),
              dbc.Button("↓ CSV",id="fee-csv",size="sm",color="light",outline=True,className="me-1"),
              dbc.Button("Print",id="fee-print",size="sm",color="light",outline=True),
            ],style={"display":"flex","alignItems":"center"})
            if active_tab=="fee-tab-unit":
                cols=[("unit_type_name","UNIT TYPE"),("unit_remarks","REMARKS"),("number_of_units","UNITS"),
                  ("ownership_pct","OWNERSHIP %"),("current_payment","CURRENT PAYMENT"),
                  ("proposed_monthly_without_reserves","PROPOSED MONTHLY WITHOUT RESERVES"),
                  ("proposed_monthly_reserves","PROPOSED MONTHLY RESERVES")]
                content=html.Div([html.H6("Per-unit fees",style={"fontSize":"12px"}),_table(rows,cols)])
            elif active_tab=="fee-tab-recurring":
                recurring=get_recurring_charges(year or 2026,selected_property)
                cols=[("property_name","PROPERTY"),("charge_name","CHARGE"),("description","DESCRIPTION"),
                  ("amount","AMOUNT"),("billing_frequency","FREQUENCY"),("is_active","ACTIVE")]
                content=html.Div([html.H6("Recurring charges listing",style={"fontSize":"12px"}),_table(recurring,cols)])
            elif active_tab=="fee-tab-checks":
                valid=abs(k["ownership_total"]-100)<0.01
                content=html.Div([
                  dbc.Alert("Percentage of ownership totals 100%. The schedule allocates the full required amount to owners."
                    if valid else f"Ownership allocation totals {k['ownership_total']:.2f}%, not 100%. Review unit-type ownership percentages.",
                    color="success" if valid else "warning"),
                  _table([{"check":"Ownership percentage","result":f'{k["ownership_total"]:.4f}%',"status":"PASS" if valid else "REVIEW"},
                    {"check":"Unit count","result":str(k["units"]),"status":"PASS" if k["units"]>0 else "REVIEW"},
                    {"check":"Budget source","result":str(budget_source),"status":"Selected"}],
                    [("check","CHECK"),("result","RESULT"),("status","STATUS")])
                ])
            else:
                cols=[("unit_type_name","BUILDING / UNIT TYPE"),("unit_remarks","UNIT REMARKS"),
                  ("ownership_pct","% OF UNIT OWNERSHIP"),("number_of_units","NUMBER OF UNITS"),
                  ("_total_percentage","TOTAL PERCENTAGE"),("current_payment","CURRENT PAYMENT"),
                  ("proposed_monthly_without_reserves","PROPOSED MONTHLY WITHOUT RESERVES"),
                  ("proposed_monthly_reserves","PROPOSED MONTHLY RESERVES"),
                  ("bulk_cable_tv_per_unit","BULK CABLE TELEVISION CONTRACT (PER UNIT)"),
                  ("proposed_monthly_per_unit_maintenance","PROPOSED MONTHLY PER UNIT MAINTENANCE"),
                  ("_proposed_total","PROPOSED MONTHLY TOTAL ALL UNITS")]
                display_rows=[]
                for r in rows:
                    z=dict(r)
                    z["_total_percentage"]=f'{r["ownership_pct"]*r["number_of_units"]:.4f}%'
                    z["_proposed_total"]=_money((r["proposed_monthly_without_reserves"]+r["proposed_monthly_reserves"]+
                       r["bulk_cable_tv_per_unit"]+r["proposed_monthly_per_unit_maintenance"])*r["number_of_units"])
                    z["ownership_pct"]=f'{r["ownership_pct"]:.4f}%'
                    for key in ("current_payment","proposed_monthly_without_reserves","proposed_monthly_reserves",
                                "bulk_cable_tv_per_unit","proposed_monthly_per_unit_maintenance"):
                        z[key]=_money(z[key])
                    display_rows.append(z)
                total_units=sum(r["number_of_units"] for r in rows)
                total_base=sum(r["proposed_monthly_without_reserves"]*r["number_of_units"] for r in rows)
                total_reserve=sum(r["proposed_monthly_reserves"]*r["number_of_units"] for r in rows)
                total_cable=sum(r["bulk_cable_tv_per_unit"]*r["number_of_units"] for r in rows)
                total_maintenance=sum(r["proposed_monthly_per_unit_maintenance"]*r["number_of_units"] for r in rows)
                total_current=sum(r["current_payment"]*r["number_of_units"] for r in rows)
                total_monthly=total_base+total_reserve+total_cable+total_maintenance
                display_rows.append({
                  "unit_type_name":"TOTAL","unit_remarks":"","ownership_pct":"",
                  "number_of_units":total_units,"_total_percentage":f'{k["ownership_total"]:.4f}%',
                  "current_payment":_money(total_current),"proposed_monthly_without_reserves":_money(total_base),
                  "proposed_monthly_reserves":_money(total_reserve),"bulk_cable_tv_per_unit":_money(total_cable),
                  "proposed_monthly_per_unit_maintenance":_money(total_maintenance),
                  "_proposed_total":_money(total_monthly)
                })
                content=html.Div([
                  html.Div(title,style={"fontSize":"12px","fontWeight":"700","marginBottom":"8px"}),
                  html.Div([dbc.Alert("Percentage of ownership totals 100%. The schedule allocates the full required amount to owners.",
                    color="success",className="py-2") if abs(k["ownership_total"]-100)<0.01 else
                    dbc.Alert(f'Ownership percentage totals {k["ownership_total"]:.2f}%. Review unit types.',color="warning",className="py-2")],
                    style={"fontSize":"9px"}),
                  _table(display_rows,cols),
                  html.Div("Fees shown are per unit per billing period. Annual and per-unit amounts depend on the selected billing frequency.",
                    style={"fontSize":"9px","color":MUTED,"marginTop":"8px"})
                ])
            return cards,html.Div([html.Div(buttons,style={"display":"flex","justifyContent":"flex-end","marginBottom":"8px"}),content]),html.Div(f"{k['unit_types']} unit types · {k['units']} units · {k['property_count']} properties")
        except Exception as exc:
            alert=dbc.Alert(f"Unable to load Fee Schedule data: {exc}",color="danger")
            return alert,alert,"Fee Schedule data could not be loaded."

    @app.callback(
      Output("fee-download","data"),Input("fee-csv","n_clicks"),
      State("fee-year","value"),State("fee-business-unit","value"),State("fee-property","value"),
      State("fee-property-global","value"),State("fee-budget-source","value"),prevent_initial_call=True)
    def export_fee(_clicks,year,business_unit,property_id,global_property,budget_source):
        selected=property_id if property_id not in (None,"ALL") else global_property
        rows=get_fee_schedule(year or 2026,business_unit,selected,budget_source)
        stream=io.StringIO()
        fields=["property_name","unit_type_code","unit_type_name","unit_remarks","ownership_pct","number_of_units",
          "current_payment","proposed_monthly_without_reserves","proposed_monthly_reserves",
          "bulk_cable_tv_per_unit","proposed_monthly_per_unit_maintenance"]
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction="ignore")
        writer.writeheader();writer.writerows(rows)
        return dcc.send_string(stream.getvalue(),f"fee_schedule_FY{year}.csv")
 
    @app.callback(
      Output("fee-unit-save-message","children"),Output("fee-refresh","data"),
      Input("fee-save-unit-type","n_clicks"),
      State("fee-property","value"),State("fee-property-global","value"),State("fee-year","value"),
      State("fee-edit-code","value"),State("fee-edit-name","value"),State("fee-edit-remarks","value"),
      State("fee-edit-ownership","value"),State("fee-edit-units","value"),State("fee-edit-current","value"),
      State("fee-edit-base","value"),State("fee-edit-reserve","value"),State("fee-edit-cable","value"),
      State("fee-edit-maintenance","value"),State("fee-refresh","data"),prevent_initial_call=True)
    def save_fee_unit_type(_clicks,property_id,global_property,year,code,name,remarks,ownership,units,
                           current,base,reserve,cable,maintenance,refresh):
        selected=property_id if property_id not in (None,"ALL") else global_property
        if selected in (None,"ALL"):
            return dbc.Alert("Select one property before saving a unit type.",color="warning"),no_update
        try:
            save_unit_type({"property_id":int(selected),"unit_type_code":code,"unit_type_name":name,
              "unit_remarks":remarks,"ownership_pct":ownership,"number_of_units":units,
              "current_payment":current,"proposed_monthly_without_reserves":base,
              "proposed_monthly_reserves":reserve,"bulk_cable_tv_per_unit":cable,
              "proposed_monthly_per_unit_maintenance":maintenance},int(year))
            return dbc.Alert("Unit type saved.",color="success"),(refresh or 0)+1
        except Exception as exc:
            return dbc.Alert(f"Unable to save unit type: {exc}",color="danger"),no_update

    @app.callback(Output("fee-manage-modal","is_open"),
      Input("fee-manage-open","n_clicks"),Input("fee-manage-close","n_clicks"),
      State("fee-manage-modal","is_open"),prevent_initial_call=True)
    def toggle_manage(open_click,close_click,is_open):
        if ctx.triggered_id=="fee-manage-open": return True
        if ctx.triggered_id=="fee-manage-close": return False
        return is_open

    @app.callback(Output("fee-message","children"),Input("fee-billing-frequency","value"),
      Input("fee-same-ownership","value"),State("fee-property","value"),State("fee-property-global","value"),
      State("fee-year","value"),prevent_initial_call=True)
    def persist_fee_settings(frequency,same,property_id,global_property,year):
        selected=property_id if property_id not in (None,"ALL") else global_property
        if selected in (None,"ALL"):
            raise PreventUpdate
        try:
            save_fee_settings(int(selected),int(year),frequency,"same" in (same or []))
            return dbc.Alert("Fee schedule settings saved.",color="success",duration=2500)
        except Exception as exc:
            return dbc.Alert(f"Unable to save fee settings: {exc}",color="danger")
