"""Read Brazilian addresses and check them against the register of the 2022 census."""

from brwhere.cities import City, find_city
from brwhere.finder import Finder, Match, Result
from brwhere.reader import Address, read
from brwhere.register import NotInstalledError, Register

__version__ = "0.1.0"

__all__ = [
    "Address",
    "City",
    "Finder",
    "Match",
    "NotInstalledError",
    "Register",
    "Result",
    "find_city",
    "read",
]
