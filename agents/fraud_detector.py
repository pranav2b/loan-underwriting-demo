# agents/fraud_detector.py — Agent 3: Fraud Prevention Specialist

import os
from crewai import Agent, LLM
from config import (
    MODEL_NAME,
    DETECTOR_ROLE,
    DETECTOR_GOAL,
    DETECTOR_BACKSTORY,
)

_llm = LLM(
    model=MODEL_NAME,
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0.1,
)


def create_fraud_detector() -> Agent:
    return Agent(
        role=DETECTOR_ROLE,
        goal=DETECTOR_GOAL,
        backstory=DETECTOR_BACKSTORY,
        llm=_llm,
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )
