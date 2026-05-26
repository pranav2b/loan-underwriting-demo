# app_loan.py — Loan Officer view (business-facing)

import os
import time
import threading
from dotenv import load_dotenv

load_dotenv()

import streamlit as st

# Import crew first — crewai must be fully initialised before agentops patches it.
from crew.underwriting_crew import run_underwriting

# AgentOps init — once per server process, not per Streamlit rerun.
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

# ── Persistent shared state for background→main thread communication ──────────
# st.cache_resource creates this dict ONCE per server process and never resets
# it on reruns — unlike plain module-level vars which are re-assigned every run.
@st.cache_resource
def _get_shared_state():
    return {"runs": {}, "lock": threading.Lock()}

_shared   = _get_shared_state()
_runs     = _shared["runs"]
_runs_lock = _shared["lock"]

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Loan Underwriting — Officer View",
    page_icon="🏦",
    layout="wide",
)

st.markdown("""
<style>
  .stApp { background-color: #ffffff; }
  h1, h2, h3 { color: #1a2c5b; }
  .agent-card {
      padding: 0.85rem 1.25rem;
      border-radius: 8px;
      margin-bottom: 0.6rem;
      border-left: 5px solid #ccc;
      font-size: 0.97rem;
  }
  .agent-waiting { background: #f5f6fa; border-left-color: #adb5bd; color: #6c757d; }
  .agent-running { background: #fff8e1; border-left-color: #ffc107; color: #856404; }
  .agent-done    { background: #f0faf4; border-left-color: #28a745; color: #155724; }
  .agent-error   { background: #fdf3f3; border-left-color: #dc3545; color: #721c24; }
  .section-header {
      color: #1a2c5b;
      font-size: 0.8rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 0.4rem;
  }
</style>
""", unsafe_allow_html=True)

# ── Session state defaults ────────────────────────────────────────────────────
_DEFAULTS = {
    "run_status":    "idle",   # idle | running | complete | error
    "agent_results": {},       # {1: str, 2: str, 3: str, 4: str}
    "final_result":  None,
    "loan_app":      None,
    "error_msg":     "",
    "run_key":       "",       # key into _runs dict
}
for k, v in _DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

AGENT_NAMES = {
    1: "Document Parser",
    2: "Credit Risk Analyst",
    3: "Fraud Signal Detector",
    4: "Decision Writer",
}

# ── Background crew thread ────────────────────────────────────────────────────
def _run_crew_thread(loan_app: dict, run_key: str) -> None:
    completed = [0]

    def on_agent_complete(agent_output):
        completed[0] += 1
        idx = completed[0]
        with _runs_lock:
            _runs[run_key]["agent_results"][idx] = str(agent_output)

    try:
        result = run_underwriting(loan_app, on_agent_complete=on_agent_complete)
        with _runs_lock:
            _runs[run_key]["final_result"] = result
            _runs[run_key]["status"] = "complete"
    except Exception as exc:
        with _runs_lock:
            _runs[run_key]["error_msg"] = str(exc)
            _runs[run_key]["status"] = "error"


def _sync_from_shared(run_key: str) -> None:
    """Copy latest background-thread state into st.session_state."""
    with _runs_lock:
        run_data = dict(_runs.get(run_key, {}))
    # Always overwrite — even an empty dict is valid (clears stale state).
    st.session_state.agent_results = dict(run_data.get("agent_results", {}))
    status = run_data.get("status", "running")
    if status in ("complete", "error"):
        st.session_state.run_status   = status
        st.session_state.final_result = run_data.get("final_result")
        st.session_state.error_msg    = run_data.get("error_msg", "")


# ─────────────────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("# 🏦 Loan Underwriting System")
st.caption("Loan Officer View — AI-assisted underwriting pipeline with full audit trail")
st.markdown("---")


# ─────────────────────────────────────────────────────────────────────────────
# IDLE — application form
# ─────────────────────────────────────────────────────────────────────────────
if st.session_state.run_status == "idle":
    with st.form("loan_form"):
        st.subheader("New Loan Application")
        col1, col2 = st.columns([1, 1], gap="large")

        with col1:
            st.markdown('<p class="section-header">Applicant Information</p>', unsafe_allow_html=True)
            applicant_name  = st.text_input("Full Name",              value="Rajesh Sharma")
            age             = st.number_input("Age",                  min_value=18, max_value=80, value=34, step=1)
            employment_type = st.selectbox("Employment Type",         ["Salaried", "Self-Employed"])
            monthly_income  = st.number_input("Monthly Income (INR)", min_value=0.0, value=85000.0, step=1000.0, format="%.0f")
            years_at_job    = st.number_input("Years at Current Job", min_value=0.0, value=6.0, step=0.5, format="%.1f")
            credit_score    = st.number_input("Credit Score",         min_value=300, max_value=900, value=710, step=1)

        with col2:
            st.markdown('<p class="section-header">Financial & Loan Details</p>', unsafe_allow_html=True)
            existing_emi   = st.number_input("Existing Monthly EMI (INR)", min_value=0.0, value=12000.0, step=500.0, format="%.0f")
            existing_loans = st.number_input("Number of Existing Loans",   min_value=0, max_value=20, value=1, step=1)
            defaults_3yr   = st.selectbox("Defaults in Last 3 Years?",     ["No", "Yes"])
            loan_amount    = st.number_input("Loan Amount (INR)",          min_value=0.0, value=500000.0, step=10000.0, format="%.0f")
            loan_purpose   = st.text_input("Loan Purpose",                 value="Home Renovation")
            tenure_months  = st.number_input("Tenure (months)",            min_value=6, max_value=360, value=36, step=6)

        submitted = st.form_submit_button(
            "Submit for Underwriting", use_container_width=True, type="primary"
        )

    if submitted:
        if not applicant_name.strip():
            st.error("Applicant name is required.")
        elif monthly_income <= 0:
            st.error("Monthly income must be greater than zero.")
        elif loan_amount <= 0:
            st.error("Loan amount must be greater than zero.")
        else:
            loan_app = {
                "applicant_name":           applicant_name.strip(),
                "age":                      int(age),
                "employment_type":          employment_type,
                "monthly_income":           float(monthly_income),
                "years_at_job":             float(years_at_job),
                "credit_score":             int(credit_score),
                "existing_emi":             float(existing_emi),
                "existing_loans":           int(existing_loans),
                "defaults_in_last_3_years": defaults_3yr == "Yes",
                "loan_amount":              float(loan_amount),
                "loan_purpose":             loan_purpose.strip(),
                "tenure_months":            int(tenure_months),
            }
            run_key = f"{applicant_name.strip()}_{time.time()}"
            with _runs_lock:
                _runs[run_key] = {
                    "status":       "running",
                    "agent_results": {},
                    "final_result": None,
                    "error_msg":    "",
                }

            st.session_state.loan_app      = loan_app
            st.session_state.run_status    = "running"
            st.session_state.agent_results = {}
            st.session_state.final_result  = None
            st.session_state.error_msg     = ""
            st.session_state.run_key       = run_key

            threading.Thread(
                target=_run_crew_thread, args=(loan_app, run_key), daemon=True
            ).start()
            st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# RUNNING / COMPLETE / ERROR — pipeline view
# ─────────────────────────────────────────────────────────────────────────────
if st.session_state.run_status in ("running", "complete", "error"):

    # Sync from background thread on every poll cycle
    if st.session_state.run_status == "running":
        _sync_from_shared(st.session_state.run_key)

    app      = st.session_state.loan_app or {}
    num_done = len(st.session_state.agent_results)

    st.markdown(
        f"### Application: {app.get('applicant_name','')} "
        f"&nbsp;|&nbsp; INR {app.get('loan_amount',0):,.0f} "
        f"&nbsp;|&nbsp; {app.get('loan_purpose','')}"
    )
    st.markdown("---")
    st.markdown("#### AI Agent Pipeline")

    for i in range(1, 5):
        agent_name  = AGENT_NAMES[i]
        output_text = st.session_state.agent_results.get(i)

        is_complete = st.session_state.run_status == "complete"
        if output_text is not None or is_complete:
            css_class, icon, status_label = "agent-done",    "Done",    "✅"
        elif i == num_done + 1 and st.session_state.run_status == "running":
            css_class, icon, status_label = "agent-running", "Running", "⏳"
        elif st.session_state.run_status == "error" and i > num_done:
            css_class, icon, status_label = "agent-error",   "Error",   "❌"
        else:
            css_class, icon, status_label = "agent-waiting", "Waiting", "○"

        st.markdown(f"""
        <div class="agent-card {css_class}">
            <strong>Agent {i}: {agent_name}</strong>
            &nbsp;&nbsp; {status_label} {icon}
        </div>
        """, unsafe_allow_html=True)

        if output_text:
            with st.expander(f"Agent {i} output"):
                st.text(output_text[:4000])

    # ── Keep polling ──────────────────────────────────────────────────────────
    if st.session_state.run_status == "running":
        time.sleep(1.5)
        st.rerun()

    # ── Decision banner ───────────────────────────────────────────────────────
    elif st.session_state.run_status == "complete" and st.session_state.final_result:
        # Sync once more — callbacks may have fired at crew completion rather than mid-run.
        _sync_from_shared(st.session_state.run_key)
        result   = st.session_state.final_result
        d        = result.get("decision", {})
        decision = d.get("decision", "REFERRED")
        conf     = float(d.get("confidence", 0.5))

        st.markdown("---")
        st.markdown("### Underwriting Decision")

        banner_fn = {"APPROVED": st.success, "REJECTED": st.error, "REFERRED": st.warning}.get(decision, st.warning)
        banner_fn(f"**{decision}** — Confidence: {conf:.0%}")

        col_r, col_m = st.columns([2, 1])
        with col_r:
            if d.get("rationale"):
                st.markdown(f"**Rationale:** {d['rationale']}")
            if d.get("conditions"):
                st.info(f"**Conditions:** {d['conditions']}")
            if d.get("recommended_action"):
                st.markdown(f"**Recommended Action:** {d['recommended_action']}")
            if d.get("risk_summary"):
                st.caption(f"Risk: {d['risk_summary']}")
            if d.get("fraud_summary"):
                st.caption(f"Fraud: {d['fraud_summary']}")
        with col_m:
            st.metric("Total Cost", f"${result.get('total_cost', 0):.4f}")
            st.metric("Processing Time", f"{result.get('total_time', 0):.1f}s")
            if result.get("mlflow_run_id"):
                st.caption(f"MLflow Run: `{result['mlflow_run_id'][:8]}...`")

        st.markdown("---")
        if st.button("New Application", use_container_width=True):
            for k, v in _DEFAULTS.items():
                st.session_state[k] = v
            st.rerun()

    # ── Error ─────────────────────────────────────────────────────────────────
    elif st.session_state.run_status == "error":
        st.error(f"Pipeline error: {st.session_state.get('error_msg', 'Unknown error')}")
        if st.button("Start Over"):
            for k, v in _DEFAULTS.items():
                st.session_state[k] = v
            st.rerun()
