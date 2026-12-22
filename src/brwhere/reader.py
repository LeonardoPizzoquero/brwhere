"""Read one line of free text into the parts of an address. No register is needed for this."""

from __future__ import annotations

import re
from dataclasses import dataclass

from brwhere.cities import City, city_at_end
from brwhere.words import PLACE_TYPES, STREET_TYPES, address_words, split_words

_CEP = re.compile(r"(?:\bCEP\b\s*:?\s*)?\b(\d{2})\.?(\d{3})\s?-?\s?(\d{3})\b", re.IGNORECASE)
_PART = re.compile(r"[,;()|\n]|\s-\s|\s[\u2013\u2014]\s")

UNITS = frozenset(
    "QUADRA QD LOTE LT BLOCO BL ANEXO CASA APTO APT AP APARTAMENTO SALA SL LOJA LJ ANDAR CS KM".split()
)
ALONE = frozenset("FUNDOS FDOS FDS FRENTE TERREO ALTOS SOBRADO SUBSOLO".split())
NUMBER_MARKS = frozenset("SN S N NO NR NUM NUMERO".split())
LANDMARKS = frozenset(
    "PROXIMO PROXIMA PROX PERTO ESQUINA ESQ ENTRE DEFRONTE LADO REFERENCIA REF ZONA".split()
)
FILLERS = frozenset("RURAL URBANA CEP".split())


@dataclass(frozen=True)
class Address:
    """Parts of an address as they were written, in capitals without accents."""

    street: str
    number: int | None
    complement: str
    neighbourhoods: tuple[str, ...]
    cep: str
    cities: tuple[City, ...]


def _ends_street(words: list[str], i: int) -> bool:
    """Is the word at i the first one after the street's name?"""
    if i < 2:
        return False
    word = words[i]
    if word in UNITS | NUMBER_MARKS | LANDMARKS | ALONE | PLACE_TYPES:
        return True
    if not word.isdigit() or words[i + 1 : i + 2] == ["DE"]:
        return False
    # "RUA X 162" ends in the house number, but in "RUA A 51" and "RODOVIA BR 101" the number is the name.
    return i > 2 or len(words[1]) > 2


def _split_street(words: list[str]) -> tuple[list[str], list[str]]:
    end = next((i for i in range(len(words)) if _ends_street(words, i)), len(words))
    street = words[:end]
    if len(street) > 2 and street[0] in STREET_TYPES and street[1] in STREET_TYPES:
        street = street[1:]  # "RUA ALAMEDA DAS FLORES"
    return street, words[end:]


@dataclass
class _Details:
    number: int | None
    complement: list[str]
    neighbourhoods: list[str]

    def add(self, words: list[str]) -> None:
        """Take the number, the complement and the neighbourhood from the words after the street."""
        place: list[str] = []
        i = 0
        while i < len(words):
            word = words[i]
            following = words[i + 1] if i + 1 < len(words) else ""
            if word in LANDMARKS:
                break
            if word in UNITS and (any(c.isdigit() for c in following) or len(following) == 1):
                size = 1
                if following.isalpha() and any(c.isdigit() for c in "".join(words[i + 2 : i + 3])):
                    size = 2  # "QUADRA F-26A"
                self.complement.append(" ".join(words[i : i + 1 + size]))
                i += size
            elif word in ALONE:
                self.complement.append(word)
            elif word.isdigit() and not place:
                if self.number is None and len(word) <= 6:
                    self.number = int(word)
            elif word not in NUMBER_MARKS | UNITS | FILLERS:
                place.append(word)
            i += 1
        if len(place) > 1 and place[0] == "BAIRRO":
            place = place[1:]
        if place:
            self.neighbourhoods.append(" ".join(place))


def read(text: str) -> Address:
    """Read "r. das flores 25 ap 12, cambuí, campinas - sp" into its parts."""
    found = _CEP.search(text)
    cep = "".join(found.groups()) if found else ""
    if found:
        text = f"{text[: found.start()]} {text[found.end() :]}".strip(" ,;-\u2013\u2014")
    city = city_at_end(text)
    parts = [part for part in _PART.split(city.rest) if split_words(part)]
    words = address_words(parts[0]) if parts else []
    if len(parts) > 1 and len(words) == 1 and words[0] in STREET_TYPES:
        parts[:2] = [f"{parts[0]} {parts[1]}"]  # "AV, PAULO BARRETO"
        words = address_words(parts[0])
    street, after = _split_street(words)
    details = _Details(None, [], [])
    for rest in [after, *map(address_words, parts[1:])]:
        details.add(rest)
    return Address(
        street=" ".join(street),
        number=details.number,
        complement=", ".join(details.complement),
        neighbourhoods=tuple(details.neighbourhoods),
        cep=cep,
        cities=city.cities,
    )
