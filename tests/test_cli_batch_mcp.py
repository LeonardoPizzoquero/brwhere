import asyncio
import csv
import json

import pytest

import brwhere
from brwhere import Register
from brwhere.cli import cities_named, main

ADDRESS = "r. das flores 25 ap 12, cambuí, campinas - sp"


def test_find(register, capsys):
    assert main(["find", ADDRESS, "-k", "2"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("RUA DAS FLORES, 25, CAMBUI, Campinas - SP, 13024-000\n  -22.89985, -47.05000\n")
    assert "confidence: high" in out
    assert "others:\n  RUA DAS FLORES, JARDIM AURELIA" in out


def test_find_as_json(register, capsys):
    assert main(["find", ADDRESS, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["read"]["complement"] == "AP 12"
    assert data["matches"][0]["cep"] == "13024000"


def test_find_says_what_is_missing(register, capsys):
    assert main(["find", "rua x, santos sp"]) == 2
    assert 'brwhere install "Santos - SP"' in capsys.readouterr().err
    assert main(["find", "campinas"]) == 1


def test_find_can_install(register, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(Register, "install", lambda self, cities: asked.extend(map(str, cities)))
    main(["find", ADDRESS, "--install"])
    main(["find", "rua das flores", "--city", "Campinas - SP", "--install"])
    assert asked == ["Campinas - SP", "Campinas - SP"]


def test_read_list_and_install(register, monkeypatch, capsys):
    assert main(["read", ADDRESS]) == 0
    assert json.loads(capsys.readouterr().out)["street"] == "RUA DAS FLORES"
    assert main(["list"]) == 0
    assert capsys.readouterr().out == "Campinas - SP: 158 addresses\n"
    monkeypatch.setattr(Register, "install", lambda self, cities, report: report(cities[0], 1234))
    assert main(["install", "Santos - SP"]) == 0
    assert capsys.readouterr().out == "Santos - SP: 1,234 addresses\n"


def test_a_state_is_all_its_cities():
    assert len(cities_named(["se", "Campinas - SP"])) == 76


@pytest.mark.parametrize("delimiter", [",", ";"])
def test_check_a_file(register, tmp_path, capsys, delimiter):
    source = tmp_path / "clients.csv"
    with source.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerows(
            [["id", "rua", "cidade"], ["1", "rua das flores 25 cambui", "Campinas"], ["2", "rua x", ""]]
        )
    assert main(["check", str(source), "-c", "rua", "-c", "cidade"]) == 0
    with (tmp_path / "clients-checked.csv").open(encoding="utf-8", newline="") as f:
        first, second = csv.DictReader(f, delimiter=delimiter)
    assert (first["id"], first["brwhere_cep"], first["brwhere_confidence"]) == ("1", "13024000", "high")
    assert second["brwhere_confidence"] == "none"
    assert "no city" in second["brwhere_warnings"]


def test_check_refuses_a_wrong_column_and_its_own_file(register, tmp_path, capsys):
    source = tmp_path / "clients.csv"
    source.write_text("id,rua\n1,rua x\n", encoding="utf-8")
    assert main(["check", str(source), "-c", "endereco"]) == 2
    assert "no column endereco" in capsys.readouterr().err
    assert main(["check", str(source), "-c", "rua", "-o", str(source)]) == 2
    assert source.read_text(encoding="utf-8") == "id,rua\n1,rua x\n"


def test_mcp_tools(register, monkeypatch):
    pytest.importorskip("mcp")
    from brwhere import mcp_server

    monkeypatch.setattr(mcp_server, "_finder", brwhere.Finder(register))
    tools = {tool.name for tool in asyncio.run(mcp_server.mcp.list_tools())}
    assert tools == {"find_address", "read_address", "install_city"}
    assert mcp_server.find_address(ADDRESS)["matches"][0]["cep"] == "13024000"
    assert mcp_server.find_address("rua x, santos sp")["install_city"] == "Santos - SP"
    assert "no city" in mcp_server.find_address("rua x")["error"]
    assert mcp_server.read_address(ADDRESS)["number"] == 25
    monkeypatch.setattr(Register, "install", lambda self, cities: None)
    assert mcp_server.install_city("Campinas - SP") == {"installed": "Campinas - SP", "addresses": 158}
    assert "no Brazilian city" in mcp_server.install_city("Springfield")["error"]


def test_version_matches_the_package():
    import tomllib
    from pathlib import Path

    project = Path(__file__).parent.parent / "pyproject.toml"
    assert tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"] == brwhere.__version__
