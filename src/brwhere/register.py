"""The address register of the 2022 census (CNEFE, by IBGE), kept on this computer one city at a time."""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
import sqlite3
import statistics
import struct
import tempfile
import urllib.request
import zipfile
import zlib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from brwhere.cities import City, all_cities
from brwhere.words import split_words

SOURCE = (
    "https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/"
    "Censo_Demografico_2022/Arquivos_CNEFE/CSV/Municipio"
)
DATA_VARIABLE = "BRWHERE_DATA"
DOWNLOADS_AT_ONCE = 4
TIMEOUT_SECONDS = 60
_DEGREE_PARTS = 100_000  # coordinates are kept to about one metre
_GRID = 1_000  # addresses without a number are kept once per 100 metres

_SCHEMA = """
CREATE TABLE IF NOT EXISTS city (code TEXT PRIMARY KEY, addresses INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS spot (
    id INTEGER PRIMARY KEY, city TEXT NOT NULL, street TEXT NOT NULL, neighbourhood TEXT NOT NULL,
    cep TEXT NOT NULL, addresses INTEGER NOT NULL, latitude REAL, longitude REAL, points BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS spot_city ON spot (city);
"""


class NotInstalledError(LookupError):
    """The city's register is not on this computer yet."""

    def __init__(self, city: City) -> None:
        super().__init__(f'{city} is not installed; run: brwhere install "{city}"')
        self.city = city


@dataclass(frozen=True)
class Point:
    """One address of a street. The number is 0 when it has none."""

    number: int
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Spot:
    """A street inside one neighbourhood and postal code, as the census wrote it."""

    id: int
    street: str
    neighbourhood: str
    cep: str
    addresses: int
    latitude: float | None
    longitude: float | None


def data_folder() -> Path:
    """Where the register is kept: BRWHERE_DATA, or .brwhere in the home folder."""
    return Path(os.environ.get(DATA_VARIABLE) or Path.home() / ".brwhere")


def _pack(points: list[Point]) -> bytes:
    n = len(points)
    values = [p.number for p in points]
    values += [round(p.latitude * _DEGREE_PARTS) for p in points]
    values += [round(p.longitude * _DEGREE_PARTS) for p in points]
    return zlib.compress(struct.pack(f"<{3 * n}i", *values), 9)


def _unpack(blob: bytes) -> list[Point]:
    data = zlib.decompress(blob)
    n = len(data) // 12
    values = struct.unpack(f"<{3 * n}i", data)
    return [
        Point(values[i], values[n + i] / _DEGREE_PARTS, values[2 * n + i] / _DEGREE_PARTS) for i in range(n)
    ]


def _thin(points: Iterable[Point]) -> list[Point]:
    """One point per house number, and one per 100 metres for addresses without a number."""
    kept: dict[tuple[int, int, int], Point] = {}
    for p in points:
        grid = (0, 0) if p.number else (round(p.latitude * _GRID), round(p.longitude * _GRID))
        kept.setdefault((p.number, *grid), p)
    return sorted(kept.values(), key=lambda p: (p.number, p.latitude, p.longitude))


def _middle(points: list[Point]) -> tuple[float | None, float | None]:
    """The address closest to the middle of the street, so that the place is on the street."""
    if not points:
        return None, None
    latitude = statistics.fmean(p.latitude for p in points)
    longitude = statistics.fmean(p.longitude for p in points)
    best = min(points, key=lambda p: (p.latitude - latitude) ** 2 + (p.longitude - longitude) ** 2)
    return best.latitude, best.longitude


def _read_rows(source: Iterable[str]) -> Iterator[tuple[tuple[str, str, str], Point | None]]:
    """Street, neighbourhood and CEP of each address of a CNEFE file, with its place on the map."""
    for row in csv.DictReader(source, delimiter=";"):
        street = f"{row['NOM_TIPO_SEGLOGR']} {row['NOM_TITULO_SEGLOGR']} {row['NOM_SEGLOGR']}"
        key = (" ".join(split_words(street)), " ".join(split_words(row["DSC_LOCALIDADE"])), row["CEP"])
        if not key[0]:
            continue
        number = int(row["NUM_ENDERECO"] or 0)
        located = row["LATITUDE"] and row["LONGITUDE"]
        point = Point(number, float(row["LATITUDE"]), float(row["LONGITUDE"])) if located else None
        yield key, point


