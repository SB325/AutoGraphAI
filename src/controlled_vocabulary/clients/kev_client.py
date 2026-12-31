"""HTTP client for the kev decision service (``POST /v1/systemone``).

``QuestionSpec`` and ``EvaluationInput`` are copied from
Agentic_Baseline/src/agent/layers/evaluation/evaluation_manager.py. The typesafe_sdk
dependency is replaced by direct HTTP calls that use the same wire format.
"""
import os
import subprocess
from typing import Any, Literal

import requests
from pydantic import BaseModel

import config
from clients._retry import http_retry

SYSTEM_ONE_PATH = "/v1/systemone"
REQUEST_TIMEOUT_SECONDS = float(os.getenv("KEV_TIMEOUT_SECONDS", "30"))


class QuestionSpec(BaseModel):
    """One evaluation question expressed as plain data."""
    type: Literal["noul", "choice", "score"] = "noul"
    text: str
    options: list[str] | None = None   # used for choice options / score criteria


class EvaluationInput(BaseModel):
    state: str
    questions: dict[str, QuestionSpec]  # question_name -> spec


def resolve_base_url() -> str:
    """KEV_BASE_URL if set, else the kev container's docker IP, else its container DNS name."""
    explicit = os.getenv("KEV_BASE_URL")
    if explicit:
        return explicit.rstrip("/")
    container = os.getenv("KEV_CONTAINER_NAME", "kev-serve")
    port = os.getenv("KEV_PORT", "8009")
    try:
        ip = subprocess.run(
            ["docker", "inspect", "-f",
             "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", container],
            capture_output=True, text=True, check=True, timeout=5,
        ).stdout.strip()
        if ip:
            return f"http://{ip}:{port}"
    except Exception:
        pass
    return f"http://{container}:{port}"


def _to_wire_question(spec: QuestionSpec) -> dict[str, Any]:
    question: dict[str, Any] = {"type": spec.type, "instructions": spec.text}
    if spec.type == "choice":
        question["criteria"] = {opt: opt for opt in (spec.options or [])}
    elif spec.type == "score":
        question["criteria"] = list(spec.options or [])
    return question


class KevClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
    ):
        self.base_url = (base_url or resolve_base_url()).rstrip("/")
        self.api_key = api_key or os.getenv("KEV_API_KEY", "local")
        self.model = model or os.getenv("KEV_MODEL", "kev-0.8b")

    @http_retry()
    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        response = requests.post(
            f"{self.base_url}{SYSTEM_ONE_PATH}",
            json=body,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()

    def evaluate(self, state: str, questions: dict[str, QuestionSpec]) -> dict[str, Any]:
        """Ask kev the questions about ``state``.

        Returns a flat dict keyed by question name: a float probability of "yes" for
        noul questions, the chosen option for choice questions and an int for score questions.
        """
        EvaluationInput(state=state, questions=questions)  # validate input shape
        body = {
            "state": state,
            "model": self.model,
            "questions": {name: _to_wire_question(spec) for name, spec in questions.items()},
        }
        answers = self._post(body).get("answers", {})
        return {name: answer[answer["type"]] for name, answer in answers.items()}

    def ask_bool(self, state: str, text: str, threshold: float | None = None) -> bool:
        """Ask a single yes/no (noul) question; True when P(yes) >= threshold."""
        threshold = config.KEV_NOUL_THRESHOLD if threshold is None else threshold
        result = self.evaluate(state, {"q": QuestionSpec(type="noul", text=text)})
        return float(result["q"]) >= threshold


_client: KevClient | None = None


def get_kev_client() -> KevClient:
    global _client
    if _client is None:
        _client = KevClient()
    return _client


def ask_bool(state: str, text: str, threshold: float | None = None) -> bool:
    return get_kev_client().ask_bool(state, text, threshold)
