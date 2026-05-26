# crew/underwriting_crew.py — CrewAI crew assembly and run orchestration

import os
import json
import time
import logging
from typing import Callable, Any

from dotenv import load_dotenv
load_dotenv()

from crewai import Crew, Task, Process
from agents.document_parser import create_document_parser
from agents.credit_analyst import create_credit_analyst
from agents.fraud_detector import create_fraud_detector
from agents.decision_writer import create_decision_writer
from config import (
    MLFLOW_EXPERIMENT_NAME,
    calculate_cost,
    PARSER_TASK_DESCRIPTION,
    PARSER_TASK_EXPECTED_OUTPUT,
    ANALYST_TASK_DESCRIPTION,
    ANALYST_TASK_EXPECTED_OUTPUT,
    DETECTOR_TASK_DESCRIPTION,
    DETECTOR_TASK_EXPECTED_OUTPUT,
    WRITER_TASK_DESCRIPTION,
    WRITER_TASK_EXPECTED_OUTPUT,
)
import mlflow_logger as mfl

logger = logging.getLogger(__name__)

# AgentOps is initialised once at module import (app startup), not per run.
# The Streamlit apps call agentops.init() before importing this module.

_AGENT_NAMES = {
    1: "Document Parser",
    2: "Credit Risk Analyst",
    3: "Fraud Signal Detector",
    4: "Decision Writer",
}


def build_crew(loan_application: str, on_agent_complete: Callable | None = None) -> Crew:
    """Assemble the 4-agent underwriting crew for a single loan application."""

    parser  = create_document_parser()
    analyst = create_credit_analyst()
    detector = create_fraud_detector()
    writer  = create_decision_writer()

    parse_task = Task(
        description=PARSER_TASK_DESCRIPTION.format(loan_application=loan_application),
        expected_output=PARSER_TASK_EXPECTED_OUTPUT,
        agent=parser,
    )

    analyze_task = Task(
        description=ANALYST_TASK_DESCRIPTION,
        expected_output=ANALYST_TASK_EXPECTED_OUTPUT,
        agent=analyst,
        context=[parse_task],
    )

    detect_task = Task(
        description=DETECTOR_TASK_DESCRIPTION,
        expected_output=DETECTOR_TASK_EXPECTED_OUTPUT,
        agent=detector,
        context=[parse_task, analyze_task],
    )

    decide_task = Task(
        description=WRITER_TASK_DESCRIPTION,
        expected_output=WRITER_TASK_EXPECTED_OUTPUT,
        agent=writer,
        context=[parse_task, analyze_task, detect_task],
    )

    crew = Crew(
        agents=[parser, analyst, detector, writer],
        tasks=[parse_task, analyze_task, detect_task, decide_task],
        process=Process.sequential,
        verbose=True,
        task_callback=on_agent_complete,  # fires once per completed task
    )
    return crew


def _parse_decision_json(raw_output: str) -> dict:
    """Extract the JSON object from the decision writer's output."""
    try:
        # Strip any accidental markdown fences
        text = raw_output.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(
                line for line in lines if not line.startswith("```")
            ).strip()
        return json.loads(text)
    except Exception:
        # Fallback: return a safe default so the caller never crashes
        logger.warning("Could not parse decision JSON; using fallback.")
        return {
            "decision": "REFERRED",
            "confidence": 0.5,
            "risk_summary": "Unable to parse agent output.",
            "fraud_summary": "Unable to parse agent output.",
            "rationale": raw_output[:500],
            "conditions": "Manual review required — automated parsing failed.",
            "recommended_action": "Escalate to senior underwriter.",
        }


def _estimate_tokens_from_messages(task_output: Any) -> tuple[int, int]:
    """Estimate input/output tokens for one agent from TaskOutput message content."""
    inp = 0
    if hasattr(task_output, "messages") and task_output.messages:
        for msg in task_output.messages:
            content = msg.get("content", "") or ""
            if isinstance(content, str):
                inp += len(content) // 4
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict):
                        inp += len(str(block.get("text", ""))) // 4
    out = len(getattr(task_output, "raw", "") or "") // 4
    return max(inp, 1), max(out, 1)


