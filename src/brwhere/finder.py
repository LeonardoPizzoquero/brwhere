"""Find an address in the register, with a reason for each part and a warning when it is not certain."""

from __future__ import annotations

import math
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache

from rapidfuzz import fuzz, process

from brwhere.cities import City, find_city
from brwhere.place import Neighbourhoods, distance_km, position
from brwhere.reader import Address, read
from brwhere.register import Point, Register, Spot
from brwhere.similarity import (
    StreetName,
    is_generic,
    neighbourhood_similarity,
    shortlist,
    street_similarity,
    without_type,
)
from brwhere.words import STREET_TYPES

CITIES_IN_MEMORY = 16
_CUT = 25.0  # street names this much less alike than the best one are dropped
_CUT_ECHO = 35.0
# Points on top of the likeness of the street names, which goes from 0 to 100
_NEAR = 22.0  # inside the written neighbourhood
_NEAR_GENERIC = 34.0  # the same for "RUA PRINCIPAL" and the like: there the place says more than the name
_SAME_CEP = 25.0
_SIZE, _MAX_SIZE = 1.3, 4.0  # streets with more addresses
# Points that a street named after the written place loses
_ECHO_STREET, _ECHO_GENERIC, _ECHO = 6.0, 14.0, 30.0
_ECHOES = 30
_SHORTEST_PLACE = 4
_TEMPERATURE = 5.0  # a street with 5 points less is e times less likely
_OWN = 0.3
_RANKED = 60
_CANDIDATES = 5  # what the confidence looks at, even when fewer matches are asked for

_SAME_STREET = 85.0
_WEAK_STREET = 75.0
_SAME_AREA = 80.0
_LIKELY, _DOUBTFUL = 0.6, 0.55  # share of the likelihood that the first match has
_RIVAL = 0.25  # another place is worth a warning from this part of the first one's share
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
    street_score: float  # how alike the street names are, up to 100
    score: float  # from 0 to 1: share of the likelihood at this place, among everything similar


@dataclass(frozen=True)
class Result:
    address: Address
    matches: tuple[Match, ...]
    confidence: str  # "high", "medium", "low" or "none"
    warnings: tuple[str, ...] = ()


@dataclass
class _Streets:
    neighbourhoods: Neighbourhoods
    spots: dict[str, list[Spot]] = field(default_factory=lambda: defaultdict(list))
    names: list[str] = field(default_factory=list)
    prepared: list[StreetName] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    untyped: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Ranked:
    spot: Spot
    similarity: float
    score: float


class Finder:
    """Finds addresses in the installed cities. Keep one: it remembers the cities it has read."""

    def __init__(self, register: Register | None = None) -> None:
        self.register = register or Register()
        self._streets = lru_cache(maxsize=CITIES_IN_MEMORY)(self._load)

    def _load(self, city: City) -> _Streets:
        spots = self.register.spots(city)
        streets = _Streets(Neighbourhoods(spots))
        for spot in spots:
            streets.spots[spot.street].append(spot)
        streets.names = list(streets.spots)
        streets.prepared = [StreetName(name) for name in streets.names]
        streets.texts = [name.text for name in streets.prepared]
        streets.untyped = [without_type(name) for name in streets.names]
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
        ranked = self._rank(address, streets)
        if not ranked:
            return Result(address, (), "none", ("nothing similar in the register",))
        points = self.register.points_of(r.spot for r in ranked)
        ranked = [
            replace(r, score=r.score + _number_bonus(address.number, points[r.spot.id])) for r in ranked
        ]
        chosen = _vote(ranked)[: max(k, _CANDIDATES)]
        matches = tuple(_match(address, place, r, share, points[r.spot.id]) for r, share in chosen)
        confidence, warnings = judge(address, matches)
        return Result(address, matches[: max(k, 1)], confidence, warnings)

    @staticmethod
    def _rank(address: Address, streets: _Streets) -> list[_Ranked]:
        """The best streets by name, neighbourhood, CEP and size. House numbers come later."""
        wanted = StreetName(address.street)
        generic = is_generic(wanted)
        near = _NEAR_GENERIC if generic else _NEAR
        names = _similar_names(address, wanted, streets, generic)
        ranked = []
        for i, (similarity, points) in names.items():
            for spot in streets.spots[streets.names[i]]:
                places = [streets.neighbourhoods.nearness(name, spot) for name in address.neighbourhoods]
                score = points + near * max(places, default=0.0)
                score += min(_MAX_SIZE, _SIZE * math.log10(1 + spot.addresses))
                score += _SAME_CEP if address.cep and address.cep == spot.cep else 0.0
                ranked.append(_Ranked(spot, similarity, score))
        ranked.sort(key=lambda r: (-r.score, r.spot.id))
        return ranked[:_RANKED]


def _similar_names(
    address: Address, wanted: StreetName, streets: _Streets, generic: bool
) -> dict[int, tuple[float, float]]:
    """How alike the street names are and the points of each, by position. Streets named after the written
    place get points too: "RUA PRINCIPAL, PEDRA LISA" may be "ESTRADA PEDRA LISA" in the register."""
    close = {i: street_similarity(wanted, streets.prepared[i]) for i in shortlist(wanted, streets.texts)}
    top = max(close.values(), default=0.0)
    found = {i: similarity for i, similarity in close.items() if similarity >= top - _CUT}
    places = [(name, _ECHO_GENERIC if generic else _ECHO) for name in address.neighbourhoods]
    if address.street.split()[0] not in STREET_TYPES:
        places.append((address.street, _ECHO_STREET))
    for name, penalty in places:
        untyped = without_type(name)
        if len(untyped) < _SHORTEST_PLACE or untyped == "CENTRO":
            continue
        echoes = process.extract(
            untyped,
            streets.untyped,
            scorer=fuzz.ratio,
            processor=None,
            score_cutoff=_SAME_AREA,
            limit=_ECHOES,
        )
        for _, similarity, i in echoes:
            found[i] = max(found.get(i, 0.0), similarity - penalty)
    lowest = max(found.values(), default=0.0) - _CUT_ECHO
    return {
        i: (close[i] if i in close else street_similarity(wanted, streets.prepared[i]), points)
        for i, points in found.items()
        if points >= lowest
    }


def _number_bonus(number: int | None, points: Sequence[Point]) -> float:
    """A street that has the house number, or numbers around it, is more likely. High numbers say more."""
    numbers = [p.number for p in points if p.number]  # in order
    if not number or not numbers:
        return 0.0
    k = bisect_left(numbers, number)
    gap = min(abs(n - number) for n in numbers[max(0, k - 1) : k + 1])
    weight = 5.0 if number < 100 else 9.0 if number < 1000 else 11.0
    if gap == 0:
        return weight
    inside = 1.5 if 0 < k < len(numbers) else 0.0
    return max(inside, 0.7 * weight * math.exp(-gap / (20 + 0.03 * number)))


def _vote(ranked: Sequence[_Ranked]) -> list[tuple[_Ranked, float]]:
    """Order the answers by how much of the likelihood is at their place, theirs and of those around.

    The same street is often split in several spots: together they beat a lone one that scores the same."""
    top = max(r.score for r in ranked)
    likely = [(r, math.exp((r.score - top) / _TEMPERATURE), position(r.spot)) for r in ranked]
    total = sum(weight for _, weight, _ in likely)
    shares = []
    for mine, weight, here in likely:
        reach = 0.3 + min(0.5, 0.0025 * mine.spot.addresses)
        around = sum(
            other * math.exp(-((distance_km(here, there) / reach) ** 2))
            for _, other, there in likely
            if here and there
        )
        shares.append((mine, (_OWN * weight + (around or weight)) / (1 + _OWN) / total))
    return sorted(shares, key=lambda item: (-item[1], item[0].spot.id))


def _match(address: Address, city: City, ranked: _Ranked, share: float, points: Sequence[Point]) -> Match:
    spot = ranked.spot
    latitude, longitude, found = spot.latitude, spot.longitude, None
    if address.number:
        numbered = [p for p in points if p.number]
        closest = min(numbered, key=lambda p: abs(p.number - (address.number or 0)), default=None)
        found = closest is not None and closest.number == address.number
        if closest:
            latitude, longitude = closest.latitude, closest.longitude
    return Match(
        street=spot.street,
        neighbourhood=spot.neighbourhood,
        cep=spot.cep,
        city=city,
        latitude=latitude,
        longitude=longitude,
        number_found=found,
        street_score=ranked.similarity,
        score=share,
    )


def judge(address: Address, matches: tuple[Match, ...]) -> tuple[str, tuple[str, ...]]:
    """How sure the first match is, and what to check. The limits were set on real addresses."""
    if not matches:
        return "none", ("nothing similar in the register",)
    best = matches[0]
    warnings = []
    area = max((neighbourhood_similarity(n, best.neighbourhood) for n in address.neighbourhoods), default=0.0)
    same_area = area >= _SAME_AREA or (bool(address.cep) and address.cep == best.cep)
    if best.street_score < _SAME_STREET:
        warnings.append("the street name is only similar")
    if address.neighbourhoods and not same_area:
        warnings.append("the neighbourhood is different")
    rival = next((m for m in matches[1:] if _far(best, m) and m.score >= _RIVAL * best.score), None)
    if rival:
        warnings.append(f"it could also be {rival.street}, {rival.neighbourhood}, {rival.cep}")
    if best.number_found is False:
        warnings.append(f"number {address.number} is not in the register")
    confirmed = same_area or bool(best.number_found)
    if best.score >= _LIKELY and best.street_score >= _SAME_STREET and confirmed:
        confidence = "high"
    elif best.score < _DOUBTFUL or best.street_score < _WEAK_STREET:
        confidence = "low"
    else:
        confidence = "medium"
    return confidence, tuple(warnings)


def _far(a: Match, b: Match) -> bool:
    if a.latitude is None or a.longitude is None or b.latitude is None or b.longitude is None:
        return a.street != b.street
    return distance_km((a.latitude, a.longitude), (b.latitude, b.longitude)) > _SAME_PLACE_KM
