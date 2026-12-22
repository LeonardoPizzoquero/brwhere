"""The neighbourhoods of a city: how alike their names are, and where they are on the map."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from functools import lru_cache

from brwhere.register import Spot
from brwhere.similarity import neighbourhood_similarity

KM_PER_DEGREE = 111.2
_PLACES_IN_MEMORY = 256
_ALIKE = 50.0  # names less alike than this say nothing
_SAME_NAME = 78.0  # from here on, the neighbourhood is taken as the written one
_NAME_GAP = 6.0
_SURE = 0.9  # the map does not add to a name this close
_NEXT_TO_KM = 0.8
_FAR_KM = 5.0
_MAX_POINTS = 100

Position = tuple[float, float]


def distance_km(a: Position, b: Position) -> float:
    east = (a[1] - b[1]) * math.cos(math.radians(a[0]))
    return math.hypot(a[0] - b[0], east) * KM_PER_DEGREE


def position(spot: Spot) -> Position | None:
    if spot.latitude is None or spot.longitude is None:
        return None
    return spot.latitude, spot.longitude


class Neighbourhoods:
    def __init__(self, spots: Iterable[Spot]) -> None:
        self._points: dict[str, list[Position]] = defaultdict(list)
        for spot in spots:
            points = self._points[spot.neighbourhood]
            if here := position(spot):
                points.append(here)
        self._locate = lru_cache(maxsize=_PLACES_IN_MEMORY)(self._find)

    def _find(self, name: str) -> tuple[dict[str, float], float, Sequence[Position]]:
        """How alike each neighbourhood is to a name, the best of them, and where the name is on the map."""
        alike = {area: neighbourhood_similarity(name, area) for area in self._points}
        best = max(alike.values(), default=0.0)
        points: list[Position] = []
        if best >= _SAME_NAME:
            limit = max(_SAME_NAME, best - _NAME_GAP)
            points = [
                p for area, similarity in alike.items() if similarity >= limit for p in self._points[area]
            ]
        return alike, best, points[:: len(points) // _MAX_POINTS + 1]

    def nearness(self, name: str, spot: Spot) -> float:
        """From 0 to 1: is the spot in the place with this name, by its neighbourhood or on the map?"""
        alike, best, points = self._locate(name)
        by_name = max(0.0, (alike.get(spot.neighbourhood, 0.0) - _ALIKE) / (100.0 - _ALIKE))
        here = position(spot)
        if by_name >= _SURE or here is None or not points:
            return by_name
        away = min(distance_km(here, point) for point in points)
        close = 0.7 / (1 + (away / _NEXT_TO_KM) ** 2) + 0.3 * math.exp(-away / _FAR_KM)
        return max(by_name, _SURE * best / 100 * close)
