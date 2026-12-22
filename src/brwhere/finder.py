"""Find an address in the register, with a reason for each part and a warning when it is not certain."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from brwhere.cities import City, find_city
from brwhere.reader import Address, read
from brwhere.register import Point, Register, Spot
from brwhere.similarity import StreetName, neighbourhood_similarity, shortlist, street_similarity

CITIES_IN_MEMORY = 16
_CUT = 20.0  # streets this much worse than the best one are dropped
_NEIGHBOURHOOD_WEIGHT = 0.3
_SAME_CEP = 25.0
_KM_PER_DEGREE = 111.2
_CANDIDATES = 5  # what the confidence looks at, even when fewer matches are asked for

_SAME_STREET = 85.0
_WEAK_STREET = 75.0
_SAME_AREA = 80.0
_CLEAR_GAP = 15.0
_TIGHT_GAP = 6.0
_SAME_PLACE_KM = 0.5


@dataclass(frozen=True)
class Match:
    """A street of the register that may be the address."""

    street: str
    neighbourhood: str
    cep: str
    city: City
    latitude: float | None
    longitude: float | None
    number_found: bool | None  # None when the address has no number
    street_score: float
    score: float


@dataclass(frozen=True)
class Result:
    address: Address
    matches: tuple[Match, ...]
    confidence: str  # "high", "medium", "low" or "none"
    warnings: tuple[str, ...] = ()


@dataclass
class _Streets:
    spots: dict[str, list[Spot]] = field(default_factory=lambda: defaultdict(list))
    names: list[str] = field(default_factory=list)
    prepared: list[StreetName] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    east = (a[1] - b[1]) * math.cos(math.radians(a[0]))
    return math.hypot(a[0] - b[0], east) * _KM_PER_DEGREE


class Finder:
    """Finds addresses in the installed cities. Keep one: it remembers the cities it has read."""

    def __init__(self, register: Register | None = None) -> None:
        self.register = register or Register()
        self._streets = lru_cache(maxsize=CITIES_IN_MEMORY)(self._load)

    def _load(self, city: City) -> _Streets:
        streets = _Streets()
        for spot in self.register.spots(city):
            streets.spots[spot.street].append(spot)
        streets.names = list(streets.spots)
        streets.prepared = [StreetName(name) for name in streets.names]
        streets.texts = [name.text for name in streets.prepared]
        return streets

    def _choose_city(self, address: Address, city: City | str | None) -> City:
        if isinstance(city, City):
            return city
        if city:
            return find_city(city)
        if not address.cities:
            raise ValueError("no city in the address; write it at the end or pass it apart")
        installed = self.register.installed()
        options = [c for c in address.cities if c.code in installed] or list(address.cities)
        if len(options) > 1:
            raise ValueError(f"which city? {', '.join(map(str, options))}")
        return options[0]

    def find(self, text: str, city: City | str | None = None, k: int = 5) -> Result:
        """The streets of the register closest to an address written in one line."""
        address = read(text)
        place = self._choose_city(address, city)
        streets = self._streets(place)
        if not address.street:
            return Result(address, (), "none", ("no street in the address",))
        wanted = StreetName(address.street)
        close = {i: street_similarity(wanted, streets.prepared[i]) for i in shortlist(wanted, streets.texts)}
        if not close:
            return Result(address, (), "none", ("this city has no streets in the register",))
        top = max(close.values())
        ranked: list[tuple[float, float, Spot]] = []
        for i, similarity in close.items():
            if similarity < top - _CUT:
                continue
            for spot in streets.spots[streets.names[i]]:
                ranked.append((self._score(address, spot, similarity), similarity, spot))
        ranked.sort(key=lambda item: (-item[0], item[2].id))
        matches = tuple(self._match(address, place, *item) for item in ranked[: max(k, _CANDIDATES)])
        confidence, warnings = judge(address, matches)
        return Result(address, matches[: max(k, 1)], confidence, warnings)

    @staticmethod
    def _score(address: Address, spot: Spot, similarity: float) -> float:
        names = address.neighbourhoods
        near = max((neighbourhood_similarity(name, spot.neighbourhood) for name in names), default=0.0)
        score = similarity + _NEIGHBOURHOOD_WEIGHT * near + min(3.0, math.log10(1 + spot.addresses))
        return score + (_SAME_CEP if address.cep and address.cep == spot.cep else 0.0)

    def _match(self, address: Address, city: City, score: float, similarity: float, spot: Spot) -> Match:
        latitude, longitude, found = spot.latitude, spot.longitude, None
        if address.number:
            numbered = [p for p in self.register.points(spot) if p.number]
            closest = min(numbered, key=lambda p: abs(p.number - (address.number or 0)), default=None)
            found = isinstance(closest, Point) and closest.number == address.number
            if closest:
                latitude, longitude = closest.latitude, closest.longitude
        return Match(
            spot.street, spot.neighbourhood, spot.cep, city, latitude, longitude, found, similarity, score
        )


def judge(address: Address, matches: tuple[Match, ...]) -> tuple[str, tuple[str, ...]]:
    """How sure the first match is, and what to check. The limits were set on real addresses."""
    if not matches:
        return "none", ("nothing similar in the register",)
    best = matches[0]
    warnings = []
    rival = next((m for m in matches[1:] if _far(best, m)), None)
    gap = best.score - rival.score if rival else math.inf
    area = max((neighbourhood_similarity(n, best.neighbourhood) for n in address.neighbourhoods), default=0.0)
    same_area = area >= _SAME_AREA or (bool(address.cep) and address.cep == best.cep)
    if best.street_score < _SAME_STREET:
        warnings.append("the street name is only similar")
    if address.neighbourhoods and not same_area:
        warnings.append("the neighbourhood is different")
    if rival and gap < _CLEAR_GAP:
        warnings.append(f"it could also be {rival.street}, {rival.neighbourhood}, {rival.cep}")
    if best.number_found is False:
        warnings.append(f"number {address.number} is not in the register")
    if best.street_score >= _SAME_STREET and same_area and gap >= _CLEAR_GAP:
        confidence = "high"
    elif best.street_score < _WEAK_STREET or (gap < _TIGHT_GAP and not same_area):
        confidence = "low"
    else:
        confidence = "medium"
    return confidence, tuple(warnings)


def _far(a: Match, b: Match) -> bool:
    if a.latitude is None or a.longitude is None or b.latitude is None or b.longitude is None:
        return a.street != b.street
    return distance_km((a.latitude, a.longitude), (b.latitude, b.longitude)) > _SAME_PLACE_KM
