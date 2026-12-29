"""Write the pages of every city and the overview to site/."""

import json
from datetime import date
from html import escape
from importlib import import_module
from pathlib import Path

from common import homes
from common.charts import day, num, share, table
from common.city import City, Page
from common.compare import PATH as COMPARISON, compare_page
from common.texts import PRIVACY_TEXT

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
HOME = "https://samosprava-v-datach.github.io/"
ISSUES = "https://github.com/samosprava-v-datach/byvanie/issues/new?template=chyba.yml"
CONTACT = "samosprava.data.opravy@gmail.com"  # public address for reported mistakes
TOPICS = [
    (f"{HOME}municipal-tracker/", "Hlasovania v mestách a krajoch"),
    (f"{HOME}rozpocty/", "Rozpočty a dlhy miest"),
    (HOME, "Všetky témy"),
]
# Pages of our other sites about one city, by its slug
BUDGETS = {"banska-bystrica", "bratislava", "kosice", "nitra", "presov", "trencin", "trnava", "zilina"}
SPENDING = {"bratislava", "trnava"}
SCHOOLS = "https://skoly-obce.cvtisr.sk/data/materske-skoly/"


def city_modules() -> dict:
    """Every folder in cities/ that has a page. A folder is a Python package, so it has _ instead of -."""
    return {path.parent: import_module(f"cities.{path.parent.name}.page") for path in sorted((ROOT / "cities").glob("*/page.py"))}


def footer_links(root: str, city: City | None = None) -> str:
    """Links by group. The footer names topics and never lists cities, so it stays as long as it is when a city is added."""
    groups = [("Byty a obyvatelia", [(root or "./", "Všetky mestá"), (f"{root}{COMPARISON}", "Porovnanie krajských miest")]), ("Ďalšie témy", TOPICS)]
    if city:
        about = [(f"{HOME}rozpocty/{city.slug}/", "Rozpočet a dlh", BUDGETS), (f"{HOME}{city.slug}-crzp/", "Výdavky mesta", SPENDING)]
        if own := [(url, name) for url, name, slugs in about if city.slug in slugs]:
            groups.insert(0, (f"{city.name}: ďalšie údaje", own))
    return '<nav class="foot-links" aria-label="Ďalšie stránky">' + "".join(
        f'<div><b>{heading}</b><ul>{"".join(f"""<li><a href="{url}">{name}</a></li>""" for url, name in links)}</ul></div>' for heading, links in groups) + "</nav>"


def frame(page: Page, site_name: str, site_url: str, root: str, sources: str, styles: tuple[str, ...], owner: str, city: City | None = None) -> str:
    """Head, header and footer. root is the way from the page to site/."""
    sheets = "".join(f'<link rel="stylesheet" href="{root}{name}">\n' for name in ("samosprava.css", "style.css", *styles))
    scripts = "".join(f'<script src="{root}{name}"></script>\n' for name in page.scripts)
    return f"""<!doctype html>
<html lang="sk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(page.title)}</title>
<meta name="description" content="{escape(page.description)}">
<link rel="icon" href="{root}logo/favicon.svg">
{sheets}<script src="{root}theme.js"></script>
<script src="{root}report.js" defer></script>
</head>
<body>
<a class="skip" href="#obsah">Preskočiť na obsah</a>
<header class="site-head"><div class="wrap"><img src="{root}logo/logo.svg" alt=""><b><a href="{HOME}">Samospráva v dátach</a></b><span class="name"><a href="{site_url}">{site_name}</a></span><small>neoficiálny projekt</small><a class="src" href="#zdroje">Odkiaľ sú údaje</a><a class="report" href="{ISSUES}" target="_blank" rel="noopener">Nahlásiť chybu</a></div></header>
<main id="obsah">
{page.body}
</main>
<footer class="site-foot" id="zdroje"><div class="wrap">
<b>Samospráva v dátach</b>
<p class="note">Toto nie je oficiálna stránka {owner}. Zdroj: {sources}. Údaje sme spočítali a upravili. Stiahnuté {day(page.updated)}.</p>
{footer_links(root, city)}
<p>Našli ste chybu? Napíšte na <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>
</div></footer>
{scripts}</body>
</html>
"""


def city_name(city: City) -> str:
    return f"Byty a obyvatelia {city.genitive}"


