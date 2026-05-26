# CLAUDE.md — Loan Underwriting Multi-Agent Demo (Demo 2)
# Read this file before doing ANYTHING else in every session.

## Project Overview

This project builds a production-grade multi-agent loan underwriting system using CrewAI,
AgentOps for observability, MLflow for cost/decision logging, and two Streamlit UIs:
- app_loan.py    → Loan Officer view (clean, business-facing)
- app_audit.py   → Architect/Compliance view (full trace, cost, audit trail)

This is Demo 2 in a series. Demo 1 was an LLMOps governance dashboard using MLflow + OpenAI.
This demo extends the observability story into agentic workflows.

---

## Stack

| Layer | Tool | Version |
|---|---|---|
| Agent Framework | CrewAI | latest |
| Observability | AgentOps | latest |
| Experiment Tracking | MLflow | latest |
| LLM | OpenAI gpt-4o-mini | via openai sdk |
| UI — Business | Streamlit | latest |
| UI — Architect | Streamlit | latest |
| Data Store | SQLite (via MLflow) | built-in |
| Environment | Python 3.11+ | |

---

## Environment Variables (in .env)

```
OPENAI_API_KEY=your_openai_api_key
AGENTOPS_API_KEY=your_agentops_api_key
MLFLOW_TRACKING_URI=sqlite:///mlflow.db
```

---

## Folder Structure

```
loan-underwriting-demo/
├── CLAUDE.md                    ← this file
├── IMPLEMENTATION_PLAN.md       ← session-by-session build guide
├── .env                         ← API keys (never commit)
├── .env.example                 ← safe to commit
├── requirements.txt
├── config.py                    ← all constants, thresholds, agent configs
├── mlflow_logger.py             ← MLflow logging helpers
├── agents/
│   ├── __init__.py
│   ├── document_parser.py       ← Agent 1
│   ├── credit_analyst.py        ← Agent 2
│   ├── fraud_detector.py        ← Agent 3
│   └── decision_writer.py       ← Agent 4
├── crew/
│   ├── __init__.py
│   └── underwriting_crew.py     ← CrewAI crew assembly + callbacks
├── app_loan.py                  ← Streamlit UI: Loan Officer view
├── app_audit.py                 ← Streamlit UI: Architect/Audit view
└── mlflow.db                    ← auto-created on first run
```

---

## Agent Definitions

### Agent 1 — Document Parser
- Role: Loan Application Analyst
- Goal: Extract, validate and structure all applicant data from the raw JSON input
- Output: Structured applicant profile with computed fields (DTI ratio, income stability score, loan-to-income ratio)
- Key computed fields:
  - DTI ratio = (existing_emi / monthly_income) * 100
  - Loan-to-income ratio = loan_amount / (monthly_income * 12)
  - Employment stability = years_at_job >= 3 → HIGH, 1-3 → MEDIUM, <1 → LOW

### Agent 2 — Credit Risk Analyst
- Role: Credit Risk Specialist
- Goal: Assess creditworthiness based on parsed profile
- Output: Risk classification (LOW / MODERATE / HIGH), risk score (1-10), key risk factors
- Scoring logic (guide the LLM with this in the task description):
  - Credit score 750+: strong positive
  - Credit score 650-749: neutral
  - Credit score <650: negative
  - DTI > 40%: high risk flag
  - DTI 30-40%: moderate flag
  - Existing loans > 2: negative
  - Defaults in last 3 years: strong negative

### Agent 3 — Fraud Signal Detector
- Role: Fraud Prevention Specialist
- Goal: Identify anomalies or inconsistency signals in the application
- Output: Fraud risk level (NONE / LOW / MEDIUM / HIGH), list of specific flags raised, confidence score
- Signal patterns to check (guide the LLM):
  - Income vs loan amount disproportionate (loan > 10x annual income → flag)
  - Age vs income inconsistency (age 22, income ₹2,00,000/mo → flag)
  - Employment type vs income mismatch (self-employed, very high income, 0 existing loans → flag)
  - Multiple loans + new loan request (existing_loans >= 3 → flag)
  - Round number loan amounts (₹10,00,000 exactly → soft flag)

### Agent 4 — Underwriting Decision Writer
- Role: Senior Underwriting Officer
- Goal: Synthesize all agent outputs into a final structured decision with full reasoning
- Output: Decision (APPROVED / REFERRED / REJECTED), confidence score, full rationale, recommended conditions if referred
- Decision logic (guide the LLM):
  - APPROVED: Risk LOW, Fraud NONE/LOW, DTI < 35%, credit score > 700
  - REFERRED: Any MODERATE signals, borderline DTI, minor fraud flags
  - REJECTED: Risk HIGH, Fraud MEDIUM/HIGH, DTI > 50%, defaults + high loan amount
