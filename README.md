# brwhere

[![ci](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml)

**Read Brazilian addresses the way people write them, and check that they exist. It runs on your
computer: no API key, no address leaves the machine.**

[Português](README.pt-BR.md)

```
$ brwhere find "av fernandes lima 1500, farol, maceio"
AVENIDA FERNANDES LIMA, FAROL, Maceió - AL, 57050-000
  -9.64040, -35.73519
  confidence: high
  check: number 1500 is not in the register
```

A language model splits an address well, but it cannot know whether the street exists, and it may
make up a postal code (CEP). brwhere compares the address with the
[register of the 2022 census](https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/)
(CNEFE, by IBGE), which has over 100 million addresses with coordinates. It answers with what is in the
register, how sure it is, and what to check.

## Results

Measured **once**, with the code frozen, in two states never used to choose the rules. The addresses are
real: polling places of the 2024 elections, typed by election offices and published by
[TSE](https://dadosabertos.tse.jus.br/). A street is right when it has an address within 300 metres of the polling place.

| | Paraíba | Espírito Santo |
|---|---|---|
| Addresses | 1,411 | 1,595 |
| **Right street first** | **86.0%** | **70.1%** |
| Right street among the first 5 | 92.0% | 75.3% |
| Same CEP as TSE | 77.5% | 60.3% |

| Confidence, both states | Answers | Right |
|---|---|---|
| high | 60% | **94.4%** |
| medium | 22% | 72.4% |
| low | 18% | 26.8% |

**Why Espírito Santo is so much lower:** one in five of its addresses is a "Rua Principal" or a "Rua Projetada",
names that repeat in every village, and only 68% of the places have a street with the written name
within 300 metres in the register (Paraíba: 79%). Expect the same in rural areas elsewhere.

**Against a language model.** In 300 addresses of two other states, the first version of brwhere and
Claude Opus 5.6, reading the same text and using the same lookup, tied: 86.0% and 86.3%. Asked for the CEP
alone, without a register, Opus was right in 16% of the addresses of cities where each street has its
own CEP, and brwhere in 44%. The right CEP is in the census register in only 69% of those, so
that is the ceiling.

What to know about these numbers:

- **The addresses are official ones, not chat messages.** They have abbreviations, typos and missing
  numbers, but people write worse than that in a chat. That was not measured.
- **Coordinates are not perfect.** In the wrong answers we read, some streets were the right ones, with the
  polling place a little over 300 metres away.
- The confidence level is worth using: see how often each one is right.

Reproduce with `python benchmarks/tse.py --install PB ES` and `python benchmarks/tse.py PB ES`.

## Install

```bash
pip install "brwhere[mcp] @ git+https://github.com/LeonardoPizzoquero/brwhere"
brwhere install "Campinas - SP"      # one city, about 20 seconds
brwhere install SE                   # or a whole state
```

The register is downloaded from IBGE once, city by city, and kept in `~/.brwhere` (or in `BRWHERE_DATA`).
Four small states, with 6 million addresses, take 54 MB. Large cities take minutes.

## CLI

```bash
brwhere find "r. sacramento 25 ap 12, centro, campinas"       # add -k 5 for other options, --json for programs
brwhere read "r. das flores 25 ap 12, cambuí, campinas"        # only split it; needs no register
brwhere check clients.csv -c address -c city                   # every row of a CSV file
```

`check` copies the file and adds the official street, the CEP, the coordinates, the confidence and the warnings.

## Python

```python
from brwhere import Finder

finder = Finder()  # keep one: it remembers the cities it has read
result = finder.find("av fernandes lima 1500, farol, maceio")
best = result.matches[0]
print(best.street, best.neighbourhood, best.cep, best.latitude, best.longitude)
print(result.confidence, result.warnings)
print(result.address.number)  # what was read from the text
```

## For AI agents (MCP)

```bash
claude mcp add brwhere -- brwhere mcp
```

| Tool | What it does |
|---|---|
| `find_address(address, city?, k?)` | the official street, neighbourhood, CEP and coordinates, with confidence and warnings |
| `read_address(address)` | only splits the text into its parts |
| `install_city(city)` | downloads the register of a city, once |

The model understands the conversation, and brwhere confirms the address. There is also a
[skill](skills/brwhere/SKILL.md) and an [`llms.txt`](llms.txt).

## How it works

1. **Read**: rules take the CEP, the city and the state from the text, then the street, the number, the
   complement and the neighbourhood. Abbreviations are written out ("Dep." is "Deputado").
2. **Compare**: the street name against every street of the city, ignoring accents, word order and small
   typos. Numbers and single letters inside the name count a lot, because "Rua A 51" is not "Rua A 52".
3. **Choose**: the neighbourhood and the CEP decide between streets with the same name.
4. **Doubt**: the confidence is lower when the name is only similar, when the neighbourhood does not
   match, or when another place fits almost as well.

## Limits

- The register is from **2022**. Newer streets are missing, and the CEPs are the ones the census takers had.
- The house number is reported but does not choose the street yet.
- Rural addresses ("sítio, km 12") are often not in the register in a way that can be found.
- Neighbourhood names are the ones of the census, in capitals and without accents.

## Development

See [AGENTS.md](AGENTS.md). MIT license. The register belongs to IBGE and is not part of this package.
