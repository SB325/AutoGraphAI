"""Client for the Agentic_Baseline ``POST /run`` endpoint, reached through the LiteLLM reverse proxy."""
import os
import uuid
from typing import Any

import requests
from json_repair import repair_json

import config  # noqa: F401  (loads .env)
from clients._retry import http_retry

REQUEST_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))


def run_url() -> str:
    """LiteLLM proxy ``/run`` URL built from LITELLM_PROXY_DNS and LITELLM_PORT (LLM_RUN_URL overrides)."""
    override = os.getenv("LLM_RUN_URL")
    if override:
        return override
    dns = os.getenv("LITELLM_PROXY_DNS", "http://litellm").rstrip("/")
    port = os.getenv("LITELLM_PORT", "4000")
    return f"{dns}:{port}/run"


@http_retry()
def _post(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def run_agent(
    system_prompt: str,
    user_prompt: str,
    session_prefix: str,
    max_tokens: int = 1000,
) -> str:
    """Send a prompt to the agent and return its text output."""
    short_uuid = uuid.uuid4().hex[:6]
    payload = {
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "session_id": f"{session_prefix}-{short_uuid}",
        "provider": "local",
        "max_tokens": max_tokens,
    }
    body = _post(run_url(), payload)
    if "output" not in body:
        raise ValueError(f"/run response has no 'output' key: {body!r}")
    return str(body["output"]).strip()


def run_agent_json(
    system_prompt: str,
    user_prompt: str,
    session_prefix: str,
    max_tokens: int = 1000,
) -> Any:
    """Like run_agent, but parses the output as JSON, repairing minor formatting errors."""
    text = run_agent(system_prompt, user_prompt, session_prefix, max_tokens)
    return repair_json(text, return_objects=True)
