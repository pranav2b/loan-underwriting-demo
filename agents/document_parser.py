# agents/document_parser.py — Agent 1: Loan Application Analyst

import os
from crewai import Agent, LLM
from config import (
    MODEL_NAME,
    PARSER_ROLE,
    PARSER_GOAL,
    PARSER_BACKSTORY,
)

_llm = LLM(
    model=MODEL_NAME,
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0.1,
)


def create_document_parser() -> Agent:
    return Agent(
        role=PARSER_ROLE,
        goal=PARSER_GOAL,
        backstory=PARSER_BACKSTORY,
        llm=_llm,
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )
