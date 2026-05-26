# IMPLEMENTATION_PLAN.md — Loan Underwriting Multi-Agent Demo (Demo 2)

## Before You Start — One-Time Setup

### 1. Create project folder
```bash
mkdir loan-underwriting-demo && cd loan-underwriting-demo
```

### 2. Copy both CLAUDE.md and IMPLEMENTATION_PLAN.md into this folder

### 3. Create .env file
```
OPENAI_API_KEY=your_openai_api_key_here
AGENTOPS_API_KEY=your_agentops_api_key_here
MLFLOW_TRACKING_URI=sqlite:///mlflow.db
```
Get AgentOps key free at: https://app.agentops.ai → Settings → API Keys

### 4. Create requirements.txt
```
crewai>=0.80.0
agentops>=0.3.0
openai>=1.0.0
mlflow>=2.10.0
streamlit>=1.32.0
python-dotenv>=1.0.0
tiktoken>=0.6.0
pandas>=2.0.0
plotly>=5.18.0
```

### 5. Install dependencies
```bash
pip install -r requirements.txt
```

### 6. Start MLflow server (keep this terminal open throughout all sessions)
```bash
mlflow server \
  --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root ./mlflow_artifacts \
  --host 0.0.0.0 --port 5000
```
Verify: open http://localhost:5000 — MLflow UI should load.

### 7. Open Claude Code
```bash
claude
```

---

## Session 1 — Project Scaffold + Agent Definitions
**Goal:** Folder structure, config, all 4 agent files, crew assembly. No UI yet.
**Expected duration:** 60-75 minutes
**Expected outputs:** config.py, mlflow_logger.py, agents/*.py, crew/underwriting_crew.py

---

### Session 1 Start Prompt — Copy and paste this into Claude Code

```
Read CLAUDE.md in this folder before doing anything else.

Your job in this session is to build the project scaffold and all agent definitions.
Do not build any Streamlit UI yet. Do not run any demo. Just build the backend.

Complete these tasks in order:

TASK 1 — Create config.py
Include:
- All constants: model name, cost per token (input and output), decision thresholds
- Risk scoring thresholds (DTI ratios, credit score bands)
- Fraud signal thresholds (loan-to-income ratio limits, age-income flags)
- Agent role/goal/backstory strings for all 4 agents
- Task description strings for all 4 tasks — these must include explicit output format
  instructions so agents return structured, parseable text

TASK 2 — Create mlflow_logger.py
Include:
- start_run(applicant_name, loan_amount) → returns run_id
- log_agent_result(run_id, agent_num, agent_name, input_tokens, output_tokens, time_seconds, output_text)
- log_final_decision(run_id, decision, risk_score, fraud_confidence, decision_confidence, agentops_url)
- end_run(run_id)
- get_all_runs() → returns pandas DataFrame of all past runs for the history table
All functions must handle exceptions gracefully — never raise, always log the error.

TASK 3 — Create agents/__init__.py (empty)

TASK 4 — Create agents/document_parser.py
CrewAI Agent definition for Agent 1.
Import role/goal/backstory from config.py.
LLM: gpt-4o-mini via ChatOpenAI.

TASK 5 — Create agents/credit_analyst.py
CrewAI Agent definition for Agent 2.

TASK 6 — Create agents/fraud_detector.py
CrewAI Agent definition for Agent 3.

TASK 7 — Create agents/decision_writer.py
CrewAI Agent definition for Agent 4.
This agent MUST be instructed to return a JSON object with these exact keys:
decision, confidence, risk_summary, fraud_summary, rationale, conditions, recommended_action

TASK 8 — Create crew/__init__.py (empty)

TASK 9 — Create crew/underwriting_crew.py
- build_crew(on_agent_complete=None) function
- Assembles all 4 agents and their tasks in sequential process
- Accepts optional step_callback for UI real-time updates
- run_underwriting(loan_application_json, on_agent_complete=None) function
  - Initializes AgentOps session
  - Starts MLflow run
  - Kicks off the crew with the loan application as input
  - Collects per-agent token counts and timing from callbacks
  - Logs everything to MLflow
  - Returns a result dict with: decision, audit_trail, total_cost, total_time, agentops_url, mlflow_run_id

After completing all tasks, verify by running:
python -c "from crew.underwriting_crew import run_underwriting; print('import ok')"

Report any import errors and fix them before finishing this session.
```

---

### Session 1 Checkpoint — Verify Before Closing

```bash
python -c "
from crew.underwriting_crew import run_underwriting
from mlflow_logger import get_all_runs
import config
print('config ok:', config.MODEL_NAME)
print('all imports ok')
"
```

Expected output:
```
config ok: gpt-4o-mini
all imports ok
```

---

## Session 2 — End-to-End Test Run (No UI)
**Goal:** Run the full crew once with a test loan application. Verify AgentOps trace appears. Verify MLflow logs the run.
**Expected duration:** 30-45 minutes
**Expected outputs:** Confirmed working crew run, AgentOps session visible, MLflow run visible

---

### Session 2 Start Prompt

```
Read CLAUDE.md in this folder before doing anything else.

Session 1 built the full backend. Your job today is to run a test and fix any issues.

TASK 1 — Create test_run.py in the project root with this content:

import json
from dotenv import load_dotenv
load_dotenv()

from crew.underwriting_crew import run_underwriting

test_application = {
    "applicant_name": "Rajesh Sharma",
    "age": 34,
    "employment_type": "Salaried",
    "monthly_income": 85000,
    "years_at_job": 6,
    "credit_score": 710,
    "existing_emi": 12000,
    "existing_loans": 1,
    "defaults_last_3_years": False,
    "loan_amount": 500000,
    "loan_purpose": "Home Renovation",
    "tenure_months": 36
}

def on_agent_complete(output):
    print(f"Agent completed: {str(output)[:200]}")

result = run_underwriting(test_application, on_agent_complete=on_agent_complete)
print("\n=== FINAL RESULT ===")
print(json.dumps(result, indent=2, default=str))

TASK 2 — Run the test:
python test_run.py

TASK 3 — Fix any errors that appear. Common issues to watch for:
- AgentOps init errors: check AGENTOPS_API_KEY in .env
- MLflow connection errors: confirm mlflow server is running on port 5000
- CrewAI task output parsing errors: fix the task description in config.py to enforce output format
- OpenAI rate limit: just retry

TASK 4 — After a successful run:
- Open http://localhost:5000 and confirm the run appears in MLflow with all metrics
- Open https://app.agentops.ai and confirm the session appears with agent trace
- Print the agentops_url from the result dict

TASK 5 — Run two more test applications (copy test_run.py, change the applicant data):

Run 2 — APPROVED profile:
  Priya Mehta, 29, Salaried, 120000/mo, 4 yrs,
  Credit 780, EMI 8000, 0 loans, no defaults,
  300000, Vehicle, 24 months

Run 3 — REJECTED profile:
  Amit Joshi, 42, Self-Employed, 45000/mo, 2 yrs,
  Credit 580, EMI 22000, 3 loans, YES defaults,
  800000, Business Expansion, 60 months

Report the decision, risk level, and total cost for all 3 runs.
```

---

### Session 2 Checkpoint

```bash
python -c "
import mlflow
client = mlflow.tracking.MlflowClient('sqlite:///mlflow.db')
runs = client.search_runs(experiment_ids=['0'])
print(f'MLflow runs logged: {len(runs)}')
for r in runs:
    print(f'  {r.data.tags.get(\"decision\", \"?\")} | {r.data.params.get(\"applicant_name\", \"?\")} | cost: {r.data.metrics.get(\"total_cost_usd\", 0):.4f}')
"
```

Expected output: 3 runs showing APPROVED, REFERRED, REJECTED decisions.

---

## Session 3 — Loan Officer UI (app_loan.py)
**Goal:** Build app_loan.py — the clean business-facing UI with form + live agent pipeline + decision banner.
**Expected duration:** 75-90 minutes
**Expected outputs:** Working app_loan.py that runs end-to-end

---

### Session 3 Start Prompt

```
Read CLAUDE.md in this folder before doing anything else.

Sessions 1 and 2 built and verified the backend. Your job today is to build app_loan.py.

This is the Loan Officer view — clean, professional, no technical details.

TASK 1 — Build app_loan.py with this exact layout:

PAGE HEADER:
  🏦 AI Loan Underwriting System
  "Intelligent credit decisions with complete transparency"
  Thin divider line

SECTION 1 — APPLICATION FORM (before submission)
  Use st.form() with key="loan_form"
  Two columns side by side:
  
  LEFT COLUMN — Applicant Details:
    - Full Name (text input)
    - Age (number input, 18-75)
    - Employment Type (selectbox: Salaried / Self-Employed / Business Owner)
    - Monthly Income ₹ (number input, step=1000)
    - Years at Current Job (number input, 0-40)
  
  RIGHT COLUMN — split into two sub-sections:
    Financial History:
      - Credit Score (slider, 300-900)
      - Existing EMI per month ₹ (number input)
      - Number of Existing Loans (number input, 0-10)
      - Any defaults in last 3 years (radio: No / Yes)
    
    Loan Request:
      - Loan Amount ₹ (number input, step=10000)
      - Loan Purpose (selectbox: Home Renovation / Vehicle Purchase /
                      Education / Medical Emergency / Business Expansion /
                      Personal / Debt Consolidation)
      - Tenure (selectbox: 12 months / 24 months / 36 months / 60 months)
  
  Submit button: "🚀 Submit for AI Underwriting" (full width, primary)

SECTION 2 — AGENT PIPELINE (appears after submit, replaces form)
  Show 4 agent cards in a 2x2 grid (2 columns, 2 rows)
  
  Each card must show:
    - Agent number + name (e.g., "Agent 1 — Document Parser")
    - Status: ○ Waiting | ⏳ Analyzing... | ✅ Complete (Xs) | ❌ Error
    - When complete: agent output summary (first 300 chars)
    - When complete: subtle token count in small grey text
  
  Cards update in real time using st.empty() placeholders.
  Use threading to run the crew without blocking Streamlit.
  Update st.session_state from the callback, then trigger rerun.

SECTION 3 — FINAL DECISION BANNER (appears after all agents complete)
  Full-width colored banner:
    - APPROVED → st.success with green styling
    - REFERRED → st.warning with amber styling  
    - REJECTED → st.error with red styling
  
  Inside the banner:
    Decision label (large, bold)
    Applicant name + loan amount
    One-line rationale from Agent 4
    "Full audit trail available in Architect Console →" (subtle link text)

IMPORTANT IMPLEMENTATION NOTES:
- Use st.session_state["agent_results"] = {} to store per-agent outputs
- Use st.session_state["run_status"] = "idle" | "running" | "complete"
- Run the crew in a background thread so Streamlit doesn't freeze
- The step_callback updates session_state and calls st.rerun()
- Do not show token counts, MLflow IDs, or costs in this UI — keep it clean

TASK 2 — Run and verify:
streamlit run app_loan.py

Submit the Rajesh Sharma test case and confirm:
- All 4 agent cards update live
- Final decision banner appears with correct decision
- No crashes or blank screens
```

---

### Session 3 Checkpoint

Run `streamlit run app_loan.py` and manually verify:
- Form renders correctly with all fields
- Submit triggers agent pipeline
- Each card updates one by one (not all at once)
- Decision banner shows correct color and content
- No Python errors in terminal

---

## Session 4 — Architect Audit UI (app_audit.py)
**Goal:** Build app_audit.py — the full technical view with live run trace, decision history, cost projections.
**Expected duration:** 90-120 minutes
**Expected outputs:** Working app_audit.py with both tabs functional

---

### Session 4 Start Prompt

```
Read CLAUDE.md in this folder before doing anything else.

Sessions 1-3 built the backend and Loan Officer UI. 
Your job today is to build app_audit.py — the Architect/Compliance view.

This UI has two tabs: Live Run and Decision History.

TASK 1 — Build app_audit.py

PAGE HEADER:
  🔍 LLMOps Audit Console — Loan Underwriting
  "Complete observability for AI-assisted credit decisions"
  Two-column header: left = title, right = small MLflow status indicator (green dot if connected)

TAB 1 — "🔴 Live Run"

  Sub-header showing: Run ID | Started timestamp | Status
  
  4 Agent trace cards (full width, stacked vertically — not grid):
  
  Each card structure:
    ┌─────────────────────────────────────────────────────┐
    │ [STATUS ICON] Agent N — Agent Name      Xs | $0.00XX│
    │ ─────────────────────────────────────────────────── │
    │ INPUT:  [first 200 chars of input]                  │
    │ OUTPUT: [full agent output]                         │
    │ TOKENS: XXX input / XXX output                      │
    └─────────────────────────────────────────────────────┘
    
    Status icons: ○ Waiting | ⏳ Running | ✅ Complete | ❌ Error
    Cost shown per agent in top-right corner
    Use st.expander for each card (default expanded when complete)
  
  RUNNING COST TICKER (below all cards):
    Shows: "Running cost: $0.00XX | Projected total: ~$0.00XX"
    Updates after each agent completes
    Use a prominent metric display (st.metric)
  
  FINAL DECISION SECTION (appears after all agents):
    Colored decision banner (same as app_loan.py)
    PLUS additional technical details:
      - MLflow Run ID with clickable link to MLflow UI
      - AgentOps Trace URL as clickable button "View Full Trace in AgentOps →"
      - Total tokens: input / output
      - Total cost: $X.XXXX
      - Total time: X.Xs
  
  Include a "Run New Application" button that resets the session state
  and shows a small form (same fields as app_loan.py) within this tab.

TAB 2 — "📋 Decision History"

  METRICS ROW (3 columns):
    - Total Decisions: N
    - Approval Rate: XX%
    - Avg Cost/Decision: $0.XXXX
  
  FILTER ROW:
    - Search by applicant name (text input)
    - Filter by decision (multiselect: APPROVED / REFERRED / REJECTED)
    - Date filter (selectbox: Today / Last 7 days / All time)
  
  DECISION TABLE:
    Columns: Run ID | Applicant | Loan Amount | Decision | Risk | Fraud | Cost | Time | Trace
    Decision column: colored badges (🟢 APPROVED / 🟡 REFERRED / 🔴 REJECTED)
    Trace column: clickable "🔗 View" link per row (opens AgentOps URL)
    Use st.dataframe with column_config for formatting
    Pull data from mlflow_logger.get_all_runs()
  
  COST PROJECTION TABLE:
    Title: "Scale Economics — What does this cost at volume?"
    
    | Daily Volume | Cost/Day | Cost/Month | Cost/Year |
    |---|---|---|---|
    | 100 decisions | $0.41 | $12.30 | $147.60 |
    | 1,000 decisions | $4.10 | $123 | $1,476 |
    | 10,000 decisions | $41 | $1,230 | $14,760 |
    | 1,00,000 decisions | $410 | $12,300 | $1,47,600 |
    
    Note below table: "Based on gpt-4o-mini at $0.0041/decision average.
    Switch to on-premises Llama 3 via vLLM: compute cost only, ~90% reduction."
    
    This table is hardcoded — do not calculate dynamically.
  
  EXPLAINABILITY NOTE (bottom of tab):
    A light blue info box:
    "RBI Master Directions on Digital Lending (2022) and the proposed AI
    governance framework require lenders to provide applicants with the
    specific reasons for credit decisions. Every decision in this system
    includes a full agent reasoning chain stored in MLflow and AgentOps,
    meeting the explainability requirement without additional engineering."

TASK 2 — Run and verify:
streamlit run app_audit.py

Verify:
- Tab 1 shows same live run experience as app_loan.py but with technical details
- Tab 2 shows the 3 pre-seeded runs from Session 2 in the history table
- Cost projection table renders correctly
- AgentOps links are present (even if placeholder for now)
- MLflow metrics row shows correct counts
```

---

### Session 4 Checkpoint

Run both apps simultaneously:
```bash
# Terminal 1
streamlit run app_loan.py --server.port 8501

# Terminal 2  
streamlit run app_audit.py --server.port 8502
```

Verify:
- Both run without errors
- Submit same application in app_loan.py
- Switch to app_audit.py and confirm history table shows the new run
- Both apps show consistent decisions for the same applicant

---

## Session 5 — Polish, Pre-load Demo Data, Rehearsal
**Goal:** Final polish, seed demo data, run full demo rehearsal, fix any rough edges.
**Expected duration:** 45-60 minutes
**Expected outputs:** Demo-ready system, verified end-to-end

---

### Session 5 Start Prompt

```
Read CLAUDE.md in this folder before doing anything else.

Sessions 1-4 built the complete system. Today is polish and demo prep.

TASK 1 — Seed demo data
Run the 3 pre-load applications from CLAUDE.md (Priya Mehta, Amit Joshi, Rajesh Sharma)
if not already in MLflow from Session 2. Verify all 3 appear in app_audit.py history tab.

TASK 2 — UI polish checklist. Fix any of these that are broken:
□ app_loan.py: Form fields have correct placeholder text and help tooltips
□ app_loan.py: Credit score slider shows current value prominently
□ app_loan.py: Loan amount field formats with comma separators
□ app_loan.py: Agent cards have consistent height (use min-height CSS)
□ app_loan.py: Decision banner is visually prominent — not just a small box
□ app_audit.py: Running cost ticker animates/updates smoothly
□ app_audit.py: Decision table has alternating row colors
□ app_audit.py: Cost projection table has clear header and uses Indian number formatting
□ app_audit.py: AgentOps link opens in new tab (target="_blank")
□ Both apps: Page title set correctly (st.set_page_config)
□ Both apps: Favicon set to 🏦

TASK 3 — Add a sidebar to app_audit.py only:
  Sidebar content:
    - MLflow status: Connected ✅ | Disconnected ❌
    - AgentOps status: Connected ✅ | Disconnected ❌
    - Today's stats: X decisions, $X.XX total cost
    - Quick links: MLflow UI | AgentOps Dashboard

TASK 4 — Create run_demo.sh for easy startup:
```bash
#!/bin/bash
echo "Starting MLflow server..."
mlflow server --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root ./mlflow_artifacts \
  --host 0.0.0.0 --port 5000 &

sleep 2
echo "MLflow running at http://localhost:5000"

echo "Starting Loan Officer UI..."
streamlit run app_loan.py --server.port 8501 &

sleep 1
echo "Starting Architect Console..."
streamlit run app_audit.py --server.port 8502 &

echo ""
echo "=== Demo Ready ==="
echo "Loan Officer UI:    http://localhost:8501"
echo "Architect Console:  http://localhost:8502"
echo "MLflow UI:          http://localhost:5000"
echo "AgentOps:           https://app.agentops.ai"
```

TASK 5 — Final verification. Run full demo script from CLAUDE.md:
- Open app_loan.py on port 8501
- Submit Rajesh Sharma application
- Confirm all 4 agents complete, decision is REFERRED
- Switch to app_audit.py port 8502
- Confirm run appears in history
- Confirm cost metrics are correct
- Confirm AgentOps link is present

Report any issues found. Fix them.
```

---

## Final Demo Setup — Day of Demo Checklist

```
□ Run: bash run_demo.sh
□ Verify http://localhost:5000 loads (MLflow)
□ Verify http://localhost:8501 loads (Loan Officer UI)
□ Verify http://localhost:8502 loads (Architect Console)
□ Verify https://app.agentops.ai shows your account
□ Open Decision History tab — confirm 3 pre-seeded runs visible
□ Do one dry run of the full 10-minute demo script from CLAUDE.md
□ Close all other browser tabs
□ Set browser zoom to 110% for visibility
□ Have .env file with valid API keys confirmed working
□ Confirm OpenAI API key has sufficient credits (check platform.openai.com)
```

---

## Estimated Total API Cost — Full Build

| Phase | Runs | Est. Cost |
|---|---|---|
| Session 2 testing | ~10 runs | ~$0.05 |
| Session 3 UI testing | ~15 runs | ~$0.07 |
| Session 4 UI testing | ~10 runs | ~$0.05 |
| Session 5 polish | ~10 runs | ~$0.05 |
| Demo rehearsal | ~5 runs | ~$0.02 |
| **Total** | **~50 runs** | **~$0.24** |

Well under $1 for the entire build and demo.
