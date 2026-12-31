"""Structural metadata: where and when the token instance was found."""
import time

import config
from models import Instance
from state import OverallState


def extract_structural_meta(state: OverallState) -> dict:
    """Build the Instance for this token.

    source_type, source_location and filename come from the command line input;
    first_character_index comes from the payload's start_token_index for this token.
    """
    instance = Instance(
        source_type=state["source_type"],
        source_location=state["source_location"],
        filename=state["filename"],
        insert_date=int(time.time() * 1000),
        first_character_index=state["first_character_index"],
        authority=[state.get("authority") or config.DEFAULT_AUTHORITY],
        extraction_tools=[config.spacy_model_name()],
    )
    return {"structural_meta": instance}
