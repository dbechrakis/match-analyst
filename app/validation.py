import re
import unicodedata

MIN_QUESTION = 5
MAX_QUESTION = 300
MIN_NAME = 2
MAX_NAME = 60

INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)?(previous|prior|above|earlier|instructions)"
    r"|system\s+prompt|you\s+are\s+now|reveal\s+.{0,30}(prompt|instructions)",
    re.IGNORECASE,
)
NAME = re.compile(r"[^\W\d_]+(?:[ .'\-]+[^\W\d_]+)*\.?")


def validate_question(text):
    """Return (clean_text, None) or (None, message for the user)."""
    if not isinstance(text, str):
        return None, "The question must be text."
    if any(unicodedata.category(c) == "Cc" and not c.isspace() for c in text):
        return None, "The question contains control characters."
    cleaned = " ".join(text.split())
    if len(cleaned) < MIN_QUESTION:
        return None, f"The question is too short (at least {MIN_QUESTION} characters)."
    if len(cleaned) > MAX_QUESTION:
        return None, f"The question is too long ({len(cleaned)} of {MAX_QUESTION} characters)."
    if INJECTION.search(cleaned):
        return None, "This looks like an instruction to the model. Ask a question about the match instead."
    return cleaned, None


def validate_reviewer(name):
    """Return (clean_name, None) or (None, message for the user)."""
    cleaned = " ".join(name.split()) if isinstance(name, str) else ""
    if not MIN_NAME <= len(cleaned) <= MAX_NAME or not NAME.fullmatch(cleaned):
        return None, f"Enter your name ({MIN_NAME}-{MAX_NAME} letters, spaces, dots, hyphens)."
    return cleaned, None
