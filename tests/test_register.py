import io

import pytest

import brwhere.register as module
from brwhere import NotInstalledError, Register, find_city
from conftest import cnefe_zip

CAMPINAS = find_city("Campinas - SP")


def test_a_city_is_kept_by_street_neighbourhood_and_cep(register):
    assert register.installed() == {"3509502": 158}
    spots = register.spots(CAMPINAS)
    assert len([s for s in spots if s.street == "RUA DAS FLORES"]) == 2
    flowers = next(s for s in spots if s.neighbourhood == "CAMBUI")
    assert (flowers.cep, flowers.addresses) == ("13024000", 50)
    points = register.points(flowers)
    assert [p.number for p in points] == list(range(10, 60))
    assert points[0].latitude == pytest.approx(-22.9, abs=1e-5)


def test_addresses_without_number_or_place(register):
    spots = {s.street: s for s in register.spots(CAMPINAS)}
    assert spots["RUA PRINCIPAL"].addresses == 3
    assert len(register.points(spots["RUA PRINCIPAL"])) == 1
    assert spots["RUA SEM MAPA"].latitude is None
    assert register.points(spots["RUA SEM MAPA"]) == []


def test_adding_a_city_again_replaces_it(register, tmp_path):
    before = len(register.spots(CAMPINAS))
    register.add_file(CAMPINAS, cnefe_zip(tmp_path / "again.zip"))
    assert len(register.spots(CAMPINAS)) == before


def test_a_city_that_is_not_installed(tmp_path):
    register = Register(tmp_path / "empty")
    assert register.installed() == {}
    with pytest.raises(NotInstalledError, match='brwhere install "Campinas - SP"'):
        register.spots(CAMPINAS)


def test_install_downloads_only_what_is_missing(tmp_path, monkeypatch):
    archive = cnefe_zip(tmp_path / "source.zip").read_bytes()
    asked = []

    def fake_open(url):
        asked.append(url)
        if url.endswith("/"):
            return io.BytesIO(b'<a href="3509502_CAMPINAS.zip">x</a> <a href="../">up</a>')
        return io.BytesIO(archive)

    monkeypatch.setattr(module, "_open", fake_open)
    register = Register(tmp_path / "new")
    seen = []
    register.install([CAMPINAS], lambda city, n: seen.append((str(city), n)))
    assert seen == [("Campinas - SP", 158)]
    assert asked[0].endswith("/Municipio/35_SP/")
    assert asked[1].endswith("/35_SP/3509502_CAMPINAS.zip")
    register.install([CAMPINAS])
    assert len(asked) == 2
    with pytest.raises(ValueError, match="IBGE has no file for Santos"):
        register.install([find_city("Santos - SP")])
