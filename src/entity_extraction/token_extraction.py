import spacy
from spacy.matcher import Matcher
from dotenv import load_dotenv
from entities_to_ui import display_text_annotations
import os
import argparse
import json

load_dotenv()
spacy_model = os.getenv("SPACY_MODEL")

# tags:
# $        -> symbol, currency
# ''       -> closing quotation mark
# ,        -> punctuation mark, comma
# -LRB-    -> left round bracket
# -RRB-    -> right round bracket
# .        -> punctuation mark, sentence closer
# :        -> punctuation mark, colon or ellipsis
# ADD      -> email
# AFX      -> affix
# CC       -> conjunction, coordinating
# CD       -> cardinal number
# DT       -> determiner
# EX       -> existential there
# FW       -> foreign word
# HYPH     -> punctuation mark, hyphen
# IN       -> conjunction, subordinating or preposition
# JJ       -> adjective (English), other noun-modifier (Chinese)
# JJR      -> adjective, comparative
# JJS      -> adjective, superlative
# LS       -> list item marker
# MD       -> verb, modal auxiliary
# NFP      -> superfluous punctuation
# NN       -> noun, singular or mass
# NNP      -> noun, proper singular
# NNPS     -> noun, proper plural
# NNS      -> noun, plural
# PDT      -> predeterminer
# POS      -> possessive ending
# PRP      -> pronoun, personal
# PRP$     -> pronoun, possessive
# RB       -> adverb
# RBR      -> adverb, comparative
# RBS      -> adverb, superlative
# RP       -> adverb, particle
# SYM      -> symbol
# TO       -> infinitival "to"
# UH       -> interjection
# VB       -> verb, base form
# VBD      -> verb, past tense
# VBG      -> verb, gerund or present participle
# VBN      -> verb, past participle
# VBP      -> verb, non-3rd person singular present
# VBZ      -> verb, 3rd person singular present
# WDT      -> wh-determiner
# WP       -> wh-pronoun, personal
# WP$      -> wh-pronoun, possessive
# WRB      -> wh-adverb
# XX       -> unknown
# _SP      -> whitespace
# ``       -> opening quotation mark

# pos_labels = {
#     "PERSON": "People, including fictional characters.",
#     "NORP": "Nationalities, or religious or political groups.",
#     "FAC": "Buildings, airports, highways, bridges, and other infrastructure.",
#     "ORG": "Companies, agencies, institutions, and organizations.",
#     "GPE": "Geo-political entities, such as countries, cities, and states.",
#     "LOC": "Non-GPE locations, mountain ranges, or bodies of water.",
#     "PRODUCT": "Objects, vehicles, foods, etc. (does not include services).",
#     "EVENT": "Named hurricanes, battles, wars, or sports events.",
#     "WORK_OF_ART": "Titles of books, songs, movies, or academic papers.",
#     "LAW": "Named documents made into laws or legal regulations.",
#     "LANGUAGE": "Any named, distinct language.",
#     "DATE": "Absolute or relative dates or specific calendar periods.",
#     "TIME": "Times of day smaller than 24 hours.",
#     "PERCENT": "Percentage values (includes \"%\" and textual values).",
#     "MONEY": "Monetary values, including their specific currency units.",
#     "QUANTITY": "Physical measurements, such as weight, area, or distance.",
#     "ORDINAL": "Sequential numbers like “first”, “second”, or “3rd”.",
#     "CARDINAL": "Numerals, digits, or amounts that do not fit into other types.",
# }

def analyze_tokens(text_source: str, verbose: bool = False):
    """Tokenizes a text source and returns the controlled-vocabulary payload object.

    ``text_source`` may be a path to a text file (read here) or the raw text string.
    The returned payload validates against controlled_vocabulary.models.TokenPayload:
    it carries ``text`` plus per-token ``ranges``, ``pos``, ``tag`` and ``start_token_index``.
    """
    if os.path.isfile(text_source):
        with open(text_source, "r", encoding="utf-8") as file:
            text = file.read()
    else:
        text = text_source

    if verbose:
        print(text)

    # Load the English NLP model
    try:
        nlp = spacy.load(spacy_model)
    except OSError:
        raise OSError("Please install the spaCy model using: python -m spacy download en_core_web_sm")

    # Process the text
    doc = nlp(text)
    matcher = Matcher(nlp.vocab)
    matcher.add("PROPER_NAME", [[{"POS": "PROPN", "OP": "+"}]])
    spans = spacy.util.filter_spans([doc[start:end] for _, start, end in matcher(doc)])

    # Merge multi-token proper-name spans into single tokens
    with doc.retokenize() as retokenizer:
        for span in spans:
            if len(span) > 1:
                retokenizer.merge(span, attrs={"POS": "PROPN", "TAG": "NNP"})

    if verbose:
        [(print((tok.text, tok.pos_, tok.tag_))) for tok in doc]

    ranges = [{"start": tok.idx, "length": len(tok.text)} for tok in doc]
    pos = [tok.pos_ for tok in doc]
    tag = [tok.tag_ for tok in doc]
    start_token_index = [tok.idx for tok in doc]

    return {
        "text": text,
        "ranges": ranges,
        "pos": pos,
        "tag": tag,
        "start_token_index": start_token_index,
    }


# --- Example Usage ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-t", "--text_sample", required=True, help="Sample Text for Entity extraction.")
    parser.add_argument("-v", "--verbose", action='store_true', help="Print label outputs.", default=False)
    parser.add_argument("-o", "--output", required=False, help="Write the payload as JSON to this file (input for vocab_builder.py).")

    args = parser.parse_args()

    payload = analyze_tokens(args.text_sample, verbose=args.verbose)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as out_file:
            json.dump(payload, out_file)

    print(len(payload["ranges"]))
    display_text_annotations(payload)
