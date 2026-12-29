"""Collect the data of Nitra and write the totals to housing.json."""

import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cities.nitra.page import TOWN  # noqa: E402
from common import town  # noqa: E402
from common.checks import Rejected  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402
from common.egov import SMALL_STREET, number  # noqa: E402

# The city publishes no residents by street, so the page shows the parts of the city from the census.
LEXICON = "https://www.scitanie.sk/storage/app/media/dokumenty/SLO2021IV.csv"
CENSUS_DAY = "2021-01-01"
CODE = "500011"
HOMES = HomeArea(code="SK0233500011", districts=("SK0233",))
SCHOOLS = SchoolArea(search="Nitra", codes={500011: "Nitra"}, counties=frozenset({"403"}), minimum=18, town="Nitra")
LEVEL, MUNICIPALITY, PART = "Typ územnej úrovne", "Kód ZÚJ (obec/mestská časť/vojenský obvod)", "Názov časti obce"
RESIDENTS, *AGES = FIGURES = (
    "Počet obyvateľov spolu", "Počet obyvateľov v predproduktívnom veku (0 – 14)",
    "Počet obyvateľov v poproduktívnom veku (65+)", "Počet obyvateľov v produktívnom veku (15 – 64)",
)


def parts(body: bytes) -> dict:
    """Residents, children, seniors and people in the three age groups in the parts of Nitra, in the form of egov.streets()."""
    table = csv.reader(io.StringIO(body.decode("cp1250"), newline=""), delimiter=";")
    head = [" ".join(cell.split()) for cell in next(table, [])]  # names of columns are broken into lines
    if missing := {LEVEL, MUNICIPALITY, PART, *FIGURES} - set(head):
        raise Rejected(f"lexicon: missing columns: {', '.join(sorted(missing))}")
    rows = [row for row in (dict(zip(head, cells)) for cells in table) if row.get(MUNICIPALITY) == CODE]

    def figures(level: str) -> list[list]:
        found = []
        for row in rows:
            if row[LEVEL] == level:
                children, seniors, adults = (number(row[name]) for name in AGES)
                found.append([row[PART].strip(), number(row[RESIDENTS]), children, seniors, children + adults + seniors])
        return found

    whole, found = figures("obec"), figures("časť obce")
    if len(whole) != 1 or [sum(column) for column in list(zip(*found))[1:]] != whole[0][1:]:
        raise Rejected("lexicon: the parts of the city do not add up to the whole city")
    small = [row for row in found if row[1] < SMALL_STREET]
    return {
        "listed": sorted((row for row in found if row[1] >= SMALL_STREET), key=lambda row: (-row[1], row[0])),
        "small": {"streets": len(small), "residents": sum(row[1] for row in small)} if small else {},
        "without_address": 0, "date": CENSUS_DAY,
    }


if __name__ == "__main__":
    town.collect(__doc__, Path(__file__).resolve().parent, TOWN, lambda get: parts(get("lexicon", LEXICON)))
