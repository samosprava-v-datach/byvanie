"""The page about Nitra."""

from pathlib import Path

from common import statdata, town
from common.city import City, Page
from common.town import Town, summary  # noqa: F401  (build.py reads summary)

LEXICON = "https://www.scitanie.sk/statisticky-lexikon-obci"
BORDERS = "https://data.gov.sk/dataset/register-zakladnych-sidelnych-jednotiek"
CITY = City(
    slug="nitra", name="Nitra", genitive="Nitry",
    sources=f'<a href="{statdata.SOURCE}">Štatistický úrad SR</a> (CC BY 4.0), <a href="{LEXICON}">Štatistický lexikón obcí SR 2021</a>, '
            f'<a href="{BORDERS}">Slovenská agentúra životného prostredia</a> (hranice častí mesta, CC BY 4.0), '
            '<a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
TOWN = Town(
    city=CITY, code="SK0233500011", inside="v Nitre", into="do Nitry", people="Nitrania", schools="nitrianske",
    streets_source=f'<a href="{LEXICON}">Štatistický lexikón obcí SR 2021</a>. Novšie údaje za časti mesta sme nenašli. '
                   f'Hranice častí na mape sú z roku 2010 z <a href="{BORDERS}">Registra základných sídelných jednotiek</a>',
    place=("časť mesta", "časť mesta", "časti mesta", "častí mesta"), places_heading="Vaša časť mesta",
    age_limits="Za deti považujeme obyvateľov vo veku 0 až 14 rokov, za seniorov obyvateľov vo veku 65 a viac rokov.",
)
REPORT = "https://www.stitare.sk/modules/file_storage/download.php?file=93232b72%7C658&amp;inline=1"
BORDER_CHANGE = f"""<section>
<h2>Zmena hraníc mesta</h2>
<p>Od 1. januára 2003 sú Štitáre samostatnou obcou, dovtedy patrili k Nitre. Preto v roku 2003 klesol počet obyvateľov mesta viac, ako vyplýva z narodení, úmrtí a sťahovania. Na konci toho roka mali Štitáre 587 obyvateľov.</p>
<p class="note">Zdroj: <a href="{REPORT}">výročná správa obce Štitáre za rok 2017</a> a Štatistický úrad SR, STATdata.</p>
</section>"""


def pages(folder: Path) -> dict[str, Page]:
    return town.pages(TOWN, folder, BORDER_CHANGE)
