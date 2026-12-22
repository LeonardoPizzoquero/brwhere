# brwhere

[![ci](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml)

**Read Brazilian addresses the way people write them, and check that they exist. It runs on your
computer: no API key, no address leaves the machine.**

[Português](README.pt-BR.md)

```
$ brwhere find "r. pe cicero 410, centro, juazeiro do norte"
RUA PADRE CICERO, CENTRO, Juazeiro do Norte - CE, 63010-020
  -7.20194, -39.31846
  confidence: high
  check: it could also be RUA PADRE CICERO, SALESIANOS, 63050208
  check: number 410 is not in the register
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

| | Ceará, 0.1 | Ceará, **0.2** | Paraná, 0.1 | Paraná, **0.2** |
|---|---|---|---|---|
| Addresses | 2,949 | 2,949 | 3,698 | 3,698 |
| **Right street first** | 84.6% | **87.4%** | 86.2% | **91.2%** |
| Right street among the first 5 | 90.9% | 92.5% | 92.1% | 94.4% |
| Same CEP as TSE | 71.7% | 72.4% | 79.7% | 80.9% |

| Confidence, both states | Answers, 0.1 | Right, 0.1 | Answers, **0.2** | Right, **0.2** |
|---|---|---|---|---|
| high | 66% | 95.0% | 72% | **96.5%** |
| medium | 24% | 78.9% | 14% | 84.6% |
| low | 10% | 40.2% | 13% | 56.7% |

**This was the second try.** The first 0.2 did not pass its test, in Tocantins and Santa Catarina: it was better
overall but worse in Tocantins, and "high" was right in only 90.8%. It did not know that "Rua 03" is "Rua Três" or that
"Setor" is a kind of neighbourhood there. That was fixed, those two states became development data, and
the table above comes from two new ones.

**Expect less in rural areas.** Espírito Santo is the hardest state we measured. In 600 of its addresses, used in
development and with a stricter test (the name also has to be similar), the right street came first in 65.3% with 0.1 and
in 72.0% with 0.2. One in five addresses there is a "Rua Principal" or a "Rua Projetada", names that repeat in every village.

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

Reproduce with `python benchmarks/tse.py --install CE PR` and `python benchmarks/tse.py CE PR`.

## Install

```bash
pip install "brwhere[mcp]"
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
3. **Choose**: between streets with similar names, the house number counts (does the street have that number,
   or numbers around it?), and so do the CEP and the neighbourhood, by its name or by where it is on the map.
   In "Rua Principal, Pedra Lisa" the settlement says more than the street, and "Estrada Pedra Lisa" may be the answer.
4. **Doubt**: `score` is the share of the likelihood that falls on that place, among everything similar. The
   confidence uses it, together with how alike the names are and whether the neighbourhood, the CEP or the number agree.

The rules in step 3 came from 48 generations of [evolab](https://github.com/LeonardoPizzoquero/evolab) on the
[`address-choice`](evolab/address-choice/README.md) problem. The winning program had 38 KB; the five rules
that did most of the work were rewritten here.

## Limits

- The register is from **2022**. Newer streets are missing, and the CEPs are the ones the census takers had.
- Rural addresses ("sítio, km 12") are often not in the register in a way that can be found.
- Neighbourhood names are the ones of the census, in capitals and without accents.

## Development

See [AGENTS.md](AGENTS.md). MIT license. The register belongs to IBGE and is not part of this package.
