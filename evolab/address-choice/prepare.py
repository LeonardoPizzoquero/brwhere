"""Build the instances from the register installed by brwhere and the polling places of TSE.

Needs the repository of brwhere (for benchmarks/tse.py) and downloads what is missing. The data stay in
EVOLAB_HOME and are never committed.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

SPLITS = {"dev": ("SE", "AL", "RN", "MS", "PB", "ES"), "holdout": ("PI", "RO")}
QUESTIONS_PER_STATE = {"dev": 600, "holdout": 2000}
RIGHT_KM = 0.3
LEAST_SIMILARITY = 60.0
BENCHMARKS = Path(__file__).resolve().parents[2] / "benchmarks"


def _numbers(points: list[Any]) -> list[int]:
    return sorted({p.number for p in points if p.number})


def _state(state: str, limit: int) -> tuple[list[dict[str, object]], list[list[list[object]]]]:
    sys.path.insert(0, str(BENCHMARKS))
    from tse import places  # noqa: PLC0415

    from brwhere.finder import distance_km  # noqa: PLC0415
    from brwhere.reader import read  # noqa: PLC0415
    from brwhere.register import Register  # noqa: PLC0415
    from brwhere.similarity import StreetName, street_similarity  # noqa: PLC0415

    register = Register()
    chosen = sorted(places(state), key=lambda p: hash_text(p.text))[:limit]
    by_city = defaultdict(list)
    for place in chosen:
        by_city[place.city].append(place)
    cities, truth = [], []
    for city in sorted(by_city, key=lambda c: c.code):
        spots = register.spots(city)
        points = [register.points(s) for s in spots]
        cities.append(
            {
                "spots": [
                    [s.street, s.neighbourhood, s.cep, s.addresses, s.latitude, s.longitude, _numbers(ps)]
                    for s, ps in zip(spots, points, strict=True)
                ],
                "texts": [p.text for p in by_city[city]],
            }
        )
        answers = []
        for place in by_city[city]:
            names = [StreetName(read(place.text).street)]
            names += [StreetName(read(part).street) for part in place.text.split(",")[:-1]]
            right = []
            for i, (spot, ps) in enumerate(zip(spots, points, strict=True)):
                if spot.latitude is None or spot.longitude is None:
                    continue
                if not any(distance_km(place.position, (p.latitude, p.longitude)) < RIGHT_KM for p in ps):
                    continue
                name = StreetName(spot.street)
                if max(street_similarity(n, name) for n in names if n.text) >= LEAST_SIMILARITY:
                    right.append(i)
            answers.append(right)
        truth.append(answers)
    return cities, truth


def hash_text(text: str) -> int:
    value = 0
    for char in text:
        value = (value * 131 + ord(char)) % 2_147_483_647
    return value


def prepare(data_dir: Path) -> None:
    from brwhere.cities import all_cities  # noqa: PLC0415
    from brwhere.register import Register  # noqa: PLC0415

    states = [s for group in SPLITS.values() for s in group]
    Register().install([c for c in all_cities() if c.state in states])
    with ProcessPoolExecutor(3) as pool:
        for split, group in SPLITS.items():
            (data_dir / split).mkdir(parents=True, exist_ok=True)
            (data_dir / "truth" / split).mkdir(parents=True, exist_ok=True)
            made = pool.map(_state, group, [QUESTIONS_PER_STATE[split]] * len(group))
            for state, (cities, truth) in zip(group, made, strict=True):
                (data_dir / split / f"{state}.json").write_text(json.dumps(cities), encoding="utf-8")
                (data_dir / "truth" / split / f"{state}.json").write_text(json.dumps(truth), encoding="utf-8")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