def run_underwriting(
    loan_application: dict,
    on_agent_complete: Callable | None = None,
) -> dict:
    """
    Execute the full underwriting pipeline for one loan application.

    Returns a dict with:
        decision, audit_trail, total_cost, total_time,
        agentops_url, mlflow_run_id
    """
    app = loan_application
    applicant_name  = app.get("applicant_name", "Unknown")
    loan_amount     = app.get("loan_amount", 0)
    loan_purpose    = app.get("loan_purpose", "")
    credit_score    = app.get("credit_score", 0)
    employment_type = app.get("employment_type", "")

    # Start MLflow run
    run_id = mfl.start_run(
        applicant_name=applicant_name,
        loan_amount=loan_amount,
        loan_purpose=loan_purpose,
        credit_score=credit_score,
        employment_type=employment_type,
    )

    # Per-agent timing and raw TaskOutput objects
    agent_timings: list[dict] = []
    raw_task_outputs: list[Any] = []
    agent_index = [0]
    last_event_time = [0.0]  # tracks when the previous task completed

    def _step_callback(agent_output: Any) -> None:
        now = time.time()
        idx = agent_index[0]
        agent_index[0] += 1
        elapsed = round(now - last_event_time[0], 2)
        last_event_time[0] = now  # start timer for next agent

        output_text = getattr(agent_output, "raw", None) or str(agent_output)

        raw_task_outputs.append(agent_output)
        agent_timings.append({
            "agent_num": idx + 1,
            "output": output_text,
            "time_seconds": elapsed,
        })
        if on_agent_complete:
            try:
                on_agent_complete(agent_output)
            except Exception as cb_err:
                logger.warning(f"on_agent_complete callback error: {cb_err}")

    loan_application_str = json.dumps(app, indent=2)
    crew = build_crew(
        loan_application=loan_application_str,
        on_agent_complete=_step_callback,
    )

    wall_start = time.time()
    last_event_time[0] = wall_start

    error_occurred = False
    raw_result = ""
    result = None
    try:
        result = crew.kickoff()
        raw_result = str(result)
    except Exception as e:
        logger.error(f"Crew kickoff failed: {e}")
        raw_result = f"ERROR: {e}"
        error_occurred = True

    total_time = round(time.time() - wall_start, 2)

    # ── Extract actual token usage from CrewOutput.token_usage ────────────────
    total_input_tokens  = 0
    total_output_tokens = 0
    try:
        if result is not None and hasattr(result, "token_usage") and result.token_usage:
            um = result.token_usage
            total_input_tokens  = getattr(um, "prompt_tokens", 0) or 0
            total_output_tokens = getattr(um, "completion_tokens", 0) or 0
    except Exception:
        pass

    total_cost = calculate_cost(total_input_tokens, total_output_tokens)

    # ── Build per-agent estimates and scale to actual totals ──────────────────
    # Estimate raw token counts from message content lengths (chars / 4 ≈ tokens)
    per_agent_est: list[tuple[int, int]] = []
    for to in raw_task_outputs:
        per_agent_est.append(_estimate_tokens_from_messages(to))

    # If we have actual totals, scale estimates proportionally
    if total_input_tokens > 0 and per_agent_est:
        raw_inp_total = sum(e[0] for e in per_agent_est) or 1
        raw_out_total = sum(e[1] for e in per_agent_est) or 1
        inp_scale = total_input_tokens  / raw_inp_total
        out_scale = total_output_tokens / raw_out_total
        per_agent_tokens = [
            (round(e[0] * inp_scale), round(e[1] * out_scale))
            for e in per_agent_est
        ]
    else:
        per_agent_tokens = per_agent_est

    # ── Parse the final decision JSON ─────────────────────────────────────────
    agent_outputs = {t["agent_num"]: t["output"] for t in agent_timings}
    decision_raw  = agent_outputs.get(4, raw_result)
    decision_dict = _parse_decision_json(decision_raw)

    decision            = decision_dict.get("decision", "REFERRED")
    confidence          = float(decision_dict.get("confidence", 0.5))
    risk_summary        = decision_dict.get("risk_summary", "")
    fraud_summary       = decision_dict.get("fraud_summary", "")

    # ── Build per-agent audit detail ──────────────────────────────────────────
    agents_detail: dict[str, dict] = {}
    for i, timing in enumerate(agent_timings):
        agent_num = timing["agent_num"]
        agent_key = f"agent_{agent_num}"
        inp_tok, out_tok = per_agent_tokens[i] if i < len(per_agent_tokens) else (0, 0)
        # Capture input text from the user message in the task's messages
        input_text = ""
        if i < len(raw_task_outputs):
            to = raw_task_outputs[i]
            if hasattr(to, "messages") and to.messages:
                for msg in to.messages:
                    if msg.get("role") == "user":
                        content = msg.get("content", "")
                        input_text = content if isinstance(content, str) else str(content)
                        break
        agents_detail[agent_key] = {
            "name":             _AGENT_NAMES.get(agent_num, f"Agent {agent_num}"),
            "input":            input_text[:2000],
            "output":           timing["output"],
            "tokens_input":     inp_tok,
            "tokens_output":    out_tok,
            "cost_usd":         calculate_cost(inp_tok, out_tok),
            "elapsed_seconds":  timing["time_seconds"],
        }

    # ── Build audit trail ─────────────────────────────────────────────────────
    audit_trail = {
        "applicant_name":       applicant_name,
        "loan_amount":          loan_amount,
        "decision":             decision_dict,
        "agents":               agents_detail,
        "agent_outputs": {
            "1_document_parser":   agent_outputs.get(1, ""),
            "2_credit_analyst":    agent_outputs.get(2, ""),
            "3_fraud_detector":    agent_outputs.get(3, ""),
            "4_decision_writer":   agent_outputs.get(4, ""),
        },
        "timings":              agent_timings,
        "total_time_seconds":   total_time,
        "total_input_tokens":   total_input_tokens,
        "total_output_tokens":  total_output_tokens,
        "total_cost_usd":       total_cost,
        "error":                error_occurred,
    }

    # ── AgentOps session URL ──────────────────────────────────────────────────
    agentops_url = ""
    try:
        import agentops
        session = agentops.get_current_session()
        if session:
            agentops_url = getattr(session, "session_url", "") or ""
    except Exception:
        pass

    # ── Log final decision to MLflow ──────────────────────────────────────────
    if run_id:
        mfl.log_final_decision(
            run_id=run_id,
            decision=decision,
            risk_score=float(decision_dict.get("confidence", 0.5)) * 10,
            risk_level=_extract_risk_level(agent_outputs.get(2, "")),
            fraud_level=_extract_fraud_level(agent_outputs.get(3, "")),
            fraud_confidence=confidence,
            decision_confidence=confidence,
            total_input_tokens=total_input_tokens,
            total_output_tokens=total_output_tokens,
            total_time_seconds=total_time,
            agentops_url=agentops_url,
            audit_trail=audit_trail,
        )
        mfl.end_run(run_id)

    return {
        "decision":      decision_dict,
        "audit_trail":   audit_trail,
        "total_cost":    total_cost,
        "total_time":    total_time,
        "agentops_url":  agentops_url,
        "mlflow_run_id": run_id or "",
        "error":         error_occurred,
        "agent_outputs": agent_outputs,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_risk_level(credit_analyst_output: str) -> str:
    text = credit_analyst_output.upper()
    for level in ("HIGH", "MODERATE", "LOW"):
        if f"RISK CLASSIFICATION: {level}" in text:
            return level
    return "MODERATE"


def _extract_fraud_level(fraud_detector_output: str) -> str:
    text = fraud_detector_output.upper()
    for level in ("HIGH", "MEDIUM", "LOW", "NONE"):
        if f"FRAUD RISK LEVEL: {level}" in text:
            return level
    return "LOW"
