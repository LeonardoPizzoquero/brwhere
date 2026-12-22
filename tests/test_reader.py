import pytest

from brwhere import find_city, read
from brwhere.cities import all_cities, city_at_end


def test_reads_a_typical_chat_address():
    address = read("r. das flores 25 ap 12 fds, prox ao mercado, campinas")
    assert address.street == "RUA DAS FLORES"
    assert address.number == 25
    assert address.complement == "AP 12, FDS"
    assert address.neighbourhoods == ()
    assert [str(city) for city in address.cities] == ["Campinas - SP"]


@pytest.mark.parametrize(
    "text",
    [
        "Rua das Flores, 25 - Ap 12 - Cambuí - Campinas/SP - CEP 13024-000",
        "rua das flores 25 ap 12 cambui campinas sp 13024000",
        "RUA DAS FLORES, Nº 25, APTO 12, CAMBUÍ, CEP: 13.024-000, CAMPINAS - SÃO PAULO, BRASIL",
    ],
)
def test_the_same_address_in_three_ways(text):
    address = read(text)
    assert (address.street, address.number, address.cep) == ("RUA DAS FLORES", 25, "13024000")
    assert address.complement.endswith("12")
    assert address.neighbourhoods == ("CAMBUI",)
    assert [city.code for city in address.cities] == ["3509502"]


@pytest.mark.parametrize(
    ("text", "street", "number"),
    [
        ("RUA A 51, N 27, MARCOS FREIRE III", "RUA A 51", 27),
        ("RUA 7 DE SETEMBRO, S/N, CENTRO", "RUA 7 DE SETEMBRO", None),
        ("av 31 de março 500 centro", "AVENIDA 31 DE MARCO", 500),
        ("AV, PAULO BARRETO DE MENEZES, S/N", "AVENIDA PAULO BARRETO DE MENEZES", None),
        ("AL 115, COHAB", "AL 115", None),
        ("Al. Santos 1.800", "ALAMEDA SANTOS", 1800),
        ("RUA ALAMEDA MARIA DAS GRAÇAS, 07", "ALAMEDA MARIA DAS GRACAS", 7),
        ("av n. s. aparecida 10", "AVENIDA NOSSA SENHORA APARECIDA", 10),
    ],
)
def test_street_and_number(text, street, number):
    address = read(text)
    assert (address.street, address.number) == (street, number)


def test_blocks_and_lots_are_the_complement():
    address = read("R. A, LOTE 01, QUADRA F-26A, OLARIA, CANINDÉ DE SÃO FRANCISCO - SE")
    assert address.complement == "LOTE 01, QUADRA F 26A"
    assert address.neighbourhoods == ("OLARIA",)
    assert address.number is None


def test_nothing_to_read():
    address = read("")
    assert address.street == ""
    assert address.cities == ()


def test_there_are_5571_cities():
    assert len(all_cities()) == 5571


@pytest.mark.parametrize(
    ("text", "city"),
    [
        ("av brasil 1500 centro sao paulo", "São Paulo - SP"),
        ("av paulista 1000 sao paulo sp", "São Paulo - SP"),
        ("rua x, rio de janeiro rj", "Rio de Janeiro - RJ"),
        ("centro, santo andré sp", "Santo André - SP"),
        ("ITAPORANGA D'AJUDA - SE", "Itaporanga d'Ajuda - SE"),
        ("asa norte, brasília, distrito federal", "Brasília - DF"),
    ],
)
def test_city_at_the_end(text, city):
    assert [str(c) for c in city_at_end(text).cities] == [city]


def test_cities_with_the_same_name_are_all_returned():
    assert len(city_at_end("centro, bom jesus").cities) > 1
    with pytest.raises(ValueError, match="more than one city"):
        find_city("Bom Jesus")
    assert find_city("Bom Jesus - PI").state == "PI"


def test_unknown_city():
    with pytest.raises(ValueError, match="no Brazilian city"):
        find_city("Springfield")
