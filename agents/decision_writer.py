# agents/decision_writer.py — Agent 4: Senior Underwriting Officer

import os
from crewai import Agent, LLM
from config import (
    MODEL_NAME,
    WRITER_ROLE,
    WRITER_GOAL,
    WRITER_BACKSTORY,
)

_llm = LLM(
    model=MODEL_NAME,
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0.1,
)


def create_decision_writer() -> Agent:
    return Agent(
        role=WRITER_ROLE,
        goal=WRITER_GOAL,
        backstory=WRITER_BACKSTORY,
        llm=_llm,
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )
