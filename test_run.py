# test_run.py — Quick smoke test for the underwriting pipeline
import os
from dotenv import load_dotenv
load_dotenv()

# AgentOps init before importing crew
try:
    import agentops
    key = os.getenv("AGENTOPS_API_KEY")
    if key:
        agentops.init(key)
except Exception as e:
    print(f"AgentOps init skipped: {e}")

from crew.underwriting_crew import run_underwriting

TEST_APPLICATION = {
    "applicant_name":           "Test Applicant",
    "age":                      34,
    "employment_type":          "Salaried",
    "monthly_income":           85000.0,
    "years_at_job":             6.0,
    "credit_score":             710,
    "existing_emi":             12000.0,
    "existing_loans":           1,
    "defaults_in_last_3_years": False,
    "loan_amount":              500000.0,
    "loan_purpose":             "Home Renovation",
    "tenure_months":            36,
}

def on_agent_done(task_output):
    agent_name = getattr(task_output, "agent", "unknown")
    output_len = len(getattr(task_output, "raw", "") or "")
    print(f"  [callback] agent={agent_name!r}  output_chars={output_len}")

print("Starting underwriting pipeline...\n")
result = run_underwriting(TEST_APPLICATION, on_agent_complete=on_agent_done)

print("\n========== RESULT SUMMARY ==========")
print(f"Decision:           {result['decision'].get('decision', 'N/A')}")
print(f"Total cost:         ${result['total_cost']:.6f}")
print(f"Total time:         {result['total_time']:.1f}s")
print(f"MLflow run ID:      {result.get('mlflow_run_id', 'N/A')}")
print(f"Error:              {result.get('error', False)}")
audit = result.get("audit_trail", {})
print(f"Total input tokens: {audit.get('total_input_tokens', 'N/A')}")
print(f"Total output tokens:{audit.get('total_output_tokens', 'N/A')}")
print(f"Total cost (audit): ${audit.get('total_cost_usd', 0):.6f}")
print("=====================================")
