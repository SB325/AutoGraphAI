import json

import pytest
from pydantic import ValidationError

import config
from models import ConceptMetadata, Administrative, Descriptive, Instance, Structural, TokenPayload, VocabEntry
from store import VocabStore


def _payload(**overrides):
    base = {
        "text": "Harrison Ford acts.",
        "ranges": [{"start": 0, "length": 14}, {"start": 15, "length": 4}],
        "pos": ["PROPN", "VERB"],
        "tag": ["NNP", "VBZ"],
        "start_token_index": [0, 15],
    }
    base.update(overrides)
    return base


def test_payload_valid():
    assert len(TokenPayload.model_validate(_payload()).ranges) == 2


def test_payload_rejects_misaligned_lists():
    with pytest.raises(ValidationError):
        TokenPayload.model_validate(_payload(start_token_index=[0]))


def test_payload_requires_start_token_index():
    data = _payload()
    del data["start_token_index"]
    with pytest.raises(ValidationError):
        TokenPayload.model_validate(data)


def test_spacy_model_name_from_storage_path(monkeypatch):
    monkeypatch.setenv("SPACY_MODEL", "/mnt/models/spacy/en_core_web_sm/1/")
    assert config.spacy_model_name() == "en_core_web_sm"
    monkeypatch.setenv("SPACY_MODEL", "en_core_web_sm")
    assert config.spacy_model_name() == "en_core_web_sm"


def _instance(index=0):
    return Instance(source_type="TXT", source_location="/x", filename="a.txt", insert_date=1,
                    first_character_index=index, authority=["me"], extraction_tools=["en_core_web_sm"])


def test_store_roundtrip_and_lookup(data_dir):
    store = VocabStore()
    entry = VocabEntry(vocabulary_id="id-1", standardized_label="Duke's Mayonnaise Company LLC",
                       aliases=["Duke's", "DMC"])
    store.save_entry(entry)
    assert store.find_entry("  duke's ").vocabulary_id == "id-1"
    assert store.find_entry("dmc").vocabulary_id == "id-1"
    assert store.find_entry("unknown") is None

    meta = ConceptMetadata(
        administrative=Administrative(name="Duke's", access_tags=[], vocabulary_id="id-1"),
        structural=Structural(instances=[_instance(5)]),
        descriptive=[Descriptive(concept_type="COMPANY")],
    )
    store.save_metadata(meta)
    loaded = store.load_metadata("id-1")
    assert loaded == meta
    assert loaded.has_instance(_instance(5)) and not loaded.has_instance(_instance(6))
    assert json.loads((data_dir / "metadata" / "id-1.json").read_text())["administrative"]["name"] == "Duke's"
