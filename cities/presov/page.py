"""The page about Prešov."""

from pathlib import Path

from common import statdata, town
from common.city import City, Page
from common.town import Town, summary  # noqa: F401  (build.py reads summary)

CATALOGUE = "https://egov.presov.sk/Default.aspx?NavigationState=1100:0:"
CITY = City(
    slug="presov", name="Prešov", genitive="Prešova",
    sources=f'<a href="{statdata.SOURCE}">Štatistický úrad SR</a> (CC BY 4.0), <a href="{CATALOGUE}">otvorené dáta mesta Prešov</a> (CC BY 4.0), '
            '<a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
TOWN = Town(
    city=CITY, code="SK0417524140", inside="v Prešove", into="do Prešova", people="Prešovčania", schools="prešovské",
    streets_source=f'<a href="{CATALOGUE}">otvorené dáta mesta Prešov</a>',
)


def pages(folder: Path) -> dict[str, Page]:
    return town.pages(TOWN, folder)
