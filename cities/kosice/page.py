"""The page about Košice and the pages of its 22 boroughs."""

import json
from datetime import date
from html import escape
from pathlib import Path

from common import homes
from common.charts import ages_chart, bars, columns, day, dec, num, pct_growth, places_chart, plural, share, signed, table, young_chart
from common.checks import fold
from common.city import City, Page
from common.statdata import SOURCE
from common.texts import PRIVACY

CATALOGUE = "https://opendata.kosice.sk/"
SCHOOL_TABLE = "https://skoly-obce.cvtisr.sk/data/materske-skoly/"
SCHOOL_LISTS = "https://www.cvtisr.sk/informacie-o-skolstve/registre/zoznamy-skol-a-skolskych-zariadeni"
SOCIAL_FLATS = "https://static.kosice.sk/s/b479bff34b8b3a06eac113ee3"
STATISTICS = f'<a href="{SOURCE}">Štatistický úrad SR, STATdata</a>'
CITY = City(
    slug="kosice", name="Košice", genitive="Košíc",
    sources=f'{STATISTICS} (CC BY 4.0), <a href="{CATALOGUE}">otvorené dáta mesta Košice</a> (CC BY 4.0), <a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a '
            '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
FIRST, LAST, AGE_FIRST = 2011, 2021, 2001  # what collect.py compares
FLATS = ("byt", "byty", "bytov")
RESIDENTS = ("obyvateľ", "obyvatelia", "obyvateľov")
NBSP = "\u00a0"

# Classes of the map for the 22 boroughs: a place belongs to the last class whose limit it reaches. d is a fall, c a rise or an amount.
CLASSES = {
    "flats": [(None, "d2", "úbytok"), (0, "c0", "rast do 10 %"), (10, "c1", "10 až 25 %"), (25, "c2", "25 až 45 %"), (45, "c4", "45 % a viac")],
    "pop": [(None, "d2", "úbytok o viac ako 8 %"), (-8, "d1", "úbytok do 8 %"), (0, "c0", "rast do 15 %"), (15, "c2", "15 až 25 %"), (25, "c4", "25 % a viac")],
    "age": [(None, "c0", "menej ako 37 rokov"), (37, "c1", "37 až 39,5 roka"), (39.5, "c2", "39,5 až 41,5 roka"), (41.5, "c3", "41,5 až 43,4 roka"), (43.4, "c4", "43,4 roka a viac")],
    "schools": [(None, "c0", "žiadne"), (1, "c1", "menej ako 100"), (100, "c2", "100 až 999"), (1000, "c3", "1 000 až 3 499"), (3500, "c4", "3 500 a viac")],
}
LABEL_SIZES = (24, 36)  # size of the names on the map in style.css: wide screen, phone
ZOOMS = (1, 2, 4, 8)


# Words. Some boroughs grow and some shrink, so no sentence can assume a rise.


def growth(before: int, after: int) -> float:
    return (after - before) / before * 100


def pct(before: int, after: int) -> str:
    """+8 %, but a change that rounds to zero is not written as zero."""
    rounded = pct_growth(before, after)
    return f"{signed(rounded)}{NBSP}%" if rounded or before == after else f"menej ako 1{NBSP}%"


def change(before: int, after: int, words: tuple[str, str, str]) -> str:
    """pribudlo 10 bytov, ubudli 3 byty, ubudol 1 byt"""
    n = abs(after - before)
    if not n:
        return f"sa počet {words[2]} nezmenil"
    ending = "ol" if n == 1 else "li" if n <= 4 else "lo"
    return f"{'pribud' if after > before else 'ubud'}{ending} {plural(n, *words)}"


def strong_change(before: int, after: int, words: tuple[str, str, str]) -> str:
    verb, _, rest = change(before, after, words).partition(" ")
    return f"{verb} <strong>{rest}</strong>" if before != after else f"{verb} {rest}"


def moved_by(before: int, after: int, middle: str = "") -> str:
    """The number of flats "sa zvýšil o 8 %". The middle stands after "sa"."""
    if before == after:
        return f"sa {middle}nezmenil"
    return f"sa {middle}{'zvýšil' if after > before else 'znížil'} o {pct(before, after).lstrip('+−')}"


def verb(before: int, after: int) -> str:
    return "pribudlo" if after >= before else "ubudlo"


def names(places: list[str]) -> str:
    """Staré Mesto, Západ a Juh"""
    return " a ".join(filter(None, (", ".join(places[:-1]), places[-1])))


def ends(rows: list[dict], key: str) -> tuple[int, int]:
    """The first and the last compared census."""
    found = {row["year"]: row[key] for row in rows}
    return found[FIRST], found[LAST]


def flats(d: dict) -> tuple[int, int]:
    return ends(d["flats"], "flats")


def residents(d: dict) -> tuple[int, int]:
    return ends(d["census"], "residents")


def difference(pair: tuple[int, int]) -> int:
    return pair[1] - pair[0]


# Charts and tables


def census_chart(rows: list[dict], key: str, unit: str, label: str) -> str:
    return columns([{"year": r["year"], "title": f"{r['year']}: {num(r[key])} {unit}", "parts": [("a", 0, r[key])]} for r in rows], label)


def census_table(rows: list[dict], key: str, head: str) -> str:
    return table(["Rok sčítania", head, "Zmena od predchádzajúceho sčítania"], [
        [str(r["year"]), num(r[key]), signed(r[key] - rows[i - 1][key]) if i else "–"] for i, r in enumerate(rows)])


def movement_chart(people: list[dict]) -> str:
    rows = []
    for p in people:
        natural, moved = p["born"] - p["died"], p["arrived"] - p["left"]
        rows.append({"year": p["year"], "parts": [(c, min(v, 0), max(v, 0)) for c, v in (("b half", natural), ("a half right", moved))],
                     "title": f"{p['year']}: narodení mínus zomrelí {signed(natural)}, prisťahovaní mínus odsťahovaní {signed(moved)}"})
    return columns(rows, "Prirodzený prírastok a sťahovanie v Košiciach podľa roku. Čísla sú v tabuľke pod grafom.")


def kindergarten_table(rows: list[dict]) -> str:
    value = lambda n: "–" if n is None else num(n)
    return table(["Jeseň", "Miesta", "Deti", "Žiadosti", "Zamietnuté žiadosti"], [
        [str(r["year"]), *(value(r[k]) for k in ("capacity", "children", "applied", "refused"))] for r in reversed(rows)])


# Map


def css_class(kind: str, value: float) -> str:
    return [name for limit, name, _ in CLASSES[kind] if limit is None or value >= limit][-1]


def label_zooms(labels: list[tuple[str, int, int]], size: int) -> list[int]:
    """The zoom at which each name has room next to the names before it. The names keep their size on the screen."""
    shown, found = [], []
    for name, x, y in labels:
        half = len(name) * size * 0.3
        clear = lambda zoom: all(abs(x - ox) * zoom > half + other or abs(y - oy) * zoom > size * 1.2 for ox, oy, other, start in shown if start <= zoom)
        # The name must not cover a name that appears at a larger zoom, so every later zoom is tried too.
        start = next((zoom for i, zoom in enumerate(ZOOMS) if all(map(clear, ZOOMS[i:]))), ZOOMS[-1])
        shown.append((x, y, half, start))
        found.append(start)
    return found


def map_section(data: dict, schools: dict, places: dict) -> str:
    districts = data["districts"]
    drawn = []
    for d in districts:
        sc = schools["by_district"][d["name"]]
        kids = sc["kg_children"] + sc["primary_children"]
        texts = {
            "flats": f"{d['name']}: {num(flats(d)[1])} bytov v roku {LAST}, od roku {FIRST} {change(*flats(d), FLATS)} ({pct(*flats(d))})",
            "pop": f"{d['name']}: {num(residents(d)[1])} obyvateľov v roku {LAST}, od roku {FIRST} {change(*residents(d), RESIDENTS)} ({pct(*residents(d))})",
            "age": f"{d['name']}: priemerný vek {dec(d['mean_age_last'])} roka v roku {LAST} (v roku {AGE_FIRST}: {dec(d['mean_age_first'])})",
            "schools": f"{d['name']}: {sc['kindergartens']} MŠ ({num(sc['kg_children'])} detí, {plural(sc['kg_refused'], 'zamietnutá žiadosť', 'zamietnuté žiadosti', 'zamietnutých žiadostí')})"
                       f" a {sc['primary']} ZŠ ({num(sc['primary_children'])} žiakov)" if kids else f"{d['name']}: žiadna bežná materská ani základná škola",
        }
        values = {"flats": growth(*flats(d)), "pop": growth(*residents(d)), "age": d["mean_age_last"], "schools": kids}
        fills = ";".join(f"--{kind}:var(--{css_class(kind, value)})" for kind, value in values.items())
        drawn.append(f'<path class="district" d="{places["districts"][d["code"]]["d"]}" data-href="mc/{d["slug"]}/" style="{fills}" '
                     + " ".join(f'data-{kind}="{escape(text)}"' for kind, text in texts.items()) + f' data-text="{escape(texts["flats"])}"/>')
    labels = [(d["name"], *places["districts"][d["code"]]["label"]) for d in districts]
    written = "".join(
        f'<text x="{x}" y="{y}" style="--from:{wide};--from-phone:{phone}">{escape(name)}</text>'
        for (name, x, y), wide, phone in zip(labels, *(label_zooms(labels, size) for size in LABEL_SIZES)))

    def legend(kind: str, label: str) -> str:
        return f'<p class="legend" data-for="{kind}"><span>{label}:</span>' + "".join(
            f'<span><i class="{name}"></i>{text.replace(" %", NBSP + "%")}</span>' for _, name, text in CLASSES[kind]) + "</p>"

    return f"""<section id="mapa">
<h2>Mapa mestských častí</h2>
<fieldset class="modes"><legend class="sr">Čo má mapa ukázať</legend>
<label><input type="radio" name="mapa" value="flats" checked> Zmena počtu bytov</label>
<label><input type="radio" name="mapa" value="pop"> Zmena počtu obyvateľov</label>
<label><input type="radio" name="mapa" value="age"> Priemerný vek</label>
<label><input type="radio" name="mapa" value="schools"> Deti v škôlkach a školách</label>
</fieldset>
<div class="map" data-mode="flats" data-zoom-to="{ZOOMS[-1]}">
<svg viewBox="0 0 {places["width"]} {places["height"]}" role="img" aria-label="Mapa {len(districts)} mestských častí Košíc. Rovnaké údaje sú v tabuľke pod mapou.">
<g class="districts-layer">{"".join(drawn)}</g>
<path class="river" d="{places["river"]}"/>
<g class="names">{written}</g>
</svg>
<div class="zoom"><button type="button" data-zoom="in" aria-label="Priblížiť">+</button><button type="button" data-zoom="out" aria-label="Oddialiť">−</button></div>
</div>
<p class="picked" aria-live="polite">Kliknite na mestskú časť.</p>
{legend("flats", f"Zmena počtu bytov od roku {FIRST} do roku {LAST}")}
{legend("pop", f"Zmena počtu obyvateľov od roku {FIRST} do roku {LAST}")}
{legend("age", f"Priemerný vek v roku {LAST}")}
{legend("schools", "Deti v škôlkach a školách")}
<p class="note">Názvy, ktoré sa na mapu nezmestili, sa ukážu po priblížení. Modrá čiara je rieka Hornád. Hranice mestských častí: <a href="{CATALOGUE}">mesto Košice</a>, Geodetický a kartografický ústav Bratislava (CC BY 4.0). Rieka: © <a href="https://www.openstreetmap.org/copyright">prispievatelia OpenStreetMap</a> (ODbL). Počty bytov a obyvateľov sú zo sčítaní v rokoch {FIRST} a {LAST}, priemerný vek zo Štatistického úradu SR. Počty detí v školách sú z CVTI SR k 15. septembru {schools["year"]}.</p>
</section>"""


# Page of the city


def children_section(data: dict, schools: dict) -> str:
    ages, year = data["ages"], data["people"][-1]["year"]
    small, middle = sum(ages[:3]), sum(ages[3:6])
    rows = schools["series"]
    last = rows[-1]
    now, pupils = (sum(s["children"] for s in schools[kind]) for kind in ("kindergartens", "primary"))
    slugs = {d["name"]: d["slug"] for d in data["districts"]}
    by_borough = table(
        ["Mestská časť", "MŠ", "Deti v MŠ", f"Kapacita MŠ ({last['year']})", f"Zamietnuté žiadosti ({last['year']})", "ZŠ", "Žiaci v ZŠ"],
        [[f'<a href="mc/{slugs[name]}/">{escape(name)}</a>',
          *(num(info[k]) for k in ("kindergartens", "kg_children", "kg_capacity", "kg_refused", "primary", "primary_children"))]
         for name, info in sorted(schools["by_district"].items(), key=lambda kv: (-kv[1]["kg_children"] - kv[1]["primary_children"], kv[0]))],
        "Škôlky a školy podľa mestských častí")
    return f"""<section id="deti">
<h2>Deti, škôlky a školy</h2>
<p>Na konci roka {year} malo v Košiciach trvalý pobyt {num(middle)} detí vo veku 3 až 5 rokov a {num(small)} mladších.</p>
<p class="key"><span class="b">deti mladšie ako 3 roky</span><span class="a">deti od 3 do 14 rokov</span></p>
{young_chart(ages, f"Počet obyvateľov Košíc vo veku 0 až 14 rokov na konci roka {year}")}
<p class="note">Počty detí podľa veku na konci roka {year}. Zdroj: {STATISTICS}.</p>
<h3>Miesta v materských školách</h3>
<p>Na jeseň {last["year"]} mali košické škôlky spolu <strong>{num(last["capacity"])} miest</strong> a chodilo do nich {num(last["children"])} detí. Za predchádzajúci školský rok pritom pre nedostatok miesta zamietli <strong>{plural(last["refused"], "žiadosť", "žiadosti", "žiadostí")}</strong>. Detí bez škôlky mohlo byť menej, lebo rodičia môžu podať žiadosť do viacerých škôlok. Voľné miesta navyše nemusia byť v mestskej časti, kde rodina býva.</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
{places_chart(rows, "Miesta a deti v košických materských školách podľa roka.")}
{kindergarten_table(rows)}
<h3>Koľko detí chodí do škôlok a škôl</h3>
<p>K 15. septembru {schools["year"]} chodilo do {len(schools["kindergartens"])} materských škôl {num(now)} detí a do {len(schools["primary"])} základných škôl {num(pupils)} žiakov. Započítané sú aj deti, ktoré do Košíc dochádzajú z okolia.</p>
{by_borough}
<p class="note">Zdroj: Centrum vedecko-technických informácií SR, <a href="{SCHOOL_TABLE}">Školy-obce</a> a <a href="{SCHOOL_LISTS}">zoznamy škôl</a>. Špeciálne školy v údajoch nie sú.</p>
</section>"""


def falls(districts: list[dict]) -> str:
    """Where the number of flats fell, the largest fall first."""
    found = sorted((d for d in districts if difference(flats(d)) < 0), key=lambda d: difference(flats(d)))
    if not found:
        return ""
    where = "v mestskej časti" if len(found) == 1 else "v mestských častiach"
    listed = names([f"{escape(d['name'])} ({signed(difference(flats(d)))})" for d in found])
    return f" Bytov ubudlo {where} {listed}."


def render(data: dict, schools: dict, places: dict, extra: str = "") -> str:
    """extra are the sections about finished flats and what the flats are like."""
    districts, people, ages, owned = data["districts"], data["people"], data["ages"], data["city_flats"]
    stock, census = flats(data), residents(data)
    last, decade, last_school = people[-1], people[-10:], schools["series"][-1]
    natural, moved = sum(p["born"] - p["died"] for p in decade), sum(p["arrived"] - p["left"] for p in decade)
    by_flats = sorted(districts, key=lambda d: (-difference(flats(d)), d["name"]))
    fastest = max(districts, key=lambda d: growth(*flats(d)))
    shrinking = sorted((d for d in districts if difference(residents(d)) < 0), key=lambda d: difference(residents(d)))
    youngest, oldest = (pick(districts, key=lambda d: d["mean_age_last"]) for pick in (min, max))
    # An empty bar stands for a fall
    flat_bars = [(f'<a href="mc/{d["slug"]}/">{escape(d["name"])}</a>', max(difference(flats(d)), 0), f"{signed(difference(flats(d)))} ({pct(*flats(d)).replace('menej ako', 'pod')})") for d in by_flats]
    people_table = table(["Rok", "Obyvatelia (31. 12.)", "Narodení", "Zomrelí", "Prisťahovaní", "Odsťahovaní"], [
        [str(p["year"]), *(num(p[k]) for k in ("residents", "born", "died", "arrived", "left"))] for p in reversed(people)])
    rows = []
    for d in districts:
        sc = schools["by_district"][d["name"]]
        kids = sc["kg_children"] + sc["primary_children"]
        cell = lambda pair: f'<td data-v="{difference(pair)}">{signed(difference(pair))}<span class="meta">{pct(*pair)}</span></td>'
        rows.append(
            f'<tr data-name="{escape(d["name"])}">'
            f'<td><strong><a href="mc/{d["slug"]}/">{escape(d["name"])}</a></strong><span class="meta">{escape(d["okres"])}</span></td>'
            f'<td data-v="{residents(d)[1]}">{num(residents(d)[1])}</td>{cell(residents(d))}'
            f'<td data-v="{flats(d)[1]}">{num(flats(d)[1])}</td>{cell(flats(d))}'
            f'<td data-v="{d["mean_age_last"]}">{dec(d["mean_age_last"])}</td><td data-v="{kids}">{num(kids)}</td></tr>')

    return f"""<div class="wrap intro">
<h1>V Košiciach bytov {verb(*stock)}, obyvateľov {verb(*census)}</h1>
<p class="lead">Medzi sčítaniami v rokoch {FIRST} a {LAST} {strong_change(*stock, FLATS)} ({pct(*stock)}). Obyvateľov s trvalým pobytom za ten istý čas {verb(*census)} <strong>{num(abs(difference(census)))}</strong> ({pct(*census)}).</p>
<dl class="figures">
  <div><dt>bytov {verb(*stock)} v rokoch {FIRST} až {LAST}</dt><dd>{num(abs(difference(stock)))}</dd></div>
  <div><dt>obyvateľov s trvalým pobytom na konci roka {last["year"]}</dt><dd>{num(last["residents"])}</dd></div>
  <div><dt>zamietnutých žiadostí o miesto v škôlke (údaj z jesene {last_school["year"]})</dt><dd>{num(last_school["refused"])}</dd></div>
</dl>
<p class="note">Zmenu počtu bytov počítame z dvoch sčítaní. Nie je to počet dokončených bytov, lebo niektoré medzitým zanikli. Každá mestská časť má na tomto webe aj vlastnú stránku, otvoríte ju kliknutím na jej názov.</p>
</div>

<section>
<h2>Ako sa mení počet bytov</h2>
<p>V roku {FIRST} bolo v Košiciach {num(stock[0])} bytov, o desať rokov neskôr <strong>{num(stock[1])}</strong>. Najviac ich pribudlo v mestských častiach {names([escape(d["name"]) for d in by_flats[:3]])}. V pomere k pôvodnému počtu bytov najrýchlejšie rástla mestská časť {escape(fastest["name"])} ({pct(*flats(fastest))}).{falls(districts)}</p>
{census_chart(data["flats"], "flats", "bytov", "Počet bytov v Košiciach podľa sčítaní obyvateľov, domov a bytov.")}
{census_table(data["flats"], "flats", "Počet bytov")}
<h3>Ako sa zmenil počet bytov v mestských častiach ({FIRST} až {LAST})</h3>
{bars(flat_bars)}
<p class="note">Mestské časti, kde bytov ubudlo, majú prázdny pruh. Počítame všetky byty, aj neobývané. Zdroj: {STATISTICS}, sčítania z rokov {data["flats"][0]["year"]} až {LAST}.</p>
</section>

{extra}

<section>
<h2>Koľko bytov vlastní mesto</h2>
<p>K {day(date.fromisoformat(owned["date"]))} spravoval Bytový podnik mesta Košice <strong>{num(owned["total"])} obecných bytov</strong>. Sociálnych bytov bolo {num(owned["social"])}, takzvaných hybridných {num(owned["mixed"])} a ostatných {num(owned["other"])}.</p>
<p>V roku 2018 mesto <a href="{SOCIAL_FLATS}">previedlo 110 sociálnych bytov</a> do vlastníctva mestskej časti Luník IX.</p>
<p class="note">Zdroj: <a href="{owned["source"]}">výročná správa Bytového podniku mesta Košice za rok {owned["date"][:4]}</a>, strana 4.</p>
</section>

<section>
<h2>Ako sa mení počet obyvateľov</h2>
<p>V rokoch {decade[0]["year"]} až {last["year"]} {"zomrelo" if natural < 0 else "sa narodilo"} o <strong>{num(abs(natural))} ľudí</strong> viac, ako {"sa narodilo" if natural < 0 else "zomrelo"}. {"Odsťahovalo" if moved < 0 else "Prisťahovalo"} sa o <strong>{num(abs(moved))} ľudí</strong> viac, ako sa {"prisťahovalo" if moved < 0 else "odsťahovalo"}.{f" Medzi sčítaniami v rokoch {FIRST} a {LAST} obyvateľov ubudlo v {len(shrinking)} z {len(districts)} mestských častí, najviac v mestskej časti {escape(shrinking[0]['name'])} ({signed(difference(residents(shrinking[0])))})." if shrinking else ""}</p>
<p class="key"><span class="b">narodení mínus zomrelí</span><span class="a">prisťahovaní mínus odsťahovaní</span></p>
{movement_chart(people)}
<p class="note">Stĺpec pod čiarou znamená úbytok obyvateľov. V rokoch 2001, 2011 a 2021 sa počet obyvateľov zmenil aj preto, že ho štatistici spresnili podľa sčítania. Medzi narodenými sú do roku 2011 aj deti, ktoré sa v zahraničí narodili matkám s trvalým pobytom na Slovensku, od roku 2012 už nie. Zdroj: {STATISTICS}, roky {people[0]["year"]} až {last["year"]}.</p>
{people_table}
</section>

<section>
<h2>Koľko rokov majú Košičania</h2>
<p>Na konci roka {last["year"]} malo v Košiciach trvalý pobyt {num(sum(ages[:18]))} ľudí mladších ako 18 rokov. Obyvateľov vo veku 65 a viac rokov bolo {num(sum(ages[65:]))}, teda {share(sum(ages[65:]), sum(ages))}{NBSP}%. Najnižší priemerný vek mala v roku {LAST} mestská časť {escape(youngest["name"])} ({dec(youngest["mean_age_last"])} roka), najvyšší {escape(oldest["name"])} ({dec(oldest["mean_age_last"])} roka).</p>
{ages_chart(ages)}
</section>

{children_section(data, schools)}

{map_section(data, schools, places)}

<section>
<h2>Vaša mestská časť</h2>
<form id="hladanie" role="search" data-words="mestská časť|mestské časti|mestských častí" data-none="Žiadna mestská časť nevyhovuje.">
  <label>Názov mestskej časti <input name="q" type="search" autocomplete="off" placeholder="Napr. Juh, Barca…"></label>
  <label>Zoradiť <select name="zoradit">
    <option value="1">Najviac obyvateľov</option>
    <option value="4">Najväčší rast počtu bytov</option>
    <option value="2">Najväčší rast počtu obyvateľov</option>
    <option value="3">Najviac bytov spolu</option>
    <option value="5">Najvyšší priemerný vek</option>
    <option value="6">Najviac detí v MŠ a ZŠ</option>
    <option value="0">Podľa názvu</option>
  </select></label>
</form>
<p id="pocet" aria-live="polite">{len(districts)} mestských častí</p>
<div class="scroll">
<table class="districts">
<thead><tr><th>Mestská časť</th><th>Obyvatelia ({LAST})</th><th>Zmena počtu obyvateľov od roku {FIRST}</th><th>Byty ({LAST})</th><th>Zmena počtu bytov od roku {FIRST}</th><th>Priemerný vek ({LAST})</th><th>Deti v MŠ a ZŠ ({schools["year"]})</th></tr></thead>
<tbody id="zoznam">{"".join(rows)}</tbody>
</table>
</div>
<p class="note">Kliknutím na názov otvoríte stránku mestskej časti. Počty obyvateľov a bytov sú zo sčítaní v rokoch {FIRST} a {LAST}. Počty detí v materských a základných školách sú za školský rok {schools["year"]}/{str(schools["year"] + 1)[2:]} z CVTI SR.</p>
</section>

<section id="metodika" class="text">
<h2>Ako údaje čítať</h2>
<ul>
  <li><strong>Počet bytov.</strong> Údaje sú zo sčítaní obyvateľov, domov a bytov a zahŕňajú všetky byty, obývané aj prázdne. Za mestské časti ich máme od roku 1991, za celé mesto od roku 1980.</li>
  <li><strong>Obyvatelia.</strong> Počítame ľudí s trvalým pobytom v Košiciach. V skutočnosti môže v meste aj v jednotlivých mestských častiach žiť iný počet ľudí. Počet zo sčítania v roku {LAST} platí k 1. januáru, preto sa líši od stavu na konci roka {LAST}.</li>
  <li><strong>Priemerný vek.</strong> Porovnávame ho s rokom {AGE_FIRST}. Staršie údaje za mestské časti na seba nenadväzujú, preto sme ich nepoužili.</li>
  <li><strong>Škôlky a školy.</strong> Počty miest a zamietnutých žiadostí sme sčítali za všetkých {len(districts)} mestských častí z portálu Školy-obce (CVTI SR).</li>
  {PRIVACY}
</ul>
</section>"""


# Page of a borough


def in_schools(n: int, one: str, many: str) -> str:
    return f"jednej {one}" if n == 1 else f"{n} {many}"


def attendance(kindergartens: list[dict], primary: list[dict], year: int) -> str:
    """How many children go to the schools of the borough. Some boroughs have no school."""
    if not kindergartens and not primary:
        return "Bežnú materskú ani základnú školu tu CVTI SR neuvádza."
    parts = [
        f"<strong>{num(sum(s['children'] for s in found))} {who}</strong> v {in_schools(len(found), one, many)}"
        for found, who, one, many in ((kindergartens, "detí", "materskej škole", "materských školách"), (primary, "žiakov", "základnej škole", "základných školách")) if found]
    missing = "" if len(parts) == 2 else f" Bežnú {'základnú' if kindergartens else 'materskú'} školu tu CVTI SR neuvádza."
    return f"K 15. septembru {year} tu bolo {' a '.join(parts)}.{missing}"


def kindergarten_block(name: str, rows: list[dict]) -> str:
    if not rows:
        return ""
    last = rows[-1]
    refused = (f"zamietli pre nedostatok miesta <strong>{plural(last['refused'], 'žiadosť', 'žiadosti', 'žiadostí')}</strong>" if last["refused"]
               else "nezamietli pre nedostatok miesta žiadnu žiadosť")
    return f"""<h3>Miesta v materských školách</h3>
<p>Na jeseň {last["year"]} bolo v miestnych materských školách <strong>{num(last["capacity"])} miest</strong> a chodilo do nich {num(last["children"])} detí. Za predchádzajúci školský rok {refused}.</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
{places_chart(rows, f"Miesta a deti v materských školách v mestskej časti {name} podľa roka.")}
{kindergarten_table(rows)}"""


def age_change(first: float, last: float) -> str:
    delta = round(last - first, 1)
    if not delta:
        return f"rovnaký ako v roku {AGE_FIRST}"
    return f"o {dec(abs(delta))} roka {'vyšší' if delta > 0 else 'nižší'} ako v roku {AGE_FIRST}"


def render_district(d: dict, data: dict, schools: dict, places: dict, extra: str = "") -> str:
    districts, name = data["districts"], escape(d["name"])
    stock, census = flats(d), residents(d)
    city_stock, city_census = flats(data), residents(data)
    rank = lambda key: sorted(districts, key=key).index(d) + 1
    more = difference(stock)
    compared = f"o {num(abs(more))} {'viac' if more > 0 else 'menej'} ako" if more else "rovnako ako"
    kindergartens, primary = ([s for s in schools[kind] if s["district"] == d["name"]] for kind in ("kindergartens", "primary"))
    school_rows = [[f"{word} {escape(s['address'])}", escape(s["founder"]), num(s["children"])] for word, found in (("MŠ", kindergartens), ("ZŠ", primary)) for s in found]
    school_list = f"""<h3>Zoznam škôlok a škôl ({schools["year"]})</h3>
{table(["Škola", "Zriaďovateľ", "Deti a žiaci"], school_rows, "Zoznam škôlok a škôl", open_by_default=len(school_rows) <= 15)}""" if school_rows else ""
    located = "".join(
        f'<path class="loc-active" d="{shape}"><title>{escape(o["name"])}</title></path>' if o is d
        else f'<a href="../{o["slug"]}/"><path class="loc-other" d="{shape}"><title>{escape(o["name"])}</title></path></a>'
        for o in districts for shape in (places["districts"][o["code"]]["d"],))
    current = ' aria-current="page"'
    others = "".join(
        f'<li><a href="../{o["slug"]}/"{current if o is d else ""}>{escape(o["name"])}</a></li>' for o in sorted(districts, key=lambda o: fold(o["name"])))
    return f"""<div class="wrap intro">
<p class="crumb"><a href="../../">← Všetky mestské časti Košíc</a> · {escape(d["okres"])}</p>
<h1>{name}</h1>
<p class="lead">V roku {LAST} tu malo trvalý pobyt <strong>{num(census[1])} obyvateľov</strong>, teda {dec(census[1] / city_census[1] * 100)}{NBSP}% obyvateľov mesta. V poradí {len(districts)} mestských častí podľa počtu obyvateľov je na {rank(lambda x: -residents(x)[1])}. mieste. Bytov bolo <strong>{num(stock[1])}</strong>, {compared} v roku {FIRST}.</p>
<dl class="figures">
  <div><dt>obyvateľov v roku {LAST} ({signed(difference(census))}, {pct(*census)} od roku {FIRST})</dt><dd>{num(census[1])}</dd></div>
  <div><dt>bytov {verb(*stock)} v rokoch {FIRST} až {LAST} ({pct(*stock)})</dt><dd>{num(abs(more))}</dd></div>
  <div><dt>detí v MŠ a ZŠ (jeseň {schools["year"]})</dt><dd>{num(sum(s["children"] for s in kindergartens + primary))}</dd></div>
</dl>
</div>

<section>
<h2>Byty</h2>
<p>Počet bytov {moved_by(*stock, "za desať rokov ")}, z {num(stock[0])} na <strong>{num(stock[1])}</strong>. V celom meste {moved_by(*city_stock)}. Na jeden byt tu v roku {LAST} pripadalo v priemere <strong>{dec(census[1] / stock[1], 2)} obyvateľa</strong> s trvalým pobytom, v celom meste {dec(city_census[1] / city_stock[1], 2)}. Počet ľudí s trvalým pobytom sa môže líšiť od počtu ľudí, ktorí tu naozaj bývajú.</p>
{census_chart(d["flats"], "flats", "bytov", f"Počet bytov v mestskej časti {d['name']} podľa sčítaní.")}
{census_table(d["flats"], "flats", "Byty")}
<p class="note">Rozdiel medzi sčítaniami nie je počet dokončených bytov. <a href="../../#metodika">Ako údaje čítať</a></p>
</section>

{extra}

<section>
<h2>Obyvatelia a vek</h2>
<p>Medzi sčítaniami v rokoch {FIRST} a {LAST} tu {strong_change(*census, RESIDENTS)} ({pct(*census)}). V celom meste {moved_by(*city_census, "počet obyvateľov ")}. Priemerný vek bol v roku {LAST} <strong>{dec(d["mean_age_last"])} roka</strong>, {age_change(d["mean_age_first"], d["mean_age_last"])}. V poradí od najmladšej mestskej časti po najstaršiu je na {rank(lambda x: x["mean_age_last"])}. mieste.</p>
{census_chart(d["census"], "residents", "obyvateľov", f"Počet obyvateľov v mestskej časti {d['name']} podľa sčítaní.")}
{census_table(d["census"], "residents", "Obyvatelia")}
<p class="note">Zdroj bytov, obyvateľov a veku: {STATISTICS}.</p>
</section>

<section>
<h2>Škôlky a školy</h2>
<p>{attendance(kindergartens, primary, schools["year"])}</p>
{kindergarten_block(d["name"], schools["series_by_district"][d["name"]])}
{school_list}
<p class="note">Zdroj: CVTI SR (<a href="{SCHOOL_TABLE}">Školy-obce</a> a <a href="{SCHOOL_LISTS}">zoznamy škôl</a>). Špeciálne školy v údajoch nie sú.</p>
</section>

<section>
<h2>Poloha a ostatné mestské časti</h2>
<div class="locator-grid">
  <div class="locator">
    <svg viewBox="0 0 {places["width"]} {places["height"]}" role="img" aria-label="Poloha mestskej časti {name} v Košiciach">
      {located}
    </svg>
  </div>
  <ul class="district-links">{others}</ul>
</div>
</section>"""


def summary(folder: Path) -> tuple[str, int]:
    """The figure on the overview of cities."""
    return f"nárast počtu bytov medzi sčítaniami v rokoch {FIRST} a {LAST}", difference(flats(json.loads((folder / "housing.json").read_text("utf-8"))))


def pages(folder: Path) -> dict[str, Page]:
    data, schools, places, found_homes = (json.loads((folder / f"{name}.json").read_text("utf-8")) for name in ("housing", "schools", "map", "homes"))
    updated = date.fromisoformat(data["updated"])
    links = {d["name"]: f"mc/{d['slug']}/" for d in data["districts"]}
    extra = homes.city_sections(found_homes, "v Košiciach", "Údaj je súčtom okresov Košice I až IV, teda za celé mesto.", links)
    found = {"": Page(
        title="Byty a obyvatelia Košíc",
        description=f"Ako sa zmenil počet bytov a obyvateľov v {len(data['districts'])} mestských častiach Košíc a koľko detí chodí do škôlok a škôl.",
        body=render(data, schools, places, extra),
        updated=updated,
        scripts=("table.js", "map.js"),
    )}
    for d in data["districts"]:
        found[f"mc/{d['slug']}/"] = Page(
            title=f"{d['name']}: byty a obyvatelia",
            description=f"Byty, obyvatelia, priemerný vek a školy v košickej mestskej časti {d['name']}.",
            body=render_district(d, data, schools, places, homes.borough_section(found_homes, d["name"])),
            updated=updated,
        )
    return found
