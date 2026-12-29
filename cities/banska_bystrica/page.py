"""The page about Banská Bystrica."""

from pathlib import Path

from common import statdata, town
from common.city import City, Page
from common.town import Town, summary  # noqa: F401  (build.py reads summary)

CATALOGUE = "https://egov.banskabystrica.sk/Default.aspx?NavigationState=1100:0:"
CITY = City(
    slug="banska-bystrica", name="Banská Bystrica", genitive="Banskej Bystrice",
    sources=f'<a href="{statdata.SOURCE}">Štatistický úrad SR</a> (CC BY 4.0), <a href="{CATALOGUE}">otvorené dáta mesta Banská Bystrica</a>, '
            '<a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
TOWN = Town(
    city=CITY, code="SK0321508438", inside="v Banskej Bystrici", into="do Banskej Bystrice", people="Banskobystričania", schools="banskobystrické",
    streets_source=f'<a href="{CATALOGUE}">otvorené dáta mesta Banská Bystrica</a>',
)


def pages(folder: Path) -> dict[str, Page]:
    return town.pages(TOWN, folder)
