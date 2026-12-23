from dataclasses import asdict
from pathlib import Path
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from soilloop import Scenario, simulate, compare, sweep

st.set_page_config(page_title="SoilLoop | Remediation Simulator", page_icon="🌿", layout="wide")
ROOT = Path(__file__).resolve().parent
COLORS = ["#64748B", "#087C78", "#E8A54B", "#4F80C3"]

st.markdown("""
<style>
.block-container {max-width: 1280px; padding-top: 2.2rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {
  background:#F1F6F5; border:1px solid #DCE9E6;
  border-radius:12px; padding:14px 16px;
  box-sizing:border-box; min-height:7.75rem; height:100%;
}
/* Stretch the summary cards to match the tallest card, without clipping text. */
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]) {
  align-items: stretch !important;
}
[data-testid="stColumn"]:has([data-testid="stMetric"]) > div,
[data-testid="stColumn"]:has([data-testid="stMetric"]) [data-testid="stVerticalBlock"],
[data-testid="stColumn"]:has([data-testid="stMetric"]) [data-testid="stElementContainer"]:has([data-testid="stMetric"]) {
  height:100%;
}
[data-testid="stMetricDelta"] svg {display:none !important;}
[data-testid="stMetricLabel"] {font-weight:600;}
/* Keep metric values and their units readable at narrow widths and browser zoom. */
[data-testid="stMetricValue"] {
  font-size: clamp(1.15rem, 1.9vw, 1.75rem) !important;
  line-height: 1.25 !important;
  white-space: normal !important;
  overflow: visible !important;
  text-overflow: clip !important;
}
[data-testid="stMetricValue"] > div {
  font-size: inherit !important;
  line-height: inherit !important;
  white-space: normal !important;
  overflow-wrap: anywhere !important;
  overflow: visible !important;
  text-overflow: clip !important;
}
[data-testid="stMetricLabel"] p,
[data-testid="stMetricDelta"] > div {
  white-space: normal !important;
  overflow-wrap: anywhere !important;
  overflow: visible !important;
  text-overflow: clip !important;
}
</style>
""", unsafe_allow_html=True)

presets = pd.read_csv(ROOT / "data" / "scenarios.csv").set_index("name")

def load_preset():
    row = presets.loc[st.session_state.preset]
    for k in Scenario.__dataclass_fields__:
        value = row[k]
        st.session_state[k] = int(value) if k == "stages" else float(value)
    st.session_state["recovery_pct"] = float(row.recovery)*100
    st.session_state["treatment_pct"] = float(row.treatment)*100

def default_state():
    if "preset" not in st.session_state:
        st.session_state.preset = "Reference case"
        load_preset()
    if "active_scenario" not in st.session_state:
        st.session_state.active_scenario = Scenario()

default_state()
with st.sidebar:
    st.header("Simulation inputs")
    st.selectbox("Example scenario", presets.index.tolist(), key="preset", on_change=load_preset)
    st.caption("Illustrative inputs, not measured site data.")
    with st.form("inputs"):
        st.subheader("Soil and washing")
        soil = st.number_input("Dry soil mass (kg)", 1.0, 1e7, key="soil_kg", step=100.0)
        initial = st.number_input("Initial concentration (mg/kg)", 0.0, 1e7, key="initial_mg_kg", step=10.0)
        kd = st.number_input("Partition coefficient Kd (L/kg)", 0.0, 1e5, key="kd_l_kg", step=0.5,
                             help="Equilibrium solid concentration divided by dissolved concentration. Larger Kd indicates stronger retention.")
        ratio = st.number_input("Water-to-soil ratio (L/kg per stage)", 0.01, 1000.0, key="wash_l_kg", step=0.5)
        stages = st.slider("Number of wash stages", 1, 20, key="stages")
        st.subheader("Water loop")
        recovery = st.slider("Water recovery (%)", 0.0, 100.0, key="recovery_pct", step=1.0)
        treatment = st.slider("Dissolved contaminant capture (%)", 0.0, 100.0, key="treatment_pct", step=1.0)
        target = st.number_input("Illustrative soil target (mg/kg)", 0.0, 1e7, key="target_mg_kg", step=5.0)
        submitted = st.form_submit_button("Run simulation", type="primary", width="stretch")
    if submitted:
        try:
            st.session_state.active_scenario = Scenario(soil, initial, kd, ratio, stages, recovery/100, treatment/100, target)
        except ValueError as exc:
            st.error(str(exc))
    st.caption("Changes apply when you select Run simulation.")

