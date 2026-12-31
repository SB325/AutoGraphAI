"""Pydantic models for schemas/vocabulary/vocab_metadata.json and schemas/metadata/metadata.json."""
from pydantic import BaseModel, Field, model_validator


class VocabEntry(BaseModel):
    """schemas/vocabulary/vocab_metadata.json. ``vocabulary_id`` links entries to metadata objects."""
    vocabulary_id: str
    standardized_label: str
    definition: str = ""
    aliases: list[str] = Field(default_factory=list)
    related_concepts: list[str] = Field(default_factory=list)


class Instance(BaseModel):
    source_type: str
    source_location: str
    filename: str
    insert_date: int                      # unixtime, ms
    first_character_index: int
    authority: list[str]
    extraction_tools: list[str]

    def key(self) -> tuple[str, str, int]:
        return (self.source_location, self.filename, self.first_character_index)


class Administrative(BaseModel):
    name: str
    access_tags: list[str] = Field(default_factory=list)
    vocabulary_id: str


class Structural(BaseModel):
    instances: list[Instance] = Field(default_factory=list)


class Descriptive(BaseModel):
    concept_type: str


class ConceptMetadata(BaseModel):
    """schemas/metadata/metadata.json (Concept)."""
    administrative: Administrative
    structural: Structural
    descriptive: list[Descriptive] = Field(default_factory=list)

    def has_instance(self, instance: Instance) -> bool:
        return any(i.key() == instance.key() for i in self.structural.instances)


class TokenRange(BaseModel):
    start: int
    length: int


class TokenPayload(BaseModel):
    """Output of entity_extraction/token_extraction.py, plus ``start_token_index`` (tok.idx per token).

    ``ranges``, ``pos``, ``tag`` and ``start_token_index`` hold one value per token.
    """
    text: str
    ranges: list[TokenRange]
    pos: list[str]
    tag: list[str]
    start_token_index: list[int]

    @model_validator(mode="after")
    def _lists_aligned(self):
        sizes = {
            "ranges": len(self.ranges),
            "pos": len(self.pos),
            "tag": len(self.tag),
            "start_token_index": len(self.start_token_index),
        }
        if len(set(sizes.values())) != 1:
            raise ValueError(f"Per-token lists must have equal length, got {sizes}")
        return self
