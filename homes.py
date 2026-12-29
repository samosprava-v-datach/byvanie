"""Write homes.json of all cities, or of the named ones: finished flats by year and what the flats are like.

The sources are the same for every city: STATdata of the Statistical Office and the census of 2021 (scitanie.sk).
python homes.py [--stored] [trnava ...]
"""

import argparse
import json
from datetime import date
from importlib import import_module
from pathlib import Path

from common import statdata
from common.checks import Rejected
from common.city import HomeArea

ROOT = Path(__file__).resolve().parent
CENSUS = "https://www.scitanie.sk/themes/web-sodb/assets/public/disem/data/Z03_11_OK_{}_OB.json?v=10"
YEAR = "2021"
# dimension of the table and what we show: a group and the codes that belong to it. Codes that are missing here stop the script.
KINDS = {
    "buildings": ("om7818rr", "e_buildtype", {"family": ("BUILD_FAM",), "apartment": ("BUILD_APART",), "other": ("BUILD_OTH",)}),
    "rooms": ("om7818rr", "e_nrooms", {
        "1": ("BUILD_RM1",), "2": ("BUILD_RM2",), "3": ("BUILD_RM3",), "4": ("BUILD_RM4",),
        "5": ("BUILD_RM5", "BUILD_RM6", "BUILD_RM7", "BUILD_RM8", "BUILD_RM_GE9"), "unknown": ("BUILD_UNK",)}),
    "area": ("om7820rr", "e_sqmetrs", {
        "0": ("SQM_LT30", "SQM_30-40"), "40": ("SQM_40-50", "SQM_50-60"), "60": ("SQM_60-80",), "80": ("SQM_80-100",),
        "100": ("SQM_100-120", "SQM_120-150", "SQM_GE150"), "unknown": ("SQM_UNK",)}),
    "owners": ("om7819rr", "e_ownerb", {
        "flat": ("OWN_OWN",), "house": ("OWN_HOU",), "city": ("OWN_MUN",), "cooperative": ("OWN_COH",), "rented": ("OWN_RNT",),
        "other": ("OWN_SER", "OWN_FOC", "OWN_OTH"), "unknown": ("OWN_UNK",)}),
}


def grouped(name: str, body: bytes, dimension: str, groups: dict[str, tuple[str, ...]]) -> dict[str, dict[str, int]]:
    """Flats of each municipality by group."""
    where = {code: group for group, codes in groups.items() for code in codes}
    found, totals = {}, {}
    for row in statdata.parse(name, body, {"e_nuts15_code", f"{dimension}_code", "hodnota"}):
        place, code, value = row["e_nuts15_code"], row[f"{dimension}_code"], round(float(row["hodnota"]))
        if code == "TOTAL":
            totals[place] = value
        elif code in where:
            found.setdefault(place, dict.fromkeys(groups, 0))[where[code]] += value
        else:
            raise Rejected(f"{name}: unknown item {code}")
    for place, values in found.items():
        if sum(values.values()) != totals.get(place):
            raise Rejected(f"{name}: groups of {place} do not add up to {totals.get(place)}")
    return found


def registered(bodies: list[bytes]) -> dict[str, tuple[str, dict[str, int]]]:
    """Name of each municipality, and its flats with and without a person who has permanent residence there."""
    found = {}
    for body in bodies:
        content = json.loads(body)["table"]
        if [content["names"][k]["name"] for k in ("1", "2")] != ["áno", "nie"]:
            raise Rejected("census: the meaning of the columns has changed")
        for code, row in content["data"].items():
            found[code] = (row["name"], {"yes": int(row["types"]["1"]["value"]), "no": int(row["types"]["2"]["value"])})
    return found


def finished(body: bytes, districts: tuple[str, ...]) -> list[dict[str, int]]:
    years: dict[int, dict[str, int]] = {}
    for row in statdata.parse("finished", body, {"e_nuts14_code", "e_year_code", "hodnota"}):
        years.setdefault(int(row["e_year_code"]), {})[row["e_nuts14_code"]] = round(float(row["hodnota"]))
    if short := [year for year, values in years.items() if values.keys() != set(districts)]:
        raise Rejected(f"finished: a district is missing in {short}")
    return [{"year": year, "flats": sum(years[year].values())} for year in sorted(years)]


