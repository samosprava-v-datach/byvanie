"""The page about Žilina."""

import json
from pathlib import Path

from common import statdata, town
from common.charts import num
from common.city import City, Page
from common.town import Town, summary  # noqa: F401  (build.py reads summary)

CATALOGUE = "https://egov.zilina.sk/default.aspx?NavigationState=1100:0:"
CITY = City(
    slug="zilina", name="Žilina", genitive="Žiliny",
    sources=f'<a href="{statdata.SOURCE}">Štatistický úrad SR</a> (CC BY 4.0), <a href="{CATALOGUE}">otvorené dáta mesta Žilina</a>, '
            '<a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
TOWN = Town(
    city=CITY, code="SK031B517402", inside="v Žiline", into="do Žiliny", people="Žilinčania", schools="žilinské",
    streets_source=f'<a href="{CATALOGUE}">otvorené dáta mesta Žilina</a>',
)


def since_census(people: list[dict]) -> str:
    """The residents rose between the censuses and fell afterwards, so the page says what came after the last census."""
    first, last = next(p for p in people if p["year"] == town.LAST), people[-1]
    before, after = first["residents"], last["residents"]
    word = "menej" if after < before else "viac"
    return f"""<section>
<h2>Obyvatelia po sčítaní v roku {first["year"]}</h2>
<p>Na konci roka {first["year"]} malo v Žiline trvalý pobyt {num(before)} ľudí, na konci roka {last["year"]} ich bolo {num(after)}. Je to o <strong>{num(abs(after - before))} {word}</strong>.</p>
</section>"""


def pages(folder: Path) -> dict[str, Page]:
    people = json.loads((folder / "housing.json").read_text("utf-8"))["people"]
    return town.pages(TOWN, folder, since_census(people))
