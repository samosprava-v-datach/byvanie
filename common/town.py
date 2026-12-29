"""A city without boroughs of its own: the data and the page are the same for all of them.

The city writes only its names, where its streets are and, if it has more data, its own sections.
"""

import argparse
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
from statistics import quantiles

from common import homes, statdata
from common.charts import ages_chart, columns, day, dec, num, pct_growth, places_chart, plural, share, signed, table, young_chart
from common.checks import Rejected, check_rows
from common.city import City, Page
from common.egov import street_key
from common.texts import PRIVACY

FIRST, LAST = 2011, 2021  # the censuses that the page compares
SCHOOL_LISTS = "https://www.cvtisr.sk/informacie-o-skolstve/registre/zoznamy-skol-a-skolskych-zariadeni"
SCHOOL_TABLE = "https://skoly-obce.cvtisr.sk/data/materske-skoly/"


@dataclass(frozen=True)
class Town:
    city: City
    code: str  # in STATdata
    inside: str  # v Nitre
    into: str  # do Nitry
    people: str  # Nitrania
    schools: str  # nitrianske škôlky: only the adjective
    streets_source: str  # HTML, where the residents by place are from
    place: tuple[str, str, str, str] = ("ulica", "ulicu", "ulice", "ulíc")  # 1 is, 1 (whom), 2 are, 5 are
    places_heading: str = "Vaša ulica"
    age_limits: str = (
        "Za deti považujeme obyvateľov v predproduktívnom veku, za seniorov obyvateľov v poproduktívnom veku. Presné vekové hranice mesto neuvádza, "
        "preto podiel seniorov neporovnávajte s podielom ľudí vo veku 65 a viac rokov za celé mesto. "
        "V stĺpci Obyvatelia sú len ľudia s trvalým pobytom, podiely zahŕňajú aj prechodný pobyt."
    )


# Data


def collect(description: str, folder: Path, town: Town, places: Callable[[statdata.Get], dict]) -> None:
    """Write housing.json. places returns residents by street or part of the city, in the form of egov.streets().

    When they are not from the day of the download, places has their `date` too.
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--stored", action="store_true", help="use the files in data/raw/ instead of a download")
    args = parser.parse_args()
    raw, out = folder.parents[1] / "data" / "raw" / folder.name, folder / "housing.json"
    raw.mkdir(parents=True, exist_ok=True)
    old = json.loads(out.read_text("utf-8")) if out.exists() else None

    def get(name: str, address: str) -> bytes:
        if not args.stored:
            (raw / name).write_bytes(statdata.download(address))
        return (raw / name).read_bytes()

    today = date.fromisoformat(old["updated"]) if args.stored and old else date.today()
    new = summarise(get, town, places(get), today)
    check(new, old)
    out.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{folder.name}: {new['rows']}, {new['people'][-1]}, flats {new['flats'][-1]}")


def summarise(get: statdata.Get, town: Town, places: dict, today: date) -> dict:
    only = (town.code,)
    flats, census = statdata.flats(get, only)[town.code], statdata.census_residents(get, only)[town.code]
    people = statdata.people(get, only)[town.code]
    return {
        "updated": today.isoformat(),
        "flats": [{"year": year, "flats": flats[year]} for year in sorted(flats)],
        "census": [{"year": year, "residents": census[year]} for year in sorted(census)],
        "people": people, "ages": statdata.ages(get, town.code, people[-1]["year"]), "streets": places,
        "rows": {"people": len(people), "streets": len(places["listed"])},
    }


def check(new: dict, old: dict | None) -> None:
    """Stop before a broken export replaces good totals."""
    for name in ("flats", "census"):
        if not {FIRST, LAST} <= {row["year"] for row in new[name]}:
            raise Rejected(f"{name}: a census is missing")
    if sum(new["ages"]) != new["people"][-1]["residents"]:
        raise Rejected("residents by year and by age do not agree")
    check_rows(new, old)


# Page


def capital(text: str) -> str:
    return text[0].upper() + text[1:]


def cutoffs(values: list[int]) -> list[int]:
    """Four limits with about a fifth of the places in each of the five classes."""
    limits = []
    for cut in quantiles(values, n=5):
        limits.append(max(round(cut), limits[-1] + 1 if limits else 0))
    return limits


def stock_chart(rows: list[dict]) -> str:
    return columns([{"year": r["year"], "title": f"{r['year']}: {num(r['flats'])} bytov", "parts": [("a", 0, r["flats"])]} for r in rows],
                   "Počet bytov podľa sčítaní. Čísla sú v tabuľke pod grafom.")


def movement_chart(people: list[dict]) -> str:
    rows = []
    for p in people:
        natural, moved = p["born"] - p["died"], p["arrived"] - p["left"]
        rows.append({"year": p["year"], "parts": [(c, min(v, 0), max(v, 0)) for c, v in (("b half", natural), ("a half right", moved))],
                     "title": f"{p['year']}: narodení mínus zomrelí {signed(natural)}, prisťahovaní mínus odsťahovaní {signed(moved)}"})
    return columns(rows, "Prirodzený prírastok a sťahovanie podľa roku. Čísla sú v tabuľke pod grafom.")


def map_section(town: Town, data: dict, places: dict, schools: dict) -> str:
    streets = [(name, residents, share(kids, counted), share(old, counted)) for name, residents, kids, old, counted in data["streets"]["listed"]]
    limits = {"kids": cutoffs([s[2] for s in streets]), "seniors": cutoffs([s[3] for s in streets])}
    level = lambda kind, value: sum(value >= limit for limit in limits[kind])
    listed = {street_key(s[0]): s for s in streets}
    shape = "area" if places.get("areas") else "street"
    drawn = "".join(
        f'<path class="{shape}" d="{places["streets"][key]}" data-text="{escape(name)}: {num(residents)} obyvateľov, deti {kids} %, seniori {old} %"'
        f' data-k="{level("kids", kids)}" data-s="{level("seniors", old)}"/>'
        for key, (name, residents, kids, old) in listed.items() if key in places["streets"])
    other = places["rest"] + ("" if places.get("areas") else "".join(d for key, d in places["streets"].items() if key not in listed))
    lost = [name for key, (name, *_) in listed.items() if key not in places["streets"]]
    pupils, taken = "", set()
    for kind, one, who in (("primary", "základná škola", "žiakov"), ("kindergartens", "materská škola", "detí")):
        for s in schools[kind]:
            x, y = places["schools"][s["address"]]
            shift = 16 if (x, y) in taken else 0  # a kindergarten in the building of a school stands beside its mark
            taken.add((x, y))
            pupils += (f'<g class="school {kind}" style="--x:{x}px;--y:{y}px" data-text="{escape(s["address"])}, {s["founder"]} {one}: {num(s["children"])} {who}">'
                       f'<circle cx="{shift}" r="{10 if kind == "primary" else 7}"/></g>')

    def legend(kind: str, word: str) -> str:
        a = limits[kind]
        texts = [f"menej ako {a[0]}\u00a0%", *(f"{low} až {high - 1}\u00a0%" if high - low > 1 else f"{low}\u00a0%" for low, high in zip(a, a[1:])), f"{a[-1]}\u00a0% a viac"]
        return f'<p class="legend" data-for="{kind}"><span>{word}:</span>' + "".join(f'<span><i class="c{i}"></i>{t}</span>' for i, t in enumerate(texts)) + "</p>"

    names = "".join(f'<text x="{x}" y="{y}">{escape(name)}</text>' for name, x, y in places["labels"])
    ground = "".join(f'<path class="{kind}" d="{d}"/>' for kind, d in places["ground"].items())
    roads = f'<path class="other" d="{other}"/><path class="main" d="{places["main"]}"/><path class="rail" d="{places["rail"]}"/>'
    layers = f'<g class="streets">{drawn}</g>{roads}' if places.get("areas") else f'{roads}<g class="streets">{drawn}</g>'
    return f"""<section id="mapa">
