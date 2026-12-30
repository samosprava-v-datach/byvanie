"""Download the city's exports and write the totals to housing.json.

Only totals, large projects and the companies behind them leave data/raw/: the source rows also name persons.
"""

import argparse
import json
import re
import sys
import urllib.request
from collections import Counter
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.checks import Rejected, check_rows, fold  # noqa: E402
from common.city import HomeArea, SchoolArea  # noqa: E402
from common.egov import STREET_COLUMNS, data_date, number, page_of, rows, streets  # noqa: E402

FOLDER = Path(__file__).resolve().parent
RAW = FOLDER.parents[1] / "data" / "raw" / "trnava"
OUT = FOLDER / "housing.json"
PLACES = FOLDER / "places.json"
PERMITS = FOLDER / "permits.json"  # permits matched with approvals by hand
SUPPLIERS = "https://samosprava-v-datach.github.io/trnava-crzp/data/dodavatelia.json"  # the sister site about city spending
_BASE = "https://egov.trnava.sk/Default.aspx?NavigationState="
# https://egov.trnava.sk/default.aspx?NavigationState=1100:0: (numbers 5, 7, 7 and 18 of the list), CC BY
SOURCES = {
    "population": (_BASE + "880:0::plac2009:_144107_5_1", {
        "Rok", "Počet občanov spolu", "Zomrelých", "Narodených", "Prisťahovaných", "Odsťahovaných"}),
    "streets": (_BASE + "900:0::plac520:_144017_5_1", STREET_COLUMNS),
    "ages": (_BASE + "920:0::plac1140:_144053_5_1", {"Vek", "Počet občanov v danom veku"}),
    "buildings": (_BASE + "830:0::plac2126:_144118_5_1", {
        "Typ správ. konania", "Druh správ. konania", "Konanie", "Investor (meno, IČO)", "Názov stav. objektu", "Charakter stav. objektu", "Počet bytov",
        "Dátum rozhod."}),
}
HOMES = HomeArea(code="SK0217506745", districts=("SK0217",))
SCHOOLS = SchoolArea(search="Trnava", codes={506745: "Trnava"}, counties=frozenset({"207"}), minimum=10, town="Trnava")
# Flats of 2006 and 2007 include parts of projects in the village of Zavar that do not name it.
FIRST_YEAR = 2008
LARGE = 50  # flats in a project that is named on the page
# Changes of an existing house can repeat flats that are already there, so only these count.
NEW = {"BD-novostavba": "bd", "BD-vytvoreni b.j": "bd", "RD-novostavba": "rd", "RD-vytvorenie sam.b.j": "rd"}
FINISHED = {"Kolaudačné konanie", "Kolaudačné osvedčenie-zákon 25/2025"}
PERMITTED = {"Stavebné konanie", "Stavebný zámer-zákon 25/2025"}
_NOT_A_NEW_PERMIT = re.compile("predĺženie|zmena stavby|zamietnutie", re.I)

REVIEW_FROM = 2018  # permits since this year are matched by hand
REVIEW_SIZE = 20
SITES_FROM = 2016  # finished buildings on the map
BUILDER_SIZE = 50  # flats of a builder who is named on the page
# Companies with a common name, usually one for each building. A common name does not prove a common owner.
GROUPS = {"arboria": "Arboria", "miko": "MIKO", "terra trnavia": "Terra Trnavia"}
_COMPANY = re.compile(r"([^()]+?),?\s*\(IČO:\s*(\d{8})\)")
_FORM = re.compile(r"(?:spol\. s ?r\.? ?o\.?|s\. ?r\. ?o\.?|a\. ?s\.)$")
# The general rule would cut a name with a comma inside.
_FULL_NAME = {"36226904": "ESM-YZAMER, energetické služby a monitoring s.r.o."}


def decided(row: dict) -> date | None:
    try:
        return datetime.strptime(row["Dátum rozhod."], "%d.%m.%Y").date()
    except ValueError:
        return None


def companies(text: str) -> list[tuple[str, str]]:
    """(name, IČO) of the companies among the investors. A person can stand before a company, so only the last name counts."""
    found = []
    for before, ico in _COMPANY.findall(text):
        parts = [p.strip() for p in before.split(",") if p.strip()]
        name = ", ".join(parts[-2:]) if len(parts) > 1 and _FORM.fullmatch(parts[-1]) else parts[-1]
        if _FORM.search(name):
            found.append((_FULL_NAME.get(ico, name), ico))
    return found


