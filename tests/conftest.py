"""A made-up city in the format of CNEFE, so that no test needs the network."""

import csv
import io
import zipfile
from pathlib import Path

import pytest

from brwhere import Finder, Register, find_city

HEADER = [
    "COD_UNICO_ENDERECO",
    "COD_MUNICIPIO",
    "CEP",
    "DSC_LOCALIDADE",
    "NOM_TIPO_SEGLOGR",
    "NOM_TITULO_SEGLOGR",
    "NOM_SEGLOGR",
    "NUM_ENDERECO",
    "LATITUDE",
    "LONGITUDE",
]

# CEP, neighbourhood, type, title, name, numbers, latitude, longitude
STREETS = [
    ("13024000", "CAMBUI", "RUA", "", "DAS FLORES", range(10, 60), -22.900, -47.050),
    ("13060000", "JARDIM AURELIA", "RUA", "", "DAS FLORES", range(100, 120), -22.930, -47.100),
    ("13010000", "CENTRO", "AVENIDA", "DOUTOR", "CAMPOS SALES", range(1, 40), -22.905, -47.060),
    ("13010001", "CENTRO", "RUA", "", "SETE DE SETEMBRO", range(1, 30), -22.906, -47.061),
    ("13050000", "VILA NOVA", "RUA", "", "A 51", range(1, 9), -22.950, -47.080),
    ("13050001", "VILA NOVA", "RUA", "", "A 52", range(1, 9), -22.955, -47.081),
    ("13100000", "POVOADO DA SERRA", "RUA", "", "PRINCIPAL", [0, 0, 0], -22.990, -47.200),
    ("13100000", "PEDRA LISA", "ESTRADA", "", "PEDRA LISA", [0, 0, 0], -22.800, -47.300),
    ("13200000", "BOA VISTA", "RUA", "", "DAS ACACIAS", range(1, 90), -22.850, -47.000),
    ("13210000", "BELA VISTA", "RUA", "", "DAS ACACIAS", range(700, 800), -22.700, -47.150),
    ("13220000", "SOL NASCENTE", "RUA", "", "DOS IPES", range(1, 30), -22.600, -47.400),
    ("13230000", "PLANALTO", "RUA", "", "DOS IPES", range(1, 40), -22.500, -47.000),
    ("13220000", "SOL NASCENTE NOVO", "RUA", "", "DAS PALMAS", range(1, 9), -22.600, -47.400),
    ("13220001", "ESTACAO", "RUA", "", "DAS PALMAS", range(1, 9), -22.603, -47.401),
    ("13230000", "PLANALTO", "RUA", "", "DAS PALMAS", range(1, 9), -22.500, -47.000),
    ("13240000", "SETOR AEROPORTO", "RUA", "", "VINTE E SETE", range(1, 9), -22.400, -47.300),
    ("13250000", "SETOR CENTRAL", "RUA", "", "DAS ROSAS", range(1, 9), -22.450, -47.350),
    ("13260000", "RETIRO", "RUA", "", "DAS ROSAS", range(1, 9), -22.300, -47.200),
]


def cnefe_zip(path: Path, code: str = "3509502") -> Path:
    text = io.StringIO()
    writer = csv.writer(text, delimiter=";", lineterminator="\n")
    writer.writerow(HEADER)
    n = 0
    for cep, area, kind, title, name, numbers, latitude, longitude in STREETS:
        for step, number in enumerate(numbers):
            n += 1
            place = (f"{latitude + step * 1e-5:.6f}", f"{longitude:.6f}")
            writer.writerow([n, code, cep, area, kind, title, name, number, *place])
    writer.writerow([n + 1, code, "13010000", "CENTRO", "RUA", "", "SEM MAPA", 5, "", ""])
    writer.writerow([n + 2, code, "13010000", "CENTRO", "", "", "", 5, "-22.9", "-47.0"])
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"{code}_CAMPINAS.csv", text.getvalue())
    return path


@pytest.fixture
def register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Register:
    monkeypatch.setenv("BRWHERE_DATA", str(tmp_path / "data"))
    register = Register()
    register.add_file(find_city("Campinas - SP"), cnefe_zip(tmp_path / "city.zip"))
    return register


@pytest.fixture
def finder(register: Register) -> Finder:
    return Finder(register)