<h2>Mapa mesta</h2>
<fieldset class="modes"><legend class="sr">Čo má mapa ukázať</legend>
<label><input type="radio" name="mapa" value="kids" checked> Kde býva veľa detí</label>
<label><input type="radio" name="mapa" value="seniors"> Kde býva veľa seniorov</label>
<label><input type="radio" name="mapa" value="schools"> Škôlky a školy</label>
</fieldset>
<div class="map" data-mode="kids" data-zoom-to="8">
<svg viewBox="0 0 {places["width"]} {places["height"]}" role="img" aria-label="Mapa mesta {escape(town.city.name)}. Rovnaké údaje sú v tabuľkách na tejto stránke.">
{ground}
{layers}<g class="names">{names}</g><g class="schools">{pupils}</g>
</svg>
<div class="zoom"><button type="button" data-zoom="in" aria-label="Priblížiť">+</button><button type="button" data-zoom="out" aria-label="Oddialiť">−</button></div>
</div>
<p class="picked" aria-live="polite">Kliknite na {town.place[1]} alebo značku školy.</p>
{legend("kids", "Podiel detí")}{legend("seniors", "Podiel seniorov")}
<p class="legend" data-for="schools"><span><i class="b round"></i>materská škola</span><span><i class="a round"></i>základná škola</span><span>počet detí zobrazíte kliknutím</span></p>
<p class="note">{f"V mapových podkladoch chýbajú: {escape(', '.join(lost))}. Nájdete ich v tabuľke nižšie. " if lost else ""}Mapa: © <a href="https://www.openstreetmap.org/copyright">prispievatelia OpenStreetMap</a>, ODbL.</p>
</section>"""


def children_section(town: Town, ages: list[int], year: int, schools: dict) -> str:
    small, middle = sum(ages[:3]), sum(ages[3:6])
    rows = schools["series"]
    last = rows[-1]
    now, pupils = (sum(s["children"] for s in schools[kind]) for kind in ("kindergartens", "primary"))
    value = lambda n: "–" if n is None else num(n)
    history = table(["Jeseň", "Miesta", "Deti", "Zamietnuté žiadosti za predchádzajúci školský rok"],
                    [[str(r["year"]), value(r["capacity"]), value(r["children"]), value(r["refused"])] for r in reversed(rows)])
    each = table(["Škola", "Zriaďovateľ", "Deti"], [
        [f"{word} {escape(s['address'])}", s["founder"], num(s["children"])] for kind, word in (("kindergartens", "MŠ"), ("primary", "ZŠ")) for s in schools[kind]])
    return f"""<section id="deti">
<h2>Deti, škôlky a školy</h2>
<p>Na konci roka {year} malo {town.inside} trvalý pobyt {num(middle)} detí vo veku 3 až 5 rokov a {num(small)} mladších.</p>
<p class="key"><span class="b">deti mladšie ako 3 roky</span><span class="a">staršie deti</span></p>
{young_chart(ages, "Počet detí s trvalým pobytom podľa veku od 0 do 14 rokov")}
<h3>Miesta v materských školách</h3>
<p>Na jeseň {last["year"]} mali {town.schools} škôlky spolu {num(last["capacity"])} miest a chodilo do nich {num(last["children"])} detí. Za predchádzajúci školský rok pritom pre nedostatok miesta zamietli {num(last["refused"] or 0)} žiadostí. Detí bez škôlky mohlo byť menej, lebo rodičia môžu podať žiadosť do viacerých škôlok. Voľné miesta navyše môžu byť v inej časti mesta alebo v súkromnej škôlke.</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
{places_chart(rows, "Miesta a deti v materských školách podľa roka. Čísla sú v tabuľke pod grafom.")}
{history}
<h3>Koľko detí chodí do škôlok a škôl</h3>
<p>K 15. septembru {schools["year"]} chodilo do {len(schools["kindergartens"])} materských škôl {num(now)} detí a do {len(schools["primary"])} základných škôl {num(pupils)} žiakov. Započítané sú aj deti, ktoré {town.into} dochádzajú.</p>
{each}
<p class="note">Zdroj: Centrum vedecko-technických informácií SR, <a href="{SCHOOL_TABLE}">Školy-obce</a> a <a href="{SCHOOL_LISTS}">zoznamy škôl</a>. Špeciálne školy v údajoch nie sú. Kapacitu jednotlivých škôl zdroj neuvádza.</p>
</section>"""


def places_section(town: Town, data: dict) -> str:
    one, whom, few, many = town.place
    streets = data["streets"]
    rows = "".join(
        f'<tr><td>{escape(n)}</td><td>{num(r)}</td><td data-l="Deti">{share(k, c)}\u00a0%</td><td data-l="Seniori">{share(s, c)}\u00a0%</td></tr>'
        for n, r, k, s, c in streets["listed"])
    kids, seniors, everyone = (sum(row[i] for row in streets["listed"]) for i in (2, 3, 4))
    small = streets["small"].get("streets", 0)
    left_out = (f" Do zoznamu sme nezaradili {plural(small, whom, few, many)} s menej ako 50 obyvateľmi, aby sa nedali spoznať jednotlivé domácnosti."
                if small else "")
    without = streets["without_address"]
    nowhere = f" Ďalších {num(without)} ľudí má {town.inside} trvalý pobyt bez uvedenej ulice." if without else ""
    return f"""<section>
