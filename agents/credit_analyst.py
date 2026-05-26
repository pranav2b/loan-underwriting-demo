# agents/credit_analyst.py — Agent 2: Credit Risk Specialist

import os
from crewai import Agent, LLM
from config import (
    MODEL_NAME,
    ANALYST_ROLE,
    ANALYST_GOAL,
    ANALYST_BACKSTORY,
)

_llm = LLM(
    model=MODEL_NAME,
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0.1,
)


def create_credit_analyst() -> Agent:
    return Agent(
        role=ANALYST_ROLE,
        goal=ANALYST_GOAL,
        backstory=ANALYST_BACKSTORY,
        llm=_llm,
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )
