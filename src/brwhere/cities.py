"""The 5,571 Brazilian municipalities, and how to find one at the end of an address."""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from importlib.resources import files

from brwhere.words import fold, split_words

STATES = {
    "AC": "ACRE", "AL": "ALAGOAS", "AP": "AMAPA", "AM": "AMAZONAS", "BA": "BAHIA", "CE": "CEARA",
    "DF": "DISTRITO FEDERAL", "ES": "ESPIRITO SANTO", "GO": "GOIAS", "MA": "MARANHAO", "MT": "MATO GROSSO",
    "MS": "MATO GROSSO DO SUL", "MG": "MINAS GERAIS", "PA": "PARA", "PB": "PARAIBA", "PR": "PARANA",
    "PE": "PERNAMBUCO", "PI": "PIAUI", "RJ": "RIO DE JANEIRO", "RN": "RIO GRANDE DO NORTE",
    "RS": "RIO GRANDE DO SUL", "RO": "RONDONIA", "RR": "RORAIMA", "SC": "SANTA CATARINA",
    "SP": "SAO PAULO", "SE": "SERGIPE", "TO": "TOCANTINS",
}  # fmt: skip

_LONGEST_NAME = 8
_WORD = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class City:
    code: str
    name: str
    state: str

    def __str__(self) -> str:
        return f"{self.name} - {self.state}"


@dataclass(frozen=True)
class CityAtEnd:
    """What was found at the end of a text: the cities with that name, and the text before it."""

    cities: tuple[City, ...]
    rest: str


@cache
def all_cities() -> tuple[City, ...]:
    with (files("brwhere") / "cities.csv").open(encoding="utf-8") as source:
        return tuple(City(row["code"], row["name"], row["state"]) for row in csv.DictReader(source))


@cache
def _by_name() -> dict[str, tuple[City, ...]]:
    names: dict[str, list[City]] = defaultdict(list)
    for city in all_cities():
        names[" ".join(split_words(city.name))].append(city)
    return {name: tuple(cities) for name, cities in names.items()}


def _state_at_end(words: list[str]) -> tuple[str, int]:
    """State written at the end and how many words it takes: ("SP", 1)."""
    if words and words[-1] in STATES:
        return words[-1], 1
    for code, name in sorted(STATES.items(), key=lambda item: -len(item[1])):
        parts = name.split()
        if words[-len(parts) :] == parts:
            return code, len(parts)
    return "", 0


def city_at_end(text: str) -> CityAtEnd:
    """City and state written at the end of an address, with or without commas."""
    spans = [(fold(m.group()), m.start(), m.end()) for m in _WORD.finditer(text)]
    if spans and spans[-1][0] in {"BRASIL", "BRAZIL"}:
        spans.pop()
    words = [word for word, _, _ in spans]
    state, size = _state_at_end(words)
    # "São Paulo" is a state and a city: try the text with the state removed, then as it is.
    for wanted, end in ((state, len(words) - size), ("", len(words))) if state else (("", len(words)),):
        found: list[tuple[bool, int, tuple[City, ...]]] = []
        for length in range(1, min(_LONGEST_NAME, end) + 1):
            start = end - length
            cities = _by_name().get(" ".join(words[start:end]), ())
            cities = tuple(c for c in cities if not wanted or c.state == wanted)
            if cities:
                before = text[spans[start - 1][2] : spans[start][1]] if start else ","
                found.append((bool(before.strip()), length, cities))
        if found:
            _, length, cities = max(found, key=lambda item: item[:2])
            return CityAtEnd(cities, text[: spans[end - length][1]].rstrip(" ,;-\u2013\u2014/("))
    return CityAtEnd((), text)


def find_city(text: str) -> City:
    """The one city a text names, such as "Campinas - SP". Raises ValueError if none or several."""
    match = city_at_end(text)
    if not match.cities or match.rest:
        raise ValueError(f"no Brazilian city called {text!r}")
    if len(match.cities) > 1:
        options = ", ".join(str(city) for city in match.cities)
        raise ValueError(f"more than one city is called {text!r}: {options}")
    return match.cities[0]
