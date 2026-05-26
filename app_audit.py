# app_audit.py — Architect / Compliance view (decision history + run inspector)

import os
import json
import tempfile
from dotenv import load_dotenv

load_dotenv()

import streamlit as st
import pandas as pd
import mlflow

from mlflow_logger import get_all_runs
from config import calculate_cost

@st.cache_resource
def _init_agentops():
    try:
        import agentops
        key = os.getenv("AGENTOPS_API_KEY")
        if key:
            agentops.init(key)
    except Exception:
        pass

_init_agentops()

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Loan Underwriting — Audit View",
    page_icon="🔍",
    layout="wide",
)

st.markdown("""
<style>
  .stApp { background-color: #0f1117; color: #fafafa; }
  h1, h2, h3 { color: #e8eaf6; }
  .agent-card {
      background: #1a1d27;
      border: 1px solid #2a2d3e;
      border-radius: 10px;
      padding: 1rem 1.2rem;
      margin-bottom: 0.5rem;
  }
  .agent-card h4 { color: #9fa8da; margin: 0 0 0.6rem 0; font-size: 0.9rem; }
  .metric-pill {
      display: inline-block;
      background: #0f1117;
      border: 1px solid #333;
      border-radius: 20px;
      padding: 0.15rem 0.6rem;
      font-size: 0.78rem;
      margin-right: 0.3rem;
      margin-bottom: 0.3rem;
      color: #adf7c1;
  }
  .run-summary-bar {
      background: #12121f;
      border: 1px solid #2a2a3e;
      border-radius: 8px;
      padding: 0.9rem 1.4rem;
      margin-bottom: 1.2rem;
      font-family: monospace;
      font-size: 0.88rem;
  }
  .badge-approved { color: #28a745; font-weight: 700; }
  .badge-referred { color: #ffc107; font-weight: 700; }
  .badge-rejected { color: #dc3545; font-weight: 700; }
  .section-label {
      color: #9fa8da;
      font-size: 0.75rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 0.3rem;
  }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "selected_run_id" not in st.session_state:
    st.session_state["selected_run_id"] = None
if "active_tab" not in st.session_state:
    st.session_state["active_tab"] = 0

st.markdown("# 🔍 Loan Underwriting — Architect View")
st.caption("Decision history, per-agent cost breakdown, and full audit trail")

# Banner when a run is selected — guides user to Tab 2 (Streamlit can't auto-switch tabs)
if st.session_state.get("selected_run_id"):
    st.info("Run selected — click the **🔍 Run Inspector** tab above to view details.", icon="ℹ️")

tab_history, tab_inspector = st.tabs(["📋 Decision History", "🔍 Run Inspector"])


# ═════════════════════════════════════════════════════════════════════════════
# TAB 1 — Decision History
# ═════════════════════════════════════════════════════════════════════════════
with tab_history:

    df = get_all_runs()

    if df.empty:
        st.info("No runs yet. Run a loan application (app_loan.py or test_run.py) to populate history.")
    else:
        # ── Summary metrics ───────────────────────────────────────────────────
        col_a, col_b, col_c, col_d = st.columns(4)
        with col_a:
            st.metric("Total Runs", len(df))
        with col_b:
            if "Decision" in df.columns:
                approved = (df["Decision"] == "APPROVED").sum()
                rate = approved / len(df) * 100
                st.metric("Approval Rate", f"{rate:.0f}%")
        with col_c:
            if "Cost (USD)" in df.columns:
                avg_cost = df["Cost (USD)"].mean()
                st.metric("Avg Cost / Decision", f"${avg_cost:.4f}")
        with col_d:
            if "Cost (USD)" in df.columns:
                total_spend = df["Cost (USD)"].sum()
                st.metric("Total Spend", f"${total_spend:.4f}")

        st.markdown("---")

        # ── Filters ───────────────────────────────────────────────────────────
        fcol1, fcol2 = st.columns([2, 1])
        with fcol1:
            if "Decision" in df.columns:
                decision_options = ["All"] + sorted(df["Decision"].dropna().unique().tolist())
                selected_decisions = st.multiselect(
                    "Filter by Decision",
                    options=[d for d in decision_options if d != "All"],
                    default=[],
                    placeholder="All decisions",
                )
            else:
                selected_decisions = []
        with fcol2:
            sort_order = st.selectbox("Sort by", ["Newest first", "Oldest first", "Cost (high–low)"])

        # Apply filters
        filtered = df.copy()
        if selected_decisions:
            filtered = filtered[filtered["Decision"].isin(selected_decisions)]

        if sort_order == "Oldest first":
            filtered = filtered.iloc[::-1]
        elif sort_order == "Cost (high–low)" and "Cost (USD)" in filtered.columns:
            filtered = filtered.sort_values("Cost (USD)", ascending=False)

        st.caption(f"Showing {len(filtered)} of {len(df)} runs")

        # ── Runs table ────────────────────────────────────────────────────────
        DECISION_ICON = {"APPROVED": "🟢", "REFERRED": "🟡", "REJECTED": "🔴"}

        display_cols = []
        for col in ["Applicant", "Loan Amount", "Decision", "Risk Level", "Fraud Level",
                    "Confidence", "Cost (USD)", "Time (s)", "Timestamp"]:
            if col in filtered.columns:
                display_cols.append(col)

        display_df = filtered[display_cols].copy() if display_cols else filtered.copy()

        if "Decision" in display_df.columns:
            display_df["Decision"] = display_df["Decision"].apply(
                lambda v: f"{DECISION_ICON.get(str(v), '')} {v}" if pd.notna(v) else v
            )
        if "Cost (USD)" in display_df.columns:
            display_df["Cost (USD)"] = display_df["Cost (USD)"].apply(
                lambda v: f"${v:.4f}" if pd.notna(v) else ""
            )
        if "Timestamp" in display_df.columns:
            display_df["Timestamp"] = pd.to_datetime(display_df["Timestamp"]).dt.strftime("%Y-%m-%d %H:%M")

        st.dataframe(display_df, use_container_width=True, hide_index=True)

        # ── Inspect Run buttons ───────────────────────────────────────────────
        st.markdown("---")
        st.markdown('<p class="section-label">Inspect a specific run</p>', unsafe_allow_html=True)

        if "Run ID" in filtered.columns:
            btn_cols = st.columns(min(4, len(filtered)))
            for i, (_, row) in enumerate(filtered.head(8).iterrows()):
                col_idx = i % 4
                run_id = row.get("Run ID", "")
                applicant = row.get("Applicant", "Unknown")
                dec_raw = str(row.get("Decision", "")).replace("🟢 ", "").replace("🟡 ", "").replace("🔴 ", "")
                icon = DECISION_ICON.get(dec_raw, "")
                with btn_cols[col_idx]:
                    if st.button(f"🔍 {applicant}\n{icon} {dec_raw}", key=f"inspect_{run_id}", use_container_width=True):
                        st.session_state["selected_run_id"] = run_id
                        st.rerun()

    # ── Cost projection ───────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("Cost Projection (gpt-4o-mini)")
    st.caption("Based on ~$0.0010 average cost per underwriting decision")

    proj = pd.DataFrame({
        "Volume / Day":       ["1,000",   "5,000",   "10,000",   "50,000",    "100,000"],
        "Daily Cost (USD)":   ["$1.00",   "$5.00",   "$10.00",   "$50.00",    "$100.00"],
        "Monthly Cost (USD)": ["$30",     "$150",    "$300",     "$1,500",    "$3,000"],
        "Annual Cost (USD)":  ["$365",    "$1,825",  "$3,650",   "$18,250",   "$36,500"],
    })
    st.dataframe(proj, use_container_width=True, hide_index=True)
    st.caption("Estimates based on ~3,400 input tokens + ~780 output tokens per decision at gpt-4o-mini pricing.")


# ═════════════════════════════════════════════════════════════════════════════
# TAB 2 — Run Inspector
# ═════════════════════════════════════════════════════════════════════════════
with tab_inspector:

    run_id = st.session_state.get("selected_run_id")

    if not run_id:
        st.info("Select a run from Decision History to inspect it here.")
        st.markdown("← Go to **📋 Decision History** and click **🔍 Inspect** on any run.")
        st.stop()

    # ── Load run from MLflow ──────────────────────────────────────────────────
    try:
        mlflow_uri = os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db")
        client = mlflow.MlflowClient(tracking_uri=mlflow_uri)
        run = client.get_run(run_id)
    except Exception as e:
        st.error(f"Failed to load run {run_id}: {e}")
        st.stop()

    params  = run.data.params
    metrics = run.data.metrics
    tags    = run.data.tags

    applicant   = params.get("applicant_name", "Unknown")
    loan_amt    = params.get("loan_amount", "N/A")
    decision    = tags.get("decision", "N/A")
    risk_level  = tags.get("risk_level", "N/A")
    fraud_level = tags.get("fraud_level", "N/A")
    total_cost  = metrics.get("total_cost_usd", 0.0)
    total_time  = metrics.get("total_time_seconds", 0.0)
    inp_tokens  = int(metrics.get("total_tokens_input", 0))
    out_tokens  = int(metrics.get("total_tokens_output", 0))
    agentops_url = tags.get("agentops_session_url", "")

    # ── Back button ───────────────────────────────────────────────────────────
    if st.button("← Back to Decision History"):
        st.session_state["selected_run_id"] = None
        st.rerun()

    # ── SECTION A — Run Summary ───────────────────────────────────────────────
    dec_badge_class = {
        "APPROVED": "badge-approved",
        "REFERRED": "badge-referred",
        "REJECTED": "badge-rejected",
    }.get(decision, "badge-referred")
    dec_icon = {"APPROVED": "🟢", "REFERRED": "🟡", "REJECTED": "🔴"}.get(decision, "")

    try:
        loan_display = f"₹{float(loan_amt):,.0f}"
    except Exception:
        loan_display = str(loan_amt)

    st.markdown(f"""
    <div class="run-summary-bar">
        <strong>Run ID:</strong> <code>{run_id[:12]}…</code>
        &nbsp;|&nbsp;
        <strong>Applicant:</strong> {applicant}
        &nbsp;|&nbsp;
        <strong>Loan:</strong> {loan_display}
        &nbsp;|&nbsp;
        <strong>Decision:</strong> <span class="{dec_badge_class}">{dec_icon} {decision}</span>
        &nbsp;|&nbsp;
        <strong>Cost:</strong> ${total_cost:.5f}
        &nbsp;|&nbsp;
        <strong>Time:</strong> {total_time:.1f}s
        &nbsp;|&nbsp;
        <strong>Risk:</strong> {risk_level}
        &nbsp;|&nbsp;
        <strong>Fraud:</strong> {fraud_level}
    </div>
    """, unsafe_allow_html=True)

    # ── Load audit_trail.json artifact ────────────────────────────────────────
    audit_trail: dict = {}
    audit_json_bytes: bytes = b""
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            client.download_artifacts(run_id, "audit_trail.json", tmp_dir)
            artifact_path = os.path.join(tmp_dir, "audit_trail.json")
            with open(artifact_path, "r", encoding="utf-8") as f:
                raw_bytes = f.read()
            audit_trail = json.loads(raw_bytes)
            audit_json_bytes = raw_bytes.encode("utf-8")
    except Exception as e:
        st.warning(f"Could not load audit_trail.json: {e}")

    agents_detail: dict = audit_trail.get("agents", {})

    # ── SECTION B — Per-Agent Breakdown ──────────────────────────────────────
    st.markdown("---")
    st.markdown('<p class="section-label">Per-Agent Breakdown</p>', unsafe_allow_html=True)

    AGENT_DEFS = [
        ("agent_1", "Document Parser",        "1"),
        ("agent_2", "Credit Risk Analyst",    "2"),
        ("agent_3", "Fraud Signal Detector",  "3"),
        ("agent_4", "Decision Writer",        "4"),
    ]

    card_cols = st.columns(4)
    for col, (key, label, num) in zip(card_cols, AGENT_DEFS):
        data = agents_detail.get(key, {})
        a_inp  = data.get("tokens_input", 0)
        a_out  = data.get("tokens_output", 0)
        a_cost = data.get("cost_usd", 0.0)
        a_time = data.get("elapsed_seconds", 0.0)

        with col:
            if data:
                st.markdown(f"""
                <div class="agent-card">
                  <h4>Agent {num}: {label}</h4>
                  <span class="metric-pill">{a_inp:,} in</span>
                  <span class="metric-pill">{a_out:,} out</span><br/>
                  <span class="metric-pill">${a_cost:.5f}</span>
                  <span class="metric-pill">{a_time:.1f}s</span>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div class="agent-card">
                  <h4>Agent {num}: {label}</h4>
                  <span style="color:#666;font-size:0.8rem;">No data in artifact</span>
                </div>
                """, unsafe_allow_html=True)

    # ── SECTION C — Agent Reasoning ───────────────────────────────────────────
    st.markdown("---")
    st.markdown('<p class="section-label">Agent Reasoning</p>', unsafe_allow_html=True)

    agent_outputs_flat = audit_trail.get("agent_outputs", {})

    for key, label, num in AGENT_DEFS:
        data = agents_detail.get(key, {})
        output_text = data.get("output", "") or agent_outputs_flat.get(f"{num}_{'_'.join(label.lower().split())}", "")

        # fallback: get from agent_outputs dict with numeric key
        if not output_text:
            for k, v in agent_outputs_flat.items():
                if k.startswith(num + "_"):
                    output_text = v
                    break

        with st.expander(f"Agent {num} — {label}"):
            if output_text:
                st.text(output_text[:6000])
                if len(output_text) > 6000:
                    st.caption(f"… output truncated (showing 6000 of {len(output_text)} chars)")
            else:
                st.caption("No output captured in artifact.")

    # ── SECTION D — Links and Export ──────────────────────────────────────────
    st.markdown("---")
    st.markdown('<p class="section-label">Links & Export</p>', unsafe_allow_html=True)

    link_col, dl_col = st.columns(2)
    with link_col:
        if agentops_url:
            st.link_button("🔗 Open AgentOps Trace", url=agentops_url, use_container_width=True)
        else:
            st.button("🔗 AgentOps Trace (unavailable)", disabled=True, use_container_width=True)

    with dl_col:
        if audit_json_bytes:
            st.download_button(
                label="📥 Download Audit Trail JSON",
                data=audit_json_bytes,
                file_name=f"audit_{run_id[:8]}.json",
                mime="application/json",
                use_container_width=True,
            )
        else:
            st.button("📥 Audit Trail (unavailable)", disabled=True, use_container_width=True)

    # MLflow run deep-link
    experiment_id = run.info.experiment_id
    mlflow_base = os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db")
    st.caption(
        f"View in MLflow UI → http://localhost:5000/#/experiments/{experiment_id}/runs/{run_id}"
    )
