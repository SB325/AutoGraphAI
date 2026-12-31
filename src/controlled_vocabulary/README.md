# Controlled Vocabulary Builder

Turns the tokens extracted by `entity_extraction/token_extraction.py` into controlled
vocabulary entries (`schemas/vocabulary/vocab_metadata.json`) and metadata objects
(`schemas/metadata/metadata.json`). Output is stored as one JSON file per concept in
`data/vocabulary/<vocabulary_id>.json` and `data/metadata/<vocabulary_id>.json`.

## Usage

```bash
cd apps/AutoGraphAI/src
# Single step: vocab_builder calls token_extraction.analyze_tokens(<file>), validates the
# returned payload (TokenPayload) and builds the vocabulary (one line of JSON per processed token)
../.venv/bin/python controlled_vocabulary/vocab_builder.py -f long_story_short_wiki.txt --source-type TXT

# Optional: supply a pre-built payload instead (validated by load_payload)
../.venv/bin/python entity_extraction/token_extraction.py -t entity_extraction/text_samples/long_story_short_wiki.txt -o /tmp/payload.json
../.venv/bin/python controlled_vocabulary/vocab_builder.py -p /tmp/payload.json -f long_story_short_wiki.txt
```

`analyze_tokens(text_source)` accepts a file path or raw text and returns the payload
(`text`, `ranges`, `pos`, `tag`, `start_token_index`) directly.

Options: `--source-location`, `--authority`, `--pos` (default `PROPN NOUN`; pass no values for all
tokens) and `--limit`. `--filename` is looked up in `entity_extraction/text_samples/` when it is not a path.

## Graph

```
START -> token_form_check <-> token_cleanup_agent   (loop capped by MAX_TOKEN_CLEANUP_LOOPS)
      -> [parallel] extract_structural_meta
                    extract_administrative_meta -> add_pii
                    extract_descriptive_meta
      -> existing_concept_check -> END
```

`existing_concept_check` joins the branches, then: does nothing for a known label/alias already
recorded at the same location, appends an Instance for a known label/alias at a new location or for
an alias of an existing label, and creates a new vocabulary entry for an unknown token.

## Modules

| Path | Purpose |
|---|---|
| `vocab_builder.py` | graph definition and CLI |
| `models.py`, `state.py` | pydantic models for the schemas, LangGraph state |
| `nodes/` | one module per node group |
| `clients/llm_client.py` | `POST {LITELLM_PROXY_DNS}:{LITELLM_PORT}/run` (LiteLLM proxies Agentic_Baseline's `/run`) with backoff retries |
| `clients/kev_client.py` | `QuestionSpec` and `evaluate` copied from Agentic_Baseline, calling kev `POST /v1/systemone` over HTTP |
| `store.py` | JSON persistence |
| `docs/vocab_builder_prompt.py.txt` | the original prompt/sketch this was built from |

## Environment variables

`LITELLM_PROXY_DNS`, `LITELLM_PORT`, `LLM_RUN_URL` (full override), `KEV_BASE_URL` (else
`KEV_CONTAINER_NAME`/`KEV_PORT`), `KEV_MODEL` (default `kev-0.8b`), `KEV_NOUL_THRESHOLD` (default 0.5),
`MAX_TOKEN_CLEANUP_LOOPS` (default 3), `SPACY_MODEL`, `VOCAB_DATA_DIR`.

kev returns the probability of "yes" for noul questions; it is treated as True at or above the threshold.

## Tests

```bash
cd apps/AutoGraphAI/src/controlled_vocabulary && ../../.venv/bin/python -m pytest tests -q
```

The LLM and kev services are mocked.