def builders(buildings: list[dict], today: date) -> dict:
    """Finished flats in apartment buildings of the ten newest full years, by the investor named in the approval."""
    groups, total = {}, 0
    for row in buildings:
        day = decided(row)
        if (not day or not today.year - 10 <= day.year < today.year or row["Typ správ. konania"] not in FINISHED
                or NEW.get(row["Charakter stav. objektu"]) != "bd" or "zavar" in fold(row["Názov stav. objektu"])):
            continue
        count = number(row["Počet bytov"])
        total += count
        named = companies(row["Investor (meno, IČO)"])
        if not named:
            continue
        name = " a ".join(n for n, _ in named)
        group = next((label for start, label in GROUPS.items() if fold(name).startswith(start)), None)
        entry = groups.setdefault(group or tuple(i for _, i in named), {"name": group or name, "icos": [], "flats": 0})
        entry["flats"] += count
        entry["icos"] = sorted({*entry["icos"], *(i for _, i in named)})
    large = [g for g in groups.values() if g["flats"] >= BUILDER_SIZE]
    return {"total": total, "large": sorted(large, key=lambda g: (-g["flats"], g["name"]))}


def permits(buildings: list[dict], review: dict) -> list[dict]:
    """Permits for large buildings that are not finished. Stops when a decision has not been matched by hand."""
    rows = {row["Konanie"]: row for row in buildings}
    known = set(review["reviewed"]) | {i for p in review["projects"] for i in (p["permit"], *p["finished"], *p["extended"])}
    if missing := known - set(rows):
        raise Rejected(f"decisions in permits.json are not in the export: {', '.join(sorted(missing))}")
    for key, row in rows.items():
        day = decided(row)
        if key in known or not day or day.year < REVIEW_FROM or NEW.get(row["Charakter stav. objektu"]) != "bd":
            continue
        extension = row["Typ správ. konania"] in PERMITTED and "predĺženie" in row["Druh správ. konania"]
        permit = (row["Typ správ. konania"] in PERMITTED and not _NOT_A_NEW_PERMIT.search(row["Druh správ. konania"])
                  and number(row["Počet bytov"]) >= REVIEW_SIZE)
        if row["Typ správ. konania"] in FINISHED or extension or permit:
            raise Rejected(f"add this decision to permits.json: {key}, {row['Dátum rozhod.']}, "
                           f"{row['Druh správ. konania']}, {row['Počet bytov'] or '?'} flats, {row['Názov stav. objektu']}")
    found = []
    for p in review["projects"]:
        if p["complete"]:
            continue
        row = rows[p["permit"]]
        found.append({
            "name": p["name"], "year": decided(row).year, "flats": number(row["Počet bytov"]),
            "finished": sum(number(rows[i]["Počet bytov"]) for i in p["finished"]),
            "extended": [decided(rows[i]).year for i in p["extended"]],
            "plan": row["Typ správ. konania"] == "Stavebný zámer-zákon 25/2025",
            "companies": [n for n, _ in companies(row["Investor (meno, IČO)"])],
        })
    return sorted(found, key=lambda p: (p["year"], -(p["flats"] - p["finished"]), p["name"]))


def sites(buildings: list[dict], places: dict, unfinished: list[dict]) -> list[dict]:
    """Finished and permitted flats of each place on the map. Stops when a large building has no place."""
    rows = {row["Konanie"]: row for row in buildings}
    left = {p["name"]: p["flats"] - p["finished"] for p in unfinished}
    placed = {i for s in places["sites"] for i in s["finished"]}
    for key, row in rows.items():
        day = decided(row)
        if (row["Typ správ. konania"] in FINISHED and NEW.get(row["Charakter stav. objektu"]) == "bd" and day and day.year >= SITES_FROM
                and number(row["Počet bytov"]) >= LARGE and key not in placed):
            raise Rejected(f"add this building to places.json: {key}, {row['Názov stav. objektu']}")
    if lost := set(left) - {p for s in places["sites"] for p in s["projects"]} - set(places["unplaced"]):
        raise Rejected(f"add these projects to places.json: {', '.join(sorted(lost))}")
    return [{
        "name": s["name"], "finished": sum(number(rows[i]["Počet bytov"]) for i in s["finished"]),
        "left": sum(left.get(p, 0) for p in s["projects"]),
    } for s in places["sites"]]


def with_counts(buildings: list[dict], review: dict) -> tuple[list[dict], list[dict]]:
    """Fill in the flats of approvals that have no number, from their permits. Stops when the city has added a number."""
    rows = {row["Konanie"]: row for row in buildings}
    filled, notes = {}, []
    for key, entry in review["counts"].items():
        if missing := {key, *entry["permits"]} - set(rows):
            raise Rejected(f"decisions in `counts` of permits.json are not in the export: {', '.join(sorted(missing))}")
        if number(rows[key]["Počet bytov"]):
            raise Rejected(f"the export now has the number of flats of {key}, remove it from `counts` in permits.json")
        parts = [number(rows[i]["Počet bytov"]) for i in entry["permits"]]
        filled[key] = str(sum(parts))
        notes.append({"name": entry["name"], "year": decided(rows[key]).year, "flats": sum(parts), "permits": parts})
    return [row | {"Počet bytov": filled[row["Konanie"]]} if row["Konanie"] in filled else row for row in buildings], notes


