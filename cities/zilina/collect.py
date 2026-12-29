"""Collect the data of Žilina and write the totals to housing.json."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cities.zilina.page import TOWN  # noqa: E402
from common import egov, town  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402

PORTAL = "https://egov.zilina.sk/"
HOMES = HomeArea(code="SK031B517402", districts=("SK031B",))
SCHOOLS = SchoolArea(search="Žilina", codes={517402: "Žilina"}, counties=frozenset({"511"}), minimum=18, town="Žilina")


def streets(get) -> dict:
    return egov.streets(egov.rows("streets", get("streets", PORTAL + egov.STREETS), egov.STREET_COLUMNS))


if __name__ == "__main__":
    town.collect(__doc__, Path(__file__).resolve().parent, TOWN, streets)
