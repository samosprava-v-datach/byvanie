"""Municipalities in STATdata, the database of the Statistical Office of the SR (CC BY 4.0).

The code of a municipality is the code of its district and its own number: SK0233500011 is Nitra. Košice as a whole
is SK0422_0425. Results are always {municipality: {year: value}}.
"""

import csv
import io
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from collections.abc import Callable

from common.checks import Rejected

API = "https://statdata.statistics.sk/public/api/dc/opendata/cube/dataset/"
SOURCE = "https://statdata.statistics.sk/"
CENSUSES = ("1980", "1991", "2001", "2011", "2021")
MOVEMENT = {"residents": "U_OM_0005", "born": "U_OM_0048", "died": "U_OM_0013", "arrived": "U_OM_0030", "left": "U_OM_0031"}


def url(cube: str, rows: dict[str, tuple[str, ...]], years: tuple[str, ...], fixed: dict[str, str]) -> str:
    """rows can have more values, fixed only one: the database drops a column of `fixed` with more values without an error."""
    part = lambda dimensions: urllib.parse.quote("~".join(",".join((name, "ASC", *values)) for name, values in dimensions.items()), safe=",~")
    context = part({name: (value,) for name, value in fixed.items()})
    return f"{API}{cube}/rows/{part(rows)}/columns/{part({'e_year': years})}/context/{context}?lang=SK&type=CSV"


def download(address: str) -> bytes:
    request = urllib.request.Request(address, headers={"User-Agent": "byvanie/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise Rejected(f"{address}: {error.code} {error.read()[:300].decode('utf-8', 'replace')}") from error


def parse(name: str, body: bytes, needed: set[str]) -> list[dict[str, str]]:
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    if not rows:
        raise Rejected(f"{name}: no rows")
    if missing := needed - rows[0].keys():
        raise Rejected(f"{name}: missing columns: {', '.join(sorted(missing))}")
    return [row for row in rows if row["hodnota"]]


# get(name, address) returns the body of a source, downloaded or stored
Get = Callable[[str, str], bytes]


def _values(get: Get, name: str, cube: str, codes: tuple[str, ...], years: tuple[str, ...], fixed: dict[str, str]) -> dict[str, dict[int, float]]:
    found = defaultdict(dict)
    for row in parse(name, get(name, url(cube, {"e_nuts15": codes}, years, fixed)), {"e_nuts15_code", "e_year_code", "hodnota"}):
        found[row["e_nuts15_code"]][int(row["e_year_code"])] = float(row["hodnota"])
    if lost := set(codes) - found.keys():
        raise Rejected(f"{name}: nothing about {', '.join(sorted(lost))}")
    return dict(found)


def _whole(found: dict[str, dict[int, float]]) -> dict[str, dict[int, int]]:
    return {code: {year: round(value) for year, value in years.items()} for code, years in found.items()}


def flats(get: Get, codes: tuple[str, ...]) -> dict[str, dict[int, int]]:
    """All flats in each census, empty ones too. Other sources give only the occupied ones, do not mix them."""
    return _whole(_values(get, "flats", "om7818rr", codes, CENSUSES, {
        "e_nrooms": "TOTAL", "e_buildtype": "TOTAL", "e_indic": "U_OM_0157", "e_unit": "UNIT_NR"}))


def census_residents(get: Get, codes: tuple[str, ...]) -> dict[str, dict[int, int]]:
    return _whole(_values(get, "census", "om7802rr", codes, CENSUSES, {
        "e_age": "TOTAL", "e_sex": "TOTAL", "e_indic": "U_OM_0103", "e_unit": "UNIT_PERS"}))


def mean_age(get: Get, codes: tuple[str, ...]) -> dict[str, dict[int, float]]:
    return _values(get, "mean_age", "om7052rr", codes, ("all",), {"e_sex": "TOTAL", "e_indic": "U_OM_0041", "e_unit": "UNIT_YRS"})


def people(get: Get, codes: tuple[str, ...]) -> dict[str, list[dict[str, int]]]:
    """Residents at the end of each year, and who was born, died, arrived and left."""
    body = get("people", url("om7010rr", {"e_nuts15": codes, "e_indic": tuple(MOVEMENT.values())}, ("all",), {"e_unit": "UNIT_PERS"}))
    ours = {code: name for name, code in MOVEMENT.items()}
    found = defaultdict(lambda: defaultdict(dict))
    for row in parse("people", body, {"e_nuts15_code", "e_year_code", "e_indic_code", "hodnota"}):
        found[row["e_nuts15_code"]][int(row["e_year_code"])][ours[row["e_indic_code"]]] = round(float(row["hodnota"]))
    result = {}
    for code in codes:
        years = found[code]
        if not years or any(MOVEMENT.keys() - values.keys() for values in years.values()):
            raise Rejected(f"people: incomplete years of {code}")
        result[code] = [{"year": year, **{name: years[year][name] for name in MOVEMENT}} for year in sorted(years)]
    return result


def ages(get: Get, code: str, year: int) -> list[int]:
    """Residents by age at the end of the year. The last number is for 110 years and more."""
    body = get("ages", url("om7008rr", {"e_nuts15": (code,), "e_age": ("all",)}, (str(year),), {
        "e_sex": "TOTAL", "e_indic": "U_OM_0005", "e_unit": "UNIT_PERS"}))
    found = {row["e_age_code"]: round(float(row["hodnota"])) for row in parse("ages", body, {"e_age_code", "hodnota"})}
    result = [found.get(f"AGE_Y{age}", 0) for age in range(110)] + [found.get("AGE_Y_GE110", 0)]
    if sum(result) != found.get("TOTAL"):
        raise Rejected(f"ages: {sum(result)} residents by age, {found.get('TOTAL')} in total")
    return result