def flats(buildings: list[dict], today: date) -> dict:
    """New flats per year of decision, and the large projects among the finished ones."""
    years = {y: {"year": y, "bd": 0, "rd": 0, "permits": 0, "unknown": 0} for y in range(FIRST_YEAR, today.year + 1)}
    large, elsewhere = [], 0
    for row in buildings:
        kind = NEW.get(row["Charakter stav. objektu"])
        finished = row["Typ správ. konania"] in FINISHED
        permitted = row["Typ správ. konania"] in PERMITTED and not _NOT_A_NEW_PERMIT.search(row["Druh správ. konania"])
        day = decided(row)
        year = years.get(day.year) if day else None
        if not kind or not year or not (finished or permitted):
            continue
        count = number(row["Počet bytov"])
        if "zavar" in fold(row["Názov stav. objektu"]):
            elsewhere += count if finished else 0
            continue
        if permitted:
            year["permits"] += count
            continue
        year[kind] += count
        year["unknown"] += not count
        if kind == "bd" and count >= LARGE:
            large.append({"year": year["year"], "name": row["Názov stav. objektu"], "flats": count})
    large.sort(key=lambda p: (-p["year"], -p["flats"], p["name"]))
    return {"years": list(years.values()), "large": large, "elsewhere": elsewhere}


def population(source: list[dict]) -> list[dict]:
    """Residents at the end of each year. The newest year is not over."""
    found = [{
        "year": int(r["Rok"]), "residents": number(r["Počet občanov spolu"]), "born": number(r["Narodených"]),
        "died": number(r["Zomrelých"]), "arrived": number(r["Prisťahovaných"]), "left": number(r["Odsťahovaných"]),
    } for r in source]
    return sorted(found, key=lambda r: r["year"])


def summarise(source: dict[str, list[dict]], today: date, day: date, review: dict, places: dict, suppliers: set[str]) -> dict:
    """day is the date of the data on the portal, which can be older than the download today."""
    ages = Counter()
    for r in source["ages"]:
        ages[number(r["Vek"])] += number(r["Počet občanov v danom veku"])
    buildings, counted = with_counts(source["buildings"], review)
    built = builders(buildings, day)
    for group in built["large"]:  # link one company to its page about city money
        group["supplier"] = group["icos"][0] if len(group["icos"]) == 1 and group["icos"][0] in suppliers else None
    unfinished = permits(buildings, review)
    return {
        "updated": today.isoformat(), "date": day.isoformat(), "flats": flats(buildings, day), "counted": counted,
        "builders": built, "permits": unfinished, "sites": sites(buildings, places, unfinished), "population": population(source["population"]),
        "ages": [ages[a] for a in range(max(ages) + 1)], "streets": streets(source["streets"]),
        "rows": {name: len(found) for name, found in source.items()},
    }


def check(new: dict, old: dict | None) -> None:
    """Stop before a broken export replaces good totals."""
    if new["population"][-1]["residents"] != sum(new["ages"]):
        raise Rejected("residents by year and by age do not agree")
    for a, b in zip(new["population"], new["population"][1:]):
        change = b["born"] - b["died"] + b["arrived"] - b["left"]
        if abs(a["residents"] + change - b["residents"]) > 1000:
            raise Rejected(f"residents of {b['year']} do not follow from the year before")
    check_rows(new, old)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stored", action="store_true", help="use the files in data/raw/trnava/ instead of a download")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else None
    bodies, portal = {}, {}
    for name, (url, _) in SOURCES.items():
        # The page with the date is read first, so the date is never newer than the rows
        for found, end, address in ((portal, "html", page_of(url)), (bodies, "xml", url)):
            if args.stored:
                found[name] = (RAW / f"{name}.{end}").read_bytes()
            else:
                with urllib.request.urlopen(address, timeout=180) as response:
                    found[name] = response.read()
    day = date.fromisoformat(min(data_date(name, page) for name, page in portal.items()))
    stored = RAW / "suppliers.json"
    if args.stored:
        body = stored.read_bytes()
    else:
        with urllib.request.urlopen(SUPPLIERS, timeout=60) as response:
            body = response.read()
    suppliers = {row[0] for row in json.loads(body)}
    review = json.loads(PERMITS.read_text("utf-8"))
    today = date.fromisoformat(old["updated"]) if args.stored and old else date.today()
    new = summarise({name: rows(name, body, SOURCES[name][1]) for name, body in bodies.items()}, today, day, review, json.loads(PLACES.read_text("utf-8")), suppliers)
    check(new, old)
    stored.write_bytes(body)
    for name, body in bodies.items():
        (RAW / f"{name}.xml").write_bytes(body)
        (RAW / f"{name}.html").write_bytes(portal[name])
    OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(", ".join(f"{name}: {count}" for name, count in new["rows"].items()))


if __name__ == "__main__":
    main()
