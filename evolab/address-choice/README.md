# address-choice

Given an address written in one line and every street of its city in the register of the 2022 census,
put the right street first. The baseline is brwhere 0.1.

## Contract

One Python file with:

```python
class Chooser:
    def __init__(self, spots: list[Spot]) -> None:
        """All the streets of one city."""

    def find(self, text: str) -> list[int]:
        """Positions in ``spots`` of up to 5 answers, best first, without repeats."""
```

`Spot` is a named tuple: `street`, `neighbourhood`, `cep` (capitals without accents, as the census wrote
them), `addresses` (how many), `latitude`, `longitude` (an address near the middle, or None) and `numbers`
(sorted house numbers, without zeros). The same street appears once per neighbourhood and CEP.

- The text is always "address, neighbourhood, city - state", typed by an election office. It has
  abbreviations, typos, missing numbers, settlements ("povoado", "distrito", "assentamento") and streets
  under their old name.
- You may import `brwhere.reader`, `brwhere.words`, `brwhere.similarity`, `rapidfuzz` and `collections
  itertools heapq math bisect functools operator re unicodedata typing dataclasses array string difflib
  statistics`.
- At most 240 s of CPU for the whole split. The baseline takes under 60 s.

## Score (higher is better)

An answer is right when the spot has an address within 300 metres of the real place **and** its street is not
an unrelated one: its name must be at least a little like the written one (`street_similarity` of 60 or
more against what `brwhere.reader.read` finds, or against any street name inside the text). Guessing a
central street because it is near everything does not count.

The score is the share of right first answers, computed per state and then averaged, so that each state
weighs the same.

The feedback shows each state, how often the right street was among the 5, what kind of mistakes there were
and some examples.

## Ideas worth trying

- The register has coordinates. A neighbourhood or a settlement written in the text has a place on the map,
  even when the street is filed under another neighbourhood name near it.
- "Rua Principal" and "Rua Projetada" exist in every village: there, the settlement decides.
- The house number may exist in only one of the streets with the same name.
- People drop or add titles ("Prefeito", "Doutor"), first names and "de/da/do".

## Splits

- **dev** (scored here): Sergipe, Alagoas, Rio Grande do Norte, Mato Grosso do Sul, Paraíba and Espírito Santo.
- **holdout** (hidden, checked once by a human): other states.

Rules must be general: no names of particular streets, places or cities.
