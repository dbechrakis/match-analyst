import re
from dataclasses import dataclass, field

NUMBER = re.compile(r"\d+(?:\.\d+)?")
WORD = re.compile(r"[^\W\d_]+")
MIN_SURNAME_LENGTH = 4
# Concepts the dataset does not contain; the facts only have "pass share".
UNSUPPORTED_TERMS = ("possession",)
# "The data does not show which team had more possession" is the right answer to a question about it:
# the term is allowed in a sentence that says the data or facts do not show it, and nowhere else.
DATA_LACKS = re.compile(
    r"\b(?:data|facts)\b.*\b(?:does\s+not|doesn't|do\s+not|don't|cannot|can't|can\s+not)\s+"
    r"(?:show|contain|include|have|measure|record|determine|tell|give)\b",
    re.IGNORECASE,
)
# Roster surnames that are also ordinary English words. Capitalised at the start of a sentence
# ("Given that France...") they are words, not players; anywhere else they still count as names.
COMMON_WORD_SURNAMES = {"Given", "Grant", "Long", "Rose", "Young"}
SENTENCE_START = re.compile(r"(?:^|[.!?]\s+|\n\s*)([^\W\d_]+)")

# Numbers written as words. A word counts only before a counted noun ("two goals", "one shot")
# or as "twice"/"thrice", so ordinary prose ("no one", "the two teams") is left alone.
WORD_VALUES = {
    w: i for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
}
WORD_VALUES.update({"twice": 2, "thrice": 3})
COUNTED = r"(?:goals?|shots?|chances?|passes|attempts?|saves?)"
NUMBER_WORD = re.compile(
    r"\b(" + "|".join(w for w in WORD_VALUES if w not in ("twice", "thrice")) + r")\b"
    r"(?=\s+(?:[\w-]+\s+)?" + COUNTED + r"\b)"
    r"|\b(twice|thrice)\b",
    re.IGNORECASE,
)
# A clause is the unit for attribution: a number is attributed to the one team or player named in it.
# Sentence ends skip initials ("O. Giroud") and decimals ("1.53") because they need a space after the dot.
CLAUSE_SPLIT = re.compile(
    r"(?<!\b[A-Z])[.!?;:]\s+|,\s+|\s*\n\s*"
    r"|\s+(?:vs\.?|versus|compared (?:to|with)|than|while|whereas|but|and|against)\s+"
    # "637 to 243": a range between two numbers belongs to both sides
    r"|(?<=[\d%])\s+to\s+(?=\d)"
    # "Their xG of 3.35 outpaced Wales' 0.48": the verb separates the two sides
    r"|\s+(?:outpaced|outperformed|outshot|outscored|outnumbered|exceeded|surpassed|dwarfed|trailed|lagged)\s+",
    re.IGNORECASE,
)
# "more passes than Romania (501 vs 279)": a pair in brackets gives one number to each side in order,
# which a clause cannot see. The numbers are still checked against the facts, only not attributed.
BRACKET_PAIR = re.compile(
    r"\(\s*[\d.]+%?\s*(?:vs\.?|versus|to|and|-|–)\s*[\d.]+%?\s*\)", re.IGNORECASE
)
# "two chances rated at xG 0.22, both by Lallana": the facts list chances one per line and hold no count of
# them, so a count of chances cannot be attributed. It is still checked against the facts like any number.
CHANCE_COUNT = re.compile(
    r"\b(?:\d+|" + "|".join(w for w in WORD_VALUES if w not in ("twice", "thrice")) + r")"
    r"\s+(?:[\w-]+\s+)?chances?\b",
    re.IGNORECASE,
)
# A minus or plus the text writes itself, as in "an xG difference of -0.70". Only after a space, a bracket, "=" or ":", and not
# after a number, so a score ("2-1"), a range ("501 - 279") and a bullet at the start of a line are not signs.
SIGNED = re.compile(r"(?<=[ (=:])(?<![\d%] )([-+−])(\d+(?:\.\d+)?)")
# "Differences (France minus Romania): ...": the only fact line with signed numbers, seen from the first team
DIFFERENCES = re.compile(r"^Differences \(.+ minus (.+?)\): (.*)$", re.MULTILINE)
# "France had more passes (501 vs 279)": the first number is the named team's, whether it has more or fewer
COMPARED_PAIR = re.compile(r"\(\s*([\d.]*\d)%?\s*(?:vs\.?|versus|to|-|–)\s*([\d.]*\d)%?\s*\)", re.IGNORECASE)
COMPARATIVE = re.compile(r"\b(?:more|fewer|less|higher|lower|greater|better|worse)\b", re.IGNORECASE)
SENTENCE = re.compile(r"(?<!\b[A-Z])[.!?]\s+|\s*\n\s*")


