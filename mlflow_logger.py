# mlflow_logger.py — MLflow logging helpers for the loan underwriting demo

import os
import logging
import mlflow
import pandas as pd
from config import MLFLOW_EXPERIMENT_NAME, calculate_cost

logger = logging.getLogger(__name__)

mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))


def _get_or_create_experiment() -> str:
    try:
        experiment = mlflow.get_experiment_by_name(MLFLOW_EXPERIMENT_NAME)
        if experiment is None:
            return mlflow.create_experiment(MLFLOW_EXPERIMENT_NAME)
        return experiment.experiment_id
    except Exception as e:
        logger.error(f"Failed to get/create MLflow experiment: {e}")
        return None


def start_run(
    applicant_name: str,
    loan_amount: float,
    loan_purpose: str = "",
    credit_score: int = 0,
    employment_type: str = "",
) -> str | None:
    """Start an MLflow run and log input parameters. Returns run_id or None on error."""
    try:
        experiment_id = _get_or_create_experiment()
        run = mlflow.start_run(experiment_id=experiment_id, run_name=applicant_name)
        mlflow.log_param("applicant_name", applicant_name)
        mlflow.log_param("loan_amount", loan_amount)
        mlflow.log_param("loan_purpose", loan_purpose)
        mlflow.log_param("credit_score", credit_score)
        mlflow.log_param("employment_type", employment_type)
        mlflow.set_tag("demo", "loan-underwriting-v1")
        return run.info.run_id
    except Exception as e:
        logger.error(f"start_run failed: {e}")
        return None


def log_agent_result(
    run_id: str,
    agent_num: int,
    agent_name: str,
    input_tokens: int,
    output_tokens: int,
    time_seconds: float,
    output_text: str,
) -> None:
    """Log per-agent metrics under the active run."""
    try:
        with mlflow.start_run(run_id=run_id, nested=True):
            prefix = f"agent{agent_num}"
            mlflow.log_metric(f"{prefix}_input_tokens", input_tokens)
            mlflow.log_metric(f"{prefix}_output_tokens", output_tokens)
            mlflow.log_metric(f"{prefix}_cost_usd", calculate_cost(input_tokens, output_tokens))
            mlflow.log_metric(f"{prefix}_time_seconds", time_seconds)
            mlflow.set_tag(f"{prefix}_name", agent_name)
            mlflow.log_text(output_text, f"agent{agent_num}_{agent_name.lower().replace(' ', '_')}.txt")
    except Exception as e:
        logger.error(f"log_agent_result failed for agent {agent_num}: {e}")


def log_final_decision(
    run_id: str,
    decision: str,
    risk_score: float,
    risk_level: str,
    fraud_level: str,
    fraud_confidence: float,
    decision_confidence: float,
    total_input_tokens: int,
    total_output_tokens: int,
    total_time_seconds: float,
    agentops_url: str = "",
    audit_trail: dict = None,
) -> None:
    """Log final decision metrics and tags into the already-active MLflow run."""
    try:
        # The run was opened by start_run() and is still active — log directly,
        # no second start_run() call needed.
        mlflow.log_metric("total_tokens_input", total_input_tokens)
        mlflow.log_metric("total_tokens_output", total_output_tokens)
        mlflow.log_metric("total_cost_usd", calculate_cost(total_input_tokens, total_output_tokens))
        mlflow.log_metric("total_time_seconds", total_time_seconds)
        mlflow.log_metric("risk_score", risk_score)
        mlflow.log_metric("fraud_confidence", fraud_confidence)
        mlflow.log_metric("decision_confidence", decision_confidence)

        mlflow.set_tag("decision", decision)
        mlflow.set_tag("risk_level", risk_level)
        mlflow.set_tag("fraud_level", fraud_level)
        if agentops_url:
            mlflow.set_tag("agentops_session_url", agentops_url)

        if audit_trail:
            mlflow.log_dict(audit_trail, "audit_trail.json")
    except Exception as e:
        logger.error(f"log_final_decision failed: {e}")


def end_run(run_id: str) -> None:
    """End the MLflow run gracefully."""
    try:
        mlflow.end_run()
    except Exception as e:
        logger.error(f"end_run failed: {e}")


def get_all_runs() -> pd.DataFrame:
    """Return a DataFrame of all past runs from the experiment for the history table."""
    try:
        experiment_id = _get_or_create_experiment()
        if experiment_id is None:
            return pd.DataFrame()

        runs = mlflow.search_runs(
            experiment_ids=[experiment_id],
            order_by=["start_time DESC"],
            max_results=200,
        )
        if runs.empty:
            return runs

        # Flatten to the columns the UI cares about
        columns_map = {
            "params.applicant_name":   "Applicant",
            "params.loan_amount":      "Loan Amount",
            "params.loan_purpose":     "Purpose",
            "params.credit_score":     "Credit Score",
            "params.employment_type":  "Employment",
            "tags.decision":           "Decision",
            "tags.risk_level":         "Risk Level",
            "tags.fraud_level":        "Fraud Level",
            "metrics.total_cost_usd":  "Cost (USD)",
            "metrics.total_time_seconds": "Time (s)",
            "metrics.risk_score":      "Risk Score",
            "metrics.decision_confidence": "Confidence",
            "tags.agentops_session_url": "AgentOps URL",
            "start_time":              "Timestamp",
            "run_id":                  "Run ID",
        }
        available = {k: v for k, v in columns_map.items() if k in runs.columns}
        df = runs[list(available.keys())].rename(columns=available)
        return df
    except Exception as e:
        logger.error(f"get_all_runs failed: {e}")
        return pd.DataFrame()
