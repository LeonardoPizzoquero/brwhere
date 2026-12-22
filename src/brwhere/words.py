"""Words of an address: without accents, in capitals, with the usual abbreviations written out."""

from __future__ import annotations

import re
import unicodedata

ABBREVIATIONS = {
    "R": "RUA", "AV": "AVENIDA", "AVN": "AVENIDA", "TV": "TRAVESSA", "TRAV": "TRAVESSA", "PC": "PRACA",
    "PCA": "PRACA", "PRC": "PRACA", "ROD": "RODOVIA", "EST": "ESTRADA", "ESTR": "ESTRADA", "AL": "ALAMEDA",
    "POV": "POVOADO", "CJ": "CONJUNTO", "CONJ": "CONJUNTO", "LOT": "LOTEAMENTO", "RES": "RESIDENCIAL",
    "JD": "JARDIM", "JDIM": "JARDIM", "PQ": "PARQUE", "PRQ": "PARQUE", "VL": "VILA", "DR": "DOUTOR",
    "DRA": "DOUTORA", "PROF": "PROFESSOR", "PROFA": "PROFESSORA", "CEL": "CORONEL", "GOV": "GOVERNADOR",
    "PRES": "PRESIDENTE", "PREF": "PREFEITO", "SEN": "SENADOR", "DEP": "DEPUTADO", "VER": "VEREADOR",
    "STO": "SANTO", "STA": "SANTA", "MAL": "MARECHAL", "GAL": "GENERAL", "CAP": "CAPITAO",
    "ENG": "ENGENHEIRO", "PE": "PADRE", "DES": "DESEMBARGADOR", "MAJ": "MAJOR",
}  # fmt: skip

STREET_TYPES = frozenset(
    "RUA AVENIDA TRAVESSA PRACA ALAMEDA LARGO RODOVIA LADEIRA ESTRADA VIA BECO VILA CAMINHO ACESSO"
    " PASSAGEM QUADRA".split()
)

PLACE_TYPES = frozenset(
    "POVOADO CONJUNTO LOTEAMENTO BAIRRO SITIO FAZENDA ASSENTAMENTO DISTRITO COHAB RESIDENCIAL VILA"
    " COMUNIDADE ALDEIA PARQUE JARDIM SETOR".split()
)

_NUMBERS = dict(
    zip(
        "UM DOIS TRES QUATRO CINCO SEIS SETE OITO NOVE DEZ ONZE DOZE TREZE QUATORZE QUINZE DEZESSEIS"
        " DEZESSETE DEZOITO DEZENOVE VINTE TRINTA".split(),
        [*map(str, range(1, 21)), "30"],
        strict=True,
    )
)

_NUMBERS["PRIMEIRO"] = "1"
_TENS = (["20"], ["30"])

_WORD = re.compile(r"[A-Z0-9]+")
_THOUSANDS = re.compile(r"(?<=\d)\.(?=\d{3}\b)")  # "1.800"
_NO_NUMBER = re.compile(r"\bS\s*/\s*N\w*\b|\bN\s*[º°.]\s*(?=\d)")


def fold(text: str) -> str:
    """Capitals without accents. Keeps the length of texts that use one code point per letter."""
    letters = unicodedata.normalize("NFD", text.upper())
    return "".join(c for c in letters if unicodedata.category(c) != "Mn")


def split_words(text: str) -> list[str]:
    return _WORD.findall(fold(text))


def address_words(text: str) -> list[str]:
    """Words of an address, with "s/n" as SN and abbreviations written out."""
    text = _THOUSANDS.sub("", text.upper())
    words = split_words(_NO_NUMBER.sub(" SN ", text))
    result: list[str] = []
    for i, word in enumerate(words):
        following = words[i + 1] if i + 1 < len(words) else ""
        if word == "AL" and following.isdigit():
            result.append(word)  # the state road AL 115, not an alameda
        elif word == "N" and following == "S":
            result.append("NOSSA")
        elif word == "S" and i and words[i - 1] == "N":
            result.append("SENHORA")
        else:
            result.append(ABBREVIATIONS.get(word, word))
    return result


def name_tokens(words: list[str]) -> list[str]:
    """Letters and digits apart, and numbers in one form: "VINTE E SETE" is 27, "03" and "TRES" are 3."""
    parts = [part for word in words for part in re.findall(r"\d+|[A-Z]+", word)]
    tokens: list[str] = []
    for part in parts:
        token = _NUMBERS.get(part, part)
        if token.isdigit():
            token = str(int(token))
            if tokens[-1:] == ["E"] and tokens[-2:-1] in _TENS and 0 < int(token) < 10:
                token = str(int(tokens[-2]) + int(token))
                del tokens[-2:]
        tokens.append(token)
    return tokens