@dataclass
class GroundingResult:
    bad_numbers: list = field(default_factory=list)
    bad_names: list = field(default_factory=list)
    bad_terms: list = field(default_factory=list)
    bad_attributions: list = field(default_factory=list)
    bad_teams: list = field(default_factory=list)

    @property
    def ok(self):
        return not (self.bad_numbers or self.bad_names or self.bad_terms or self.bad_attributions or self.bad_teams)

    def problems(self):
        """Short descriptions of every failure, for the user and for the retry prompt."""
        out = []
        if self.bad_numbers:
            out.append(f"numbers not in the facts: {', '.join(self.bad_numbers)}")
        if self.bad_names:
            out.append(f"players not in the facts: {', '.join(self.bad_names)}")
        if self.bad_terms:
            out.append(f"terms the data cannot support: {', '.join(self.bad_terms)}")
        if self.bad_attributions:
            out.append(f"numbers given to the wrong team or player: {', '.join(self.bad_attributions)}")
        if self.bad_teams:
            out.append(f"players given to the wrong team: {', '.join(self.bad_teams)}")
        return out


def _numbers(text, words=True):
    """(token, value, decimals) for every number in the text: digits, and number words if `words`."""
    out = []
    for token in NUMBER.findall(text):
        decimals = len(token.split(".")[1]) if "." in token else 0
        out.append((token, float(token), decimals))
    if words:
        for m in NUMBER_WORD.finditer(text):
            token = m.group(0)
            out.append((token, float(WORD_VALUES[token.lower()]), 0))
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


def _bad_signs(text, facts_text):
    """Signed numbers whose sign contradicts the facts, such as "-0.70" when the difference is +0.70.

    The facts give each difference from the first team's side. A sentence that names the second team may state it
    from that side, with the other sign, so there both signs pass. Directions in words ("fewer") are not checked."""
    lines = DIFFERENCES.search(facts_text)
    second, listed = (lines.group(1), lines.group(2)) if lines else ("", "")
    differences = [float(sign + number) for sign, number in re.findall(r"([-+])(\d+(?:\.\d+)?)", listed)]
    unsigned = {value for _, value, _ in _numbers(facts_text.replace(listed, "") if listed else facts_text, words=False)}
    bad = []
    for sentence in SENTENCE.split(text):
        for sign, number in SIGNED.findall(sentence or ""):
            token = ("+" if sign == "+" else "-") + number
            decimals = len(number.split(".")[1]) if "." in number else 0
            value = abs(float(number))
            wanted = [abs(d) for d in differences if (d > 0) == (sign == "+")]
            other = [abs(d) for d in differences if (d < 0) == (sign == "+")]
            if value == 0 or _is_grounded(value, decimals, wanted):
                continue
            if _is_grounded(value, decimals, other):
                if not (second and second in sentence):
                    bad.append(token)
            elif sign != "+" and _is_grounded(value, decimals, unsigned):
                bad.append(token)  # shots, passes and xG are never negative
    return bad


def surname(short_name):
    return short_name.split()[-1] if short_name.split() else ""


def roster_surnames(short_names):
    """Surnames of every player in the dataset, to catch mentions of players not in the facts."""
    return {s for s in (surname(n) for n in short_names) if len(s) >= MIN_SURNAME_LENGTH}


def _fact_entities(facts_text, team_names, roster):
    """Map each team and each player in the facts to the numbers on the fact lines that name them."""
    lines = facts_text.splitlines()
    fact_words = set(WORD.findall(facts_text))
    teams = {t for t in team_names if t and t in facts_text}
    # "Ireland" in "Northern Ireland" is part of a team name, even though a player has that surname
    team_words = {w for t in teams for w in WORD.findall(t)}
    players = {w for w in fact_words if w in roster and w not in team_words}

    def values(name, is_player):
        found = set()
        for line in lines:
            hit = name in set(WORD.findall(line)) if is_player else name in line
            if hit:
                found |= {v for _, v, _ in _numbers(line, words=False)}
        return found

    return (
        {t: values(t, False) for t in teams},
        {p: values(p, True) for p in players},
    )


def _bad_attributions(text, facts_text, team_names, roster):
    """In a clause that names exactly one player (or, with no player, exactly one team), every number
    must appear on a fact line of that player or team. Clauses with no name or several names are skipped,
    so the check can miss errors but should not flag correct text."""
    teams, players = _fact_entities(facts_text, team_names, roster)
    bad = []
    # "Evans and Ward had xG 0.27 and 0.02 respectively": pairs by position, which a clause cannot see
    sentences = [
        CHANCE_COUNT.sub("", BRACKET_PAIR.sub("", s))
        for s in SENTENCE.split(text) if "respectively" not in s.lower()
    ]
    for clause in (c for s in sentences for c in CLAUSE_SPLIT.split(s)):
        if not clause or not clause.strip():
            continue
        words = set(WORD.findall(clause))
        named_players = sorted(p for p in players if p in words)
        named_teams = [t for t in teams if t in clause]
        # "Gabriel Jesus" gives two roster words with the same fact lines: one player, not two
        if len({frozenset(players[p]) for p in named_players}) == 1:
            entity, allowed = " ".join(named_players), players[named_players[0]]
        elif not named_players and len(named_teams) == 1:
            entity, allowed = named_teams[0], teams[named_teams[0]]
        else:
            continue
        for token, value, decimals in _numbers(clause):
            if not _is_grounded(value, decimals, allowed):
                bad.append(f"{token} ({entity})")
    return bad


