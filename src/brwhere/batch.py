"""Check every address of a CSV file."""

from __future__ import annotations

import csv
from collections.abc import Iterator
from pathlib import Path

from brwhere.finder import Finder, Result
from brwhere.register import NotInstalledError

ADDED = (
    "brwhere_street",
    "brwhere_number",
    "brwhere_complement",
    "brwhere_neighbourhood",
    "brwhere_cep",
    "brwhere_city",
    "brwhere_latitude",
    "brwhere_longitude",
    "brwhere_confidence",
    "brwhere_warnings",
)


def _added(result: Result) -> list[str]:
    best = result.matches[0] if result.matches else None
    address = result.address
    return [
        best.street if best else "",
        str(address.number or ""),
        address.complement,
        best.neighbourhood if best else "",
        best.cep if best else "",
        str(best.city) if best else "",
        f"{best.latitude:.5f}" if best and best.latitude is not None else "",
        f"{best.longitude:.5f}" if best and best.longitude is not None else "",
        result.confidence,
        "; ".join(result.warnings),
    ]


def check_rows(
    finder: Finder, rows: Iterator[dict[str, str]], columns: list[str], city: str | None
) -> Iterator[list[str]]:
    """What brwhere adds to each row. An address that cannot be checked says why, and the rest goes on."""
    for row in rows:
        text = ", ".join(value for column in columns if (value := (row[column] or "").strip()))
        try:
            yield _added(finder.find(text, city))
        except (ValueError, NotInstalledError) as problem:
            yield [""] * (len(ADDED) - 2) + ["none", str(problem)]


def check_file(source: Path, target: Path, columns: list[str], city: str | None, finder: Finder) -> int:
    """Copy a CSV file with the columns of brwhere at the end. Returns the number of rows."""
    if target.exists() and target.samefile(source):
        raise ValueError("the output must be another file")
    with source.open(encoding="utf-8-sig", newline="") as reading:
        header = reading.readline()
        reading.seek(0)
        delimiter = ";" if header.count(";") > header.count(",") else ","
        reader = csv.DictReader(reading, delimiter=delimiter)
        names = list(reader.fieldnames or [])
        if missing := [column for column in columns if column not in names]:
            raise ValueError(f"no column {', '.join(missing)}; the file has {', '.join(names)}")
        rows = list(reader)
    with target.open("w", encoding="utf-8", newline="") as writing:
        writer = csv.writer(writing, delimiter=delimiter)
        writer.writerow([*names, *ADDED])
        for row, added in zip(rows, check_rows(finder, iter(rows), columns, city), strict=True):
            writer.writerow([*(row[name] for name in names), *added])
    return len(rows)
