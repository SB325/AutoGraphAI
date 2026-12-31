"""Administrative metadata: concept name, governance tags and vocabulary id."""
import uuid

from clients import kev_client, llm_client
from models import Administrative
from state import OverallState

ADMIN_SYSTEM_PROMPT = (
    "You are a metadata librarian building a controlled vocabulary. "
    "Respond with a single JSON object and nothing else."
)
ADMIN_USER_PROMPT = (
    "Token: {token}\n"
    "Context: {context}\n\n"
    "Return JSON with two keys:\n"
    "\"name\": the name of the concept that the token represents (the token itself if appropriate),\n"
    "\"access_tags\": a list of short governance labels (strings) useful for access control or "
    "search, or [] if none apply."
)


def _as_str_list(value) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    return []


def extract_administrative_meta(state: OverallState) -> dict:
    """Ask an agent for the concept name and access tags. The next node, add_pii, adjudicates PII."""
    token = state["token"]
    result = llm_client.run_agent_json(
        system_prompt=ADMIN_SYSTEM_PROMPT,
        user_prompt=ADMIN_USER_PROMPT.format(token=token, context=state.get("context", "")),
        session_prefix="admin_meta",
        max_tokens=1000,
    )
    if not isinstance(result, dict):
        result = {}
    admin = Administrative(
        name=str(result.get("name") or token).strip() or token,
        access_tags=_as_str_list(result.get("access_tags")),
        vocabulary_id=str(uuid.uuid4()),
    )
    return {"administrative_meta": admin}


def add_pii(state: OverallState) -> dict:
    """Tag the concept PII when kev judges the token to be personally identifiable information."""
    token = state["token"]
    admin = state["administrative_meta"]
    is_pii = kev_client.ask_bool(
        f"The token \n {token}\n is a noun extracted from a document.",
        f"Is {token} Personally identifiable information (email, address, name, other personal identifier)?",
    )
    if is_pii:
        admin = admin.model_copy(update={"access_tags": ["PII"]})
    return {"administrative_meta": admin}