def _bad_pairs(text, facts_text, team_names, roster):
    """Pairs in brackets given the wrong way round, as in "Romania had more passes (501 vs 279)". Judged only when
    the words right before the pair compare something and name one team and no player."""
    teams, players = _fact_entities(facts_text, team_names, roster)
    bad = []
    for sentence in SENTENCE.split(text):
        for m in COMPARED_PAIR.finditer(sentence):
            clause = CLAUSE_SPLIT.split(sentence[:m.start()])[-1]
            named = [t for t in teams if t in clause]
            if len(named) != 1 or not COMPARATIVE.search(clause) or set(WORD.findall(clause)) & set(players):
                continue
            (first, value, decimals), (_, other, other_decimals) = _numbers(m.group(0), words=False)[:2]
            allowed = teams[named[0]]
            if not _is_grounded(value, decimals, allowed) and _is_grounded(other, other_decimals, allowed):
                bad.append(f"{first} ({named[0]})")
    return bad


def _bad_teams(text, facts_text, team_names, roster):
    """Players given to the other team, in the two forms that leave no doubt: "France's B. Stancu" and
    "Stancu (France)". The facts list each player next to his team."""
    teams, players = _fact_entities(facts_text, team_names, roster)
    own = {p: set() for p in players}
    for line in facts_text.splitlines():
        if line.startswith(("- ", "Best chance")):
            listed = [t for t in teams if t in line]
            for player in set(WORD.findall(line)) & set(players):
                own[player].update(listed)
    bad = []
    for team in sorted(teams):
        name = re.escape(team)
        after = re.findall(rf"\b{name}['’]s?\s+(?:[^\W\d_]\.\s*)*([^\W\d_]+)(?:[\s-]([^\W\d_]+))?", text)
        before = re.findall(rf"([^\W\d_]+)\s+\({name}\)", text)
        # "Spain's Álvaro Morata": the surname may follow a first name, but not an ordinary word
        found = [w if w in own else (n if w[0].isupper() else "") for w, n in after] + before
        bad += [f"{p} ({team})" for p in dict.fromkeys(found) if len(own.get(p, ())) == 1 and team not in own[p]]
    return bad


def check_grounding(text, facts_text, roster=(), team_names=()):
    """Every number (digits or a counted number word) must exist in the facts; numbers must belong to
    the team or player the sentence gives them to; no roster player may appear unless the facts name
    them, or be given to the other team; terms the data cannot support (possession) are flagged."""
    fact_values = {value for _, value, _ in _numbers(facts_text, words=False)}
    bad_numbers = [
        token for token, value, decimals in _numbers(text)
        if not _is_grounded(value, decimals, fact_values)
    ]
    bad_numbers += [token for token in _bad_signs(text, facts_text) if token not in bad_numbers]
    text_words = set(WORD.findall(text))
    starts = SENTENCE_START.findall(text)
    for word in COMMON_WORD_SURNAMES & set(starts):
        # a word, not a player, when every use of it is at the start of a sentence
        if len(re.findall(rf"\b{word}\b", text)) == starts.count(word):
            text_words.discard(word)
    fact_words = set(WORD.findall(facts_text))
    bad_names = sorted((text_words & set(roster)) - fact_words)
    lowered, facts_lowered = text.lower(), facts_text.lower()
    sentences_with = lambda term: [s for s in SENTENCE.split(text) if term in s.lower()]  # noqa: E731
    bad_terms = [
        t for t in UNSUPPORTED_TERMS
        if t in lowered and t not in facts_lowered and not all(DATA_LACKS.search(s) for s in sentences_with(t))
    ]
    # Attribution only for numbers that exist somewhere in the facts; the others are already bad_numbers.
    attributions = [
        a for a in dict.fromkeys(_bad_attributions(text, facts_text, team_names, roster)
                                 + _bad_pairs(text, facts_text, team_names, roster))
        if a.split(" (")[0] not in bad_numbers
    ]
    return GroundingResult(
        bad_numbers=bad_numbers, bad_names=bad_names, bad_terms=bad_terms, bad_attributions=attributions,
        bad_teams=_bad_teams(text, facts_text, team_names, roster),
    )
