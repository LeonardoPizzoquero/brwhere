"""Measure brwhere on real addresses: the polling places of the 2024 elections, typed by election offices.

    python benchmarks/tse.py --install SE AL RN MS     # download, once
    python benchmarks/tse.py SE AL RN MS

The question is one line: address, neighbourhood, city - state. The postal code and the coordinates are
in other columns and serve as the answer. A street is right when it has an address within 300 metres of
the polling place. Data: TSE (CC BY) and IBGE, downloaded to .data/ and never committed.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
import time
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from brwhere.cities import City, all_cities
from brwhere.finder import Finder, Match, Result, distance_km
from brwhere.register import Register
from brwhere.words import address_words, split_words

URL = "https://cdn.tse.jus.br/estatistica/sead/odsele/eleitorado_locais_votacao/eleitorado_local_votacao_2024.zip"
DATA = Path(__file__).parent.parent / ".data"
RIGHT_KM = 0.3
STREETS = frozenset(
    ["RUA", "AVENIDA", "TRAVESSA", "PRACA", "ALAMEDA", "LARGO", "RODOVIA", "LADEIRA", "ESTRADA", "VIA"]
)


@dataclass(frozen=True)
class Place:
    text: str
    city: City
    cep: str
    position: tuple[float, float]


def places(state: str) -> Iterator[Place]:
    """Polling places on a street and with coordinates, once each."""
    archive = DATA / "tse-2024.zip"
    if not archive.exists():
        DATA.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL, archive)
    names = {" ".join(split_words(c.name)): c for c in all_cities() if c.state == state}
    seen = set()
    with zipfile.ZipFile(archive) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        for row in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="latin-1"), delimiter=";"):
            key = (row["CD_MUNICIPIO"], row["NR_ZONA"], row["NR_LOCAL_VOTACAO"])
            if row["SG_UF"] != state or key in seen:
                continue
            seen.add(key)
            city = names.get(" ".join(split_words(row["NM_MUNICIPIO"])))
            street, area = row["DS_ENDERECO"].strip(), row["NM_BAIRRO"].strip()
            if city is None or row["NR_LATITUDE"] == "-1" or not address_words(street):
                continue
            if address_words(street)[0] in STREETS:
                position = (float(row["NR_LATITUDE"]), float(row["NR_LONGITUDE"]))
                yield Place(f"{street}, {area}, {city.name} - {state}", city, row["NR_CEP"], position)


def is_right(finder: Finder, place: Place, match: Match) -> bool:
    spots = [
        s
        for s in finder.register.spots(place.city)
        if (s.street, s.neighbourhood, s.cep) == (match.street, match.neighbourhood, match.cep)
    ]
    points = [p for s in spots for p in finder.register.points(s)]
    return any(distance_km(place.position, (p.latitude, p.longitude)) < RIGHT_KM for p in points)


def answer(state: str) -> list[tuple[Place, Result, list[bool]]]:
    finder = Finder()
    found = []
    for place in sorted(places(state), key=lambda p: p.city.code):
        result = finder.find(place.text)
        found.append((place, result, [is_right(finder, place, m) for m in result.matches]))
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("states", nargs="+")
    parser.add_argument("--install", action="store_true", help="download the states first")
    parser.add_argument("--misses", type=int, default=0, help="show this many wrong answers")
    args = parser.parse_args()
    if args.install:
        Register().install([c for c in all_cities() if c.state in args.states])
        return
    start = time.time()
    with ProcessPoolExecutor(min(4, len(args.states))) as pool:
        answers = dict(zip(args.states, pool.map(answer, args.states), strict=True))
    for state, rows in answers.items():
        n = len(rows)
        first = sum(right[:1] == [True] for _, _, right in rows)
        five = sum(any(right) for _, _, right in rows)
        cep = sum(bool(r.matches) and r.matches[0].cep == p.cep for p, r, _ in rows)
        print(f"{state}: {n} addresses, right {first / n:.1%}, among the 5 {five / n:.1%}, CEP {cep / n:.1%}")
    levels: Counter[str] = Counter()
    rights: Counter[str] = Counter()
    everything = [row for rows in answers.values() for row in rows]
    for _, result, right in everything:
        levels[result.confidence] += 1
        rights[result.confidence] += right[:1] == [True]
    for level, count in levels.most_common():
        share, right = count / len(everything), rights[level] / count
        print(f"confidence {level}: {share:.0%} of the answers, right {right:.1%}")
    print(f"{time.time() - start:.0f} s")
    misses = [(p, r) for p, r, right in everything if right[:1] != [True]]
    for place, result in misses[:: max(1, len(misses) // max(1, args.misses))][: args.misses]:
        print(place.text, "->", result.confidence, result.matches[:1], file=sys.stderr)


if __name__ == "__main__":
    main()