def render_city(city: City, pages: dict[str, Page]) -> dict[str, str]:
    """HTML by the path of the page inside the city."""
    found = {}
    for path, page in pages.items():
        own = "../" * path.count("/")
        root = own + "../"
        found[path] = frame(page, city_name(city), own or "./", root, city.sources, (f"{city.slug}/style.css",), "mesta", city)
    return found


def overview(cities: list[tuple[City, tuple[str, int], dict]], updated: date) -> Page:
    """cities: the city, its figure and its schools.json."""
    figures = "".join(
        f'<div><dt><a href="{city.slug}/">{city_name(city)}</a>: {label}</dt><dd>{num(value)}</dd></div>' for city, (label, value), _ in cities
    )
    rows = []
    for city, _, schools in cities:
        last = schools["series"][-1]
        rows.append([
            f'<a href="{city.slug}/#deti">{escape(city.name)}</a>', str(last["year"]), num(last["capacity"]), num(last["children"]),
            f"{share(last['children'], last['capacity'])}\u00a0%", num(last["refused"]), str(share(last["refused"], last["capacity"])),
        ])
    head = ["Mesto", "Jeseň", "Miesta", "Deti", "Obsadené miesta", "Zamietnuté žiadosti", "Zamietnuté žiadosti na 100 miest"]
    body = f"""<div class="wrap intro">
<h1>Byty a obyvatelia miest</h1>
<p class="lead">Pozrite si, koľko bytov v meste pribudlo, kto v ňom býva a koľko detí tam chodí do škôlok a škôl. Každé mesto má vlastnú stránku. Vedľa seba ich nájdete v <a href="{COMPARISON}">porovnaní krajských miest</a>.</p>
<dl class="figures">{figures}</dl>
<p class="note">Údaj za Trnavu s inými mestami neporovnávajte. V Trnave ide o nové byty v bytových domoch, ktoré stavebný úrad povolil užívať, v ostatných mestách o rozdiel medzi dvoma sčítaniami. Ten nie je počtom dokončených bytov.</p>
</div>

<section>
<h2>Miesta v materských školách</h2>
<p>Údaje o škôlkach zbiera štát vo všetkých mestách rovnako, takže ich môžete porovnať.</p>
{table(head, rows, open_by_default=True)}
<p class="note">Žiadosti škôlky zamietli za predchádzajúci školský rok pre nedostatok miesta. Detí bez škôlky mohlo byť menej, lebo rodičia môžu podať žiadosť do viacerých škôlok. Zdroj: Centrum vedecko-technických informácií SR, <a href="{SCHOOLS}">Školy-obce</a>.</p>
</section>

<section id="metodika" class="text">
<h2>Súkromie</h2>
<p>{PRIVACY_TEXT}</p>
</section>"""
    return Page("Byty a obyvatelia miest", "Koľko bytov v mestách pribudlo, kto v nich býva a koľko detí chodí do škôlok a škôl.", body, updated)


def main() -> None:
    modules = city_modules()
    cities = [module.CITY for module in modules.values()]
    shown, updated, compared = [], [], []
    for folder, module in modules.items():
        pages = module.pages(folder)
        for path, html in render_city(module.CITY, pages).items():
            out = SITE / module.CITY.slug / path
            out.mkdir(parents=True, exist_ok=True)
            (out / "index.html").write_text(html, encoding="utf-8", newline="\n")
        shown.append((module.CITY, module.summary(folder), json.loads((folder / "schools.json").read_text("utf-8"))))
        compared.append((module.CITY, json.loads((folder / "homes.json").read_text("utf-8"))))
        updated.append(pages[""].updated)
    page = overview(shown, max(updated))
    sources = f'otvorené dáta miest a <a href="{SCHOOLS}">CVTI SR</a>'
    (SITE / "index.html").write_text(frame(page, page.title, "./", "", sources, (), "miest"), encoding="utf-8", newline="\n")
    comparison = compare_page(compared)
    out = SITE / COMPARISON
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(
        frame(comparison, page.title, "../", "../", f"{homes.STATDATA} a {homes.CENSUS}", (), "miest"), encoding="utf-8", newline="\n")
    print(f"Wrote site/index.html, the comparison and the pages of {', '.join(c.slug for c in cities)}")


if __name__ == "__main__":
    main()
