"""Command line: install cities, then read and check addresses."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from brwhere import __version__
from brwhere.batch import check_file
from brwhere.cities import STATES, City, all_cities, find_city
from brwhere.finder import Finder, Match, Result
from brwhere.reader import Address, read
from brwhere.register import Register


def address_data(address: Address) -> dict[str, Any]:
    return {
        "street": address.street,
        "number": address.number,
        "complement": address.complement,
        "neighbourhoods": list(address.neighbourhoods),
        "cep": address.cep,
        "cities": [str(city) for city in address.cities],
    }


def match_data(match: Match) -> dict[str, Any]:
    data = asdict(match)
    data["city"] = str(match.city)
    return data | {"street_score": round(match.street_score, 1), "score": round(match.score, 1)}


def result_data(result: Result) -> dict[str, Any]:
    return {
        "read": address_data(result.address),
        "confidence": result.confidence,
        "warnings": list(result.warnings),
        "matches": [match_data(match) for match in result.matches],
    }


def cities_named(names: Sequence[str]) -> list[City]:
    """Cities from names such as "Campinas - SP", and whole states from codes such as "SE"."""
    cities: list[City] = []
    for name in names:
        if name.upper() in STATES:
            cities += [city for city in all_cities() if city.state == name.upper()]
        else:
            cities.append(find_city(name))
    return cities


def _line(match: Match, number: int | None) -> str:
    cep = f"{match.cep[:5]}-{match.cep[5:]}"
    street = f"{match.street}, {number}" if number and match.number_found else match.street
    return f"{street}, {match.neighbourhood}, {match.city}, {cep}"


def render(result: Result) -> str:
    if not result.matches:
        return f"not found: {'; '.join(result.warnings)}"
    number = result.address.number
    best = result.matches[0]
    lines = [_line(best, number)]
    if best.latitude is not None:
        lines.append(f"  {best.latitude:.5f}, {best.longitude:.5f}")
    lines.append(f"  confidence: {result.confidence}")
    lines += [f"  check: {warning}" for warning in result.warnings]
    if others := result.matches[1:]:
        lines += ["others:", *(f"  {_line(match, number)}" for match in others)]
    return "\n".join(lines)


def cmd_install(args: argparse.Namespace) -> int:
    cities = cities_named(args.cities)
    if not args.quiet:
        print(f"installing {len(cities)} from IBGE; large cities take a few minutes", file=sys.stderr)
    Register().install(cities, lambda city, n: print(f"{city}: {n:,} addresses"))
    return 0


def cmd_find(args: argparse.Namespace) -> int:
    if args.install:
        chosen = find_city(args.city) if args.city else None
        cities = [chosen] if chosen else list(read(args.address).cities)
        if len(cities) == 1:
            Register().install(cities)
    result = Finder().find(args.address, args.city, args.k)
    print(json.dumps(result_data(result), ensure_ascii=False, indent=2) if args.json else render(result))
    return 0 if result.matches else 1


def cmd_read(args: argparse.Namespace) -> int:
    print(json.dumps(address_data(read(args.address)), ensure_ascii=False, indent=2))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    source = Path(args.file)
    target = Path(args.output) if args.output else source.with_name(f"{source.stem}-checked.csv")
    count = check_file(source, target, args.column, args.city, Finder())
    print(f"{count} addresses checked in {target}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    installed = Register().installed()
    for city in all_cities():
        if city.code in installed:
            print(f"{city}: {installed[city.code]:,} addresses")
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    from brwhere.mcp_server import run  # noqa: PLC0415 - mcp is an optional dependency

    run()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brwhere", description="Read Brazilian addresses and check them against the census register"
    )
    parser.add_argument("--version", action="version", version=f"brwhere {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("install", help="download the register of cities or whole states from IBGE")
    p.add_argument("cities", nargs="+", metavar="city", help='"Campinas - SP", or a state such as SE')
    p.add_argument("-q", "--quiet", action="store_true")
    p.set_defaults(handler=cmd_install)

    p = commands.add_parser("find", help="find an address written in one line")
    p.add_argument("address")
    p.add_argument("--city", help='when the address does not say it: "Campinas - SP"')
    p.add_argument("-k", type=int, default=1, help="how many streets to show (default: 1)")
    p.add_argument("--install", action="store_true", help="download the city first if needed")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(handler=cmd_find)

    p = commands.add_parser("read", help="only split an address into its parts; needs no register")
    p.add_argument("address")
    p.set_defaults(handler=cmd_read)

    p = commands.add_parser("check", help="check every address of a CSV file")
    p.add_argument("file")
    p.add_argument(
        "-c", "--column", action="append", required=True, help="address column; repeat to join several"
    )
    p.add_argument("--city", help="when every row is in the same city")
    p.add_argument("-o", "--output", help="default: the same name with -checked")
    p.set_defaults(handler=cmd_check)

    p = commands.add_parser("list", help="show the installed cities")
    p.set_defaults(handler=cmd_list)

    p = commands.add_parser("mcp", help="run the MCP server over stdio")
    p.set_defaults(handler=cmd_mcp)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")  # never crash on what a console cannot show
    args = build_parser().parse_args(argv)
    try:
        code: int = args.handler(args)
    except (OSError, ValueError, LookupError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())
