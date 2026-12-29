"""Download the data about Košice and its 22 boroughs and write the totals to housing.json.

Sources: STATdata of the Statistical Office (CC BY 4.0), list of boroughs of Mesto Košice (opendata.kosice.sk, CC BY 4.0)
and the annual report of the municipal housing company.
"""

import argparse
import json
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common import statdata  # noqa: E402
from common.checks import Rejected, check_rows, fold  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402

FOLDER = Path(__file__).resolve().parent
RAW = FOLDER.parents[1] / "data" / "raw" / FOLDER.name
OUT = FOLDER / "housing.json"

CITY = "SK0422_0425"
BOROUGHS = 22
LAYER = "https://services-eu1.arcgis.com/qrtO0RIRViAdEN4F/arcgis/rest/services/" + urllib.parse.quote("Administratívne_hranice") + "/FeatureServer/1/query?"
FIRST, LAST = 2011, 2021  # the censuses that the page compares
# Mean age of boroughs before 2001 is wrong in STATdata: in Luník IX it is 27.65 years in 2000 and 20.97 in 2001,
# in Sídlisko Ťahanovce 36.83 and 26.93. Only the whole city is continuous.
AGE_FIRST = 2001
# The report is a scan, so the numbers are copied by hand: page 4, table "Prehľad o spravovaných bytoch a nebytových priestoroch".
CITY_FLATS = {
    "date": "2025-12-31", "total": 1242, "social": 956, "mixed": 220, "other": 66,
    "source": "https://bpmk.sk/uploads/global/uploads/documents/2026/08/" + urllib.parse.quote("BPMK_Výročná správa za rok 2025.pdf"),
}
HOMES = HomeArea(code="SK0422_0425", districts=("SK0422", "SK0423", "SK0424", "SK0425"))
SCHOOLS = SchoolArea(
    search="Košice",
    codes={
        598119: "Kavečany",
        598127: "Ťahanovce",
        598151: "Sever",
        598186: "Staré Mesto",
        598194: "Lorinčík",
        598208: "Pereš",
        598216: "Myslava",
        598224: "Západ",
        598682: "Dargovských hrdinov",
        599018: "Košická Nová Ves",
        599093: "Barca",
        599786: "Šebastovce",
        599794: "Krásna",
        599816: "Nad jazerom",
        599824: "Juh",
        599841: "Šaca",
        599859: "Poľov",
        599875: "Sídlisko Ťahanovce",
        599883: "Sídlisko KVP",
        599891: "Džungľa",
        599913: "Vyšné Opátske",
        599972: "Luník IX",
    },
    counties=frozenset({"802", "803", "804", "805"}),
    minimum=45,
)


def layer(**wanted: str) -> str:
    """Address of a question about the boroughs."""
    return LAYER + urllib.parse.urlencode({"where": "1=1", "outFields": "IDN4,NM4,NM3,LAU2_CODE", "f": "json"} | wanted)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")


def boroughs(body: bytes) -> list[dict]:
    """code in STATdata, number, name and county of every borough. The names must be those used for schools."""
    answer = json.loads(body)
    if "features" not in answer:
        raise Rejected(f"boroughs: {answer.get('error', 'no features')}")
    found = [
        {"code": a["LAU2_CODE"], "number": int(a["IDN4"]), "name": a["NM4"].strip().removeprefix("Košice-"), "okres": a["NM3"].strip()}
        for a in (f["attributes"] for f in answer["features"])
    ]
    if len(found) != BOROUGHS:
        raise Rejected(f"expected {BOROUGHS} boroughs, got {len(found)}")
    if {b["number"]: b["name"] for b in found} != SCHOOLS.codes:
        raise Rejected("boroughs: numbers or names have changed")
    return found


def adds_up(name: str, values: dict[str, dict[int, int]], codes: tuple[str, ...]) -> None:
    """Every census that the boroughs have must give the number of the whole city."""
    for year in sorted({year for code in codes for year in values[code]} | {FIRST, LAST}):
        if lost := [code for code in codes if year not in values[code]]:
            raise Rejected(f"{name} {year}: nothing about {', '.join(lost)}")
        if (total := sum(values[code][year] for code in codes)) != values[CITY].get(year):
            raise Rejected(f"{name} {year}: boroughs have {total}, the city {values[CITY].get(year)}")


def summarise(get: statdata.Get, today: date) -> dict:
    listed = boroughs(get("boroughs", layer(returnGeometry="false")))
    codes = tuple(b["code"] for b in listed)
    flats, census = statdata.flats(get, (CITY, *codes)), statdata.census_residents(get, (CITY, *codes))
    adds_up("flats", flats, codes)
    adds_up("census", census, codes)
    mean_age = statdata.mean_age(get, codes)
    people = statdata.people(get, (CITY,))[CITY]
    districts = []
    for b in listed:
        ages = mean_age[b["code"]]
        if missing := {AGE_FIRST, LAST} - ages.keys():
            raise Rejected(f"mean age of {b['name']} is missing in {sorted(missing)}")
        districts.append({
            "code": str(b["number"]), "slug": slugify(b["name"]), "name": b["name"], "okres": b["okres"],
            "flats": [{"year": year, "flats": n} for year, n in sorted(flats[b["code"]].items())],
            "census": [{"year": year, "residents": n} for year, n in sorted(census[b["code"]].items())],
            "mean_age_first": ages[AGE_FIRST], "mean_age_last": ages[LAST],
        })
    districts.sort(key=lambda d: (-d["census"][-1]["residents"], d["name"]))
    return {
        "updated": today.isoformat(),
        "flats": [{"year": year, "flats": n} for year, n in sorted(flats[CITY].items())],
        "census": [{"year": year, "residents": n} for year, n in sorted(census[CITY].items())],
        "people": people,
        "ages": statdata.ages(get, CITY, people[-1]["year"]),
        "city_flats": CITY_FLATS,
        "districts": districts,
        "rows": {"people": len(people), "boroughs": len(districts)},
    }


def check(new: dict, old: dict | None) -> None:
    """Stop before a broken export replaces good totals."""
    if sum(new["ages"]) != new["people"][-1]["residents"]:
        raise Rejected("residents by year and by age do not agree")
    check_rows(new, old)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stored", action="store_true", help="use the files in data/raw/kosice/ instead of a download")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else None

    def get(name: str, address: str) -> bytes:
        if not args.stored:
            (RAW / name).write_bytes(statdata.download(address))
        return (RAW / name).read_bytes()

    new = summarise(get, date.fromisoformat(old["updated"]) if args.stored and old else date.today())
    check(new, old)
    OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"kosice: {new['rows']}, {new['people'][-1]}, flats {new['flats'][-1]}")


if __name__ == "__main__":
    main()