- Output must be structured JSON with these keys:
  - decision, confidence, risk_summary, fraud_summary, rationale, conditions, recommended_action

---

## CrewAI Configuration

```python
# crew/underwriting_crew.py pattern
from crewai import Agent, Task, Crew, Process
import agentops

# AgentOps init — do this once at app startup
agentops.init(os.getenv("AGENTOPS_API_KEY"))

# Sequential process — agents run one after another
# This is intentional: each agent needs previous agent's output
process = Process.sequential

# Callbacks — capture each agent completion for UI updates
# Use step_callback on the Crew object
```

---

## MLflow Logging Schema

Every crew run logs one MLflow run with:

```python
# Parameters (inputs)
mlflow.log_param("applicant_name", ...)
mlflow.log_param("loan_amount", ...)
mlflow.log_param("loan_purpose", ...)
mlflow.log_param("credit_score", ...)
mlflow.log_param("employment_type", ...)

# Metrics (outputs)
mlflow.log_metric("total_tokens_input", ...)
mlflow.log_metric("total_tokens_output", ...)
mlflow.log_metric("total_cost_usd", ...)
mlflow.log_metric("total_time_seconds", ...)
mlflow.log_metric("risk_score", ...)           # 1-10
mlflow.log_metric("fraud_confidence", ...)     # 0-1
mlflow.log_metric("decision_confidence", ...)  # 0-1

# Tags
mlflow.set_tag("decision", "APPROVED" | "REFERRED" | "REJECTED")
mlflow.set_tag("risk_level", "LOW" | "MODERATE" | "HIGH")
mlflow.set_tag("fraud_level", "NONE" | "LOW" | "MEDIUM" | "HIGH")
mlflow.set_tag("agentops_session_url", ...)    # link to AgentOps trace
mlflow.set_tag("demo", "loan-underwriting-v1")

# Artifact — full agent reasoning as JSON
mlflow.log_dict(full_audit_trail, "audit_trail.json")
```

---

## Cost Formula (gpt-4o-mini pricing)

```python
INPUT_COST_PER_1K  = 0.000150   # $0.150 per 1M input tokens
OUTPUT_COST_PER_1K = 0.000600   # $0.600 per 1M output tokens

def calculate_cost(input_tokens, output_tokens):
    return (input_tokens / 1000 * INPUT_COST_PER_1K) + \
           (output_tokens / 1000 * OUTPUT_COST_PER_1K)
```

---

## Streamlit UI Patterns

### app_loan.py layout
- Use st.columns([1, 1]) for the form — two columns side by side
- Use st.form() with a single submit button
- Agent pipeline: 4 x st.container() cards updated via st.empty()
- Status icons: ○ Waiting | ⏳ Running... | ✅ Done | ❌ Error
- Final decision banner: st.success / st.warning / st.error based on decision
- Color scheme: Professional banking — white background, dark navy headers, green/amber/red for decisions

### app_audit.py layout
- st.tabs(["🔴 Live Run", "📋 Decision History"])
- Live Run tab: same agent cards but with token counts + cost per agent visible
- Running cost ticker at the bottom: updates as each agent completes
- Decision History tab: st.dataframe with decision log from MLflow
- Cost projection table: hardcoded scaling table (show cost at 1K, 10K, 100K decisions/day)
- AgentOps trace link: clickable button that opens AgentOps dashboard in new tab

### Shared state pattern (both apps)
- Use st.session_state to hold agent outputs between reruns
- Key: agent_results = {} dict, keyed by agent number
- Key: run_status = "idle" | "running" | "complete" | "error"

---

## Callback Pattern for Real-time UI Updates

CrewAI's step_callback fires after each agent completes. Use this pattern:

```python
# In underwriting_crew.py
def build_crew(on_agent_complete=None):
    crew = Crew(
        agents=[parser, analyst, detector, writer],
        tasks=[parse_task, analyze_task, detect_task, decide_task],
        process=Process.sequential,
        step_callback=on_agent_complete  # fires after each task completes
    )
    return crew

# In Streamlit app
def on_agent_complete(agent_output):
    # update st.session_state here
    # then call st.rerun() to refresh UI
    pass
```

---

## Coding Standards