s = st.session_state.active_scenario
r = simulate(s)
cases = compare(s)
st.title("SoilLoop")
st.markdown("Soil washing & water recycling simulator")
st.caption(f"Active case · {s.soil_kg:,.0f} kg dry soil · {s.stages} wash stages · {s.recovery:.0%} water recovery · {s.treatment:.0%} contaminant capture")

a,b,c,d = st.columns(4)
a.metric("Final soil concentration", f"{r.final_mg_kg:,.2f} mg/kg", f"Target {s.target_mg_kg:g} mg/kg", delta_color="off")
b.metric("Soil contaminant removal", "N/A" if r.removal_pct is None else f"{r.removal_pct:.1f}%")
c.metric("Freshwater demand", f"{r.freshwater_l/1000:,.2f} m³")
d.metric("Freshwater saved", f"{r.savings_pct:.1f}%", f"{r.saved_l/1000:,.2f} m³ avoided", delta_color="off")
if r.meets_target:
    st.success("Modeled soil concentration meets the user-entered target. This is not a regulatory clearance.")
else:
    st.warning("Modeled soil concentration exceeds the user-entered target.")
st.caption("Screening model only; site-specific testing and qualified environmental review are required for actual treatment design.")

overview, water, comparison, sensitivity, method = st.tabs(["Soil performance", "Water & mass balance", "Scenario comparison", "Sensitivity", "Model & exports"])
df = pd.DataFrame([asdict(row) for row in r.stages])

def layout(fig):
    fig.update_layout(margin=dict(l=12,r=12,t=25,b=12), legend_title_text="", hovermode="closest")
    return fig

