import sys
from pathlib import Path

import pytest

PACKAGE_DIR = Path(__file__).resolve().parents[1]
if str(PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(PACKAGE_DIR))

import config  # noqa: E402


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """Isolated vocabulary/metadata storage."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


class FakeServices:
    """Scripted replacements for the LLM /run endpoint and kev."""

    def __init__(self):
        self.kev_answers = {}      # substring of question text -> bool
        self.llm_json = {}         # session prefix -> dict
        self.llm_text = {}         # session prefix -> str
        self.llm_calls = []        # (prefix, user_prompt)

    def ask_bool(self, state, text, threshold=None):
        for needle, answer in self.kev_answers.items():
            if needle in text:
                return answer(text) if callable(answer) else answer
        raise AssertionError(f"Unscripted kev question: {text}")

    def run_agent(self, system_prompt, user_prompt, session_prefix, max_tokens=1000):
        self.llm_calls.append((session_prefix, user_prompt))
        return self.llm_text[session_prefix]

    def run_agent_json(self, system_prompt, user_prompt, session_prefix, max_tokens=1000):
        self.llm_calls.append((session_prefix, user_prompt))
        return self.llm_json[session_prefix]


@pytest.fixture
def fake_services(monkeypatch):
    from clients import kev_client, llm_client

    fake = FakeServices()
    monkeypatch.setattr(kev_client, "ask_bool", fake.ask_bool)
    monkeypatch.setattr(llm_client, "run_agent", fake.run_agent)
    monkeypatch.setattr(llm_client, "run_agent_json", fake.run_agent_json)
    return fake
