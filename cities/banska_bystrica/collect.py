"""Collect the data of Banská Bystrica and write the totals to housing.json."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cities.banska_bystrica.page import TOWN  # noqa: E402
from common import egov, town  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402

PORTAL = "https://egov.banskabystrica.sk/"
HOMES = HomeArea(code="SK0321508438", districts=("SK0321",))
SCHOOLS = SchoolArea(search="Banská Bystrica", codes={508438: "Banská Bystrica"}, counties=frozenset({"601"}), minimum=15, town="Banská Bystrica")
# The export writes these streets differently than OpenStreetMap, so the map would not find them
NAMES = {"Kuzmányho": "Karola Kuzmányho", "M.Rázusa": "Martina Rázusa", "Oremburská": "Orenburská"}


def streets(get) -> dict:
    rows = egov.rows("streets", get("streets", PORTAL + egov.STREETS), egov.STREET_COLUMNS)
    return egov.streets([row | {"Ulica": NAMES.get(row["Ulica"], row["Ulica"])} for row in rows])


if __name__ == "__main__":
    town.collect(__doc__, Path(__file__).resolve().parent, TOWN, streets)