1. Every agent task description must include explicit output format instructions
2. All agent outputs must be parseable — instruct agents to respond in structured text with clear labels
3. Never hardcode API keys — always use os.getenv()
4. MLflow run must be started before crew kicks off and ended after
5. AgentOps session starts at app startup, not per-run
6. Error handling: if any agent fails, log the error to MLflow and show in UI — never crash silently
7. Token counting: use tiktoken for accurate pre-run estimates, actual counts from OpenAI response
8. All monetary values displayed as USD with 4 decimal places ($0.0042)
9. All rupee values formatted with Indian numbering (₹5,00,000 not ₹500000)

---

## Session Handoff Protocol

At the end of each session, before closing Claude Code, run:
```bash
find . -name "*.py" | head -20
python -c "import crewai; import agentops; import mlflow; print('deps ok')"
```
Paste the output as a note at the top of the next session prompt so Claude Code
knows exactly what exists and what the dependency state is.

---

## Demo Script (10 minutes)

```
00:00 - Open app_loan.py. Walk through the form fields briefly.
01:00 - Fill in: Rajesh Sharma, 34, Salaried, ₹85,000/mo, 6 yrs,
         Credit 710, EMI ₹12,000, 1 loan, no defaults,
         ₹5,00,000, Home Renovation, 36 months
02:00 - Click Submit. Watch Agent 1 card light up.
02:30 - Agent 1 completes. Read out the DTI ratio computed.
03:00 - Agent 2 completes. Point to risk classification.
03:30 - Agent 3 completes. Point to the one fraud flag raised.
04:30 - Agent 4 completes. Decision banner appears — REFERRED.
05:00 - "Now let me show you what the architect sees."
05:15 - Switch to app_audit.py Live Run tab.
05:30 - Show same run — token counts, cost per agent, total $0.0041.
06:00 - Point to AgentOps trace link. Open it. Show the trace tree.
06:30 - Switch to Decision History tab.
07:00 - Show 3 pre-loaded runs — one APPROVED, one REFERRED, one REJECTED.
07:30 - Point to cost projection table. "10,000 decisions/day = $41/day."
08:00 - "This is full auditability — every agent's reasoning, every rupee spent."
08:30 - "RBI asks why a loan was rejected. You click the trace. Done."
09:00 - Q&A
```

---

## Pre-loaded Demo Data (3 runs to seed before demo)

Run these before the live demo so Decision History tab is not empty:

```
Run 1 — APPROVED
  Priya Mehta, 29, Salaried, ₹1,20,000/mo, 4 yrs,
  Credit 780, EMI ₹8,000, 0 loans, no defaults,
  ₹3,00,000, Vehicle, 24 months

Run 2 — REJECTED
  Amit Joshi, 42, Self-Employed, ₹45,000/mo, 2 yrs,
  Credit 580, EMI ₹22,000, 3 loans, YES defaults,
  ₹8,00,000, Business Expansion, 60 months

Run 3 — REFERRED (the live demo run)
  Rajesh Sharma, 34, Salaried, ₹85,000/mo, 6 yrs,
  Credit 710, EMI ₹12,000, 1 loan, no defaults,
  ₹5,00,000, Home Renovation, 36 months
```

---

## Architect Q&A — Prepared Answers

Q: How does this scale to thousands of applications per day?
A: CrewAI crews are stateless — each run is independent. Deploy behind
   FastAPI with async endpoints. MLflow handles concurrent logging.
   At 10,000 runs/day on gpt-4o-mini, cost is ~$41/day.

Q: Can the decision be overridden by a human?
A: Yes — the REFERRED decision is explicitly designed for human-in-the-loop.
   The audit trail gives the reviewer exactly what the AI flagged so they
   can make an informed override. Override can be logged back to MLflow.

Q: What stops the AI from being biased against certain applicants?
A: The agent task descriptions explicitly instruct agents to evaluate only
   financial signals — income, credit score, DTI, loan history. Name, age,
   and employment type are used only for anomaly detection, not scoring.
   The full reasoning trace makes bias auditable.

Q: Is this RBI compliant for AI in lending?
A: The RBI's 2024 guidelines on AI/ML in credit require explainability and
   audit trails. This architecture provides both — every decision has a
   full reasoning chain stored in MLflow and AgentOps.

Q: Can we swap gpt-4o-mini for an on-premises model?
A: Yes — CrewAI supports any OpenAI-compatible endpoint. Point it at
   a local vLLM server running Llama 3 or Qwen2.5 and the rest of the
   stack stays identical. Cost per decision drops to compute cost only.

Q: What's the latency per decision?
A: 4 sequential agent calls on gpt-4o-mini typically complete in 10-15 seconds.
   For high-volume batch processing, run crews in parallel async workers.
   Real-time (<3s) would require a faster model or parallel agent execution.
