# AGENTS.md

Guidance for AI coding agents (and humans) working **on** this repository.
To **use** brwhere as a tool, read [`llms.txt`](llms.txt) and the [skill](skills/brwhere/SKILL.md).

## Project in one paragraph

brwhere reads Brazilian addresses written in free text and checks them against the address register of the
2022 census (CNEFE, by IBGE), kept on the user's computer. It answers with the official street, a
confidence level and reasons to doubt. It ships a Python API, a CLI and an MCP server.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[mcp,dev]"
```

## Checks (all must pass before a commit)

| Command | What it checks |
|---|---|
| `ruff check .` | lint |
| `ruff format --check .` | formatting (run `ruff format .` to fix) |
| `mypy` | strict type checking of `src/brwhere` |
| `pytest --cov` | tests, without network; fails below 90% coverage |
| `python benchmarks/tse.py SE AL RN MS` | quality on the **development** states (run once with `--install`); run after any change to reading or scoring |

## Layout

| Path | Contents |
|---|---|
| `src/brwhere/words.py` | capitals without accents, abbreviations, kinds of streets and places |
| `src/brwhere/cities.py`, `cities.csv` | the 5,571 municipalities; finds a city at the end of a text |
| `src/brwhere/reader.py` | `read`: one line of text into an `Address` |
| `src/brwhere/register.py` | downloads CNEFE city by city and keeps it in SQLite |
| `src/brwhere/similarity.py` | how alike two streets or two neighbourhoods are |
| `src/brwhere/place.py` | the neighbourhoods of a city: how alike their names are, and where they are on the map |
| `evolab/address-choice/` | the [evolab](https://github.com/LeonardoPizzoquero/evolab) problem behind the rules of the finder |
| `src/brwhere/finder.py` | `Finder`: scores the streets, and judges how sure the answer is |
| `src/brwhere/batch.py` | CSV files |
| `src/brwhere/cli.py`, `mcp_server.py` | CLI and MCP tools |
| `benchmarks/tse.py` | real addresses from TSE, with the coordinates as the answer |

## Conventions

- **English only in code**; Portuguese only as data and in `README.pt-BR.md`.
- **Never invent**: the street, the neighbourhood and the CEP of a match always come from the register.
- **Say the doubt**: anything that lowers the confidence also gives a warning that a person can read.
- **Benchmark honesty**: SE, AL, RN, MS, PB, ES, PI, RO, TO, SC, CE and PR are development states. A state used once for a final
  test is spent: pick new ones for the next claim, freeze the code first, and publish the result as it is.
- **No register and no addresses in the repository**, not even samples. Tests use a made-up city.
- `rapidfuzz` is the only dependency. `mcp` is optional and imported only by the server.
- Types: full annotations; `mypy --strict` must pass. Conventional Commits.

## Definition of done

1. All checks above pass. 2. New behaviour has tests; fixes have a regression test.
3. README (both languages), `llms.txt` and the skill updated if the CLI or MCP surface changed.
