"""The page about Trenčín."""

from pathlib import Path

from common import statdata, town
from common.city import City, Page
from common.town import Town, summary  # noqa: F401  (build.py reads summary)

CATALOGUE = "https://egov.trencin.sk/default.aspx?NavigationState=1100:0:"
CITY = City(
    slug="trencin", name="Trenčín", genitive="Trenčína",
    sources=f'<a href="{statdata.SOURCE}">Štatistický úrad SR</a> (CC BY 4.0), <a href="{CATALOGUE}">otvorené dáta mesta Trenčín</a>, '
            '<a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
TOWN = Town(
    city=CITY, code="SK0229505820", inside="v Trenčíne", into="do Trenčína", people="Trenčania", schools="trenčianske",
    streets_source=f'<a href="{CATALOGUE}">otvorené dáta mesta Trenčín</a>',
)


def pages(folder: Path) -> dict[str, Page]:
    return town.pages(TOWN, folder)