<h2>{town.places_heading}</h2>
<form id="hladanie" role="search" data-shown="15" data-words="{one}|{few}|{many}" data-none="Nič nevyhovuje. Skúste kratší názov.">
  <label>Názov <input name="q" type="search" autocomplete="off"></label>
  <label>Zoradiť <select name="zoradit"><option value="1">Najviac obyvateľov</option><option value="2">Najvyšší podiel detí</option><option value="3">Najvyšší podiel seniorov</option><option value="0">Podľa názvu</option></select></label>
</form>
<p id="pocet" aria-live="polite">{plural(len(streets["listed"]), one, few, many)}</p>
<table class="streets"><thead><tr><th>{capital(one)}</th><th>Obyvatelia</th><th>Deti</th><th>Seniori</th></tr></thead><tbody id="zoznam">{rows}</tbody></table>
<p class="more"><button type="button" id="viac" hidden>Zobraziť všetky</button></p>
<p class="note">Stav k {day(date.fromisoformat(streets.get("date", data["updated"])))}. Zdroj: {town.streets_source}. {town.age_limits} V celom zozname tvoria deti {share(kids, everyone)}\u00a0% a seniori {share(seniors, everyone)}\u00a0%.{left_out}{nowhere}</p>
</section>"""


def change(before: int, after: int, what: str) -> str:
    """pribudlo <strong>10 bytov</strong>"""
    return f'{"pribudlo" if after >= before else "ubudlo"} <strong>{num(abs(after - before))} {what}</strong> ({signed(pct_growth(before, after))}\u00a0%)'


def render(town: Town, data: dict, schools: dict, places: dict, extra: str = "") -> str:
    """extra are the sections that only this city has. They stand after the flats."""
    flats, census = ({r["year"]: r[key] for r in data[name]} for name, key in (("flats", "flats"), ("census", "residents")))
    people, ages = data["people"], data["ages"]
    last = people[-1]
    decade = people[-10:]
    natural, moved = sum(p["born"] - p["died"] for p in decade), sum(p["arrived"] - p["left"] for p in decade)
    stock = data["flats"]
    flats_table = table(["Rok sčítania", "Byty", "Zmena od predchádzajúceho sčítania", "Obyvatelia"], [
        [str(r["year"]), num(r["flats"]), signed(r["flats"] - stock[i - 1]["flats"]) if i else "–", num(census[r["year"]]) if r["year"] in census else "–"]
        for i, r in enumerate(stock)])
    people_table = table(["Rok", "Obyvatelia", "Narodení", "Zomrelí", "Prisťahovaní", "Odsťahovaní"], [
        [str(p["year"]), *(num(p[k]) for k in ("residents", "born", "died", "arrived", "left"))] for p in reversed(people)])
    return f"""<div class="wrap intro">
<h1>{capital(town.inside)} {"pribudlo" if flats[LAST] >= flats[FIRST] else "ubudlo"} za desať rokov {num(abs(flats[LAST] - flats[FIRST]))} bytov</h1>
<p class="lead">Medzi sčítaniami v rokoch {FIRST} a {LAST} {change(flats[FIRST], flats[LAST], "bytov")}. Obyvateľov s trvalým pobytom za ten čas {change(census[FIRST], census[LAST], "").replace(" </strong>", "</strong>")}.</p>
<dl class="figures">
  <div><dt>bytov podľa sčítania v roku {LAST}</dt><dd>{num(flats[LAST])}</dd></div>
  <div><dt>obyvateľov s trvalým pobytom na konci roka {last["year"]}</dt><dd>{num(last["residents"])}</dd></div>
  <div><dt>narodených detí v roku {last["year"]}</dt><dd>{num(last["born"])}</dd></div>
</dl>
<p class="note">Príčiny z týchto údajov nevyčítate. Rozdiel medzi sčítaniami nie je počet dokončených bytov. Byt môže byť prázdny alebo prenajatý a ľudia, ktorí {town.inside} bývajú bez trvalého pobytu, v počte obyvateľov chýbajú.</p>
</div>

