"""Collect the data of Trenčín and write the totals to housing.json."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cities.trencin.page import TOWN  # noqa: E402
from common import egov, town  # noqa: E402
from common.checks import Rejected  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402

PORTAL = "https://egov.trencin.sk/"
HOMES = HomeArea(code="SK0229505820", districts=("SK0229",))
SCHOOLS = SchoolArea(search="Trenčín", codes={505820: "Trenčín"}, counties=frozenset({"309"}), minimum=8, town="Trenčín")
FULL_NAMES = {"I. Krasku": "Ivana Krasku"}  # the map has only the full name


def streets(get) -> dict:
    day, rows = egov.street_export(get, PORTAL, egov.STREET_COLUMNS | {"Časť obce"})
    return named(rows) | {"date": day}


def named(rows: list[dict[str, str]]) -> dict:
    """Residents by street. The city lists a street with the part of the city, the page shows only the street."""
    spaced = [re.sub(r"\.(?=\w)", ". ", row["Ulica"]) for row in rows]  # 10.apríla, so that a search for "10. apríla" finds it
    rows = [{**row, "Ulica": FULL_NAMES.get(name, name)} for row, name in zip(rows, spaced, strict=True)]
    keys = [egov.street_key(row["Ulica"]) for row in rows]
    if twice := sorted({row["Ulica"] for row, key in zip(rows, keys, strict=True) if keys.count(key) > 1}):
        raise Rejected(f"streets: the same name in more parts of the city: {', '.join(twice)}")
    return egov.streets(rows)


if __name__ == "__main__":
    town.collect(__doc__, Path(__file__).resolve().parent, TOWN, streets)
