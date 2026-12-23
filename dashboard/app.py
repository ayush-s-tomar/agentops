"""AgentOps observability dashboard.

Run with: streamlit run dashboard/app.py
"""

import html
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import pandas as pd
import plotly.express as px
import streamlit as st

# Streamlit Cloud injects secrets into st.secrets, while the storage layer reads
# environment variables. Locally, dotenv is loaded by tracer.db instead.
try:
    for key in (
        "SUPABASE_DB_HOST",
        "SUPABASE_DB_PORT",
        "SUPABASE_DB_NAME",
        "SUPABASE_DB_USER",
        "SUPABASE_DB_PASSWORD",
    ):
        if key in st.secrets and key not in os.environ:
            os.environ[key] = str(st.secrets[key])
except Exception:
    pass  # No secrets.toml is expected during local development.

from tracer.db import fetch_traces, fetch_eval_runs, init_db
from eval.regression import check_regression
from dashboard.trace_view import (
    filter_trace_rows,
    prepare_trace_views,
    should_fallback_to_all_available,
)

st.set_page_config(
    page_title="AgentOps | Agent observability",
    page_icon="◉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Self-contained styles keep deployment simple; no frontend build is required.
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
      :root { color-scheme: dark; }
      .stApp { background: #090d13; color: #e8edf4; }
      [data-testid="stHeader"] { background: rgba(9,13,19,.86); }
      [data-testid="stToolbar"] { right: 1.5rem; }
      [data-testid="stAppViewContainer"] > .main { background: radial-gradient(ellipse at 68% -16%, rgba(22, 92, 99, .17), transparent 38%), #090d13; }
      .block-container { max-width: 1480px; padding-top: 2.2rem; padding-bottom: 4rem; }
      html, body, [class*="css"] { font-family: 'Manrope', sans-serif; }
      h1, h2, h3 { letter-spacing: -.045em; }
      h1 { font-size: 2rem !important; font-weight: 700 !important; }
      h2 { font-size: 1.25rem !important; font-weight: 700 !important; }
      h3 { font-size: 1rem !important; font-weight: 700 !important; }
      p, label, [data-testid="stCaptionContainer"] { color: #98a5b5; }
      [data-testid="stSidebar"] { background: #0c1119; border-right: 1px solid #1b2531; }
      [data-testid="stSidebar"] > div:first-child { padding-top: 1.3rem; }
      [data-testid="stMetric"] { background: transparent; }
      [data-testid="stMetricLabel"] { color: #8290a0; font-size: .78rem; }
      [data-testid="stMetricValue"] { color: #edf3f8; font-weight: 700; }
      [data-testid="stMetricDelta"] { font-size: .75rem; }
      [data-testid="stTabs"] button { color: #8d9aaa; }
      [data-testid="stTabs"] button[aria-selected="true"] { color: #63e6d3; }
      [data-baseweb="select"] > div, [data-testid="stDateInput"] input { background: #101721; border-color: #263342; }
      [data-testid="stDataFrame"] { border: 1px solid #1d2936; border-radius: 12px; overflow: hidden; }
      [data-testid="stDownloadButton"] button, [data-testid="stButton"] button { border-radius: 9px; }
      [data-testid="stButton"] button[kind="secondary"] { background: #121b25; border: 1px solid #273747; color: #dce7ef; }
      hr { border-color: #202b38; }
      .brand-lockup { display:flex; align-items:center; gap:11px; margin: 0 0 2rem 2px; }
      .brand-mark { width:34px; height:34px; border:1px solid #2f827e; background:linear-gradient(145deg,#173d42,#10232d); border-radius:10px; display:grid; place-items:center; color:#70f0d8; font-size:17px; box-shadow:0 0 24px rgba(69,226,203,.10); }
      .brand-name { color:#eef5f7; font-weight:800; font-size:16px; letter-spacing:-.04em; }
      .brand-sub { color:#697888; font:10px 'DM Mono',monospace; letter-spacing:.12em; text-transform:uppercase; margin-top:2px; }
      .eyebrow { color:#58cbbb; font:500 11px 'DM Mono',monospace; letter-spacing:.13em; text-transform:uppercase; margin-bottom:8px; }
      .page-head { display:flex; justify-content:space-between; align-items:flex-end; gap:24px; margin-bottom:1.25rem; }
      .page-head h1 { margin:0; }
      .page-subtitle { color:#8290a0; margin-top:7px; font-size:13px; }
      .live-pill { display:inline-flex; align-items:center; gap:8px; color:#b7c7d0; background:#111b22; border:1px solid #243e42; border-radius:999px; padding:8px 12px; white-space:nowrap; font:11px 'DM Mono',monospace; }
      .live-dot { width:7px; height:7px; border-radius:50%; background:#51e3b4; box-shadow:0 0 12px #51e3b4; }
      .metric-card { height:100%; min-height:127px; background:linear-gradient(135deg,#111923,#0e141c); border:1px solid #202b37; border-radius:14px; padding:17px 18px; position:relative; overflow:hidden; }
      .metric-card:after { content:''; position:absolute; width:90px; height:90px; right:-36px; top:-42px; border-radius:50%; background:rgba(57,190,174,.055); }
      .metric-label { color:#8492a2; font-size:11px; font-weight:600; letter-spacing:.055em; text-transform:uppercase; }
      .metric-value { color:#edf4f7; font-size:25px; font-weight:700; letter-spacing:-.055em; margin-top:14px; line-height:1; }
      .metric-note { color:#728193; font:10px 'DM Mono',monospace; margin-top:9px; }
      .section-head { display:flex; align-items:center; justify-content:space-between; margin:24px 0 10px; }
      .section-kicker { color:#718092; font:10px 'DM Mono',monospace; letter-spacing:.10em; text-transform:uppercase; }
      .callout { background:#101a1f; border:1px solid #24413e; border-left:3px solid #55dfb8; border-radius:10px; padding:14px 16px; margin:6px 0 14px; }
      .callout.warn { background:#201812; border-color:#55402c; border-left-color:#f1ad60; }
      .callout.bad { background:#211416; border-color:#573034; border-left-color:#ff767d; }
      .callout-title { color:#e5f0ec; font-weight:700; font-size:13px; }
      .callout-copy { color:#94a49f; font-size:12px; margin-top:4px; }
      .status-tag { display:inline-block; border-radius:99px; padding:3px 8px; color:#8fe2c0; background:#14261f; border:1px solid #284d3d; font:10px 'DM Mono',monospace; }
      .footer-note { color:#637182; font:10px 'DM Mono',monospace; border-top:1px solid #1e2935; padding-top:16px; margin-top:32px; }
      .empty-card { background:#101721; border:1px dashed #2b3948; border-radius:14px; padding:26px; color:#92a0ae; }
      .stAlert { border-radius:10px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def money(value):
    value = float(value or 0)
    return f"${value:.4f}" if abs(value) < 0.01 else f"${value:,.2f}"


def metric_card(label, value, note):
    st.markdown(
        f'<div class="metric-card"><div class="metric-label">{label}</div>'
        f'<div class="metric-value">{value}</div>'
        f'<div class="metric-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def style_figure(fig, height=330):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Manrope, sans-serif", "color": "#8f9eae", "size": 11},
        margin={"l": 12, "r": 18, "t": 22, "b": 12},
        legend={"orientation": "h", "y": 1.12, "x": 0, "font": {"size": 10}},
        hoverlabel={"bgcolor": "#121b25", "bordercolor": "#30404e", "font": {"color": "#e8eef3"}},
    )
    fig.update_xaxes(showgrid=False, linecolor="#24303c", tickfont={"color": "#7c8b9b"})
    fig.update_yaxes(showgrid=True, gridcolor="#1b2631", zeroline=False, tickfont={"color": "#7c8b9b"})
    return fig


st.markdown(
    '<div class="brand-lockup"><div class="brand-mark">◉</div>'
    '<div><div class="brand-name">AgentOps</div><div class="brand-sub">Agent observability</div></div></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown('<div class="eyebrow">Workspace</div>', unsafe_allow_html=True)
    st.markdown("### Run intelligence")
    st.caption("Trace performance, spend, and evaluation quality across agent runs.")
    st.divider()
    st.markdown('<div class="eyebrow">View controls</div>', unsafe_allow_html=True)
    time_window = st.selectbox(
        "Time range",
        ["7 days", "24 hours", "30 days", "All available"],
        index=0,
        key="time_window",
    )
    if st.session_state.pop("show_empty_window_caption", None):
        st.caption("The selected time window was empty. Showing all available traces.")
    st.caption("Loads up to the latest 5,000 traces and 2,000 evaluations; “All available” spans only those loaded records.")
    status_filter = st.multiselect("Run status", ["success", "error"], default=["success", "error"])
    refresh = st.button("Refresh data", width="stretch")
    if refresh:
        st.rerun()
    st.divider()
    st.markdown('<span class="status-tag">TRACE STORE · POSTGRES</span>', unsafe_allow_html=True)
    st.caption("Estimated costs are directional and depend on the model rates configured in tracer/trace.py.")

st.markdown(
    '<div class="page-head"><div><div class="eyebrow">Operations / Overview</div>'
    '<h1>Agent performance</h1><div class="page-subtitle">A clear view of what your agents are doing, how long they take, and what they cost.</div></div>'
    '<div class="live-pill"><span class="live-dot"></span> POSTGRES · TRACE STORE</div></div>',
    unsafe_allow_html=True,
)

required_db = ("SUPABASE_DB_HOST", "SUPABASE_DB_USER", "SUPABASE_DB_PASSWORD")
missing = [key for key in required_db if not os.environ.get(key)]
if missing:
    st.markdown(
        '<div class="empty-card"><b>Connect a trace store to get started.</b><br><br>'
        'Add your Supabase Postgres credentials to <code>.env</code> locally or Streamlit Cloud Secrets when deployed. '
        'See <code>.env.example</code> and the setup guide in the repository README.</div>',
        unsafe_allow_html=True,
    )
    st.stop()

try:
    init_db()
    traces = fetch_traces(limit=5000)
    eval_runs = fetch_eval_runs(limit=2000)
except Exception as exc:
    st.markdown(
        '<div class="callout bad"><div class="callout-title">Trace store unavailable</div>'
        '<div class="callout-copy">AgentOps could not connect to Postgres. Check the connection details, network access, and Supabase project status, then refresh.</div></div>',
        unsafe_allow_html=True,
    )
    with st.expander("Technical details"):
        st.code(str(exc))
    st.stop()

trace_df = pd.DataFrame(traces)
eval_df = pd.DataFrame(eval_runs)
if not trace_df.empty:
    trace_df["started_at_fmt"] = pd.to_datetime(trace_df["started_at"], unit="s", errors="coerce", utc=True)
    trace_df["estimated_cost_usd"] = pd.to_numeric(trace_df["estimated_cost_usd"], errors="coerce").fillna(0)
    trace_df["duration_ms"] = pd.to_numeric(trace_df["duration_ms"], errors="coerce").fillna(0)
    if not eval_df.empty:
        eval_df["created_at_fmt"] = pd.to_datetime(eval_df["created_at"], unit="s", errors="coerce", utc=True)
    all_agents = sorted(set(trace_df["agent_name"].dropna()) | (set(eval_df["agent_name"].dropna()) if not eval_df.empty else set()))
else:
    all_agents = sorted(set(eval_df["agent_name"].dropna())) if not eval_df.empty else []

agent_options = ["All agents"] + all_agents
agent_filter = st.sidebar.selectbox(
    "Agent", agent_options,
    index=agent_options.index(st.session_state["agent_filter_loaded"]) if st.session_state.get("agent_filter_loaded") in agent_options else 0,
    key="agent_filter_loaded",
)

if trace_df.empty:
    st.markdown(
        '<div class="empty-card"><b>No traces recorded yet.</b><br><br>'
        'Run <code>python examples/example_agent.py</code> to create sample traces, or add '
        '<code>@traced</code> to an agent step and configure a shared Postgres connection.</div>',
        unsafe_allow_html=True,
    )
    st.stop()

filtered = trace_df.copy()
if agent_filter != "All agents":
    filtered = filtered[filtered["agent_name"] == agent_filter]
if status_filter:
    filtered = filtered[filtered["status"].isin(status_filter)]
else:
    filtered = filtered.iloc[0:0]

now = pd.Timestamp.now(tz="UTC")
window_days = {"24 hours": 1, "7 days": 7, "30 days": 30}.get(time_window)
if window_days:
    window_start = now - pd.Timedelta(days=window_days)
    window_trace_count = len(
        trace_df[trace_df["started_at_fmt"] >= window_start]
    )
    if should_fallback_to_all_available(
        time_window,
        database_trace_count=len(trace_df),
        window_trace_count=window_trace_count,
    ):
        st.session_state["time_window"] = "All available"
        st.session_state["show_empty_window_caption"] = True
        st.rerun()
    filtered = filtered[filtered["started_at_fmt"] >= window_start]

agents_in_scope = [agent_filter] if agent_filter != "All agents" else all_agents
visible_evals = eval_df.copy()
if not visible_evals.empty:
    if agent_filter != "All agents":
        visible_evals = visible_evals[visible_evals["agent_name"] == agent_filter]
    if window_days:
        visible_evals = visible_evals[visible_evals["created_at_fmt"] >= now - pd.Timedelta(days=window_days)]

if filtered.empty:
    st.info("No trace records match these filters. Try a wider time range or include both run statuses.")
    st.stop()

runs_count = filtered["run_id"].nunique()
steps_count = len(filtered)
cost_total = filtered["estimated_cost_usd"].sum()
error_rate = (filtered["status"] == "error").mean() * 100
p95_latency = filtered["duration_ms"].quantile(.95)

m1, m2, m3, m4 = st.columns(4)
with m1: metric_card("Agent runs", f"{runs_count:,}", f"{time_window.lower()} · selected agents")
with m2: metric_card("Steps observed", f"{steps_count:,}", "Successful + failed traced steps")
with m3: metric_card("Estimated spend", money(cost_total), "Approximate · not billing data")
with m4: metric_card("P95 step latency", f"{p95_latency:,.0f}<span style='font-size:13px;color:#8393a2'> ms</span>", f"Error rate · {error_rate:.1f}%")

st.markdown('<div class="section-head"><div class="eyebrow">Signal / Quality</div><div class="section-kicker">REGRESSION WATCH</div></div>', unsafe_allow_html=True)
regressions = []
for agent in agents_in_scope:
    try:
        result = check_regression(agent)
        if result.get("regressed"):
            regressions.append((agent, result))
    except Exception:
        continue
if regressions:
    for agent, result in regressions:
        st.markdown(
            f'<div class="callout bad"><div class="callout-title">Evaluation regression · {html.escape(str(agent))}</div>'
            f'<div class="callout-copy">{html.escape(str(result["message"]))}</div></div>',
            unsafe_allow_html=True,
        )
else:
    st.markdown(
        '<div class="callout"><div class="callout-title">No active regression detected</div>'
        '<div class="callout-copy">Quality checks compare the latest evaluation score with the mean of recent prior scores.</div></div>',
        unsafe_allow_html=True,
    )

overview_tab, traces_tab, eval_tab = st.tabs(["Overview", "Trace explorer", "Evaluations"])

with overview_tab:
    left, right = st.columns([1.25, 1])
    with left:
        st.markdown("### Step latency")
        st.caption("Distribution by instrumented function · milliseconds")
        latency_fig = px.box(
            filtered, x="step_name", y="duration_ms", color="step_name", points="outliers",
            color_discrete_sequence=["#5ee1c3", "#6ca8ff", "#bc8cff", "#f3b766", "#ff7e88"],
            labels={"duration_ms": "Latency (ms)", "step_name": "Trace step"},
        )
        latency_fig.update_traces(marker={"size": 4, "opacity": .7}, line={"width": 1.5})
        latency_fig.update_layout(showlegend=False, boxmode="group")
        style_figure(latency_fig)
        st.plotly_chart(latency_fig, width="stretch", config={"displayModeBar": False})
    with right:
        st.markdown("### Spend over time")
        st.caption("Estimated cost grouped by agent run")
        cost_by_run = (
            filtered.groupby("run_id", as_index=False)
            .agg(started_at=("started_at", "min"), cost=("estimated_cost_usd", "sum"))
            .sort_values("started_at")
        )
        cost_by_run["timestamp"] = pd.to_datetime(cost_by_run["started_at"], unit="s", errors="coerce", utc=True)
        cost_fig = px.area(
            cost_by_run, x="timestamp", y="cost",
            labels={"timestamp": "Run time", "cost": "Estimated cost (USD)"},
        )
        cost_fig.update_traces(line={"color": "#5ee1c3", "width": 2}, fillcolor="rgba(94,225,195,.10)")
        style_figure(cost_fig)
        st.plotly_chart(cost_fig, width="stretch", config={"displayModeBar": False})

    st.markdown("### Run outcomes")
    outcome_col, volume_col = st.columns([.7, 1.3])
    with outcome_col:
        counts = filtered["status"].value_counts().rename_axis("status").reset_index(name="steps")
        outcome_fig = px.pie(
            counts, names="status", values="steps", hole=.72,
            color="status", color_discrete_map={"success": "#55dfb8", "error": "#ff767d"},
        )
        outcome_fig.update_traces(textinfo="none", hovertemplate="%{label}: %{value} steps<extra></extra>")
        style_figure(outcome_fig, 250)
        outcome_fig.update_layout(showlegend=True, legend={"orientation": "v", "x": 1.02, "y": .5})
        st.plotly_chart(outcome_fig, width="stretch", config={"displayModeBar": False})
    with volume_col:
        run_volume = (
            filtered.assign(hour=filtered["started_at_fmt"].dt.floor("D"))
            .groupby(["hour", "status"], as_index=False).agg(steps=("run_id", "count"))
        )
        volume_fig = px.bar(
            run_volume, x="hour", y="steps", color="status", barmode="stack",
            color_discrete_map={"success": "#55dfb8", "error": "#ff767d"},
            labels={"hour": "Day", "steps": "Traced steps", "status": "Outcome"},
        )
        style_figure(volume_fig, 250)
        st.plotly_chart(volume_fig, width="stretch", config={"displayModeBar": False})

with traces_tab:
    st.markdown("### Trace explorer")
    st.caption("Inspect individual instrumented steps. The table is a 500-row preview; CSV includes all matching loaded traces.")
    search_text = st.text_input("Search agent, step, run ID, or error", placeholder="e.g. research, timeout, or run ID")
    trace_view = filter_trace_rows(filtered.copy(), search_text)
    columns = ["started_at_fmt", "agent_name", "run_id", "step_name", "duration_ms", "input_tokens", "output_tokens", "estimated_cost_usd", "status", "error"]
    columns = [column for column in columns if column in trace_view.columns]
    trace_view = trace_view[columns]
    trace_preview, trace_export = prepare_trace_views(trace_view)
    st.dataframe(
        trace_preview.rename(columns={
            "started_at_fmt": "Started (UTC)", "agent_name": "Agent", "run_id": "Run ID",
            "step_name": "Step", "duration_ms": "Latency (ms)", "input_tokens": "Input tokens",
            "output_tokens": "Output tokens", "estimated_cost_usd": "Est. cost (USD)",
            "status": "Status", "error": "Error details",
        }),
        width="stretch", hide_index=True,
        column_config={
            "Latency (ms)": st.column_config.NumberColumn(format="%.0f ms"),
            "Est. cost (USD)": st.column_config.NumberColumn(format="$%.5f"),
            "Started (UTC)": st.column_config.DatetimeColumn(format="MMM D, YYYY · HH:mm:ss"),
        },
    )
    csv = trace_export.to_csv(index=False).encode("utf-8")
    st.download_button("Download matching traces · CSV", data=csv, file_name="agentops-traces.csv", mime="text/csv")

with eval_tab:
    st.markdown("### Evaluation history")
    st.caption("Compare recent evaluation scores with each agent's rolling baseline.")
    if visible_evals.empty:
        st.markdown('<div class="empty-card">No evaluation scores are available in this time range. Call <code>log_eval_score()</code> at the end of an agent run to start tracking quality.</div>', unsafe_allow_html=True)
    else:
        for agent in agents_in_scope:
            try:
                result = check_regression(agent)
            except Exception as exc:
                st.warning(f"Could not check regression for {agent}: {exc}")
                continue
            if result["baseline"] is None:
                kind, title = "warn", f"Building a baseline · {agent}"
            elif result["regressed"]:
                kind, title = "bad", f"Regression detected · {agent}"
            else:
                kind, title = "", f"Within threshold · {agent}"
            st.markdown(
                f'<div class="callout {kind}"><div class="callout-title">{html.escape(str(title))}</div>'
                f'<div class="callout-copy">{html.escape(str(result["message"]))}</div></div>',
                unsafe_allow_html=True,
            )
        score_fig = px.line(
            visible_evals.sort_values("created_at"), x="created_at_fmt", y="score", color="agent_name",
            markers=True, color_discrete_sequence=["#5ee1c3", "#6ca8ff", "#bc8cff", "#f3b766"],
            labels={"created_at_fmt": "Evaluation time", "score": "Score", "agent_name": "Agent"},
        )
        score_fig.update_traces(line={"width": 2}, marker={"size": 6})
        style_figure(score_fig, 300)
        score_fig.update_yaxes(rangemode="tozero")
        st.plotly_chart(score_fig, width="stretch", config={"displayModeBar": False})
        eval_columns = [col for col in ["created_at_fmt", "agent_name", "run_id", "score", "notes"] if col in visible_evals.columns]
        st.dataframe(
            visible_evals[eval_columns].sort_values("created_at_fmt", ascending=False).head(200).rename(columns={
                "created_at_fmt": "Evaluated (UTC)", "agent_name": "Agent", "run_id": "Run ID", "score": "Score", "notes": "Notes"
            }),
            width="stretch", hide_index=True,
        )

st.markdown(
    '<div class="footer-note">AGENTOPS · Observability for LLM-powered agents · Cost estimates are informational, not billing statements.</div>',
    unsafe_allow_html=True,
)
