import json
from unittest.mock import patch

from models import TokenPayload
from store import VocabStore
from vocab_builder import iter_token_inputs, main


def test_iter_token_inputs_uses_start_token_index():
    payload = TokenPayload.model_validate({
        "text": "Today Harrison Ford acts in Chicago.",
        "ranges": [{"start": 0, "length": 5}, {"start": 6, "length": 13}, {"start": 20, "length": 4},
                   {"start": 25, "length": 2}, {"start": 28, "length": 7}],
        "pos": ["NOUN", "PROPN", "VERB", "ADP", "PROPN"],
        "tag": ["NN", "NNP", "VBZ", "IN", "NNP"],
        "start_token_index": [0, 6, 20, 25, 28],
    })
    items = list(iter_token_inputs(payload, "TXT", "/s", "f.txt", "me", ("PROPN",)))
    assert [(i["token"], i["first_character_index"], i["pos"], i["tag"]) for i in items] == [
        ("Harrison Ford", 6, "PROPN", "NNP"),
        ("Chicago", 28, "PROPN", "NNP"),
    ]
    assert len(list(iter_token_inputs(payload, "TXT", "/s", "f.txt", "me", None))) == 5


def test_cli_end_to_end_with_payload(data_dir, fake_services, tmp_path, capsys):
    fake_services.kev_answers = {"well formed": True, "Personally identifiable": False}
    fake_services.llm_json = {
        "admin_meta": {"name": "Harrison Ford", "access_tags": []},
        "descriptive_meta": {"concept_type": "person"},
        "concept_check": {"alias_of": None, "standardized_label": "Harrison Ford", "definition": "Actor."},
    }
    payload_file = tmp_path / "payload.json"
    payload_file.write_text(json.dumps({
        "text": "Harrison Ford acts.",
        "ranges": [{"start": 0, "length": 13}, {"start": 14, "length": 4}],
        "pos": ["PROPN", "VERB"], "tag": ["NNP", "VBZ"], "start_token_index": [0, 14],
    }))
    assert main(["-p", str(payload_file), "-f", "story.txt", "--source-type", "PDF"]) == 0
    [line] = capsys.readouterr().out.strip().splitlines()
    out = json.loads(line)
    assert out["token"] == "Harrison Ford" and out["first_character_index"] == 0
    meta = VocabStore().load_metadata(out["vocabulary_id"])
    assert meta.structural.instances[0].source_type == "PDF"
    assert meta.structural.instances[0].filename == "story.txt"


def test_cli_end_to_end_analyze_tokens(data_dir, fake_services, tmp_path, capsys):
    """--filename without --payload runs analyze_tokens directly and validates its output."""
    fake_services.kev_answers = {"well formed": True, "Personally identifiable": False}
    fake_services.llm_json = {
        "admin_meta": {"name": "Harrison Ford", "access_tags": []},
        "descriptive_meta": {"concept_type": "person"},
        "concept_check": {"alias_of": None, "standardized_label": "Harrison Ford", "definition": "Actor."},
    }
    sample = tmp_path / "story.txt"
    sample.write_text("Harrison Ford acts.", encoding="utf-8")
    expected_payload = {
        "text": "Harrison Ford acts.",
        "ranges": [{"start": 0, "length": 13}, {"start": 14, "length": 4}],
        "pos": ["PROPN", "VERB"], "tag": ["NNP", "VBZ"], "start_token_index": [0, 14],
    }

    with patch("vocab_builder.analyze_tokens", return_value=expected_payload) as mock_analyze:
        assert main(["-f", str(sample), "--source-type", "PDF"]) == 0
        mock_analyze.assert_called_once_with(str(sample), verbose=False)

    [line] = capsys.readouterr().out.strip().splitlines()
    out = json.loads(line)
    assert out["token"] == "Harrison Ford" and out["first_character_index"] == 0
    meta = VocabStore().load_metadata(out["vocabulary_id"])
    assert meta.structural.instances[0].source_type == "PDF"
    assert meta.structural.instances[0].filename == "story.txt"
