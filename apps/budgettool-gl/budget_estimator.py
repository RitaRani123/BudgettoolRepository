"""Dedicated interactive Budget Estimator page."""
import os
from dash import dcc, html, Input, Output, State, no_update
import dash_bootstrap_components as dbc
from services.property_service import get_properties

INK = "#18344b"
BLUE = "#17496b"
MUTED = "#718096"
BORDER = "#dfe6ec"
CATEGORIES = [
    ("Property Management Staff", .28), ("Repairs & Maintenance", .20),
    ("Utilities", .16), ("Insurance & Property Tax", .12),
    ("Security & Housekeeping", .10), ("Administrative & Other", .14),
]

def money(value):
    return "$" + format(float(value or 0), ",.0f")

def field(label, component, hint):
    return html.Div([
        html.Label(label, style={"fontSize":"10px","fontWeight":"700","color":"#34495e"}),
        component,
        html.Div(hint, style={"fontSize":"9px","color":MUTED,"marginTop":"3px"}),
    ])

def numeric(id_, value):
    return dbc.InputGroup([
        dbc.Input(id=id_, type="number", value=value, min=0, step=.25, debounce=True, size="sm"),
        dbc.InputGroupText("%", style={"fontSize":"10px"}),
    ])

def layout(property_id=None):
    year = int(os.environ.get("BUDGET_FISCAL_YEAR", "2026"))
    try:
        props = get_properties(year)
        options = [{"label":p.get("name"),"value":str(p.get("property_id"))} for p in props]
        requested = str(property_id) if property_id not in (None, "") else None
        selected = requested if requested and any(str(option["value"]) == requested for option in options) else (options[0]["value"] if options else None)
    except Exception:
        options, selected = [], None
    methods = [
        {"label":"Bottom-up (quantity × unit cost)","value":"bottom_up"},
        {"label":"Historical run-rate","value":"historical"},
        {"label":"Previous-year budget + growth","value":"growth"},
        {"label":"Fixed / variable cost split","value":"fixed_variable"},
        {"label":"Headcount-based","value":"headcount"},
        {"label":"Seasonal / monthly trend","value":"seasonal"},
    ]
    card = {"background":"white","border":"1px solid "+BORDER,"borderRadius":"11px","padding":"12px","marginBottom":"10px"}
    return html.Div([
        dcc.Store(id="estimator-result-store",data={}),

        dcc.Location(id="estimator-redirect",refresh=True),
        html.Div([
            html.Div("PLAN",style={"fontSize":"9px","fontWeight":"800","color":BLUE}),
            html.Div("Budget Intelligence Estimator",style={"fontSize":"18px","fontWeight":"800","color":INK}),
            html.Div("Estimate a budget from metrics, history and assumptions, then transfer it to Budget Planning.",style={"fontSize":"10px","color":MUTED}),
        ],style={"padding":"8px 14px 12px"}),
        html.Div([
            html.Label("ESTIMATE FOR",style={"fontSize":"9px","fontWeight":"800","color":MUTED}),
            dcc.Dropdown(id="estimator-property",options=options,value=selected,clearable=False,placeholder="Select a property",style={"width":"260px","fontSize":"11px"}),
            html.Div(id="estimator-property-context",style={"fontSize":"9px","color":MUTED}),
        ],style={**card,"display":"flex","alignItems":"center","gap":"12px","flexWrap":"wrap","margin":"0 8px 10px"}),
        html.Div([
            html.Div([
                html.Div("⚙ INPUTS  ·  What you set",style={"fontSize":"10px","fontWeight":"800","color":BLUE,"marginBottom":"8px"}),
                html.Div([
                    html.Div("1  How should we estimate?",style={"fontSize":"11px","fontWeight":"800","color":INK}),
                    html.Div("Pick the approach that fits the data you have.",style={"fontSize":"9px","color":MUTED,"margin":"4px 0 8px"}),
                    dcc.RadioItems(id="estimator-method",options=methods,value="bottom_up",
                        labelStyle={"display":"block","padding":"8px","border":"1px solid "+BORDER,"borderRadius":"8px","marginBottom":"4px","fontSize":"10px"}),
                    html.Div("SPREAD OVER THE YEAR",style={"fontSize":"9px","fontWeight":"800","color":MUTED,"marginTop":"12px"}),
                    dcc.RadioItems(id="estimator-spread",inline=True,value="historical",options=[
                        {"label":"Historical pattern","value":"historical"},{"label":"Even","value":"even"},
                        {"label":"Q4 Heavy","value":"q4"},{"label":"Summer Peak","value":"summer"},{"label":"H1 Heavy","value":"h1"}],
                        labelStyle={"fontSize":"9px","padding":"5px","marginRight":"3px"}),
                ],style=card),
                html.Div([
                    html.Div("2  What will change?",style={"fontSize":"11px","fontWeight":"800","color":INK}),
                    html.Div("Adjust assumptions only when next year differs from the baseline.",style={"fontSize":"9px","color":MUTED,"margin":"4px 0 10px"}),
                    dbc.Row([
                        dbc.Col(field("Prices (inflation)",numeric("estimator-inflation",3),"Annual supplier / price increase"),md=6),
                        dbc.Col(field("Unit cost change",numeric("estimator-unit-change",2),"Change in cost per unit"),md=6),
                        dbc.Col(field("Volume / occupancy change",numeric("estimator-volume-change",1),"Expected usage or occupancy shift"),md=6,className="mt-2"),
                        dbc.Col(field("Headcount change",numeric("estimator-headcount-change",0),"Staffing level change"),md=6,className="mt-2"),
                        dbc.Col(field("Fixed cost share",numeric("estimator-fixed-share",65),"Fixed portion of cost"),md=6,className="mt-2"),
                        dbc.Col(field("Contingency",numeric("estimator-contingency",2),"Reserve added to estimate"),md=6,className="mt-2"),
                    ],className="g-2"),
                ],style=card),
                html.Div([
                    html.Div([html.Div([html.Span("3",style={"background":BLUE,"color":"white","borderRadius":"50%","padding":"4px 7px","marginRight":"7px"}),html.B("Property inputs")]),html.Div("Property metrics and rates used by the estimate. Edit these values for the selected property.",style={"fontSize":"9px","color":MUTED,"marginTop":"5px"})],style={"marginBottom":"10px"}),
                    dbc.Button("↻ Reload defaults",id="estimator-reload-property-inputs",size="sm",color="light",outline=True,style={"fontSize":"9px","float":"right","marginTop":"-38px"}),
                    html.Div("SIZES & USAGE  ·  How much there is",style={"fontSize":"9px","fontWeight":"800","color":BLUE,"margin":"8px 0"}),
                    dbc.Row([
                        dbc.Col(field("Property staff",dbc.Input(id="estimator-staff",type="number",value=3.72,min=0,step=.01,size="sm"),"FTE · scaled to size"),md=6),
                        dbc.Col(field("Rentable area",dbc.Input(id="estimator-area",type="number",value=56300,min=0,step=1,size="sm"),"sq ft"),md=6),
                        dbc.Col(field("Energy consumption",dbc.InputGroup([dbc.Input(id="estimator-energy",type="number",value=366000,min=0,size="sm"),dbc.InputGroupText("kWh")]),"Annual usage"),md=6,className="mt-2"),
                        dbc.Col(field("Lease renewals / new leases",dbc.InputGroup([dbc.Input(id="estimator-leases",type="number",value=38,min=0,size="sm"),dbc.InputGroupText("leases")]),"Annual volume"),md=6,className="mt-2"),
                    ],className="g-2"),
                    html.Div("PRICES & RATES  ·  What each unit costs",style={"fontSize":"9px","fontWeight":"800","color":BLUE,"margin":"12px 0 8px"}),
                    dbc.Row([
                        dbc.Col(field("Annual cost / FTE",dbc.InputGroup([dbc.Input(id="estimator-cost-fte",type="number",value=62000,min=0,size="sm"),dbc.InputGroupText("$")]),"Per staff member"),md=6),
                        dbc.Col(field("Repairs & maintenance / sq ft",dbc.InputGroup([dbc.Input(id="estimator-repair-rate",type="number",value=2.2,min=0,step=.01,size="sm"),dbc.InputGroupText("$")]),"Annual rate"),md=6),
                        dbc.Col(field("Energy rate / kWh",dbc.InputGroup([dbc.Input(id="estimator-energy-rate",type="number",value=.16,min=0,step=.01,size="sm"),dbc.InputGroupText("$")]),"Cost per kWh"),md=6,className="mt-2"),
                        dbc.Col(field("Property tax / sq ft",dbc.InputGroup([dbc.Input(id="estimator-tax-rate",type="number",value=3.1,min=0,step=.01,size="sm"),dbc.InputGroupText("$")]),"Annual rate"),md=6,className="mt-2"),
                        dbc.Col(field("Insurance / sq ft",dbc.InputGroup([dbc.Input(id="estimator-insurance-rate",type="number",value=.8,min=0,step=.01,size="sm"),dbc.InputGroupText("$")]),"Annual rate"),md=6,className="mt-2"),
                        dbc.Col(field("Facility services / sq ft",dbc.InputGroup([dbc.Input(id="estimator-facility-rate",type="number",value=1.3,min=0,step=.01,size="sm"),dbc.InputGroupText("$")]),"Annual rate"),md=6,className="mt-2"),
                        dbc.Col(field("Leasing cost / lease",dbc.InputGroup([dbc.Input(id="estimator-leasing-rate",type="number",value=1200,min=0,size="sm"),dbc.InputGroupText("$")]),"Per lease"),md=6,className="mt-2"),
                    ],className="g-2"),
                    html.Div("FIXED AMOUNTS  ·  Planned yearly amounts",style={"fontSize":"9px","fontWeight":"800","color":BLUE,"margin":"12px 0 8px"}),
                    dbc.Row([
                        dbc.Col(field("Marketing campaigns (fixed)",dbc.InputGroup([dbc.Input(id="estimator-marketing",type="number",value=14686.96,min=0,size="sm"),dbc.InputGroupText("$")]),"Annual amount"),md=6),
                        dbc.Col(field("Capital improvements (planned)",dbc.InputGroup([dbc.Input(id="estimator-capex",type="number",value=88121.74,min=0,size="sm"),dbc.InputGroupText("$")]),"Annual amount"),md=6),
                        dbc.Col(field("Administration (fixed)",dbc.InputGroup([dbc.Input(id="estimator-admin",type="number",value=46998.26,min=0,size="sm"),dbc.InputGroupText("$")]),"Annual amount"),md=6,className="mt-2"),
                        dbc.Col(field("Per-unit contracts",dbc.InputGroup([dbc.Input(id="estimator-contracts",type="number",value=9343.25,min=0,size="sm"),dbc.InputGroupText("$")]),"Annual amount"),md=6,className="mt-2"),
                    ],className="g-2"),
                    html.Div(id="estimator-reserve-summary",style={"background":"#f0f5f8","padding":"8px","borderRadius":"7px","fontSize":"9px","marginTop":"10px"}),
                ],style=card),
                html.Div([
                    html.Div("4  Anything else to add?",style={"fontSize":"11px","fontWeight":"800","color":INK}),
                    html.Div("One-time costs or recurring items such as a roof repair or a new recurring subscription.",style={"fontSize":"9px","color":MUTED,"margin":"4px 0 8px"}),
                    dbc.Row([dbc.Col(dbc.Input(id="estimator-extra-name",placeholder="Item description",size="sm"),md=7),dbc.Col(dbc.InputGroup([dbc.Input(id="estimator-extra-amount",type="number",placeholder="Amount",min=0,size="sm"),dbc.InputGroupText("$")]),md=3),dbc.Col(dbc.Button("+ Add item",id="estimator-add-extra",size="sm",color="light",outline=True),md=2)],className="g-2"),
                    html.Div(id="estimator-extra-items",style={"fontSize":"9px","marginTop":"8px"}),
                    dcc.Store(id="estimator-extra-store",data=[]),
                ],style=card),
                html.Div([
                    html.Div("5  Estimation notes",style={"fontSize":"11px","fontWeight":"800","color":INK}),
                    dcc.Textarea(id="estimator-notes",placeholder="Add assumptions or notes for reviewers…",style={"width":"100%","minHeight":"58px","fontSize":"10px","marginTop":"8px","border":"1px solid "+BORDER,"borderRadius":"7px","padding":"8px"}),
                ],style=card),
            ]),
            html.Div([
                html.Div("◒ RESULTS  ·  Updates as you change the inputs",style={"fontSize":"10px","fontWeight":"800","color":"#32805b","marginBottom":"8px"}),
                html.Div(id="estimator-result-panel"),
                html.Div(id="estimator-warning"),
                html.Div(id="estimator-method-note",style={"fontSize":"9px","color":MUTED,"margin":"8px 0"}),
                html.Div([
                    dbc.Button("▧ Save scenario",id="estimator-save",color="light",outline=True,size="sm",style={"fontSize":"10px","marginRight":"8px","display":"inline-flex","visibility":"visible","opacity":"1","border":"1px solid #1d4965","color":"#1d4965","background":"transparent","padding":"8px 12px"}),
                    dbc.Button("➜ Transfer to Budget Planning",id="estimator-transfer",color="primary",size="sm",style={"fontSize":"10px","display":"inline-flex","visibility":"visible","opacity":"1","padding":"8px 12px"}),
                ],style={"display":"flex","visibility":"visible","opacity":"1","alignItems":"center","gap":"0","flexWrap":"wrap","marginTop":"8px"}),
                html.Div(id="estimator-action-message",style={"fontSize":"9px","marginTop":"7px"}),
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle("Save scenario")),
                    dbc.ModalBody([
                        dbc.Label(["Scenario name ", html.Span("*",style={"color":"#c0392b"})],html_for="estimator-scenario-name"),
                        dbc.Input(id="estimator-scenario-name",type="text",placeholder="Enter a scenario name",maxLength=160),
                        html.Div("This scenario will be saved to Unity Catalog and remain available after you close the browser.",style={"fontSize":"9px","color":MUTED,"marginTop":"7px"}),
                    ]),
                    dbc.ModalFooter([
                        dbc.Button("Cancel",id="estimator-scenario-cancel",color="light",outline=True),
                        dbc.Button("Save",id="estimator-scenario-confirm",color="primary"),
                    ]),
                ],id="estimator-scenario-modal",is_open=False,centered=True,backdrop="static"),
                html.Div([html.Div("Category breakdown",style={"fontSize":"11px","fontWeight":"800","padding":"10px","borderBottom":"1px solid "+BORDER}),html.Div(id="estimator-category-breakdown",style={"padding":"10px","overflowX":"auto"})],style={**card,"padding":"0","marginTop":"10px"}),
                dbc.Row([
                    dbc.Col(html.Div([
                        html.Div("Cost Center breakdown  ·  Allocated by existing budget shares",style={"fontSize":"10px","fontWeight":"800","padding":"10px","borderBottom":"1px solid "+BORDER}),
                        html.Div(id="estimator-cost-center-breakdown",style={"padding":"10px","flex":"1"})
                    ],style={**card,"padding":"0","marginTop":"10px","height":"100%","minHeight":"250px","display":"flex","flexDirection":"column"}),md=6),
                    dbc.Col(html.Div([
                        html.Div("Cost drivers  ·  Effect of each assumption on the recommendation",style={"fontSize":"10px","fontWeight":"800","padding":"10px","borderBottom":"1px solid "+BORDER}),
                        html.Div(id="estimator-cost-drivers",style={"padding":"10px","flex":"1"})
                    ],style={**card,"padding":"0","marginTop":"10px","height":"100%","minHeight":"250px","display":"flex","flexDirection":"column"}),md=6),
                ],className="g-2",align="stretch",style={"alignItems":"stretch"}),
                html.Div([html.Div("Calculation detail  ·  Formulas applied before assumptions",style={"fontSize":"10px","fontWeight":"800","padding":"10px","borderBottom":"1px solid "+BORDER}),html.Div(id="estimator-calculation-detail",style={"padding":"10px","overflowX":"auto"})],style={**card,"padding":"0","marginTop":"10px"}),
                html.Div([html.Div([html.Span("Savings opportunities",style={"fontSize":"11px","fontWeight":"800"}),html.Span("RULE-BASED",style={"fontSize":"8px","fontWeight":"800","color":"#245b7d","background":"#e8f1f8","padding":"4px 7px","borderRadius":"12px","marginLeft":"8px"})],style={"padding":"10px","borderBottom":"1px solid "+BORDER}),html.Div(id="estimator-savings-opportunities",style={"padding":"10px"})],style={**card,"padding":"0","marginTop":"10px"}),
            ]),
        ],style={"display":"grid","gridTemplateColumns":"minmax(350px,.9fr) minmax(480px,1.1fr)","gap":"12px","padding":"8px","alignItems":"start"}),
    ],style={"background":"#f4f7fa","minHeight":"100vh","fontFamily":"Inter,Arial,sans-serif","color":INK})

