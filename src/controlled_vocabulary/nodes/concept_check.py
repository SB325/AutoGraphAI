"""Join the parallel metadata branches and reconcile the token with the controlled vocabulary."""
import json

import config
from clients import llm_client
from models import ConceptMetadata, Descriptive, VocabEntry
from state import OverallState
from store import get_store

CONCEPT_SYSTEM_PROMPT = (
    "You maintain a controlled vocabulary of concepts. Respond with a single JSON object and nothing else."
)
CONCEPT_USER_PROMPT = (
    "Token: {token}\n"
    "Concept name: {name}\n"
    "Context: {context}\n\n"
    "Existing standardized labels:\n{labels}\n\n"
    "Return JSON with keys:\n"
    "\"alias_of\": the exact existing standardized label that this token is an alias, acronym, "
    "abbreviation or lemma of, or null if it is a new concept,\n"
    "\"standardized_label\": formal label of the concept without acronyms or abbreviations,\n"
    "\"definition\": one sentence giving the formal, specific meaning of the concept."
)


def _resolve_concept(state: OverallState, labels: list[str], name: str) -> dict:
    result = llm_client.run_agent_json(
        system_prompt=CONCEPT_SYSTEM_PROMPT,
        user_prompt=CONCEPT_USER_PROMPT.format(
            token=state["token"],
            name=name,
            context=state.get("context", ""),
            labels=json.dumps(labels[: config.MAX_ALIAS_CANDIDATES]),
        ),
        session_prefix="concept_check",
        max_tokens=1000,
    )
    return result if isinstance(result, dict) else {}


def existing_concept_check(state: OverallState) -> dict:
    """Assemble the metadata object and update the vocabulary.

    * Token is an existing label/alias already recorded at this text location: do nothing.
    * Token is an existing label/alias (or an alias of one) at a new location: append an Instance.
    * Token is unknown: create an Instance and a new standardized label in the vocabulary.
    """
    store = get_store()
    token = state["token"]
    instance = state["structural_meta"]
    admin = state["administrative_meta"]
    descriptive = state.get("descriptive_meta") or Descriptive(concept_type="UNKNOWN")

    entry = store.find_entry(token)
    if entry is None:
        resolved = _resolve_concept(state, store.labels(), admin.name)
        alias_of = resolved.get("alias_of")
        entry = store.find_entry(alias_of) if isinstance(alias_of, str) and alias_of else None
        if entry is not None:
            # Alias of an existing standardized label.
            if token not in entry.aliases:
                entry = entry.model_copy(update={"aliases": [*entry.aliases, token]})
                store.save_entry(entry)
        else:
            label = str(resolved.get("standardized_label") or admin.name or token).strip()
            entry = VocabEntry(
                vocabulary_id=admin.vocabulary_id,
                standardized_label=label,
                definition=str(resolved.get("definition") or "").strip(),
                aliases=[token] if token != label else [],
            )
            store.save_entry(entry)

    metadata = store.load_metadata(entry.vocabulary_id)
    if metadata is None:
        metadata = ConceptMetadata(
            administrative=admin.model_copy(update={"vocabulary_id": entry.vocabulary_id}),
            structural={"instances": []},
            descriptive=[descriptive],
        )
    if not metadata.has_instance(instance):
        metadata.structural.instances.append(instance)
        if descriptive not in metadata.descriptive:
            metadata.descriptive.append(descriptive)
        if "PII" in admin.access_tags and "PII" not in metadata.administrative.access_tags:
            metadata.administrative.access_tags = ["PII"]
        store.save_metadata(metadata)

    return {"controlled_vocab_object": entry, "metadata_object": metadata}
