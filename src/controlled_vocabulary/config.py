"""Shared configuration for the controlled vocabulary builder."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("VOCAB_DATA_DIR", PACKAGE_DIR / "data"))
TEXT_SAMPLES_DIR = PACKAGE_DIR.parent / "entity_extraction" / "text_samples"

DEFAULT_AUTHORITY = "Sheldon Bish"

# Maximum number of times token_cleanup_agent may loop back to token_form_check.
MAX_TOKEN_CLEANUP_LOOPS = int(os.getenv("MAX_TOKEN_CLEANUP_LOOPS", "3"))

# kev returns the probability of a "yes" for noul questions; at/above this it is True.
KEV_NOUL_THRESHOLD = float(os.getenv("KEV_NOUL_THRESHOLD", "0.5"))

# Number of characters of surrounding text handed to the agents as context.
CONTEXT_WINDOW_CHARS = int(os.getenv("CONTEXT_WINDOW_CHARS", "200"))

# Upper bound on existing vocabulary labels shown to the alias-resolution agent.
MAX_ALIAS_CANDIDATES = int(os.getenv("MAX_ALIAS_CANDIDATES", "200"))


def spacy_model_name() -> str:
    """Name of the spaCy model (e.g. ``en_core_web_sm``) from the SPACY_MODEL env var.

    SPACY_MODEL may be a bare model name or a storage path such as
    ``/mnt/models/spacy/en_core_web_sm/1/`` whose last part is a version directory.
    """
    value = os.getenv("SPACY_MODEL", "")
    parts = [p for p in Path(value).parts if p not in ("/", "")]
    while parts and parts[-1].isdigit():
        parts.pop()
    return parts[-1] if parts else "en_core_web_sm"
