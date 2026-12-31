"""JSON persistence for vocabulary entries and concept metadata."""
import json
from pathlib import Path

import config
from models import ConceptMetadata, VocabEntry


def _norm(value: str) -> str:
    return " ".join(value.casefold().split())


class VocabStore:
    """Stores one JSON file per concept: ``vocabulary/<id>.json`` and ``metadata/<id>.json``."""

    def __init__(self, data_dir: Path | None = None):
        root = Path(data_dir) if data_dir else config.DATA_DIR
        self.vocab_dir = root / "vocabulary"
        self.metadata_dir = root / "metadata"
        self.vocab_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_dir.mkdir(parents=True, exist_ok=True)

    def entries(self) -> list[VocabEntry]:
        return [
            VocabEntry.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted(self.vocab_dir.glob("*.json"))
        ]

    def labels(self) -> list[str]:
        return [entry.standardized_label for entry in self.entries()]

    def find_entry(self, token: str) -> VocabEntry | None:
        """Entry whose standardized label or alias equals ``token`` (case/whitespace-insensitive)."""
        needle = _norm(token)
        for entry in self.entries():
            if needle == _norm(entry.standardized_label) or needle in {_norm(a) for a in entry.aliases}:
                return entry
        return None

    def save_entry(self, entry: VocabEntry) -> None:
        path = self.vocab_dir / f"{entry.vocabulary_id}.json"
        path.write_text(json.dumps(entry.model_dump(mode="json"), indent=2), encoding="utf-8")

    def load_metadata(self, vocabulary_id: str) -> ConceptMetadata | None:
        path = self.metadata_dir / f"{vocabulary_id}.json"
        if not path.exists():
            return None
        return ConceptMetadata.model_validate_json(path.read_text(encoding="utf-8"))

    def save_metadata(self, metadata: ConceptMetadata) -> None:
        path = self.metadata_dir / f"{metadata.administrative.vocabulary_id}.json"
        path.write_text(json.dumps(metadata.model_dump(mode="json"), indent=2), encoding="utf-8")


def get_store() -> VocabStore:
    return VocabStore()
