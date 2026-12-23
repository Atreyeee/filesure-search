"""Company search: load the CSV, match names and numbers, apply filters."""

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz.distance import OSA

DATA_FILE = Path(__file__).parent / "data" / "companies.csv"

MAX_QUERY_LENGTH = 100
MIN_WORD_SCORE = 72  # out of 100; lower finds more typos but also more noise

# Words that say nothing about which company is meant.
IGNORED_WORDS = {"private", "pvt", "limited", "ltd", "company", "co", "the"}


def words(text):
    """'Girnar Infra (India) Pvt. Ltd' -> ['girnar', 'infra', 'india']"""
    text = unicodedata.normalize("NFKC", text).lower()
    found = re.findall(r"[a-z0-9]+", text)
    return [w for w in found if w not in IGNORED_WORDS]


def is_misspelt_legal_word(word):
    """True for typos such as 'limted' or 'pirvate'."""
    return len(word) >= 5 and any(
        similarity(word, legal) >= 70 for legal in ("private", "limited")
    )


def load_companies(path=DATA_FILE):
    with open(path, newline="", encoding="utf-8-sig") as f:
        companies = list(csv.DictReader(f))
    for c in companies:
        c["paid_up_capital_inr"] = int(c["paid_up_capital_inr"])
        c["name_words"] = words(c["name"])
        c["old_name_words"] = words(c["old_name"])
    return companies


def plain(text):
    """The full name in one standard form, so 'Pvt. Ltd' == 'Private Limited'."""
    text = unicodedata.normalize("NFKC", text).lower()
    short_forms = {"pvt": "private", "ltd": "limited"}
    return " ".join(short_forms.get(w, w) for w in re.findall(r"[a-z0-9]+", text))


def similarity(a, b):
    """0-100. A swapped pair of letters counts as one mistake."""
    return OSA.normalized_similarity(a, b) * 100


def word_score(typed, word):
    """How well one typed word matches one word of a company name."""
    if typed == word:
        return 100
    if len(typed) >= 2 and word.startswith(typed):
        return 92  # still typing the word
    if len(typed) >= 4 and typed in word:
        return 80  # the middle or end of a word: "field" in "lotusfield"
    if len(typed) <= 2:
        return 0  # too short to guess at spelling mistakes
    score = similarity(typed, word)
    if len(typed) >= 5 and len(word) > len(typed):
        # a mistake in a half-typed word
        score = max(score, similarity(typed, word[: len(typed)]) * 0.9)
    return score


def name_score(typed_words, name_words):
    """Score a whole name. Returns 0 if it does not match."""
    if not name_words:
        return 0

    unused = list(name_words)
    scores = []
    for typed in typed_words:
        best = max(unused, key=lambda w: word_score(typed, w), default=None)
        score = word_score(typed, best) if best else 0
        if score < MIN_WORD_SCORE:
            scores = []
            break
        scores.append(score)
        unused.remove(best)

    if scores:
        # Fewer left-over words means a closer match.
        return sum(scores) / len(scores) - len(unused)

    # Spaces in the wrong place: "blue peak" or "kaveriyatrading".
    typed = "".join(typed_words)
    name = "".join(name_words)
    if len(typed) < 6:
        return 0
    score = similarity(typed, name[: len(typed)])
    return score * 0.9 if score >= 80 else 0


def looks_like_number(query):
    compact = re.sub(r"[^a-z0-9]", "", query.lower())
    return sum(ch.isdigit() for ch in compact) >= 4


def compact_number(query):
    """'CIN: U63241 UP...' -> 'u63241up...'"""
    typed = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", query).lower())
    return typed.removeprefix("cin")


def number_score(query, number):
    typed = compact_number(query)
    number = number.lower()
    if typed == number:
        return 100
    if typed in number:
        return 95
    # Typos are only forgiven in a (nearly) complete 21-character number.
    if len(typed) >= 19:
        mistakes = OSA.distance(typed, number)
        if mistakes <= 2:
            return 90 - mistakes * 5
    return 0


@dataclass
class Match:
    company: dict
    score: float
    matched_on: str  # "all", "name", "old_name" or "number"


@dataclass
class SearchResult:
    # "ok", "too_short", "no_words" (only symbols) or "too_general" (only "Pvt Ltd")
    kind: str
    matches: list
    hidden_by_filters: int = 0


def find_matches(companies, query):
    """Match the text only; filters are applied afterwards."""
    if not query:
        return SearchResult("ok", [Match(c, 0, "all") for c in companies])

    if not re.search(r"[a-zA-Z0-9]", unicodedata.normalize("NFKC", query)):
        return SearchResult("no_words", [])

    if looks_like_number(query):
        matches = []
        for c in companies:
            score = number_score(query, c["company_number"])
            if score:
                matches.append(Match(c, score, "number"))
        return SearchResult("ok", matches)

    typed = [w for w in words(query) if not is_misspelt_legal_word(w)]
    if not typed:
        return SearchResult("too_general", [])
    if len("".join(typed)) < 2:
        return SearchResult("too_short", [])

    matches = []
    for c in companies:
        current = name_score(typed, c["name_words"])
        old = name_score(typed, c["old_name_words"])
        if current or old:
            # Exact full names go first: the current name, then an old one.
            if plain(query) == plain(c["name"]):
                current += 1
            elif plain(query) == plain(c["old_name"]):
                old += 0.5
            if current >= old:
                matches.append(Match(c, current, "name"))
            else:
                matches.append(Match(c, old, "old_name"))
    return SearchResult("ok", matches)


def search(companies, query="", state="", status=""):
    query = (query or "").strip()[:MAX_QUERY_LENGTH]
    result = find_matches(companies, query)

    kept = [
        m for m in result.matches
        if (not state or m.company["state"] == state)
        and (not status or m.company["status"] == status)
    ]
    result.hidden_by_filters = len(result.matches) - len(kept)

    # Best score first, then A-Z.
    kept.sort(key=lambda m: (-m.score, m.company["name"], m.company["company_number"]))
    result.matches = kept
    return result