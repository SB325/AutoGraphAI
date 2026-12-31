############ Controlled Vocabulary Builder ################
# Builds controlled vocabulary entries (schemas/vocabulary) and their
# metadata objects (schemas/metadata) for tokens extracted from a text.
#
# Input: the payload produced by entity_extraction/token_extraction.py,
#   {"text", "ranges", "pos", "tag", "start_token_index"}
#   where ranges, pos, tag and start_token_index hold one value per token.
#
# Flow:
#   START -> token_form_check <-> token_cleanup_agent (bounded loop)
#         -> [parallel] extract_structural_meta
#                       extract_administrative_meta -> add_pii
#                       extract_descriptive_meta
#         -> existing_concept_check -> END
###########################################################
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "entity_extraction"))

from langgraph.graph import END, START, StateGraph

import config
from models import TokenPayload
from nodes.administrative import add_pii, extract_administrative_meta
from nodes.concept_check import existing_concept_check
from nodes.descriptive import extract_descriptive_meta
from nodes.structural import extract_structural_meta
from nodes.token_cleanup import token_cleanup_agent, token_form_check
from token_extraction import analyze_tokens
from state import InputState, OutputState, OverallState

# Parts of speech worth adding to a controlled vocabulary by default.
DEFAULT_POS = ("PROPN", "NOUN")


def build_graph():
    builder = StateGraph(OverallState, input_schema=InputState, output_schema=OutputState)

    builder.add_node("token_form_check", token_form_check)
    builder.add_node("token_cleanup_agent", token_cleanup_agent)
    builder.add_node("extract_structural_meta", extract_structural_meta)
    builder.add_node("extract_administrative_meta", extract_administrative_meta)
    builder.add_node("add_pii", add_pii)
    builder.add_node("extract_descriptive_meta", extract_descriptive_meta)
    builder.add_node("existing_concept_check", existing_concept_check)

    builder.add_edge(START, "token_form_check")
    # token_form_check / token_cleanup_agent route with Command(goto=...).
    builder.add_edge("extract_administrative_meta", "add_pii")
    # Wait for all three parallel branches before reconciling with the vocabulary.
    builder.add_edge(
        ["extract_structural_meta", "add_pii", "extract_descriptive_meta"],
        "existing_concept_check",
    )
    builder.add_edge("existing_concept_check", END)
    return builder.compile()


def load_payload(path: str) -> TokenPayload:
    return TokenPayload.model_validate_json(Path(path).read_text(encoding="utf-8"))


def iter_token_inputs(
    payload: TokenPayload,
    source_type: str,
    source_location: str,
    filename: str,
    authority: str,
    pos_filter: tuple[str, ...] | None,
):
    """Yield one graph input per token in the payload, in document order."""
    window = config.CONTEXT_WINDOW_CHARS
    for i, rng in enumerate(payload.ranges):
        if pos_filter and payload.pos[i] not in pos_filter:
            continue
        token = payload.text[rng.start : rng.start + rng.length]
        if not token.strip():
            continue
        first_character_index = payload.start_token_index[i]
        yield {
            "token": token,
            "context": payload.text[
                max(0, first_character_index - window) : first_character_index + len(token) + window
            ],
            "first_character_index": first_character_index,
            "pos": payload.pos[i],
            "tag": payload.tag[i],
            "source_type": source_type,
            "source_location": source_location,
            "filename": filename,
            "authority": authority,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a controlled vocabulary from extracted tokens.")
    parser.add_argument("-p", "--payload", required=False,
                        help="JSON file with text, ranges, pos, tag and start_token_index "
                             "(the token_extraction.py payload).")
    parser.add_argument("-f", "--filename", required=False,
                        help=f"Source text file name, looked up in {config.TEXT_SAMPLES_DIR} when not a path.")
    parser.add_argument("--source-type", default="TXT", help="Type/format of the data source (default: TXT).")
    parser.add_argument("--source-location", default=None,
                        help="Directory or url of the source document (default: the file's directory).")
    parser.add_argument("--authority", default=config.DEFAULT_AUTHORITY,
                        help="Individual or entity responsible for the extraction.")
    parser.add_argument("--pos", nargs="*", default=list(DEFAULT_POS),
                        help="Parts of speech to process (default: PROPN NOUN). Pass no values for all tokens.")
    parser.add_argument("--limit", type=int, default=None, help="Process at most this many tokens.")
    args = parser.parse_args(argv)

    if args.payload:
        payload = load_payload(args.payload)
        file_path = Path(args.filename or args.payload)
    else:
        if not args.filename:
            print("either --payload or --filename is required", file=sys.stderr)
            return 2
        file_path = Path(args.filename)
        if not file_path.exists():
            file_path = config.TEXT_SAMPLES_DIR / args.filename
        payload = analyze_tokens(str(file_path), verbose=False)
        # Validate the object returned from token_extraction before running the graph.
        payload = TokenPayload.model_validate(payload)

    graph = build_graph()

    processed = 0
    for graph_input in iter_token_inputs(
        payload,
        source_type=args.source_type,
        source_location=args.source_location or str(file_path.resolve().parent),
        filename=file_path.name,
        authority=args.authority,
        pos_filter=tuple(args.pos) or None,
    ):
        if args.limit is not None and processed >= args.limit:
            break
        result = graph.invoke(graph_input, {"recursion_limit": 25})
        entry = result["controlled_vocab_object"]
        print(json.dumps({
            "token": graph_input["token"],
            "first_character_index": graph_input["first_character_index"],
            "vocabulary_id": entry.vocabulary_id,
            "standardized_label": entry.standardized_label,
            "access_tags": result["metadata_object"].administrative.access_tags,
        }))
        processed += 1

    print(f"Processed {processed} tokens.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

