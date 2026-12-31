"""LangGraph state schemas for the controlled vocabulary builder."""
from typing import Optional

from typing_extensions import NotRequired, TypedDict

from models import Administrative, ConceptMetadata, Descriptive, Instance, VocabEntry


class InputState(TypedDict):
    token: str
    context: str
    first_character_index: int
    pos: NotRequired[str]
    tag: NotRequired[str]
    source_type: str
    source_location: str
    filename: str
    authority: NotRequired[str]


class OutputState(TypedDict):
    controlled_vocab_object: VocabEntry
    metadata_object: ConceptMetadata


class OverallState(InputState):
    token_format_check_counter: int
    # Each parallel branch writes its own key so concurrent updates never collide;
    # assemble_metadata merges them into metadata_object.
    structural_meta: Optional[Instance]
    administrative_meta: Optional[Administrative]
    descriptive_meta: Optional[Descriptive]
    metadata_object: Optional[ConceptMetadata]
    controlled_vocab_object: Optional[VocabEntry]
