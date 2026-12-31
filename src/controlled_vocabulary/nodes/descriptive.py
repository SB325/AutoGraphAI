"""Descriptive metadata: the category (concept type) of the token."""
from clients import llm_client
from models import Descriptive
from state import OverallState

DESCRIPTIVE_SYSTEM_PROMPT = (
    "You classify nouns extracted from documents. Respond with a single JSON object and nothing else."
)
DESCRIPTIVE_USER_PROMPT = (
    "Token: {token}\n"
    "Part of speech: {pos}\n"
    "Tag: {tag}\n"
    "Context: {context}\n\n"
    "Return JSON {{\"concept_type\": \"<CATEGORY>\"}} where CATEGORY is a short upper-case label "
    "such as PERSON, CITY, CURRENCY, COMPANY, PRODUCT, DATE, EVENT or OTHER."
)


def extract_descriptive_meta(state: OverallState) -> dict:
    """Ask an agent for the concept type, falling back to the spaCy POS tag."""
    fallback = state.get("pos") or "UNKNOWN"
    result = llm_client.run_agent_json(
        system_prompt=DESCRIPTIVE_SYSTEM_PROMPT,
        user_prompt=DESCRIPTIVE_USER_PROMPT.format(
            token=state["token"],
            pos=state.get("pos", ""),
            tag=state.get("tag", ""),
            context=state.get("context", ""),
        ),
        session_prefix="descriptive_meta",
        max_tokens=500,
    )
    concept_type = result.get("concept_type") if isinstance(result, dict) else None
    return {"descriptive_meta": Descriptive(concept_type=str(concept_type or fallback).strip().upper())}
