"""What a city has to say about itself, and one page of its site."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class City:
    slug: str
    name: str  # mesto Trnava
    genitive: str  # obyvatelia Trnavy
    sources: str  # HTML of the footer


@dataclass(frozen=True)
class Page:
    title: str
    description: str
    body: str
    updated: date
    scripts: tuple[str, ...] = ()


@dataclass(frozen=True)
class HomeArea:
    """Where to find the city in STATdata."""

    code: str
    districts: tuple[str, ...]  # finished flats are known only for whole districts


@dataclass(frozen=True)
class SchoolArea:
    """Where to find the city in the files of the state education centre (CVTI)."""

    search: str  # start of the municipality name
    codes: dict[int, str]  # municipality code and the name of the city or of its borough
    counties: frozenset[str]
    minimum: int  # fewer schools mean that the format of the file has changed
    town: str | None = None  # the only place to take from the counties
