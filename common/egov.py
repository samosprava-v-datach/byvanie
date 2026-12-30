"""Exports of the CG eGOV portal, which several cities use for their open data."""

import re
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable
from datetime import datetime

from common.checks import Rejected, fold

STREETS = "Default.aspx?NavigationState=900:0::plac520:_144017_5_1"  # the same on the portal of every city
_DATE = re.compile(r"Aktualizácia údajov:\s*</span>\s*<span[^>]*>\s*(\d{1,2}\.\d{1,2}\.\d{4})\b")
STREET_COLUMNS = {"Ulica", "Na trvalom pobyte", "V predproduktívnom veku", "V produktívnom veku", "V poproduktívnom veku"}
SMALL_STREET = 50  # streets with fewer residents are not listed, so that no household can be recognised


def rows(name: str, body: bytes, needed: set[str]) -> list[dict[str, str]]:
    try:
        root = ET.fromstring(body)
    except ET.ParseError as error:
        raise Rejected(f"{name}: not a complete XML file: {error}") from error
    columns = [c.get("name", "").strip() for c in root.iter("column")]
    if missing := needed - set(columns):
        raise Rejected(f"{name}: missing columns: {', '.join(sorted(missing))}")
    found = [{c: " ".join(row.get(f"col_{i}", "").split()) for i, c in enumerate(columns)} for row in root.iter("row")]
    if not found:
        raise Rejected(f"{name}: no rows")
    return found


def page_of(export: str) -> str:
    """Address of the page that shows the date of an export."""
    return export.split("::")[0] + ":"


def data_date(name: str, page: bytes) -> str:
    """The day when the city updated the data. It can be older than the download."""
    found = set(_DATE.findall(page.decode("utf-8", "replace")))
    if len(found) != 1:
        raise Rejected(f"{name}: the portal does not show one date of the data: {', '.join(sorted(found)) or 'none'}")
    try:
        return datetime.strptime(found.pop(), "%d.%m.%Y").date().isoformat()
    except ValueError as error:
        raise Rejected(f"{name}: wrong date of the data: {error}") from error


def street_export(get: Callable[[str, str], bytes], portal: str, needed: set[str] = STREET_COLUMNS) -> tuple[str, list[dict[str, str]]]:
    """Date and rows of the residents by street. The date is read first, so it is never newer than the rows."""
    day = data_date("streets", get("streets.html", page_of(portal + STREETS)))
    return day, rows("streets", get("streets", portal + STREETS), needed)


def number(text: str) -> int:
    return int(re.sub(r"\s", "", text) or 0)


def street_key(name: str) -> str:
    """The same street is written with and without the word "Ulica" in different sources."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(?:ulica|ul|namestie|nam)\b\.?", "", fold(name)))


def streets(source: list[dict]) -> dict:
    """[name, residents, children, seniors, people in the three age groups] of each street.

    The age groups count temporary residents too, so shares must be of the last number.
    """
    listed, small, none = [], Counter(), 0
    for r in source:
        residents = number(r["Na trvalom pobyte"])
        if r["Ulica"].startswith("*"):  # people registered in the city without an address
            none += residents
        elif residents < SMALL_STREET:
            small.update(streets=1, residents=residents)
        else:
            kids, seniors = number(r["V predproduktívnom veku"]), number(r["V poproduktívnom veku"])
            listed.append([r["Ulica"], residents, kids, seniors, kids + number(r["V produktívnom veku"]) + seniors])
    return {"listed": sorted(listed, key=lambda r: (-r[1], r[0])), "small": dict(small), "without_address": none}
