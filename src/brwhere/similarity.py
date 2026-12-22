"""How alike two street names or two neighbourhoods are, from 0 to 100."""

from __future__ import annotations

from collections.abc import Sequence

from rapidfuzz import fuzz, process

from brwhere.words import PLACE_TYPES, STREET_TYPES, name_tokens

_SHORTLIST = 60
_DIFFERENT_CODE = 12.0  # "RUA A 51" and "RUA A 52": numbers and single letters are the name
_DIFFERENT_TYPE = 3.0

_LINKS = frozenset(["DE", "DA", "DO", "DAS", "DOS", "E"])
_GENERIC = _LINKS | frozenset(
    [
        "PRINCIPAL",
        "PROJETADA",
        "PROJETADO",
        "CENTRAL",
        "GERAL",
        "VICINAL",
        "RURAL",
        "MUNICIPAL",
        "ESTADUAL",
        "FEDERAL",
        "RUA",
        "SEM",
        "NOME",
        "DENOMINACAO",
    ]
)
_BEFORE_NAMES = STREET_TYPES | PLACE_TYPES | _LINKS | {"PARA", "O", "A"}


class StreetName:
    """A street name prepared for many comparisons."""

    __slots__ = ("codes", "joined", "text", "type")

    def __init__(self, name: str) -> None:
        words = name.split()
        tokens = name_tokens(words[1:] if words and words[0] in STREET_TYPES else words) or name_tokens(words)
        self.type = words[0] if words else ""
        self.text = " ".join(tokens)
        self.joined = "".join(tokens)
        self.codes = {t for t in tokens if t.isdigit() or (len(t) == 1 and t not in "EO")}


def street_similarity(a: StreetName, b: StreetName) -> float:
    score = 0.5 * fuzz.token_sort_ratio(a.text, b.text)
    score += 0.3 * fuzz.token_set_ratio(a.text, b.text)
    score += 0.2 * fuzz.ratio(a.joined, b.joined)
    score -= _DIFFERENT_CODE * min(2, len(a.codes ^ b.codes))
    return score - (_DIFFERENT_TYPE if a.type != b.type else 0.0)


def shortlist(wanted: StreetName, texts: Sequence[str]) -> set[int]:
    """Positions of the names worth comparing in full; quick even with 60,000 streets."""
    best: set[int] = set()
    for scorer in (fuzz.token_sort_ratio, fuzz.token_set_ratio):
        found = process.extract(wanted.text, texts, scorer=scorer, processor=None, limit=_SHORTLIST)
        best.update(position for _, _, position in found)
    return best


def without_type(name: str) -> str:
    """The name itself: "SANTA CLARA" for "POVOADO DE SANTA CLARA" and for "ESTRADA PARA SANTA CLARA"."""
    words = name.split()
    while len(words) > 1 and words[0] in _BEFORE_NAMES:
        words = words[1:]
    return " ".join(words)


def is_generic(name: StreetName) -> bool:
    """Names that many places repeat, such as "RUA PRINCIPAL", "RUA PROJETADA" or "RUA 3"."""
    return all(t in _GENERIC or t.isdigit() or len(t) <= 2 for t in name.text.split())


def _bare(name: str) -> str:
    words = [w for w in name.split() if w not in PLACE_TYPES and w not in {"ZONA", "RURAL", "URBANA"}]
    return "CENTRO" if words == ["CENTRAL"] else " ".join(words) or name


def neighbourhood_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    a, b = _bare(a), _bare(b)
    return max(fuzz.ratio(a, b), 0.9 * fuzz.token_set_ratio(a, b))