class Register:
    """The installed cities, in one SQLite file."""

    def __init__(self, folder: Path | str | None = None) -> None:
        self.folder = Path(folder) if folder else data_folder()
        self.path = self.folder / "register.db"

    def _connect(self) -> sqlite3.Connection:
        self.folder.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=TIMEOUT_SECONDS)
        connection.executescript(_SCHEMA)
        return connection

    def installed(self) -> dict[str, int]:
        """Code of each installed city and how many addresses it has."""
        if not self.path.exists():
            return {}
        with closing(self._connect()) as db:
            return dict(db.execute("SELECT code, addresses FROM city ORDER BY code"))

    def spots(self, city: City) -> list[Spot]:
        if city.code not in self.installed():
            raise NotInstalledError(city)
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT id, street, neighbourhood, cep, addresses, latitude, longitude FROM spot"
                " WHERE city = ? ORDER BY id",
                (city.code,),
            )
            return [Spot(*row) for row in rows]

    def points(self, spot: Spot) -> list[Point]:
        """Every house number of a street, with its place on the map."""
        return self.points_of([spot]).get(spot.id, [])

    def points_of(self, spots: Iterable[Spot]) -> dict[int, list[Point]]:
        """The same for several streets, by the id of the spot."""
        with closing(self._connect()) as db:
            found = [
                db.execute("SELECT id, points FROM spot WHERE id = ?", (spot.id,)).fetchone()
                for spot in spots
            ]
        return {row[0]: _unpack(row[1]) for row in found if row}

    def add_file(self, city: City, archive: Path | str) -> int:
        """Add a city from its CNEFE zip file. Returns how many addresses it has."""
        addresses: Counter[tuple[str, str, str]] = Counter()
        points: dict[tuple[str, str, str], list[Point]] = defaultdict(list)
        with zipfile.ZipFile(archive) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            with z.open(name) as raw, io.TextIOWrapper(raw, encoding="utf-8") as source:
                for key, point in _read_rows(source):
                    addresses[key] += 1
                    if point:
                        points[key].append(point)
        rows = []
        for key, count in sorted(addresses.items()):
            kept = _thin(points[key])
            rows.append((city.code, *key, count, *_middle(kept), _pack(kept)))
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM spot WHERE city = ?", (city.code,))
            db.executemany(
                "INSERT INTO spot (city, street, neighbourhood, cep, addresses, latitude, longitude, points)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
            db.execute("INSERT OR REPLACE INTO city VALUES (?, ?)", (city.code, addresses.total()))
        return addresses.total()

    def install(self, cities: Iterable[City], report: Callable[[City, int], None] | None = None) -> None:
        """Download cities from IBGE and add them. Cities already installed are skipped."""
        have = self.installed()
        wanted = [city for city in cities if city.code not in have]
        links = {state: _links(state) for state in sorted({city.state for city in wanted})}
        missing = [str(city) for city in wanted if city.code not in links[city.state]]
        if missing:
            raise ValueError(f"IBGE has no file for {', '.join(missing)}")
        with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(DOWNLOADS_AT_ONCE) as pool:

            def fetch(city: City) -> tuple[City, Path]:
                target = Path(folder) / f"{city.code}.zip"
                _download(links[city.state][city.code], target)
                return city, target

            for city, archive in pool.map(fetch, wanted):
                count = self.add_file(city, archive)
                archive.unlink()
                if report:
                    report(city, count)


def _open(url: str) -> io.BufferedIOBase:
    request = urllib.request.Request(url, headers={"User-Agent": "brwhere"})
    response: io.BufferedIOBase = urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS)
    return response


def _links(state: str) -> dict[str, str]:
    """Address of the file of each city of a state, by the city's code."""
    folder = f"{SOURCE}/{next(c.code[:2] for c in all_cities() if c.state == state)}_{state}"
    with _open(f"{folder}/") as page:
        names = re.findall(r'href="(\d{7}_[^"/]+\.zip)"', page.read().decode("latin-1"))
    return {name[:7]: f"{folder}/{name}" for name in names}


def _download(url: str, target: Path) -> None:
    with _open(url) as source, target.open("wb") as out:
        shutil.copyfileobj(source, out)
