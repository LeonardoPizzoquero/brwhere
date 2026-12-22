import pytest

from brwhere import NotInstalledError
from brwhere.finder import distance_km


def test_finds_the_street_the_number_and_the_place(finder):
    result = finder.find("r. das flores 25 ap 12, cambuí, campinas - sp")
    best = result.matches[0]
    assert (best.street, best.neighbourhood, best.cep) == ("RUA DAS FLORES", "CAMBUI", "13024000")
    assert best.number_found
    assert best.latitude == pytest.approx(-22.9 + 15e-5, abs=1e-5)
    assert result.confidence == "high"
    assert result.warnings == ()


def test_the_neighbourhood_chooses_between_streets_with_the_same_name(finder):
    assert finder.find("rua das flores, jd aurélia, campinas").matches[0].cep == "13060000"


def test_the_cep_chooses_too(finder):
    result = finder.find("rua das flores 110, campinas, 13060-000")
    assert result.matches[0].neighbourhood == "JARDIM AURELIA"
    assert result.confidence == "high"


def test_says_when_two_places_fit(finder):
    result = finder.find("rua das flores, campinas")
    assert result.confidence == "low"
    assert any(w.startswith("it could also be RUA DAS FLORES") for w in result.warnings)


def test_typos_abbreviations_and_written_numbers(finder):
    assert finder.find("av dr canpos salles, centro, campinas").matches[0].cep == "13010000"
    assert finder.find("rua 7 de setembro 10, centro, campinas").matches[0].cep == "13010001"


def test_numbers_that_are_part_of_the_name_matter(finder):
    assert finder.find("rua a 52, vila nova, campinas").matches[0].street == "RUA A 52"


def test_a_number_that_is_not_in_the_register(finder):
    result = finder.find("rua das flores 999, cambuí, campinas")
    assert result.matches[0].number_found is False
    assert "number 999 is not in the register" in result.warnings


def test_a_street_that_is_only_similar(finder):
    result = finder.find("avenida campos moura, centro, campinas")
    assert result.confidence != "high"
    assert "the street name is only similar" in result.warnings


def test_a_street_that_does_not_exist(finder):
    result = finder.find("avenida juscelino kubitschek 10, campinas")
    assert result.confidence == "low"
    assert "the street name is only similar" in result.warnings


def test_the_house_number_chooses_between_streets_with_the_same_name(finder):
    result = finder.find("rua das acacias 742, campinas")
    assert result.matches[0].neighbourhood == "BELA VISTA"
    assert finder.find("rua das acacias 12, campinas").matches[0].neighbourhood == "BOA VISTA"


def test_a_number_that_is_missing_counts_by_the_ones_around_it(finder):
    assert finder.find("rua das acacias 805, campinas").matches[0].neighbourhood == "BELA VISTA"


def test_the_road_of_a_settlement_is_named_after_it(finder):
    result = finder.find("rua principal, pedra lisa, campinas")
    best = result.matches[0]
    assert (best.street, best.neighbourhood) == ("ESTRADA PEDRA LISA", "PEDRA LISA")
    assert result.confidence != "high"  # the name of the street is another one
    assert "the street name is only similar" in result.warnings


@pytest.mark.parametrize("text", ["rua 27", "rua 027", "rua vinte e sete"])
def test_numbers_as_names_have_one_form(finder, text):
    result = finder.find(f"{text}, setor aeroporto, campinas")
    assert (result.matches[0].street, result.confidence) == ("RUA VINTE E SETE", "high")


def test_the_centre_has_two_names(finder):
    assert finder.find("rua das rosas, centro, campinas").matches[0].neighbourhood == "SETOR CENTRAL"


def test_the_map_brings_streets_next_to_the_written_neighbourhood(finder):
    result = finder.find("rua das palmas, sol nascente, campinas")
    assert [m.cep for m in result.matches[:3]] == ["13220000", "13220001", "13230000"]


def test_the_score_is_a_share(finder):
    matches = finder.find("rua dos ipes, campinas").matches
    assert all(0 <= m.score <= 1 for m in matches)
    assert matches[0].score + matches[1].score == pytest.approx(1, abs=0.01)


def test_which_city(finder):
    with pytest.raises(ValueError, match="no city"):
        finder.find("rua das flores 25")
    assert finder.find("rua das flores 25, cambuí", "Campinas - SP").matches
    with pytest.raises(NotInstalledError):
        finder.find("rua das flores 25, santos sp")
    with pytest.raises(ValueError, match="which city"):
        finder.find("rua das flores, bom jesus")


def test_only_a_city(finder):
    assert finder.find("campinas").confidence == "none"


def test_as_many_matches_as_asked(finder):
    assert len(finder.find("rua das flores, campinas", k=1).matches) == 1
    assert len(finder.find("rua das flores, campinas", k=2).matches) == 2


def test_distance():
    assert distance_km((-22.9, -47.0), (-22.9, -47.0)) == 0
    assert distance_km((0, 0), (0, 1)) == pytest.approx(111.2)
