import re
from dataclasses import dataclass, field

NUMBER = re.compile(r"\d+(?:\.\d+)?")
WORD = re.compile(r"[^\W\d_]+")
MIN_SURNAME_LENGTH = 4
# Concepts the dataset does not contain; the facts only have "pass share".
UNSUPPORTED_TERMS = ("possession",)


@dataclass
class GroundingResult:
    bad_numbers: list = field(default_factory=list)
    bad_names: list = field(default_factory=list)
    bad_terms: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.bad_numbers and not self.bad_names and not self.bad_terms


def _numbers(text):
    out = []
    for token in NUMBER.findall(text):
        decimals = len(token.split(".")[1]) if "." in token else 0
        out.append((token, float(token), decimals))
    return out


def _is_grounded(value, decimals, fact_values):
    for fact in fact_values:
        if decimals == 0:
            if value == fact:
                return True
        elif abs(round(fact, decimals) - value) < 1e-9:
            # decimals >= 1: a rounded fact is fine (1.5 for 1.53), a whole number is not
            return True
    return False


def surname(short_name):
    return short_name.split()[-1] if short_name.split() else ""


def roster_surnames(short_names):
    """Surnames of every player in the dataset, to catch mentions of players not in the facts."""
    return {s for s in (surname(n) for n in short_names) if len(s) >= MIN_SURNAME_LENGTH}


def check_grounding(text, facts_text, roster=()):
    """Every number must exist in the facts; no roster player may appear unless the facts name them;
    terms the data cannot support (possession) are flagged."""
    fact_values = {value for _, value, _ in _numbers(facts_text)}
    bad_numbers = [
        token for token, value, decimals in _numbers(text)
        if not _is_grounded(value, decimals, fact_values)
    ]
    text_words = set(WORD.findall(text))
    fact_words = set(WORD.findall(facts_text))
    bad_names = sorted((text_words & set(roster)) - fact_words)
    lowered, facts_lowered = text.lower(), facts_text.lower()
    bad_terms = [t for t in UNSUPPORTED_TERMS if t in lowered and t not in facts_lowered]
    return GroundingResult(bad_numbers=bad_numbers, bad_names=bad_names, bad_terms=bad_terms)