with overview:
    left,right = st.columns([1.4,1])
    with left:
        st.subheader("Residual soil concentration")
        fig = go.Figure()
        for idx,(name,res) in enumerate(cases.items()):
            fig.add_scatter(x=list(range(s.stages+1)), y=[s.initial_mg_kg]+[x.soil_mg_kg for x in res.stages],
                            mode="lines+markers", name=name,line=dict(color=COLORS[idx],width=3 if idx==1 else 2))
        fig.add_hline(y=s.target_mg_kg,line_dash="dash",line_color="#B45309",annotation_text="User target")
        fig.update_layout(xaxis_title="Wash stage",yaxis_title="Soil concentration (mg/kg)",yaxis_rangemode="tozero")
        fig.update_xaxes(dtick=max(1,s.stages//10))
        st.plotly_chart(layout(fig),width="stretch")
    with right:
        st.subheader("Contaminant fate")
        fate = pd.DataFrame({"Destination":["Residual soil","Captured in treatment","Liquid discharge","Final water inventory"],
                             "Mass (g)":[r.residual_soil_mg/1000,r.captured_mg/1000,r.discharge_mg/1000,r.stored_mg/1000]})
        if r.initial_mg:
            fig = px.pie(fate,names="Destination",values="Mass (g)",hole=.55,color_discrete_sequence=COLORS)
            fig.update_traces(textinfo="percent",hovertemplate="%{label}: %{value:.3g} g<extra></extra>")
            fig.update_layout(legend=dict(orientation="h",y=-.22))
            st.plotly_chart(layout(fig),width="stretch")
        else:
            st.info("Zero initial contaminant mass.")
        st.caption("Captured contaminant is transferred to a residual requiring management; it is not assumed destroyed.")
    st.subheader("Stage results")
    display = df[["stage","soil_mg_kg","raw_water_mg_l","treated_water_mg_l","freshwater_l","recycled_input_l"]].rename(columns={
        "stage":"Stage","soil_mg_kg":"Soil (mg/kg)","raw_water_mg_l":"Raw water (mg/L)",
        "treated_water_mg_l":"Treated water (mg/L)","freshwater_l":"Freshwater (L)","recycled_input_l":"Reused water (L)"})
    st.dataframe(display.round(3),hide_index=True,width="stretch")

with water:
    st.subheader("Water demand by wash stage")
    fig=go.Figure()
    fig.add_bar(x=df.stage,y=df.freshwater_l/1000,name="Freshwater",marker_color="#4F80C3")
    fig.add_bar(x=df.stage,y=df.recycled_input_l/1000,name="Recycled water",marker_color="#087C78")
    fig.update_layout(barmode="stack",xaxis_title="Wash stage",yaxis_title="Wash water (m³)")
    st.plotly_chart(layout(fig),width="stretch")
    a,b=st.columns(2)
    with a:
        st.subheader("Water ledger")
        st.dataframe(pd.DataFrame({"Flow":["Gross wash throughput","Freshwater input","Internal reuse","Liquid discharge","Final reclaimed-water inventory","Balance error"],
            "L":[r.gross_wash_l,r.freshwater_l,r.saved_l,r.discharge_l,r.stored_water_l,r.water_error_l]}).round(6),hide_index=True,width="stretch")
        st.caption("Final recovered water is inventory, not reuse within this run.")
    with b:
        st.subheader("Contaminant ledger")
        st.dataframe(pd.DataFrame({"Destination":["Initial soil mass","Final soil","Captured residual","Liquid discharge","Final water inventory","Balance error"],
            "mg":[r.initial_mg,r.residual_soil_mg,r.captured_mg,r.discharge_mg,r.stored_mg,r.mass_error_mg]}).round(6),hide_index=True,width="stretch")
        st.caption("Inputs equal final soil, treatment residual, discharge and stored water within numerical precision.")
    st.subheader("Washwater concentration")
    fig=go.Figure()
    fig.add_scatter(x=df.stage,y=df.raw_water_mg_l,name="Before treatment",mode="lines+markers",line_color="#B45309")
    fig.add_scatter(x=df.stage,y=df.treated_water_mg_l,name="After treatment",mode="lines+markers",line_color="#087C78")
    fig.update_layout(xaxis_title="Wash stage",yaxis_title="Dissolved concentration (mg/L)",yaxis_rangemode="tozero")
    st.plotly_chart(layout(fig),width="stretch")

with comparison:
    st.subheader("Compare recycling strategies")
    table=pd.DataFrame([{"Scenario":name,"Recovery (%)":100*x.scenario.recovery,"Capture (%)":100*x.scenario.treatment,
        "Final soil (mg/kg)":x.final_mg_kg,"Removal (%)":x.removal_pct,"Freshwater (m³)":x.freshwater_l/1000,
        "Water saved (%)":x.savings_pct,"Target met":x.meets_target} for name,x in cases.items()])
    st.dataframe(table.round(2),hide_index=True,width="stretch")
    left,right=st.columns(2)
    for pane,col,caption in [(left,"Final soil (mg/kg)","Residual soil concentration"),(right,"Freshwater (m³)","Freshwater demand")]:
        with pane:
            st.markdown(f"**{caption}**")
            fig=px.bar(table,x="Scenario",y=col,color="Scenario",color_discrete_sequence=COLORS)
            fig.update_layout(showlegend=False,xaxis_title=None)
            if col=="Final soil (mg/kg)": fig.add_hline(y=s.target_mg_kg,line_dash="dash",line_color="#B45309")
            st.plotly_chart(layout(fig),width="stretch")
    st.caption("All cases use identical soil, wash ratio and stage count. The high-performance case is an illustrative 95% recovery / 99% capture, not a guaranteed technology capability.")

with sensitivity:
    st.subheader("Recovery versus contaminant capture")
    grid=pd.DataFrame(sweep(s,recoveries=[i/10 for i in range(11)],treatments=[i/10 for i in range(11)]))
    pivot=grid.pivot(index="treatment_pct",columns="recovery_pct",values="final_mg_kg")
    fig=go.Figure(go.Heatmap(x=pivot.columns,y=pivot.index,z=pivot.values,colorscale="Viridis",
        colorbar={"title":"mg/kg"},hovertemplate="Recovery: %{x:.0f}%<br>Capture: %{y:.0f}%<br>Final soil: %{z:.2f} mg/kg<extra></extra>"))
    fig.add_scatter(x=[s.recovery*100],y=[s.treatment*100],mode="markers",name="Selected case",
        marker=dict(symbol="x",size=14,color="white",line=dict(color="black",width=2)))
    fig.update_layout(xaxis_title="Water recovery (%)",yaxis_title="Contaminant capture (%)",height=460)
    st.plotly_chart(layout(fig),width="stretch")
    feasible=grid[grid.meets_target]
    st.caption(f"{len(feasible)} of {len(grid)} grid combinations meet the user-entered soil target. Grid resolution: 10 percentage points.")
    if not feasible.empty:
        best=feasible.sort_values(["freshwater_l","final_mg_kg"]).iloc[0]
        st.info(f"Lowest freshwater demand among evaluated target-meeting combinations: {best.freshwater_l/1000:,.2f} m³ at {best.recovery_pct:.0f}% recovery and {best.treatment_pct:.0f}% capture. No cost or feasibility constraint is modeled.")
    st.download_button("Export sensitivity grid (CSV)",grid.to_csv(index=False),"soilloop_sensitivity.csv","text/csv")

with method:
    st.subheader("Model equations")
    st.markdown("A single homogeneous dry soil batch is washed repeatedly. At each stage, a linear equilibrium partitions total incoming contaminant between solid soil and water.")
    st.latex(r"V=M_s R_w,\quad C_w=\frac{m_s+m_{r,in}}{V+K_dM_s}")
    st.latex(r"m_{s,out}=K_dM_sC_w,\quad m_{w}=VC_w")
    st.latex(r"m_{capture}=\eta m_w,\quad m_{r,out}=r(1-\eta)m_w")
    st.markdown("Freshwater makeup brings each stage to its specified wash volume; unrecovered treated water is discharged. The last reclaimed-water stream is held in inventory.")
    st.markdown("**Assumptions:** constant linear Kd, equilibrium contact, complete separation of solids and liquid, constant dry soil mass, perfectly mixed treated water, constant capture efficiency, no evaporation, no contaminant degradation, and clean makeup water.")
    st.markdown("**Excluded:** particle-size separation, nonlinear sorption, chemical speciation, kinetics, pH effects, residual porewater, multiple contaminants, regulatory compliance and costs. All presets are synthetic.")
    st.markdown("**Background:** [US EPA Soil Washing treatability guide](https://semspub.epa.gov/work/HQ/175653.pdf) · [US EPA partition coefficient discussion](https://www.epa.gov/sites/default/files/2015-05/documents/05.pdf). The equations are a simplified engineering abstraction, not an EPA-validated design method.")
    st.subheader("Export active simulation")
    x,y,z=st.columns(3)
    x.download_button("Stage data (CSV)",df.to_csv(index=False),"soilloop_stages.csv","text/csv",width="stretch")
    y.download_button("Scenario comparison (CSV)",table.to_csv(index=False),"soilloop_comparison.csv","text/csv",width="stretch")
    z.download_button("Full results (JSON)",json.dumps(asdict(r),indent=2,allow_nan=False),"soilloop_results.json","application/json",width="stretch")
