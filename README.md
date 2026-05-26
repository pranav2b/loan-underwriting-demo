# LLMOps for Agentic Systems — AI Loan Underwriting Demo

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![CrewAI](https://img.shields.io/badge/CrewAI-Multi--Agent-FF6B6B?style=flat)](https://crewai.com)
[![AgentOps](https://img.shields.io/badge/AgentOps-Observability-4CAF50?style=flat)](https://agentops.ai)
[![MLflow](https://img.shields.io/badge/MLflow-Experiment%20Tracking-0194E2?style=flat&logo=mlflow)](https://mlflow.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?style=flat&logo=streamlit&logoColor=white)](https://streamlit.io)

A production-grade multi-agent loan underwriting system demonstrating end-to-end LLMOps practices for agentic AI. Four specialized CrewAI agents — Document Parser, Credit Risk Analyst, Fraud Detector, and Decision Writer — work sequentially to evaluate loan applications and produce structured, auditable underwriting decisions. Every run is traced in AgentOps for full agent-level observability and logged to MLflow for cost tracking, risk metrics, and decision history, giving both business users and technical architects the visibility they need to operate AI systems responsibly in a regulated environment.

---

## Tech Stack

| Layer | Tool | Purpose |
|---|---|---|
| Agent Framework | CrewAI | Orchestrates 4 sequential agents |
| Agent Observability | AgentOps | Traces every agent call, LLM token, and decision |
| Experiment Tracking | MLflow | Logs cost, risk scores, and full audit trail per run |
| LLM | OpenAI gpt-4o-mini | Powers all four agents |
| Business UI | Streamlit (`app_loan.py`) | Clean loan officer interface |
| Architect UI | Streamlit (`app_audit.py`) | Full trace, cost, and compliance view |
| Data Store | SQLite (via MLflow) | Auto-created, zero-config |

---

## Prerequisites

- **Python 3.12** (3.11 minimum)
- **OpenAI API key** — [platform.openai.com](https://platform.openai.com)
- **AgentOps API key** — [app.agentops.ai](https://app.agentops.ai) → Settings → API Keys (free tier available)

---

## Setup

```bash
# 1. Clone the repository
git clone https://github.com/your-username/loan-underwriting-demo.git
cd loan-underwriting-demo

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
```

Edit `.env` with your keys:

```env
OPENAI_API_KEY=sk-...
AGENTOPS_API_KEY=...
MLFLOW_TRACKING_URI=sqlite:///mlflow.db
```

---

## Running the App

Open three terminals (or run sequentially):

```bash
# Terminal 1 — Loan Officer UI (business view)
streamlit run app_loan.py --server.port 8501

# Terminal 2 — Architect / Audit UI (observability view)
streamlit run app_audit.py --server.port 8502

# Terminal 3 — MLflow Tracking UI (optional, for raw experiment data)
mlflow ui --port 5000
```

| Interface | URL |
|---|---|
| Loan Officer | http://localhost:8501 |
| Architect / Audit | http://localhost:8502 |
| MLflow UI | http://localhost:5000 |

---

## Project Structure

```
loan-underwriting-demo/
├── .env                         ← API keys (never commit)
├── .env.example                 ← Safe template to commit
├── requirements.txt
├── config.py                    ← Constants, thresholds, agent configs
├── mlflow_logger.py             ← MLflow logging helpers
├── agents/
│   ├── __init__.py
│   ├── document_parser.py       ← Agent 1: extracts and structures applicant data
│   ├── credit_analyst.py        ← Agent 2: assesses credit risk (LOW/MODERATE/HIGH)
│   ├── fraud_detector.py        ← Agent 3: detects anomalies and fraud signals
│   └── decision_writer.py       ← Agent 4: synthesizes final underwriting decision
├── crew/
│   ├── __init__.py
│   └── underwriting_crew.py     ← CrewAI crew assembly and callbacks
├── app_loan.py                  ← Streamlit UI: Loan Officer view
├── app_audit.py                 ← Streamlit UI: Architect / Compliance view
└── mlflow.db                    ← Auto-created on first run
```

---

## Architecture Overview

### Agent Pipeline (Sequential)

```
Raw Application JSON
        │
        ▼
┌─────────────────────┐
│  Agent 1            │  Extracts DTI ratio, loan-to-income ratio,
│  Document Parser    │  employment stability score from raw input
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Agent 2            │  Classifies credit risk (LOW / MODERATE / HIGH)
│  Credit Analyst     │  Scores 1–10 based on credit score, DTI, loan history
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Agent 3            │  Raises fraud flags: income/age mismatch,
│  Fraud Detector     │  disproportionate loan amount, employment anomalies
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Agent 4            │  Issues final decision: APPROVED / REFERRED / REJECTED
│  Decision Writer    │  with full rationale, confidence score, and conditions
└────────┬────────────┘
         │
         ▼
  Structured Decision JSON
```

### Observability Layers

| Layer | What It Captures |
|---|---|
| **AgentOps** | Per-agent trace tree, LLM calls, token usage, latency, full reasoning chain |
| **MLflow** | Input parameters, risk/fraud/confidence metrics, total cost (USD), decision tag, full audit trail artifact |

Every run produces a clickable AgentOps trace URL stored in MLflow — giving compliance teams one-click access to the full reasoning behind any decision.

---

## Demo Test Data

Use this applicant to reproduce the **REFERRED** decision shown in the demo:

| Field | Value |
|---|---|
| Name | Rajesh Sharma |
| Age | 34 |
| Employment | Salaried |
| Monthly Income | ₹85,000 |
| Years at Job | 6 |
| Credit Score | 710 |
| Existing EMI | ₹12,000/month |
| Existing Loans | 1 |
| Defaults | None |
| Loan Amount | ₹5,00,000 |
| Purpose | Home Renovation |
| Tenure | 36 months |

**Expected output:** `REFERRED` — moderate DTI (14%), borderline credit score (710), one minor fraud flag (round loan amount).

**Typical cost:** ~$0.0041 per decision on gpt-4o-mini  
**Typical latency:** 10–15 seconds for all 4 agents

---

## Cost Projection

| Volume | Daily Cost (gpt-4o-mini) |
|---|---|
| 1,000 decisions/day | ~$4.10 |
| 10,000 decisions/day | ~$41.00 |
| 100,000 decisions/day | ~$410.00 |

Swap to a local vLLM endpoint (Llama 3, Qwen2.5) to reduce cost to compute-only — the rest of the stack is model-agnostic.

---

## License

MIT
