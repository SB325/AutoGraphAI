import pytest

import config
from store import VocabStore
from vocab_builder import build_graph


def _input(token="Harrison Ford", index=10, **overrides):
    data = {
        "token": token,
        "context": f"... {token} ...",
        "first_character_index": index,
        "pos": "PROPN",
        "tag": "NNP",
        "source_type": "TXT",
        "source_location": "/samples",
        "filename": "story.txt",
        "authority": "Sheldon Bish",
    }
    data.update(overrides)
    return data


def _script(fake, pii=False, well_formed=True, label="Harrison Ford", alias_of=None):
    fake.kev_answers = {
        "well formed": well_formed,
        "Personally identifiable": pii,
    }
    fake.llm_json = {
        "admin_meta": {"name": label, "access_tags": ["actor"]},
        "descriptive_meta": {"concept_type": "person"},
        "concept_check": {"alias_of": alias_of, "standardized_label": label,
                          "definition": "An American actor."},
    }


def test_new_concept_creates_vocab_and_metadata(data_dir, fake_services):
    _script(fake_services, pii=True)
    result = build_graph().invoke(_input())

    entry = result["controlled_vocab_object"]
    meta = result["metadata_object"]
    assert entry.standardized_label == "Harrison Ford"
    assert entry.definition == "An American actor."
    assert meta.administrative.vocabulary_id == entry.vocabulary_id
    assert meta.administrative.access_tags == ["PII"]          # PII replaces the agent's tags
    assert meta.descriptive[0].concept_type == "PERSON"
    [instance] = meta.structural.instances
    assert instance.first_character_index == 10
    assert instance.authority == ["Sheldon Bish"]
    assert instance.source_type == "TXT" and instance.filename == "story.txt"
    assert instance.insert_date > 1_600_000_000_000          # unixtime in ms
    assert VocabStore().find_entry("Harrison Ford").vocabulary_id == entry.vocabulary_id
    assert VocabStore().load_metadata(entry.vocabulary_id) == meta


def test_known_concept_same_location_changes_nothing(data_dir, fake_services):
    _script(fake_services)
    graph = build_graph()
    first = graph.invoke(_input())
    calls_after_first = len(fake_services.llm_calls)
    second = graph.invoke(_input())

    assert second["controlled_vocab_object"].vocabulary_id == first["controlled_vocab_object"].vocabulary_id
    assert len(second["metadata_object"].structural.instances) == 1
    assert len(VocabStore().entries()) == 1
    # No concept_check agent call was needed for an exact label match.
    assert not any(p == "concept_check" for p, _ in fake_services.llm_calls[calls_after_first:])


def test_known_concept_new_location_appends_instance(data_dir, fake_services):
    _script(fake_services)
    graph = build_graph()
    graph.invoke(_input(index=10))
    result = graph.invoke(_input(index=250))
    assert [i.first_character_index for i in result["metadata_object"].structural.instances] == [10, 250]
    assert len(VocabStore().entries()) == 1


def test_alias_is_attached_to_existing_label(data_dir, fake_services):
    _script(fake_services)
    graph = build_graph()
    graph.invoke(_input())
    _script(fake_services, label="Harrison Ford", alias_of="Harrison Ford")
    result = graph.invoke(_input(token="Indy actor", index=99))

    entry = result["controlled_vocab_object"]
    assert entry.standardized_label == "Harrison Ford"
    assert "Indy actor" in entry.aliases
    assert [i.first_character_index for i in result["metadata_object"].structural.instances] == [10, 99]
    assert len(VocabStore().entries()) == 1


def test_cleanup_loop_fixes_token_then_proceeds(data_dir, fake_services):
    _script(fake_services)
    fake_services.llm_text = {"token_cleanup": "Harrison Ford"}
    checks = {"n": 0}

    def well_formed(text):
        checks["n"] += 1
        return checks["n"] > 1       # ill formed on the first check only

    fake_services.kev_answers["well formed"] = well_formed
    result = build_graph().invoke(_input(token="Harrison Ford)[21]"))

    cleanup_calls = [c for c in fake_services.llm_calls if c[0] == "token_cleanup"]
    assert len(cleanup_calls) == 1
    assert "Harrison Ford)[21]" in cleanup_calls[0][1]
    assert result["controlled_vocab_object"].standardized_label == "Harrison Ford"


def test_cleanup_loop_is_bounded(data_dir, fake_services):
    _script(fake_services, well_formed=False)
    fake_services.llm_text = {"token_cleanup": "still bad"}
    build_graph().invoke(_input(token="b@d"))
    cleanup_calls = [c for c in fake_services.llm_calls if c[0] == "token_cleanup"]
    assert len(cleanup_calls) == config.MAX_TOKEN_CLEANUP_LOOPS