def register_callbacks(app):
    @app.callback(
        Output("estimator-staff","value"),Output("estimator-area","value"),Output("estimator-energy","value"),
        Output("estimator-leases","value"),Output("estimator-cost-fte","value"),Output("estimator-repair-rate","value"),
        Output("estimator-energy-rate","value"),Output("estimator-tax-rate","value"),Output("estimator-insurance-rate","value"),
        Output("estimator-facility-rate","value"),Output("estimator-leasing-rate","value"),Output("estimator-marketing","value"),
        Output("estimator-capex","value"),Output("estimator-admin","value"),Output("estimator-contracts","value"),
        Input("estimator-reload-property-inputs","n_clicks"),prevent_initial_call=True)
    def reload_property_defaults(clicks):
        # The current properties master has no property-metrics table. These editable starter assumptions
        # are reloaded until verified metrics are supplied by a connected Property Metrics source.
        return 3.72,56300,366000,38,62000,2.2,.16,3.1,.8,1.3,1200,14686.96,88121.74,46998.26,9343.25

    @app.callback(Output("estimator-extra-store","data"),Output("estimator-extra-items","children"),
        Input("estimator-add-extra","n_clicks"),State("estimator-extra-name","value"),
        State("estimator-extra-amount","value"),State("estimator-extra-store","data"),prevent_initial_call=True)
    def add_extra_item(clicks,item_name,amount,items):
        entries=list(items or [])
        if not item_name or amount is None or float(amount)<0:
            return no_update,dbc.Alert("Enter an item description and a non-negative amount.",color="warning",className="py-1")
        entries.append({"name":item_name.strip(),"amount":float(amount)})
        listing=html.Ul([html.Li(item["name"]+" — "+money(item["amount"])) for item in entries],style={"paddingLeft":"18px","marginBottom":"0"})
        return entries,listing

    @app.callback(
        Output("estimator-property-context","children"),Output("estimator-result-panel","children"),
        Output("estimator-warning","children"),Output("estimator-method-note","children"),
        Output("estimator-category-breakdown","children"),Output("estimator-cost-center-breakdown","children"),
        Output("estimator-cost-drivers","children"),Output("estimator-calculation-detail","children"),
        Output("estimator-savings-opportunities","children"),Output("estimator-result-store","data"),
        Input("estimator-property","value"),Input("estimator-method","value"),Input("estimator-spread","value"),
        Input("estimator-inflation","value"),Input("estimator-unit-change","value"),
        Input("estimator-volume-change","value"),Input("estimator-headcount-change","value"),
        Input("estimator-fixed-share","value"),Input("estimator-contingency","value"),
        Input("estimator-staff","value"),Input("estimator-area","value"),Input("estimator-energy","value"),
        Input("estimator-leases","value"),Input("estimator-cost-fte","value"),Input("estimator-repair-rate","value"),
        Input("estimator-energy-rate","value"),Input("estimator-tax-rate","value"),Input("estimator-insurance-rate","value"),
        Input("estimator-facility-rate","value"),Input("estimator-leasing-rate","value"),Input("estimator-marketing","value"),
        Input("estimator-capex","value"),Input("estimator-admin","value"),Input("estimator-contracts","value"),
        Input("estimator-extra-store","data"))
    def calculate(property_id,method,spread,inflation,unit_change,volume_change,headcount_change,fixed_share,contingency,
        staff_count,area,energy,leases,cost_fte,repair_rate,energy_rate,tax_rate,insurance_rate,facility_rate,leasing_rate,
        marketing,capex,admin,contracts,extra_items):
        try:
            year=int(os.environ.get("BUDGET_FISCAL_YEAR","2026"))
            properties=get_properties(year)
            prop=next((p for p in properties if str(p.get("property_id"))==str(property_id)),None)
            if not prop:
                raise ValueError("Select a property with an available fiscal-year record.")
            approved=float(prop.get("approved_amount") or 0)
            actual=float(prop.get("actual_amount") or 0)
            forecast=float(prop.get("forecast_year_end") or 0)
            baseline=approved or forecast or actual
            fallback=baseline<=0
            if fallback:
                baseline=250000.0
            inf=max(0,float(inflation or 0))/100
            unit=max(0,float(unit_change or 0))/100
            volume=float(volume_change or 0)/100
            staff=float(headcount_change or 0)/100
            fixed=min(100,max(0,float(fixed_share or 0)))/100
            reserve=max(0,float(contingency or 0))/100
            property_costs = {
                "Property Management Staff": float(staff_count or 0) * float(cost_fte or 0),
                "Repairs & Maintenance": float(area or 0) * float(repair_rate or 0),
                "Utilities": float(energy or 0) * float(energy_rate or 0),
                "Property Tax": float(area or 0) * float(tax_rate or 0),
                "Insurance": float(area or 0) * float(insurance_rate or 0),
                "Facility Services": float(area or 0) * float(facility_rate or 0),
                "Leasing": float(leases or 0) * float(leasing_rate or 0),
                "Marketing": float(marketing or 0),
                "Capital Improvements": float(capex or 0),
                "Administration": float(admin or 0),
                "Per-unit Contracts": float(contracts or 0),
            }
            property_input_total = sum(property_costs.values()) + sum(float(x.get("amount") or 0) for x in (extra_items or []))
            if method=="historical":
                raw=(actual or baseline)*(1+inf+volume)
                explanation="Historical run-rate: actual spend adjusted for price and volume."
            elif method=="growth":
                raw=(approved or baseline)*(1+inf+volume)
                explanation="Previous-year budget + growth: approved budget adjusted for price and volume."
            elif method=="fixed_variable":
                raw=baseline*(fixed*(1+inf)+(1-fixed)*(1+inf+volume))
                explanation="Fixed costs move with inflation; variable costs also move with volume."
            elif method=="headcount":
                raw=baseline*(1+inf)*(1+staff)
                explanation="Headcount-based: baseline adjusted for inflation and staffing."
            elif method=="seasonal":
                raw=baseline*(1+inf+volume)
                explanation="Seasonal trend: annual total follows price and volume assumptions."
            else:
                raw=(property_input_total or baseline)*(1+inf+unit)*(1+volume)
                explanation="Bottom-up: property quantities multiplied by editable unit rates, plus fixed and additional costs."
            subtotal=raw
            contingency_amount=subtotal*reserve
            total=subtotal+contingency_amount
            low,high=total*.96,total*1.04
            name=prop.get("name") or "Selected property"
            delta=((total/approved)-1)*100 if approved else None
            # Formula-derived planning sensitivity; not a statistical confidence interval.
            range_pct=min(.10,max(.02,(abs(inf)+abs(unit)+abs(volume))*.8))
            low,high=total*(1-range_pct),total*(1+range_pct)
            input_values=[staff_count,area,energy,leases,cost_fte,repair_rate,energy_rate,tax_rate,insurance_rate,facility_rate,leasing_rate,marketing,capex,admin,contracts]
            input_coverage=sum(v is not None for v in input_values)/len(input_values)
            confidence_score=min(99,round(70+20*input_coverage+(5 if method=="bottom_up" else 0)))
            confidence_label="High" if confidence_score>=85 else ("Medium" if confidence_score>=70 else "Low")
            potential_savings=max(0.0,baseline-subtotal)
            context=(prop.get("kind") or "Property")+" · "+(prop.get("city") or "Location unavailable")+" · approved FY"+str(year)+" budget "+money(approved)
            panel=html.Div([
                html.Div([
                    html.Div([
                        html.Div("RECOMMENDED BUDGET · FY"+str(year)+" · "+name.upper(),style={"fontSize":"9px","fontWeight":"800","color":"#c8d9e8","letterSpacing":".25px"}),
                        html.Div("▦  FORMULA-BASED · NOT AI",style={"fontSize":"8px","fontWeight":"800","color":"#e8f1f8","background":"rgba(255,255,255,.16)","padding":"6px 9px","borderRadius":"16px","whiteSpace":"nowrap"}),
                    ],style={"display":"flex","justifyContent":"space-between","alignItems":"center","gap":"8px","flexWrap":"wrap"}),
                    html.Div([
                        html.Div([
                            html.Div(money(total),style={"fontSize":"30px","fontWeight":"800","lineHeight":"1.15","color":"white"}),
                            html.Div((("▲ " if total>=approved else "▼ ")+money(abs(total-approved))+" ("+format(delta,"+.1f")+"%) vs existing approved "+money(approved)) if delta is not None else "No approved budget available for comparison",style={"fontSize":"10px","color":"#d6e5ef","marginTop":"5px"}),
                        ]),
                        html.Div([html.Div("CONFIDENCE",style={"fontSize":"9px","fontWeight":"800","color":"#c8d9e8","textAlign":"right"}),html.Div([html.B(confidence_label)," ",html.Span(str(confidence_score)+"/100",style={"fontSize":"11px","color":"#d6e5ef"})],style={"fontSize":"16px","fontWeight":"800","color":"white","textAlign":"right","marginTop":"4px"})],style={"minWidth":"105px"}),
                    ],style={"display":"flex","justifyContent":"space-between","alignItems":"center","gap":"12px","marginTop":"5px"}),
                ],style={"padding":"16px 18px 20px"}),
                html.Div([
                    html.Div([html.Div("Optimistic (low)",style={"fontSize":"9px","color":"#d6e5ef"}),html.B(money(low),style={"fontSize":"14px","color":"white"})],style={"textAlign":"center","flex":"1"}),
                    html.Div([html.Div("Base case",style={"fontSize":"9px","color":"#d6e5ef"}),html.B(money(total),style={"fontSize":"14px","color":"white"})],style={"textAlign":"center","flex":"1"}),
                    html.Div([html.Div("Conservative (high)",style={"fontSize":"9px","color":"#d6e5ef"}),html.B(money(high),style={"fontSize":"14px","color":"white"})],style={"textAlign":"center","flex":"1"}),
                ],style={"display":"flex","justifyContent":"space-around","gap":"8px","padding":"0 18px 12px"}),
                html.Div([html.Div(style={"height":"9px","background":"rgba(220,235,246,.28)","borderRadius":"10px","width":"100%"}),html.Div(style={"height":"17px","width":"4px","background":"white","borderRadius":"3px","position":"absolute","left":"50%","top":"-4px","transform":"translateX(-50%)"})],style={"position":"relative","margin":"0 18px"}),
                html.Div("Range ±"+format(range_pct*100,".1f")+"% · planning sensitivity based on combined price, unit-cost and volume assumptions",style={"fontSize":"9px","color":"#d6e5ef","padding":"8px 18px 14px"}),
                html.Div([
                    html.Div([html.Div("Subtotal",style={"fontSize":"9px","color":"#c8d9e8"}),html.B(money(subtotal),style={"fontSize":"12px","color":"white"})]),
                    html.Div([html.Div("+ Contingency",style={"fontSize":"9px","color":"#c8d9e8"}),html.B(money(contingency_amount),style={"fontSize":"12px","color":"white"})]),
                    html.Div([html.Div("Baseline cost",style={"fontSize":"9px","color":"#c8d9e8"}),html.B(money(baseline),style={"fontSize":"12px","color":"white"})]),
                    html.Div([html.Div("− Potential savings",style={"fontSize":"9px","color":"#c8d9e8"}),html.B(money(potential_savings),style={"fontSize":"12px","color":"white"})]),
                ],style={"display":"grid","gridTemplateColumns":"repeat(4,minmax(0,1fr))","gap":"12px","borderTop":"1px solid rgba(220,235,246,.25)","margin":"0 18px","padding":"12px 0 15px"}),
            ],style={"background":"linear-gradient(115deg,#123e5d,#1b3853)","borderRadius":"12px","boxShadow":"0 5px 16px rgba(20,45,70,.16)","overflow":"hidden"})
            zero_components=[label for label,value in property_costs.items() if value <= 0]
            quality_warning=dbc.Alert([
                html.Div("⚠  Data-quality warnings",style={"fontWeight":"800","marginBottom":"4px"}),
                html.Ul([html.Li(str(len(zero_components))+" cost component(s) calculate to zero – check the inputs.")],style={"marginBottom":"0","paddingLeft":"18px"})
            ],color="warning",className="py-2",style={"fontSize":"10px","background":"#fff3cd","borderColor":"#ffe69c","color":"#664d03","borderRadius":"10px"}) if zero_components else html.Div()
            baseline_warning=dbc.Alert("No approved budget, forecast or actuals found. A $250,000 planning baseline is being used; verify it before approval." if fallback else "Baseline uses approved budget, otherwise forecast, otherwise actuals.",color="warning" if fallback else "light",className="py-2",style={"fontSize":"9px"})
            warning=html.Div([quality_warning,baseline_warning],style={"display":"flex","flexDirection":"column","gap":"6px"})
            th={"fontSize":"8px","padding":"8px","background":"#1d4965","color":"white","fontWeight":"800","whiteSpace":"nowrap"}
            td={"fontSize":"9px","padding":"8px","borderBottom":"1px solid #e8edf2","whiteSpace":"nowrap"}
            # Compare the estimate with the latest approved budget's actual expense categories.
            existing_by_category = {}
            try:
                from database.databricks_connection import query_rows
                existing_rows = query_rows(
                    "SELECT ga.account_name AS category, SUM(bm.budget_amount) AS amount "
                    "FROM budget_catalog.budget.budgets b "
                    "JOIN budget_catalog.budget.budget_line_items li ON li.budget_id=b.budget_id AND li.is_active=true "
                    "JOIN budget_catalog.budget.gl_sub_accounts sa ON li.gl_sub_account_id=sa.gl_sub_account_id "
                    "JOIN budget_catalog.budget.gl_accounts ga ON sa.gl_account_id=ga.gl_account_id "
                    "JOIN budget_catalog.budget.budget_months bm ON li.budget_line_item_id=bm.budget_line_item_id "
                    "WHERE b.property_id = ? AND b.fiscal_year = ? "
                    "AND lower(trim(b.budget_status)) = 'approved' AND lower(ga.account_type)='expenses' "
                    "AND b.budget_id = (SELECT MAX(b2.budget_id) "
                    "FROM budget_catalog.budget.budgets b2 "
                    "WHERE b2.property_id = b.property_id AND b2.fiscal_year = b.fiscal_year "
                    "AND lower(trim(b2.budget_status)) = 'approved') "
                    "GROUP BY ga.account_name",
                    [int(property_id), int(year)],
                )
                existing_by_category = {str(row.get("category") or "").strip().casefold(): float(row.get("amount") or 0) for row in existing_rows}
            except Exception:
                existing_by_category = {}

            category_components = [
                ("Property Management Staff", ["Property Management Staff"]),
                ("Repairs & Maintenance", ["Repairs & Maintenance"]),
                ("Utilities", ["Utilities"]),
                ("Property Taxes", ["Property Tax"]),
                ("Insurance", ["Insurance"]),
                ("Facility Services", ["Facility Services"]),
                ("Leasing & Marketing", ["Leasing", "Marketing"]),
                ("Capital Improvements", ["Capital Improvements"]),
                ("Administration & Contracts", ["Administration", "Per-unit Contracts"]),
                ("Reserve Contributions", []),
            ]
            base_component_total = sum(sum(property_costs.get(key, 0.0) for key in keys) for _, keys in category_components)
            additional_total = sum(float(item.get("amount") or 0) for item in (extra_items or []))
            allocatable_base = base_component_total + additional_total
            allocation_scale = subtotal / allocatable_base if allocatable_base > 0 else 0.0
            breakdown = []
            for category_name, component_keys in category_components:
                method_base = sum(property_costs.get(key, 0.0) for key in component_keys)
                if category_name == "Administration & Contracts":
                    method_base += additional_total
                recommended_amount = method_base * allocation_scale
                if category_name == "Reserve Contributions":
                    recommended_amount = contingency_amount
                elif not allocatable_base:
                    recommended_amount = subtotal / (len(category_components) - 1)
                low_amount = recommended_amount * (1 - range_pct)
                high_amount = recommended_amount * (1 + range_pct)
                existing_amount = existing_by_category.get(category_name.casefold())
                if existing_amount is None:
                    aliases = {
                        "property taxes": ["property tax", "taxes"],
                        "leasing & marketing": ["leasing", "marketing"],
                        "administration & contracts": ["administration", "contracts"],
                        "reserve contributions": ["reserve", "sirs"],
                    }.get(category_name.casefold(), [])
                    existing_amount = sum(value for key, value in existing_by_category.items() if any(alias in key for alias in aliases)) if aliases else None
                change_amount = recommended_amount - existing_amount if existing_amount is not None else None
                breakdown.append({
                    "category": category_name, "method_base": round(method_base, 2),
                    "low": round(low_amount, 2), "recommended": round(recommended_amount, 2),
                    "high": round(high_amount, 2),
                    "existing": round(existing_amount, 2) if existing_amount is not None else None,
                    "change": round(change_amount, 2) if change_amount is not None else None,
                })
            if breakdown:
                recommended_difference = round(total - sum(row["recommended"] for row in breakdown), 2)
                breakdown[-1]["recommended"] = round(breakdown[-1]["recommended"] + recommended_difference, 2)
                breakdown[-1]["low"] = round(breakdown[-1]["recommended"] * (1 - range_pct), 2)
                breakdown[-1]["high"] = round(breakdown[-1]["recommended"] * (1 + range_pct), 2)
                if breakdown[-1]["existing"] is not None:
                    breakdown[-1]["change"] = round(breakdown[-1]["recommended"] - breakdown[-1]["existing"], 2)

            th={"fontSize":"8px","padding":"8px","background":"#1d4965","color":"white","fontWeight":"800","whiteSpace":"nowrap","textAlign":"right"}
            td={"fontSize":"9px","padding":"8px","borderBottom":"1px solid #e8edf2","whiteSpace":"nowrap","textAlign":"right"}
            headers=["CATEGORY","METHOD BASE","LOW","RECOMMENDED","HIGH","EXISTING","CHANGE"]
            rows=[]
            for item in breakdown:
                change_text = "—" if item["change"] is None else (("+" if item["change"] >= 0 else "−") + money(abs(item["change"])) + (f" ({item['change']/item['existing']*100:+.1f}%)" if item["existing"] else " (new)"))
                rows.append(html.Tr([
                    html.Td(item["category"],style={**td,"textAlign":"left","whiteSpace":"normal"}),
                    html.Td(money(item["method_base"]),style=td),html.Td(money(item["low"]),style=td),
                    html.Td(html.B(money(item["recommended"])),style=td),html.Td(money(item["high"]),style=td),
                    html.Td(money(item["existing"]) if item["existing"] is not None else "—",style=td),
                    html.Td(change_text,style={**td,"color":"#b33b3b" if item["change"] and item["change"] > 0 else "#26734d"}),
                ]))
            totals = {key: round(sum(row[key] or 0 for row in breakdown),2) for key in ("method_base","low","recommended","high","existing","change")}
            has_existing = any(row["existing"] is not None for row in breakdown)
            rows.append(html.Tr([
                html.Th("TOTAL",style={"fontSize":"9px","padding":"9px 8px","background":"#f1f5f8","textAlign":"left","borderTop":"2px solid #d9e2e9"}),
                *[html.Th(money(totals[key]) if key not in ("existing","change") or has_existing else "—",
                          style={"fontSize":"9px","padding":"9px 8px","background":"#f1f5f8","textAlign":"right","fontWeight":"800","borderTop":"2px solid #d9e2e9"})
                  for key in ("method_base","low","recommended","high","existing","change")]
            ]))
            table=html.Table([html.Thead(html.Tr([html.Th(h,style={**th,"textAlign":"left" if i==0 else "right"}) for i,h in enumerate(headers)])),html.Tbody(rows)],style={"width":"100%","borderCollapse":"collapse","minWidth":"760px"})
            patterns={"historical":[8,8,8,8,9,9,9,9,9,9,8,6],"even":[1]*12,"q4":[6,6,7,7,7,7,8,8,9,11,12,12],"summer":[7,7,8,9,10,11,11,10,8,7,6,6],"h1":[10,10,10,9,9,9,7,7,7,7,7,8]}
            weights=patterns.get(spread,patterns["historical"])
            months=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
            values=[total*w/sum(weights) for w in weights]
            peak=max(values) or 1
            monthly=html.Div([html.Div([html.Div(m,style={"fontSize":"8px","color":MUTED}),html.Div(html.Div(style={"height":format(v/peak*100,".0f")+"%","background":"#397da5","width":"100%"}),style={"height":"65px","background":"#e8edf2","display":"flex","alignItems":"end","overflow":"hidden"}),html.Div(money(v),style={"fontSize":"7px","whiteSpace":"nowrap"})],style={"flex":"1","minWidth":"0","textAlign":"center"}) for m,v in zip(months,values)],style={"display":"flex","gap":"5px","overflowX":"auto"})
            # Rule-based savings opportunities: target savings against baseline,
            # plus controllable reductions where the recommendation exceeds an approved
            # category allocation. Do not label approved-budget comparisons as prior-year actuals.
            savings_items = []
            target_savings = max(0.0, baseline * 0.02)
            if target_savings > 0:
                optimized_target = max(0.0, baseline - target_savings)
                savings_items.append((
                    "Achieve the 2% target-savings assumption",
                    "Baseline cost less the 2% target: " + money(baseline) + " → " + money(optimized_target) + ". Assign an owner and savings plan by category.",
                    target_savings,
                ))
            category_savings = []
            for item in breakdown:
                prior = item.get("existing")
                recommended_value = float(item.get("recommended") or 0)
                if prior is not None and recommended_value > float(prior or 0):
                    increase = recommended_value - float(prior or 0)
                    release = increase * 0.25
                    if release >= 1:
                        category_savings.append((item["category"], increase, release))
            for category_name, increase, release in sorted(category_savings, key=lambda row: row[2], reverse=True):
                savings_items.append((
                    "Challenge " + category_name + " increase",
                    "Recommendation is " + money(increase) + " above the approved category allocation. Holding the increase to 75% would release the amount shown.",
                    release,
                ))
            variable_candidates = [
                (row["category"], float(row["method_base"] or 0))
                for row in breakdown
                if any(term in row["category"].casefold() for term in ("repairs", "facility", "utilities", "leasing"))
            ]
            if variable_candidates:
                largest_variable, variable_base = max(variable_candidates, key=lambda row: row[1])
                negotiated_saving = variable_base * 0.01
                if negotiated_saving >= 1:
                    savings_items.append((
                        "Negotiate unit rates on " + largest_variable,
                        "Largest eligible variable-cost category; each 1% rate improvement is worth " + money(negotiated_saving) + ".",
                        negotiated_saving,
                    ))
            savings_panel = html.Div([
                html.Div([
                    html.Div([
                        html.Div(title,style={"fontSize":"9px","fontWeight":"700","color":INK}),
                        html.Div(description,style={"fontSize":"8px","color":MUTED,"lineHeight":"1.45","marginTop":"3px"}),
                    ],style={"flex":"1","minWidth":"0"}),
                    html.B(money(amount),style={"fontSize":"9px","color":"#26734d","whiteSpace":"nowrap","paddingLeft":"12px"}),
                ],style={"display":"flex","alignItems":"center","justifyContent":"space-between","gap":"10px","padding":"12px 2px","borderBottom":"1px solid #edf0f3"})
                for title,description,amount in savings_items
            ] or [html.Div("No savings opportunities can be calculated from the current baseline and available approved category data.",style={"fontSize":"9px","color":MUTED,"padding":"8px"})])
            expense_lines=[{"category":row["category"],"description":"Budget Estimator calculated allocation","quantity":1,"unit_cost":row["recommended"],"amount":row["recommended"],"phasing":"Monthly"} for row in breakdown if row["recommended"] > 0]
            data={"property_id":str(property_id),"property_name":name,"fiscal_year":year,"recommended":round(total,2),"method":method,"property_input_total":round(property_input_total,2),"expense_lines":expense_lines,"category_breakdown":breakdown,"low":round(low,2),"high":round(high,2),"baseline":round(baseline,2)}
            note=explanation+" The displayed range is a planning sensitivity band, not a statistical confidence interval."
            # Allocate the latest approved property budget across configured cost centres.
            center_rows = []
            try:
                from database.databricks_connection import query_rows
                center_rows = query_rows(
                    "SELECT 'Unallocated' AS cost_center, SUM(bm.budget_amount) AS amount "
                    "FROM budget_catalog.budget.budgets b "
                    "JOIN budget_catalog.budget.budget_line_items li ON li.budget_id=b.budget_id AND li.is_active=true "
                    "JOIN budget_catalog.budget.budget_months bm ON li.budget_line_item_id=bm.budget_line_item_id "
                    "WHERE b.property_id = ? AND b.fiscal_year = ? AND lower(trim(b.budget_status)) = 'approved' "
                    "AND b.budget_id = (SELECT MAX(b2.budget_id) "
                    "FROM budget_catalog.budget.budgets b2 "
                    "WHERE b2.property_id = b.property_id AND b2.fiscal_year = b.fiscal_year "
                    "AND lower(trim(b2.budget_status)) = 'approved') "
                    "GROUP BY b.property_id",
                    [int(property_id), int(year)],
                )
            except Exception:
                center_rows = []
            center_total = sum(float(row.get("amount") or 0) for row in center_rows)
            if not center_rows and approved > 0:
                center_rows = [{"cost_center": "Unallocated", "amount": approved}]
                center_total = approved
            if center_rows:
                center_items = []
                for row in center_rows:
                    amount = float(row.get("amount") or 0)
                    share = amount / center_total * 100 if center_total else 0
                    center_items.append(html.Div([
                        html.Div([
                            html.Span(str(row.get("cost_center") or "Unallocated"), style={"fontSize":"9px","color":"#34495e","fontWeight":"600","maxWidth":"65%","overflowWrap":"anywhere"}),
                            html.B(money(amount), style={"fontSize":"9px","color":INK,"whiteSpace":"nowrap"}),
                            html.Div(html.Div(style={"height":"5px","width":format(share,".1f")+"%","background":"#245b7d","borderRadius":"5px"}),style={"height":"5px","background":"#e7ebef","borderRadius":"5px","minWidth":"64px","flex":"0 0 28%"}),
                        ],style={"display":"flex","alignItems":"center","justifyContent":"space-between","gap":"9px"}),
                    ],style={"border":"1px solid #e2e8ed","borderRadius":"9px","padding":"10px","marginBottom":"7px"}))
                center_panel = html.Div(center_items + [
                    html.Div([html.Span("Total allocated",style={"fontSize":"9px","fontWeight":"700"}),html.B(money(center_total),style={"fontSize":"10px"})],
                        style={"display":"flex","justifyContent":"space-between","borderTop":"1px solid #e8edf2","padding":"8px 2px 0","marginTop":"3px"})
                ])
            else:
                center_panel = html.Div("No approved budget is available for this property and fiscal year.",style={"fontSize":"9px","color":MUTED,"padding":"8px"})
            driver_rows=[
                ("Contingency", contingency_amount),
                ("Cost escalation (inflation)", subtotal * inf),
                ("Volume / activity change", baseline * volume),
                ("Unit cost change", property_input_total * unit if method=="bottom_up" else baseline * unit if method in ("historical","growth","seasonal","fixed_variable") else 0),
                ("Headcount change", baseline * staff if method=="headcount" else 0),
            ]
            driver_items = [
                html.Div([html.Span(label,style={"fontSize":"9px","color":"#536579"}),
                    html.Span(("+" if value>=0 else "−")+money(abs(value)),style={"fontSize":"9px","fontWeight":"700","color":"#b33b3b" if value>0 else "#26734d"})],
                    style={"display":"flex","justifyContent":"space-between","alignItems":"center","padding":"10px 0","borderBottom":"1px solid #edf0f3"})
                for label,value in driver_rows
            ]
            ranked_categories = sorted([(row["category"], row["recommended"]) for row in breakdown], key=lambda item: item[1], reverse=True)[:3]
            top_text = "Top categories: " + (", ".join(
                label + " (" + format((value / total * 100), ".0f") + "%)" for label,value in ranked_categories
            ) if total else "No category allocation available")
            driver_panel = html.Div(driver_items + [
                html.Div(top_text,style={"fontSize":"9px","color":MUTED,"lineHeight":"1.5","paddingTop":"12px"})
            ])
            formulas=[("Property Management Staff",str(float(staff_count or 0))+" FTE × "+money(cost_fte)+" per FTE",property_costs["Property Management Staff"]),("Repairs & Maintenance",str(float(area or 0))+" sq ft × "+money(repair_rate)+" per sq ft",property_costs["Repairs & Maintenance"]),("Utilities",str(float(energy or 0))+" kWh × "+money(energy_rate)+" per kWh",property_costs["Utilities"]),("Property Taxes",str(float(area or 0))+" sq ft × "+money(tax_rate)+" per sq ft",property_costs["Property Tax"]),("Insurance",str(float(area or 0))+" sq ft × "+money(insurance_rate)+" per sq ft",property_costs["Insurance"]),("Facility Services",str(float(area or 0))+" sq ft × "+money(facility_rate)+" per sq ft",property_costs["Facility Services"]),("Leasing & Marketing",str(int(leases or 0))+" leases × "+money(leasing_rate)+" + "+money(marketing)+" marketing",property_costs["Leasing"]+property_costs["Marketing"]),("Capital Improvements","Planned capital projects = "+money(capex),property_costs["Capital Improvements"]),("Administration & Contracts",money(admin)+" administration + "+money(contracts)+" contracts",property_costs["Administration"]+property_costs["Per-unit Contracts"])]
            # Calculation detail uses its own column styles. Do not reuse the category
            # breakdown styles above: those are right-aligned numeric columns.
            calc_header = {
                "fontSize": "9px", "padding": "10px 12px", "background": "#1d4965",
                "color": "white", "fontWeight": "800", "verticalAlign": "middle",
                "borderBottom": "1px solid #dce5eb",
            }
            calc_cell = {
                "fontSize": "10px", "padding": "10px 12px",
                "borderBottom": "1px solid #e8edf2", "verticalAlign": "middle",
                "lineHeight": "1.45",
            }
            formula_table = html.Table([
                html.Thead(html.Tr([
                    html.Th("CATEGORY", style={**calc_header, "width": "28%", "textAlign": "left"}),
                    html.Th("FORMULA", style={**calc_header, "width": "52%", "textAlign": "center"}),
                    html.Th("RESULT", style={**calc_header, "width": "20%", "textAlign": "right"}),
                ])),
                html.Tbody([
                    html.Tr([
                        html.Td(label, style={**calc_cell, "width": "28%", "textAlign": "left", "fontWeight": "500"}),
                        html.Td(formula, style={**calc_cell, "width": "52%", "textAlign": "center", "whiteSpace": "normal", "overflowWrap": "anywhere", "color": "#536579"}),
                        html.Td(money(value), style={**calc_cell, "width": "20%", "textAlign": "right", "whiteSpace": "nowrap", "fontWeight": "600"}),
                    ]) for label, formula, value in formulas
                ])
            ], style={
                "width": "100%", "tableLayout": "fixed", "borderCollapse": "collapse",
                "minWidth": "600px", "margin": "0",
            })
            return context,panel,warning,note,table,center_panel,driver_panel,formula_table,savings_panel,data
        except Exception as exc:
            alert=dbc.Alert("Unable to calculate estimate: "+str(exc),color="danger",className="py-1")
            return "Property context unavailable",alert,alert,"Check property selection and Databricks connection.",html.Div(),html.Div(),html.Div(),html.Div(),html.Div(),{}

    @app.callback(
        Output("estimator-scenario-modal","is_open"),Output("estimator-scenario-name","value"),
        Input("estimator-save","n_clicks"),Input("estimator-scenario-cancel","n_clicks"),
        State("estimator-property","value"),State("estimator-method","value"),
        prevent_initial_call=True,
    )
    def toggle_scenario_modal(save_clicks,cancel_clicks,property_id,method):
        from dash import ctx
        if ctx.triggered_id == "estimator-scenario-cancel":
            return False, no_update
        try:
            year=int(os.environ.get("BUDGET_FISCAL_YEAR","2026"))
            prop=next((p for p in get_properties(year) if str(p.get("property_id"))==str(property_id)),{})
            property_name=prop.get("name") or "Property"
        except Exception:
            year=int(os.environ.get("BUDGET_FISCAL_YEAR","2026"))
            property_name="Property"
        method_label=str(method or "bottom_up").replace("_"," ").title()
        return True, f"FY{year} {property_name} {method_label}"

    @app.callback(
        Output("estimator-scenario-modal","is_open",allow_duplicate=True),
        Output("estimator-action-message","children"),
        Input("estimator-scenario-confirm","n_clicks"),
        State("estimator-scenario-name","value"),State("estimator-result-store","data"),
        State("estimator-notes","value"),prevent_initial_call=True,
    )
    def save_scenario(clicks,scenario_name,result,notes):
        if not result or not result.get("property_id"):
            return True,dbc.Alert("Select a property and calculate an estimate before saving.",color="warning",className="py-1")
        scenario_name=str(scenario_name or "").strip()
        if not scenario_name:
            return True,dbc.Alert("Scenario name is required.",color="warning",className="py-1")
        try:
            from services.estimator_scenario_service import save_estimator_scenario
            scenario_id=save_estimator_scenario(scenario_name=scenario_name,result=result,notes=notes or "",created_by=os.environ.get("DATABRICKS_USER","Budget Tool User"))
            return False,dbc.Alert(f"Scenario '{scenario_name}' saved to Unity Catalog (ID: {scenario_id}).",color="success",className="py-1")
        except Exception as exc:
            return True,dbc.Alert("Scenario could not be saved: "+str(exc),color="danger",className="py-1")

    @app.callback(Output("estimator-redirect","href"),Output("estimator-action-message","children",allow_duplicate=True),
        Input("estimator-transfer","n_clicks"),State("estimator-result-store","data"),
        State("estimator-notes","value"),prevent_initial_call=True)
    def transfer(clicks,result,notes):
        if not result or not result.get("property_id"):
            return no_update,dbc.Alert("Select a property and calculate an estimate first.",color="warning",className="py-1")
        try:
            from services.budget_service import save_budget
            budget_id=save_budget(property_id=result["property_id"],fiscal_year=result["fiscal_year"],
                owner_name="Demo Administrator",budget_name=result["property_name"]+" FY"+str(result["fiscal_year"])+" Estimator Draft",
                amount=result["recommended"],status="Draft",currency="USD",budget_function="Property operations",
                scenario="Base",budget_period="Annual",assumptions="Generated by Budget Estimator using "+result["method"]+".",
                notes=notes or "",expense_lines=result["expense_lines"],revenue_lines=[])
            return "/budget-planning",dbc.Alert("Transferred to Budget Planning as Draft budget "+str(budget_id)+".",color="success",className="py-1")
        except Exception as exc:
            return no_update,dbc.Alert("Transfer failed: "+str(exc),color="danger",className="py-1")
