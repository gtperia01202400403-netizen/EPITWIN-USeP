import time
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from campus_viewer import render_interactive_campus
from sim_engine import (
    BETA_LEVELS,
    BUILDING_KEYS,
    COLLEGES,
    MAX_DAYS,
    PHASE_NAMES,
    RULE_KEYS,
    RULE_LABELS,
    SCENARIOS,
    STATE_COLORS,
    STATE_NAMES,
    ZONE_RECTS,
    Simulation,
    make_params,
    run_batch_scenarios,
)

st.set_page_config(
    page_title="EPITWIN-USeP · Epidemiological Research & Campus Simulation Lab",
    page_icon="🏛️",
    layout="wide",
)

st.markdown(
    """
    <style>
      .stApp {
        background-color: #090e1a;
        color: #e2e8f0;
      }
      [data-testid="stSidebar"] {
        background-color: #0f172a;
        border-right: 1px solid rgba(148, 163, 184, 0.18);
      }
      .research-banner {
        background: #101827;
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-left: 4px solid #3b82f6;
        border-radius: 10px;
        padding: 12px 16px;
        margin-bottom: 12px;
      }
      .research-title {
        font-size: 1.2rem;
        font-weight: 700;
        color: #f8fafc;
        letter-spacing: -0.01em;
      }
      .research-sub {
        font-size: 0.84rem;
        color: #94a3b8;
        margin-top: 2px;
      }
      .scope-note {
        background: rgba(30, 41, 59, 0.65);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 8px;
        padding: 8px 12px;
        font-size: 0.8rem;
        color: #cbd5e1;
        margin-bottom: 12px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

if "cfg" not in st.session_state:
    st.session_state.cfg = dict(
        population=240,
        init_infected=5,
        beta_idx=1,
        iso_compliance=0.80,
        vax_cov=0.00,
    )
if "rules" not in st.session_state:
    st.session_state.rules = {k: False for k in RULE_KEYS}
if "sim" not in st.session_state:
    st.session_state.sim = Simulation(
        make_params(st.session_state.cfg),
        rules=st.session_state.rules,
        seed=42,
    )
if "running" not in st.session_state:
    st.session_state.running = False
if "speed" not in st.session_state:
    st.session_state.speed = 2

sim: Simulation = st.session_state.sim

st.markdown(
    """
    <div class="research-banner">
      <div class="research-title">EPITWIN-USeP · Epidemiological Research &amp; Campus Simulation Platform</div>
      <div class="research-sub">CS 3110 Modelling &amp; Simulation · SEIR+V Agent-Based Model of USeP Obrero Campus</div>
    </div>
    <div class="scope-note">
      <b>Academic Research Scope:</b> Built for university simulation coursework and comparative scenario analysis. Not intended for clinical diagnosis or real-world public health decisions.
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.subheader("Simulation Parameters")
    pop = st.slider("Student Population", 40, 400, st.session_state.cfg["population"], step=20)
    init_inf = st.slider(
        "Initial Infected (Index Cases)",
        1,
        min(30, pop),
        min(st.session_state.cfg["init_infected"], pop),
        step=1,
    )
    beta_idx = st.selectbox(
        "Transmission Rate (Beta)",
        options=list(range(len(BETA_LEVELS))),
        index=st.session_state.cfg["beta_idx"],
        format_func=lambda i: f"{BETA_LEVELS[i][0]} ({BETA_LEVELS[i][1]})",
    )
    iso_comp = st.slider("Isolation Compliance", 0.0, 1.0, float(st.session_state.cfg["iso_compliance"]), step=0.1)
    vax_cov = st.slider("Initial Vaccination Coverage", 0.0, 0.6, float(st.session_state.cfg["vax_cov"]), step=0.1)

    st.session_state.cfg = dict(
        population=pop,
        init_infected=init_inf,
        beta_idx=beta_idx,
        iso_compliance=iso_comp,
        vax_cov=vax_cov,
    )

    if st.button("Apply & Restart Simulation", use_container_width=True, type="primary"):
        st.session_state.sim = Simulation(make_params(st.session_state.cfg), rules=st.session_state.rules)
        st.session_state.running = False
        st.rerun()

    st.caption(f"Active Seed: `{sim.seed}` · Simulation ID: `{sim.sim_id}`")

# Top transport bar
t1, t2, t3, t4, t5, t6 = st.columns([1.1, 1.1, 1.1, 1.2, 1.3, 4.2])
if t1.button(
    "Start" if not st.session_state.running and sim.tick == 0 else ("Resume" if not st.session_state.running else "Pause"),
    use_container_width=True,
):
    if sim.tick > 0 and not st.session_state.running:
        sim.log("Control", -1, "Resumed", "CAMPUS")
    elif sim.tick == 0 and not st.session_state.running:
        sim.log("Control", -1, "Started", "CAMPUS")
    else:
        sim.log("Control", -1, "Paused", "CAMPUS")
    st.session_state.running = not st.session_state.running
if t2.button("Step (+1)", use_container_width=True):
    st.session_state.running = False
    if not sim.finished:
        sim.step(1)
if t3.button("+1 Day", use_container_width=True):
    st.session_state.running = False
    target_day = min(MAX_DAYS, sim.day + 1)
    while not sim.finished and sim.day < target_day:
        sim.step(4)
if t4.button("Restart", use_container_width=True):
    st.session_state.sim = Simulation(make_params(st.session_state.cfg), rules=st.session_state.rules)
    st.session_state.running = False
    st.rerun()
st.session_state.speed = t5.selectbox(
    "Speed",
    [1, 2, 4, 8],
    index=[1, 2, 4, 8].index(st.session_state.speed),
    format_func=lambda s: f"{s}x Speed",
    label_visibility="collapsed",
)
t6.markdown(
    f"<div style='padding-top:6px;font-family:monospace;font-size:0.88rem;color:#cbd5e1;'>"
    f"Day {sim.day}/{MAX_DAYS} ({sim.weekday_name}) · {sim.clock_str} · Phase: {PHASE_NAMES[sim.phase]}"
    f"</div>",
    unsafe_allow_html=True,
)

trajectory = None
if st.session_state.running and not sim.finished:
    n_steps = {1: 12, 2: 18, 4: 24, 8: 36}.get(st.session_state.speed, 18)
    if hasattr(sim, "to_trajectory"):
        trajectory = sim.to_trajectory(steps=n_steps, dt=4)
    else:
        for _ in range(max(1, st.session_state.speed // 2)):
            if not sim.finished:
                sim.step(4)

counts = sim.counts()
rt = sim.rt_estimate()
df_hist = pd.DataFrame(sim.history)

(
    tab_live,
    tab_overview,
    tab_interventions,
    tab_analytics,
    tab_experiments,
    tab_events,
) = st.tabs(
    [
        "Live Campus Simulation",
        "Overview Dashboard",
        "Intervention Management",
        "Analytics",
        "Experiment Management",
        "Event Monitoring",
    ]
)

# ---------------------------------------------------------------------
# 1. LIVE CAMPUS SIMULATION (Centerpiece)
# ---------------------------------------------------------------------
with tab_live:
    f_cols = st.columns([3.5, 1.5])
    visible_states = f_cols[0].multiselect(
        "Disease-State Visibility Filters",
        options=["S", "E", "I", "R", "V"],
        default=["S", "E", "I", "R", "V"],
        format_func=lambda k: f"{k} — {STATE_NAMES[k]}",
    )
    zone_options = ["None"] + list(ZONE_RECTS.keys())
    selected_zone_pick = f_cols[1].selectbox(
        "Inspect Campus Location",
        options=zone_options,
        format_func=lambda k: "Click map or select zone" if k == "None" else f"{ZONE_RECTS[k]['name']} ({k})",
    )
    active_zone = None if selected_zone_pick == "None" else selected_zone_pick

    try:
        render_interactive_campus(
            sim.to_snapshot(),
            visible_states=visible_states or ["S", "E", "I", "R", "V"],
            selected_zone=active_zone,
            height=620,
            trajectory=trajectory,
        )
    except TypeError:
        render_interactive_campus(
            sim.to_snapshot(),
            visible_states=visible_states or ["S", "E", "I", "R", "V"],
            selected_zone=active_zone,
            height=620,
        )

    if active_zone:
        zinfo = sim.location_summary()[active_zone]
        st.markdown(f"#### Selected Location: {zinfo['name']} (`{active_zone}`)")
        zc1, zc2, zc3, zc4, zc5, zc6, zc7 = st.columns(7)
        zc1.metric("Present", zinfo["present"])
        zc2.metric("Susceptible (S)", zinfo["S"])
        zc3.metric("Exposed (E)", zinfo["E"])
        zc4.metric("Infectious (I)", zinfo["I"])
        zc5.metric("Recovered (R)", zinfo["R"])
        zc6.metric("Vaccinated (V)", zinfo["V"])
        zc7.metric("Recorded Infections", zinfo["recorded_infections"])
        st.caption(
            "Recent recorded events at this location: "
            + (
                "; ".join(
                    f"D{e['day']} {e['clock']} {e['event_type']} #{e['person_id']} ({e['new_state']})"
                    for e in zinfo["recent_events"]
                )
                if zinfo["recent_events"]
                else "None recorded yet."
            )
        )

# ---------------------------------------------------------------------
# 2. OVERVIEW DASHBOARD (Epidemiological Summary & Core Charts)
# ---------------------------------------------------------------------
with tab_overview:
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Population", sim.params["population"])
    m2.metric("Susceptible (S)", counts["S"])
    m3.metric("Exposed (E)", counts["E"])
    m4.metric("Infectious (I)", counts["I"])
    m5.metric("Recovered (R)", counts["R"])

    m6, m7, m8, m9, m10 = st.columns(5)
    m6.metric("Vaccinated (V)", counts["V"])
    m7.metric("Active Cases (E + I)", counts["E"] + counts["I"])
    m8.metric("Total Infections", sim.cum_cases)
    m9.metric("Simulation Day", f"{sim.day} / {MAX_DAYS}")
    m10.metric("Mean Secondary Cases (Rt est.)", f"{rt:.2f}" if rt is not None else "Not yet available")

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("#### SEIR-V Epidemic Curve")
        fig_seir = go.Figure()
        for code in ["S", "E", "I", "R", "V"]:
            fig_seir.add_trace(
                go.Scatter(
                    x=df_hist["day"],
                    y=df_hist[code],
                    mode="lines",
                    name=f"{code} ({STATE_NAMES[code].split()[0]})",
                    line=dict(color=STATE_COLORS[code], width=2.2),
                )
            )
        fig_seir.update_layout(
            height=300,
            margin=dict(l=12, r=12, t=20, b=24),
            paper_bgcolor="#101827",
            plot_bgcolor="#0b1120",
            font=dict(color="#e2e8f0", size=11),
        )
        st.plotly_chart(fig_seir, use_container_width=True)

    with c_right:
        st.markdown("#### Daily New Infections")
        fig_inc = go.Figure(
            go.Bar(
                x=df_hist["day"],
                y=df_hist["new_cases"],
                name="Daily New Cases",
                marker_color="#e74c3c",
            )
        )
        fig_inc.update_layout(
            height=300,
            margin=dict(l=12, r=12, t=20, b=24),
            paper_bgcolor="#101827",
            plot_bgcolor="#0b1120",
            font=dict(color="#e2e8f0", size=11),
        )
        st.plotly_chart(fig_inc, use_container_width=True)

    c_left2, c_right2 = st.columns(2)
    with c_left2:
        st.markdown("#### Current Disease-State Distribution")
        fig_dist = go.Figure(
            go.Bar(
                x=[STATE_NAMES[k] for k in ["S", "E", "I", "R", "V"]],
                y=[counts[k] for k in ["S", "E", "I", "R", "V"]],
                marker_color=[STATE_COLORS[k] for k in ["S", "E", "I", "R", "V"]],
            )
        )
        fig_dist.update_layout(
            height=290,
            margin=dict(l=12, r=12, t=20, b=24),
            paper_bgcolor="#101827",
            plot_bgcolor="#0b1120",
            font=dict(color="#e2e8f0", size=11),
        )
        st.plotly_chart(fig_dist, use_container_width=True)

    with c_right2:
        st.markdown("#### Active Infectious by College")
        col_counts = {code: 0 for code, *_ in COLLEGES}
        for p in sim.people:
            if p.state == "I":
                col_counts[p.college] += 1
        fig_col = go.Figure(
            go.Bar(
                x=[c[0] for c in COLLEGES],
                y=[col_counts[c[0]] for c in COLLEGES],
                marker_color=[c[2] for c in COLLEGES],
            )
        )
        fig_col.update_layout(
            height=290,
            margin=dict(l=12, r=12, t=20, b=24),
            paper_bgcolor="#101827",
            plot_bgcolor="#0b1120",
            font=dict(color="#e2e8f0", size=11),
        )
        st.plotly_chart(fig_col, use_container_width=True)

# ---------------------------------------------------------------------
# 3. INTERVENTION MANAGEMENT
# ---------------------------------------------------------------------
with tab_interventions:
    st.markdown("#### Campus Public Health Interventions")
    st.caption("Toggle interventions to immediately update active simulation rules (`sim.rules`).")
    for k in RULE_KEYS:
        cur_val = st.session_state.rules[k]
        new_val = st.toggle(RULE_LABELS[k], value=cur_val, key=f"int_mgr_{k}")
        if new_val != cur_val:
            st.session_state.rules[k] = new_val
            sim.rules[k] = new_val
            sim.log("Intervention", -1, f"{RULE_LABELS[k]}_{'ON' if new_val else 'OFF'}", "CAMPUS")
            sim.say(f"{RULE_LABELS[k]} {'ENABLED' if new_val else 'disabled'}")

    ic1, ic2, ic3 = st.columns(3)
    ic1.metric("Students Currently Isolated (Clinic)", counts["Hosp"])
    ic2.metric("Students Currently Quarantined", counts["Quar"])
    ic3.metric("Cumulative Ring-Vaccinated", sim.vax_total)

# ---------------------------------------------------------------------
# 4. ANALYTICS
# ---------------------------------------------------------------------
with tab_analytics:
    st.markdown("#### Detailed Epidemic & Campus Location Trends")
    zsum = sim.location_summary()
    loc_rows = [
        {
            "Location": zsum[k]["name"],
            "Code": k,
            "Present": zsum[k]["present"],
            "S": zsum[k]["S"],
            "E": zsum[k]["E"],
            "I": zsum[k]["I"],
            "R": zsum[k]["R"],
            "V": zsum[k]["V"],
            "Recorded Infections": zsum[k]["recorded_infections"],
        }
        for k in list(ZONE_RECTS.keys())
    ]
    st.dataframe(pd.DataFrame(loc_rows), hide_index=True, use_container_width=True)

    st.markdown("#### Cumulative Cases vs. Active Infectious")
    fig_trend = go.Figure()
    fig_trend.add_trace(
        go.Scatter(x=df_hist["day"], y=df_hist["cum_cases"], name="Cumulative Cases", line=dict(color="#3b82f6", width=2.2))
    )
    fig_trend.add_trace(
        go.Scatter(x=df_hist["day"], y=df_hist["I"], name="Active Infectious (I)", line=dict(color="#e74c3c", width=2.2))
    )
    fig_trend.update_layout(
        height=320,
        margin=dict(l=12, r=12, t=20, b=24),
        paper_bgcolor="#101827",
        plot_bgcolor="#0b1120",
        font=dict(color="#e2e8f0", size=11),
    )
    st.plotly_chart(fig_trend, use_container_width=True)

    if "batch_summary" in st.session_state:
        st.markdown("#### Recorded Scenario Comparison (from Experiment Management)")
        st.dataframe(st.session_state["batch_summary"], hide_index=True, use_container_width=True)
    else:
        st.info("Run batch scenarios in **Experiment Management** to populate recorded multi-scenario comparison metrics here.")

# ---------------------------------------------------------------------
# 5. EXPERIMENT MANAGEMENT
# ---------------------------------------------------------------------
with tab_experiments:
    st.markdown("#### Preset Scenarios (`S1`–`S5`) & Batch Replication Runner")
    sc_df = pd.DataFrame(
        [
            {
                "Scenario": s["name"],
                "Beta Level": BETA_LEVELS[s["beta_idx"]][0],
                "Interventions": ", ".join(RULE_LABELS[r] for r in s["rules"]) if s["rules"] else "None",
                "Isolation Compliance": f"{int(s['iso'] * 100)}%",
                "Initial Vax Coverage": f"{int(s['vax'] * 100)}%",
            }
            for s in SCENARIOS
        ]
    )
    st.dataframe(sc_df, hide_index=True, use_container_width=True)

    b1, b2, b3 = st.columns(3)
    b_pop = b1.number_input("Batch Population", 40, 400, 200, step=20)
    b_runs = b2.slider("Runs per Scenario", 2, 15, 5)
    b_seed = b3.number_input("Base Seed", 1, 999999, 1000)

    if st.button("Execute Batch Experiments", type="primary"):
        with st.spinner("Running batch simulations across S1–S5..."):
            summary_rows, curve_map = run_batch_scenarios(
                runs=int(b_runs), pop=int(b_pop), base_seed=int(b_seed), dt=8
            )
            st.session_state["batch_summary"] = pd.DataFrame(summary_rows)
            st.session_state["batch_curves"] = curve_map

    if "batch_summary" in st.session_state:
        st.dataframe(st.session_state["batch_summary"], hide_index=True, use_container_width=True)
        fig_b = go.Figure()
        for name, pts in st.session_state["batch_curves"].items():
            cdf = pd.DataFrame(pts)
            fig_b.add_trace(go.Scatter(x=cdf["day"], y=cdf["mean_I"], mode="lines", name=name))
        fig_b.update_layout(
            title="Mean Infectious (I) Trajectory by Scenario",
            height=340,
            paper_bgcolor="#101827",
            plot_bgcolor="#0b1120",
            font=dict(color="#e2e8f0", size=11),
        )
        st.plotly_chart(fig_b, use_container_width=True)

    st.markdown("#### Export Research Data")
    e1, e2 = st.columns(2)
    e1.download_button(
        "Download Daily Time-Series (CSV)",
        data=sim.daily_csv_bytes(),
        file_name=f"{sim.sim_id}_daily.csv",
        mime="text/csv",
    )
    e2.download_button(
        "Download Event Log (JSONL)",
        data=sim.events_jsonl_bytes(),
        file_name=f"{sim.sim_id}_events.jsonl",
        mime="application/jsonl",
    )

# ---------------------------------------------------------------------
# 6. EVENT MONITORING
# ---------------------------------------------------------------------
with tab_events:
    st.markdown("#### Simulation Event Log")
    if sim.events:
        ev_df = pd.DataFrame(sim.events)
        ev_types = sorted(ev_df["event_type"].unique().tolist())
        chosen_types = st.multiselect("Filter by Event Type", options=ev_types, default=ev_types)
        filtered = ev_df[ev_df["event_type"].isin(chosen_types)] if chosen_types else ev_df
        st.dataframe(filtered.tail(250).iloc[::-1], hide_index=True, use_container_width=True, height=420)
    else:
        st.info("No events recorded yet.")

if st.session_state.running and not sim.finished:
    time.sleep(1.2 if trajectory is not None else 0.5)
    st.rerun()
