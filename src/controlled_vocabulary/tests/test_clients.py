import pytest
import requests

from clients import kev_client, llm_client
from clients.kev_client import KevClient, QuestionSpec


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(response=self)


def test_run_url_from_litellm_env(monkeypatch):
    monkeypatch.delenv("LLM_RUN_URL", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_DNS", "http://litellm/")
    monkeypatch.setenv("LITELLM_PORT", "4000")
    assert llm_client.run_url() == "http://litellm:4000/run"


def test_run_agent_payload_and_output(monkeypatch):
    sent = {}

    def fake_post(url, json, timeout):
        sent.update(url=url, json=json)
        return FakeResponse(body={"output": " Harrison Ford \n"})

    monkeypatch.setattr(requests, "post", fake_post)
    out = llm_client.run_agent("sys", "usr", "token_cleanup", max_tokens=1000)
    assert out == "Harrison Ford"
    assert sent["json"]["provider"] == "local"
    assert sent["json"]["max_tokens"] == 1000
    assert sent["json"]["system_prompt"] == "sys"
    assert sent["json"]["session_id"].startswith("token_cleanup-")
    assert len(sent["json"]["session_id"].split("-", 1)[1]) == 6
    assert sent["url"].endswith("/run")


def test_run_agent_retries_server_errors(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = []

    def fake_post(url, json, timeout):
        calls.append(1)
        if len(calls) < 3:
            return FakeResponse(status=503)
        return FakeResponse(body={"output": "ok"})

    monkeypatch.setattr(requests, "post", fake_post)
    assert llm_client.run_agent("s", "u", "p") == "ok"
    assert len(calls) == 3


def test_run_agent_does_not_retry_client_errors(monkeypatch):
    calls = []

    def fake_post(url, json, timeout):
        calls.append(1)
        return FakeResponse(status=400)

    monkeypatch.setattr(requests, "post", fake_post)
    with pytest.raises(requests.exceptions.HTTPError):
        llm_client.run_agent("s", "u", "p")
    assert len(calls) == 1


def test_kev_wire_format_and_flattening(monkeypatch):
    sent = {}

    def fake_post(url, json, headers, timeout):
        sent.update(url=url, json=json, headers=headers)
        return FakeResponse(body={
            "model": "kev-0.8b",
            "answers": {
                "pii": {"type": "noul", "noul": 0.93},
                "queue": {"type": "choice", "choice": "secops", "confidence": 0.8},
                "severity": {"type": "score", "score": 2},
            },
        })

    monkeypatch.setattr(requests, "post", fake_post)
    client = KevClient(base_url="http://kev:8009/", api_key="local", model="kev-0.8b")
    result = client.evaluate("state text", {
        "pii": QuestionSpec(type="noul", text="Is it PII?"),
        "queue": QuestionSpec(type="choice", text="Queue?", options=["support", "secops"]),
        "severity": QuestionSpec(type="score", text="How severe?", options=["low", "mid", "high"]),
    })
    assert result == {"pii": 0.93, "queue": "secops", "severity": 2}
    assert sent["url"] == "http://kev:8009/v1/systemone"
    assert sent["headers"]["Authorization"] == "Bearer local"
    body = sent["json"]
    assert body["state"] == "state text" and body["model"] == "kev-0.8b"
    assert body["questions"]["pii"] == {"type": "noul", "instructions": "Is it PII?"}
    assert body["questions"]["queue"]["criteria"] == {"support": "support", "secops": "secops"}
    assert body["questions"]["severity"]["criteria"] == ["low", "mid", "high"]


@pytest.mark.parametrize("probability,expected", [(0.9, True), (0.5, True), (0.2, False)])
def test_kev_ask_bool_threshold(monkeypatch, probability, expected):
    monkeypatch.setattr(
        requests, "post",
        lambda url, json, headers, timeout: FakeResponse(
            body={"answers": {"q": {"type": "noul", "noul": probability}}}),
    )
    client = KevClient(base_url="http://kev:8009")
    assert client.ask_bool("state", "question?") is expected


def test_resolve_base_url_prefers_env(monkeypatch):
    monkeypatch.setenv("KEV_BASE_URL", "http://example:1/")
    assert kev_client.resolve_base_url() == "http://example:1"
