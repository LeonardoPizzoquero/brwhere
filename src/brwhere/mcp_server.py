"""MCP server: lets an AI agent read Brazilian addresses and check that they exist."""

from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from brwhere.cities import find_city
from brwhere.cli import address_data, result_data
from brwhere.finder import Finder
from brwhere.reader import read
from brwhere.register import NotInstalledError, Register

MAX_RESULTS = 20

mcp = MCPServer("brwhere")
_finder = Finder()


@mcp.tool(structured_output=True)
def find_address(address: str, city: str | None = None, k: int = 3) -> dict[str, Any]:
    """Find a Brazilian address, written in one line, in the register of the 2022 census: official
    street name, neighbourhood, postal code (CEP), coordinates and a confidence level.

    Write it as "rua das flores 25, cambuí, campinas - sp", or pass the city apart. Trust "high". For
    "medium" and "low", read the warnings and the other matches, and ask the person. If the city is not
    installed the answer says so: call install_city, then try again. Never make up a CEP."""
    try:
        return result_data(_finder.find(address, city, max(1, min(k, MAX_RESULTS))))
    except NotInstalledError as problem:
        return {"error": "city not installed", "install_city": str(problem.city)}
    except ValueError as problem:
        return {"error": str(problem)}


@mcp.tool(structured_output=True)
def read_address(address: str) -> dict[str, Any]:
    """Only split an address into street, number, complement, neighbourhood, CEP and city. Nothing is
    checked and nothing needs to be installed."""
    return address_data(read(address))


@mcp.tool(structured_output=True)
def install_city(city: str) -> dict[str, Any]:
    """Download the register of one city from IBGE to this computer, such as "Campinas - SP". Needed once
    per city. It takes from seconds to a few minutes: São Paulo has millions of addresses."""
    try:
        chosen = find_city(city)
    except ValueError as problem:
        return {"error": str(problem)}
    register = Register()
    register.install([chosen])
    return {"installed": str(chosen), "addresses": register.installed()[chosen.code]}


def run() -> None:
    mcp.run()


if __name__ == "__main__":
    run()
