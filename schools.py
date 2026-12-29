# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx", "xlrd"]
# ///
"""Write schools.json of all cities, or of the named ones: kindergarten places by year and children in every school.

Run once a year, in December, when the state education centre (CVTI) publishes new files:
uv run schools.py 2026 [trnava ...]
"""

import argparse
import json
import re
from collections import defaultdict
from importlib import import_module
from pathlib import Path

import httpx
import xlrd

from common.checks import Rejected
from common.city import SchoolArea

ROOT = Path(__file__).resolve().parent
SITE = "https://skoly-obce.cvtisr.sk/"
LISTS = {"kindergartens": "zoznam_materske_skoly.xls", "primary": "zoznam_zakladne-skoly.xls"}
FIRST_YEAR = 2018  # capacity is known since then
FOUNDERS = {"1": "štátna", "2": "mestská", "3": "krajská", "5": "súkromná", "6": "cirkevná", "8": "štátna"}
FIELDS = {"capacity": "kapacita_skol", "children": "deti", "applied": "ziadosti_o_prijatie", "refused": "zamietnute_ziadosti"}


def table_rows(client: httpx.Client, search: str) -> list[dict]:
    """The table on the page Školy-obce, asked in the same way as its filter does it."""
    page = client.get(SITE + "data/materske-skoly/").raise_for_status().text
    config = json.loads(re.search(r"var SO_Config\s*=\s*({.*?});", page)[1])
    rows, number, last = [], 1, 1
    while number <= last:
        form = {"table": "materske_skoly", "token": config["token"], "filter[0][field]": "obec", "filter[0][type]": "like",
                "filter[0][value]": search, "page": str(number), "size": "100"}
        answer = client.post(config["ajax_url"], data=form).raise_for_status().json()
        last = answer["last_page"]
        rows += answer["data"]
        number += 1
    return rows


def by_year(rows: list[dict], codes: set[int]) -> list[dict]:
    years: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        if int(row["kod_obce"]) in codes and int(row["rok"]) >= FIRST_YEAR:
            for ours, theirs in FIELDS.items():
                if row[theirs] is not None:
                    years[int(row["rok"])][ours] += int(row[theirs])
    return [{"year": y, **{k: years[y].get(k) for k in FIELDS}} for y in sorted(years)]


def borough(place: str, names: list[str]) -> str:
    """The list writes boroughs in several ways: "Bratislava - mestská časť Rača", "Bratislava-Rača"."""
    cleaned = re.sub(r"^\w+\s*[-–]\s*(?:mestská časť\s+)?", "", place.strip())
    if cleaned in names:  # "Devín" is also the start of "Devínska Nová Ves"
        return cleaned
    return next((name for name in names if name.startswith(cleaned)), cleaned)


def sheet_rows(body: bytes) -> list[dict[str, str]]:
    sheet = xlrd.open_workbook(file_contents=body).sheet_by_index(0)
    head = [str(v) for v in sheet.row_values(1)]
    return [dict(zip(head, (str(v).strip() for v in sheet.row_values(i)))) for i in range(2, sheet.nrows)]


def listed(rows: list[dict], area: SchoolArea, year: int) -> list[dict]:
    names = list(area.codes.values())
    rows = [r for r in rows if r["okres"] in area.counties and area.town in (None, r["miesto"]) and r["rok"] == str(year)]
    if unknown := {r["zriadz"] for r in rows} - FOUNDERS.keys():
        raise Rejected(f"unknown founders: {', '.join(sorted(unknown))}")
    found = [
        {
            **({"district": borough(r["miesto"], names)} if len(names) > 1 else {}),
            "address": r["ulica"], "founder": FOUNDERS[r["zriadz"]], "children": int(float(r["ziaci"])),
        }
        for r in rows
    ]
    if len(found) < area.minimum:
        raise Rejected(f"only {len(found)} schools found, the format of the file has probably changed")
    return sorted(found, key=lambda s: (-s["children"], s.get("district", ""), s["address"]))


def collect(area: SchoolArea, table: list[dict], lists: dict[str, list[dict]], year: int) -> dict:
    data = {"year": year, "series": by_year(table, set(area.codes))}
    schools = {kind: listed(rows, area, year) for kind, rows in lists.items()}
    if len(area.codes) == 1:
        return data | schools
    series = {name: by_year(table, {code}) for code, name in area.codes.items()}
    latest = data["series"][-1]["year"]
    totals = {}
    for name in area.codes.values():
        last = next((r for r in series[name] if r["year"] == latest), {})
        own = {kind: [s["children"] for s in schools[kind] if s["district"] == name] for kind in schools}
        totals[name] = {
            "kindergartens": len(own["kindergartens"]), "kg_children": sum(own["kindergartens"]),
            "kg_capacity": last.get("capacity") or 0, "kg_refused": last.get("refused") or 0,
            "primary": len(own["primary"]), "primary_children": sum(own["primary"]),
        }
    return data | {"series_by_district": series} | schools | {"by_district": totals}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("year", type=int, help="year of the CVTI files, for example 2026")
    parser.add_argument("cities", nargs="*")
    parser.add_argument("--insecure", action="store_true", help="skip TLS verification if local clock is skewed")
    args = parser.parse_args()
    known = [p.parent.name for p in sorted((ROOT / "cities").glob("*/collect.py"))]
    if unknown := set(args.cities) - set(known):
        raise SystemExit(f"unknown cities: {', '.join(sorted(unknown))}")
    failed = []
    with httpx.Client(timeout=120, follow_redirects=True, verify=not args.insecure) as client:
        lists = {
            kind: sheet_rows(client.get(f"{SITE}wp-content/uploads/{args.year}/12/{name}").raise_for_status().content)
            for kind, name in LISTS.items()
        }
        for name in args.cities or known:
            area = import_module(f"cities.{name}.collect").SCHOOLS
            try:
                data = collect(area, table_rows(client, area.search), lists, args.year)
            except (Rejected, httpx.HTTPError) as error:
                print(f"{name}: {error}")
                failed.append(name)
                continue
            (ROOT / "cities" / name / "schools.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(name, data["series"][-1], {kind: (len(data[kind]), sum(s["children"] for s in data[kind])) for kind in LISTS})
    if failed:
        raise SystemExit(f"Kept the old data of: {', '.join(failed)}")


if __name__ == "__main__":
    main()
