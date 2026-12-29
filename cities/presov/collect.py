"""Collect the data of Prešov and write the totals to housing.json."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cities.presov.page import TOWN  # noqa: E402
from common import egov, town  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402

PORTAL = "https://egov.presov.sk/"
HOMES = HomeArea(code="SK0417524140", districts=("SK0417",))
SCHOOLS = SchoolArea(search="Prešov", codes={524140: "Prešov"}, counties=frozenset({"707"}), minimum=18, town="Prešov")


SHORTENED = {"Arm. gen. Svobodu": "Armádneho generála Svobodu"}  # the map has the full name


def streets(get) -> dict:
    rows = egov.rows("streets", get("streets", PORTAL + egov.STREETS), egov.STREET_COLUMNS)
    return egov.streets([{**row, "Ulica": SHORTENED.get(row["Ulica"], row["Ulica"])} for row in rows])


if __name__ == "__main__":
    town.collect(__doc__, Path(__file__).resolve().parent, TOWN, streets)