<section>
<h2>Ako sa mení počet bytov</h2>
<p>V roku {FIRST} bolo {town.inside} {num(flats[FIRST])} bytov, o desať rokov neskôr <strong>{num(flats[LAST])}</strong>. Na jeden byt pripadalo v roku {FIRST} v priemere {dec(census[FIRST] / flats[FIRST], 2)} obyvateľa, v roku {LAST} už {dec(census[LAST] / flats[LAST], 2)}.</p>
{stock_chart(stock)}
{flats_table}
<p class="note">Počítame všetky byty, aj neobývané. Zdroj: <a href="{statdata.SOURCE}">Štatistický úrad SR, STATdata</a>, sčítania obyvateľov, domov a bytov.</p>
</section>

{extra}

<section>
<h2>Ako sa mení počet obyvateľov</h2>
<p>V rokoch {decade[0]["year"]} až {last["year"]} {"zomrelo" if natural < 0 else "sa narodilo"} o {num(abs(natural))} obyvateľov viac, ako {"sa narodilo" if natural < 0 else "zomrelo"}. {"Odsťahovalo" if moved < 0 else "Prisťahovalo"} sa o {num(abs(moved))} ľudí viac, ako sa {"prisťahovalo" if moved < 0 else "odsťahovalo"}.</p>
<p class="key"><span class="b">narodení mínus zomrelí</span><span class="a">prisťahovaní mínus odsťahovaní</span></p>
{movement_chart(people)}
<p class="note">Stĺpec pod čiarou znamená úbytok obyvateľov. V rokoch 2001, 2011 a 2021 sa počet obyvateľov zmenil aj preto, že ho štatistici spresnili podľa sčítania. Medzi narodenými sú do roku 2011 aj deti, ktoré sa v zahraničí narodili matkám s trvalým pobytom na Slovensku, od roku 2012 už nie. Zdroj: Štatistický úrad SR, STATdata.</p>
{people_table}
</section>

<section>
<h2>Koľko rokov majú {town.people}</h2>
<p>Na konci roka {last["year"]} malo {town.inside} trvalý pobyt {num(sum(ages[:18]))} ľudí mladších ako 18 rokov. Obyvateľov vo veku 65 a viac rokov bolo {num(sum(ages[65:]))}, teda {share(sum(ages[65:]), sum(ages))}\u00a0%.</p>
{ages_chart(ages)}
</section>

{children_section(town, ages, last["year"], schools)}

{map_section(town, data, places, schools)}

{places_section(town, data)}

<section id="metodika" class="text">
<h2>Ako údaje čítať</h2>
<ul>
  <li><strong>Počet bytov.</strong> Údaje sú zo sčítaní a zahŕňajú všetky byty, obývané aj prázdne. Rozdiel medzi sčítaniami nie je počet dokončených bytov, lebo niektoré byty medzitým zanikli alebo sa začali používať inak a mohol sa zmeniť aj spôsob, akým sa byty sčítavali. Staršie sčítania platia pre hranice, ktoré malo mesto v tom čase.</li>
  <li><strong>Obyvatelia.</strong> Počítame ľudí s trvalým pobytom {town.inside}. Počty za celé mesto sú zo Štatistického úradu SR a môžu sa líšiť od evidencie mesta.</li>
  {PRIVACY}
</ul>
</section>"""


def summary(folder: Path) -> tuple[str, int]:
    """The figure on the overview of cities."""
    flats = {r["year"]: r["flats"] for r in json.loads((folder / "housing.json").read_text("utf-8"))["flats"]}
    return f"nárast počtu bytov medzi sčítaniami v rokoch {FIRST} a {LAST}", flats[LAST] - flats[FIRST]


def pages(town: Town, folder: Path, extra: str = "") -> dict[str, Page]:
    load = lambda name: json.loads((folder / f"{name}.json").read_text("utf-8"))
    data = load("housing")
    around = f"Údaj je za celý okres {town.city.name}, teda aj za okolité obce."
    extra = homes.city_sections(load("homes"), town.inside, around) + extra
    return {"": Page(
        title=f"Byty a obyvatelia {town.city.genitive}",
        description=f"Koľko bytov {town.inside} pribudlo, koľko ľudí tam býva a koľko detí chodí do škôlok a škôl.",
        body=render(town, data, load("schools"), load("map"), extra),
        updated=date.fromisoformat(data["updated"]),
        scripts=("table.js", "map.js"),
    )}
