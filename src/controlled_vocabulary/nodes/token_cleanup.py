"""Token quality gate: kev checks the token form and an agent cleans it up (bounded loop)."""
from typing import Literal

from langgraph.types import Command

import config
from clients import kev_client, llm_client
from state import OverallState

CLEANUP_SYSTEM_PROMPT = "You are a spell checker."
CLEANUP_USER_PROMPT = (
    "If the token {token} has odd characters or severe mispelling, fix it and return only "
    "the fixed token. Ex: \"Harrison Ford)[21]\" should be \"Harrison Ford\""
)


def token_cleanup_agent(state: OverallState) -> Command[Literal["token_form_check"]]:
    """Ask the agent for a cleaned token, then loop back to token_form_check."""
    cleaned = llm_client.run_agent(
        system_prompt=CLEANUP_SYSTEM_PROMPT,
        user_prompt=CLEANUP_USER_PROMPT.format(token=state["token"]),
        session_prefix="token_cleanup",
        max_tokens=1000,
    )
    return Command(
        update={
            "token": cleaned or state["token"],
            "token_format_check_counter": state.get("token_format_check_counter", 0) + 1,
        },
        goto="token_form_check",
    )


def token_form_check(
    state: OverallState,
) -> Command[Literal[
    "token_cleanup_agent",
    "extract_structural_meta",
    "extract_administrative_meta",
    "extract_descriptive_meta",
]]:
    """Route to cleanup when the token is ill formed (bounded), else fan out to the extractors."""
    token = state["token"]
    kev_state = f"The token \n {token}\n is a noun that may or may not be ill formed."
    is_well_formed = kev_client.ask_bool(
        kev_state, "Is the structure of this token string well formed?"
    )
    attempts = state.get("token_format_check_counter", 0)
    if not is_well_formed and attempts < config.MAX_TOKEN_CLEANUP_LOOPS:
        return Command(goto="token_cleanup_agent")

    # Branch to all three so they run in parallel.
    return Command(
        goto=[
            "extract_structural_meta",
            "extract_administrative_meta",
            "extract_descriptive_meta",
        ]
    )