def collect(get: statdata.Get, area: HomeArea, boroughs: dict[int, str], today: date) -> dict:
    census = registered([get(f"registered_{d}", CENSUS.format(d)) for d in area.districts])
    # The code of a municipality in STATdata is the code of its district and its own number.
    places = {code: name for number, name in boroughs.items() for code in census if code.endswith(str(number))}
    if len(places) != len(boroughs):
        raise Rejected(f"census: {len(places)} municipalities found, {len(boroughs)} expected")
    asked = tuple(places) if len(places) == 1 else (area.code, *places)
    kinds = {}
    for kind, (cube, dimension, groups) in KINDS.items():
        fixed = {"e_nrooms": "TOTAL", "e_buildtype": "TOTAL"} if cube == "om7818rr" else {"e_buildtype": "TOTAL"}
        fixed = {k: v for k, v in fixed.items() if k != dimension} | {"e_indic": "U_OM_0157", "e_unit": "UNIT_NR"}
        address = statdata.url(cube, {"e_nuts15": asked, dimension: ("all",)}, (YEAR,), fixed)
        kinds[kind] = grouped(kind, get(kind, address), dimension, groups)

    def one(code: str) -> dict:
        counted = census[code][1] if code in census else {k: sum(census[c][1][k] for c in places) for k in ("yes", "no")}
        own = {kind: kinds[kind][code] for kind in KINDS} | {"registered": counted}
        if len(sums := {sum(values.values()) for values in own.values()}) != 1:
            raise Rejected(f"{code}: the sources have different numbers of flats: {sorted(sums)}")
        return own

    address = statdata.url("st3004rr", {"e_nuts14": area.districts}, ("all",), {"e_indic": "U_ST_0042", "e_unit": "UNIT_NR"})
    around = statdata.people(lambda _, a: get("around", a), area.districts)
    flats, residents = statdata.flats(get, (area.code,))[area.code], statdata.census_residents(get, (area.code,))[area.code]
    people, ages = statdata.people(get, (area.code,))[area.code][-1], statdata.mean_age(get, (area.code,))[area.code]
    city = one(area.code)
    if sum(city["registered"].values()) != flats[int(YEAR)]:
        raise Rejected("the number of flats in the city does not agree")
    return {
        "updated": today.isoformat(), "finished": finished(get("finished", address), area.districts),
        "around": [{"year": rows[0]["year"], "residents": sum(r["residents"] for r in rows)} for rows in zip(*around.values())],
        "flats": {str(y): flats[y] for y in (2011, 2021)}, "census": {str(y): residents[y] for y in (2011, 2021)},
        "residents": {"year": people["year"], "count": people["residents"]}, "mean_age": {"year": max(ages), "age": ages[max(ages)]},
        "city": city, "boroughs": {name: one(code) for code, name in places.items()} if len(places) > 1 else {},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cities", nargs="*")
    parser.add_argument("--stored", action="store_true", help="use the files in data/raw/ instead of a download")
    args = parser.parse_args()
    known = [p.parent.name for p in sorted((ROOT / "cities").glob("*/collect.py"))]
    if unknown := set(args.cities) - set(known):
        raise SystemExit(f"unknown cities: {', '.join(sorted(unknown))}")
    failed = []
    for name in args.cities or known:
        module, out = import_module(f"cities.{name}.collect"), ROOT / "cities" / name / "homes.json"
        raw = ROOT / "data" / "raw" / name / "homes"
        raw.mkdir(parents=True, exist_ok=True)

        def get(source: str, address: str) -> bytes:
            if not args.stored:
                (raw / source).write_bytes(statdata.download(address))
            return (raw / source).read_bytes()

        today = date.fromisoformat(json.loads(out.read_text("utf-8"))["updated"]) if args.stored and out.exists() else date.today()
        try:
            data = collect(get, module.HOMES, module.SCHOOLS.codes, today)
        except (Rejected, OSError) as error:
            print(f"{name}: {error}")
            failed.append(name)
            continue
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(name, data["flats"], data["city"]["registered"], data["finished"][-2:])
    if failed:
        raise SystemExit(f"Kept the old data of: {', '.join(failed)}")


if __name__ == "__main__":
    main()
