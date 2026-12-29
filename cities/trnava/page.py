"""The page about Trnava, made from housing.json and the files kept beside it."""

import json
import math
from datetime import date
from html import escape
from pathlib import Path

from common import homes
from common.charts import ages_chart, bars, columns, day, num, places_chart, plural, share, short, signed, table, young_chart
from common.city import City, Page
from common.egov import street_key
from common.texts import PRIVACY

CATALOGUE = "https://egov.trnava.sk/default.aspx?NavigationState=1100:0:"
SPENDING = "https://samosprava-v-datach.github.io/trnava-crzp/"
LARGEST = 12
CITY = City(
    slug="trnava", name="Trnava", genitive="Trnavy",
    sources=f'<a href="{CATALOGUE}">otvorené dáta mesta Trnava</a> a ďalšie zdroje uvedené pri údajoch, licencia '
            '<a href="https://creativecommons.org/licenses/by/4.0/deed.sk">CC BY</a>',
)
CLASSES = {"kids": [12, 14, 16, 19], "seniors": [17, 25, 30, 34]}  # percent, about a fifth of the streets in each class
LABELLED = 150  # flats of a place whose name is on the map before zooming in
LABELS = [("Zátvor", 672, 120), ("Kopánka", 535, 137), ("Centrum", 512, 385), ("Prednádražie", 332, 490), ("Družba", 650, 364), ("Linčianska", 455, 673),
          ("Tulipán", 476, 586), ("Modranka", 762, 846), ("Prúdy", 806, 420)]


def joined(words: list[str]) -> str:
    """2016, 2017 a 2019"""
    return " a ".join(filter(None, (", ".join(words[:-1]), words[-1])))


def finished_chart(years: list[dict], running: int) -> str:
    rows = [{"year": y["year"], "title": f"{y['year']}: {y['bd']} v bytových a {y['rd']} v rodinných domoch",
             "parts": [("a", 0, y["bd"]), ("b", y["bd"], y["bd"] + y["rd"])]} for y in years]
    return columns(rows, "Nové byty podľa roku, v bytových a rodinných domoch. Čísla sú v tabuľke pod grafom.", running)


def movement_chart(people: list[dict], running: int) -> str:
    rows = []
    for p in people:
        natural, moved = p["born"] - p["died"], p["arrived"] - p["left"]
        parts = [(c, min(v, 0), max(v, 0)) for c, v in (("b half", natural), ("a half right", moved))]
        rows.append({"year": p["year"], "parts": parts,
                     "title": f"{p['year']}: narodení mínus zomrelí {signed(natural)}, prisťahovaní mínus odsťahovaní {signed(moved)}"})
    return columns(rows, "Prirodzený prírastok a sťahovanie podľa roku. Čísla sú v tabuľke pod grafom.", running)


def map_section(data: dict, places: dict, schools: dict, first: int) -> str:
    level = lambda kind, value: sum(value >= limit for limit in CLASSES[kind])
    listed = {}
    for name, residents, kids, seniors, counted in data["streets"]["listed"]:
        listed[street_key(name)] = (name, residents, share(kids, counted), share(seniors, counted))
    drawn = "".join(
        f"<path class=\"street\" d=\"{places['streets'][key]}\" data-text=\"{escape(name)}: {num(residents)} obyvateľov, deti {kids} %, seniori {seniors} %\""
        f" data-k=\"{level('kids', kids)}\" data-s=\"{level('seniors', seniors)}\"/>"
        for key, (name, residents, kids, seniors) in listed.items() if key in places["streets"])
    other = "".join(d for key, d in places["streets"].items() if key not in listed) + places["rest"]
    lost = [name for key, (name, *_) in listed.items() if key not in places["streets"]]
    spots = ""
    for site in sorted(data["sites"], key=lambda s: -(s["finished"] + s["left"])):
        place, total = places["sites"][site["name"]], site["finished"] + site["left"]
        whole, inner = (math.sqrt(n) * 0.95 + (3 if n else 0) for n in (total, site["finished"]))
        text = f"{site['name']}: " + ", ".join(
            ([f"od roku {first} dokončených {num(site['finished'])} bytov"] if site["finished"] else []) + ([f"povolených a nedokončených {num(site['left'])}"] if site["left"] else []))
        x, y = {"right": (whole + 5, 6), "left": (-whole - 5, 6), "below": (0, whole + 18)}[place["side"]]
        spots += (f"<g class=\"spot{'' if total >= LABELLED else ' minor'}\" style=\"--x:{place['at'][0]}px;--y:{place['at'][1]}px\" data-text=\"{escape(text)}\">"
                  + (f"<circle class=\"left\" r=\"{whole:.1f}\"/>" if site["left"] else "") + (f"<circle class=\"done\" r=\"{inner:.1f}\"/>" if site["finished"] else "")
                  + f"<text class=\"{place['side']}\" x=\"{x:.1f}\" y=\"{y:.1f}\">{escape(place['label'])} <tspan>{num(total)}</tspan></text></g>")
    pupils, taken = "", set()
    for kind, one in (("primary", "základná škola"), ("kindergartens", "materská škola")):
        for s in schools[kind]:
            x, y = places["schools"][s["address"]]
            text = f"{escape(s['address'])}, {s['founder']} {one}: {num(s['children'])} {'žiakov' if kind == 'primary' else 'detí'}"
            # A kindergarten in the building of a school stands beside its mark.
            shift = 16 if (x, y) in taken else 0
            taken.add((x, y))
            pupils += (f"<g class=\"school {kind}\" style=\"--x:{x}px;--y:{y}px\" data-text=\"{text}\">"
                       f"<circle cx=\"{shift}\" r=\"{10 if kind == 'primary' else 7}\"/></g>")
    legend = lambda kind, word: "<p class=\"legend\" data-for=\"" + kind + f"\"><span>{word}:</span>" + "".join(
        f"<span><i class=\"c{i}\"></i>{text}</span>" for i, text in enumerate(
            [f"menej ako {CLASSES[kind][0]}\u00a0%"] + [f"{a} až {b - 1}\u00a0%" for a, b in zip(CLASSES[kind], CLASSES[kind][1:])] + [f"{CLASSES[kind][-1]}\u00a0% a viac"])) + "</p>"
    names = "".join(f"<text x=\"{x}\" y=\"{y}\">{name}</text>" for name, x, y in LABELS)
    table_sites = table(["Miesto", f"Dokončené od roku {first}", "Povolené a nedokončené"],
                        [[escape(s["name"]), num(s["finished"]), num(s["left"])] for s in sorted(data["sites"], key=lambda s: -(s["finished"] + s["left"]))])
    return f"""<section id="mapa">
<h2>Mapa mesta</h2>
<fieldset class="modes"><legend class="sr">Čo má mapa ukázať</legend>
<label><input type="radio" name="mapa" value="kids" checked> Kde býva veľa detí</label>
<label><input type="radio" name="mapa" value="seniors"> Kde býva veľa seniorov</label>
<label><input type="radio" name="mapa" value="sites"> Nové byty</label>
<label><input type="radio" name="mapa" value="schools"> Škôlky a školy</label>
</fieldset>
<div class="map" data-mode="kids" data-zoom-to="8">
<svg viewBox="0 0 {places['width']} {places['height']}" role="img" aria-label="Mapa ulíc Trnavy. Rovnaké údaje sú v tabuľkách na tejto stránke.">
{"".join(f'<path class="{kind}" d="{d}"/>' for kind, d in places["ground"].items())}
<path class="other" d="{other}"/><path class="main" d="{places['main']}"/><path class="rail" d="{places['rail']}"/>
<g class="streets">{drawn}</g><g class="names">{names}</g><g class="spots">{spots}</g><g class="schools">{pupils}</g>
</svg>
<div class="zoom"><button type="button" data-zoom="in" aria-label="Priblížiť">+</button><button type="button" data-zoom="out" aria-label="Oddialiť">−</button></div>
</div>
<p class="picked" aria-live="polite">Kliknite na ulicu alebo značku.</p>
{legend("kids", "Podiel detí")}{legend("seniors", "Podiel seniorov")}
<p class="legend" data-for="sites"><span><i class="a"></i>dokončené</span><span><i class="b"></i>povolené a nedokončené</span><span>väčší kruh znamená viac bytov, číslo je súčet</span></p>
<p class="legend" data-for="schools"><span><i class="b round"></i>materská škola</span><span><i class="a round"></i>základná škola</span><span>počet detí zobrazíte kliknutím</span></p>
<p class="note">Farebne sú vyznačené ulice s aspoň 50 obyvateľmi. {f"V mapových podkladoch chýbajú tieto ulice: {escape(', '.join(lost))}." if lost else ""} Nové domy sme zakreslili približne a len pri väčších projektoch. Povolené domy, ktorých presnú polohu nepoznáme, na mape chýbajú, napríklad Zelený dvor na Špačinskej ceste. Mapa: © <a href="https://www.openstreetmap.org/copyright">prispievatelia OpenStreetMap</a>, ODbL.</p>
{table_sites}
</section>"""


def children_section(ages: list[int], schools: dict) -> str:
    small, middle = sum(ages[:3]), sum(ages[3:6])
    rows = schools["series"]
    last = rows[-1]
    now = sum(s["children"] for s in schools["kindergartens"])
    history = table(["Jeseň", "Miesta", "Deti", "Zamietnuté žiadosti za predchádzajúci školský rok"],
                    [[str(r["year"]), num(r["capacity"]), num(r["children"]), num(r["refused"])] for r in reversed(rows)])
    each = table(["Škola", "Zriaďovateľ", "Deti"], [
        [f"{word} {escape(s['address'])}", s["founder"], num(s["children"])] for kind, word in (("kindergartens", "MŠ"), ("primary", "ZŠ")) for s in schools[kind]])
    return f"""<section id="deti">
<h2>Deti, škôlky a školy</h2>
<p>V Trnave je prihlásených {num(middle)} detí vo veku 3 až 5 rokov a {num(small)} mladších. Keby sa nikto neprisťahoval ani neodsťahoval, o tri roky by bolo detí v škôlkarskom veku o {share(middle - small, middle)}\u00a0% menej.</p>
<p class="key"><span class="b">deti mladšie ako 3 roky</span><span class="a">staršie deti</span></p>
{young_chart(ages, "Počet prihlásených detí podľa veku od 0 do 14 rokov")}
<p class="note">Počty prihlásených detí podľa veku v rokoch. Zmeniť ich môže aj sťahovanie do nových bytov.</p>
<h3>Miesta v materských školách</h3>
<p>Na jeseň {last["year"]} mali trnavské škôlky spolu {num(last["capacity"])} miest a chodilo do nich {num(last["children"])} detí. Za predchádzajúci školský rok pritom pre nedostatok miesta zamietli {num(last["refused"])} žiadostí. Detí bez škôlky mohlo byť menej, lebo rodičia môžu podať žiadosť do viacerých škôlok. Voľné miesta navyše môžu byť v inej časti mesta alebo v súkromnej škôlke.</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
{places_chart(rows, "Miesta a deti v materských školách podľa roka. Čísla sú v tabuľke pod grafom.")}
{history}
<h3>Koľko detí chodí do škôlok a škôl</h3>
<p>K 15. septembru {schools["year"]} chodilo do {len(schools["kindergartens"])} materských škôl {num(now)} detí a do {len(schools["primary"])} základných škôl {num(sum(s["children"] for s in schools["primary"]))} žiakov. Započítané sú aj deti, ktoré do Trnavy dochádzajú.</p>
{each}
<p class="note">Zdroj: Centrum vedecko-technických informácií SR, <a href="https://skoly-obce.cvtisr.sk/data/materske-skoly/">Školy-obce</a> a <a href="https://www.cvtisr.sk/informacie-o-skolstve/registre/zoznamy-skol-a-skolskych-zariadeni">zoznamy škôl</a>. Špeciálne školy v údajoch nie sú. Kapacitu jednotlivých škôl zdroj neuvádza.</p>
</section>"""


def builders_section(built: dict, first: int, last: int) -> str:
    rows = built["large"]
    named = [(f"<a href=\"{SPENDING}dodavatel/{b['supplier']}/\">{escape(b['name'])}</a>" if b["supplier"] else escape(b["name"]), b["flats"], num(b["flats"])) for b in rows]
    three = sum(b["flats"] for b in rows[:3])
    return f"""<section>
<h2>Kto byty stavia</h2>
<p>Z {num(built["total"])} bytov, ktoré v rokoch {first} až {last} pribudli v bytových domoch, postavili {share(three, built["total"])}\u00a0% traja najväčší stavebníci: {escape(", ".join(b["name"] for b in rows[:2]))} a {escape(rows[2]["name"])}.</p>
{bars(named)}
<p class="note">Za stavebníka považujeme firmu uvedenú v rozhodnutí o užívaní, byty dnes môžu patriť niekomu inému. Stavebníci často zakladajú samostatnú firmu pre každý dom, preto sme firmy s rovnakým názvom spojili. Rovnaký názov však nedokazuje, že majú spoločného majiteľa. V grafe sú len firmy s aspoň 50 bytmi. Odkaz pri názve vedie na zmluvy, objednávky a faktúry firmy s mestom.</p>
</section>"""


def permits_section(rows: list[dict], updated: date) -> str:
    left = sum(p["flats"] - p["finished"] for p in rows)

    def state(p: dict) -> str:
        parts = ["schválený stavebný zámer" if p["plan"] else "stavebné povolenie"]
        if p["extended"]:
            parts.append(("platnosť predĺžená v rokoch " if len(p["extended"]) > 1 else "platnosť predĺžená v roku ") + " a ".join(map(str, p["extended"])))
        if p["finished"]:
            parts.append(f"dokončených {num(p['finished'])} z {num(p['flats'])}")
        return ", ".join(parts)

    cells = "".join(
        f"<tr><td>{p['year']}</td><td><strong>{escape(p['name'])}</strong><span class=\"meta\">{escape(' a '.join(p['companies']) or 'stavebník neuvedený')}</span>"
        f"<span class=\"meta\">{state(p)}</span></td><td>{num(p['flats'] - p['finished'])}</td></tr>" for p in rows)
    return f"""<section>
<h2>Ktoré povolené domy ešte nie sú dokončené</h2>
<p>Od roku 2018 úrad povolil alebo schválil vo väčších bytových domoch <strong>{num(left)} bytov</strong>, ku ktorým sme do {day(updated)} nenašli rozhodnutie o užívaní.</p>
<table class="projects"><thead><tr><th>Rok</th><th>Stavba</th><th>Zostáva dokončiť</th></tr></thead><tbody>{cells}</tbody></table>
<p class="note">Z údajov nezistíte, či sa už stavia alebo či je stavba prerušená. Povolenia sme k dokončeným domom priradili ručne a zahrnuli sme len stavby s aspoň 20 bytmi. Schválený stavebný zámer ešte nemusí na začatie stavby stačiť.</p>
</section>"""


def rentals_section(rentals: dict) -> str:
    groups = [(escape(g["name"]), sum(r[1] for r in g["rows"]), [r[2] for r in g["rows"] if r[2] is not None]) for g in rentals["groups"]]
    free_text = lambda values: num(sum(values)) if values else "neuvedené"
    addresses = table(["Adresa", "Byty", "Voľné"], [[escape(a), num(n), free_text([free] if free is not None else [])] for g in rentals["groups"] for a, n, free in g["rows"]])
    cells = "".join(f"<tr><td>{name}</td><td>{num(n)}</td><td>{free_text(free)}</td></tr>" for name, n, free in groups)
    return f"""<section>
<h2>Koľko bytov vlastní mesto</h2>
<p>K {day(date.fromisoformat(rentals["date"]))} vlastnilo mesto <strong>{num(rentals["total"])} nájomných bytov</strong> a izieb. Voľných z nich bolo {num(rentals["total_free"])}, pri časti sa už čakalo na schválenie v mestskej rade.</p>
<table class="rentals"><thead><tr><th>Druh</th><th>Byty</th><th>Voľné</th></tr></thead><tbody>{cells}</tbody></table>
{addresses}
<p class="note">Zdroj: <a href="{escape(rentals["source"])}">zoznam voľných bytov na úradnej tabuli mesta</a>. Pri adrese V. Clementisa 51 mesto počet voľných bytov neuvádza.</p>
</section>"""


def render(data: dict, rentals: dict, schools: dict, places: dict, extra: str = "") -> str:
    """extra are the sections about what the flats are like."""
    updated = date.fromisoformat(data["updated"])
    running = updated.year
    years, people = data["flats"]["years"], data["population"]
    by_year = {p["year"]: p for p in people}
    # The ten newest finished years.
    first, last = running - 10, running - 1
    decade = [y for y in years if first <= y["year"] <= last]
    finished, houses = (sum(y[kind] for y in decade) for kind in ("bd", "rd"))
    before, now = by_year[first - 1]["residents"], by_year[last]["residents"]
    natural = sum(by_year[y]["born"] - by_year[y]["died"] for y in range(first, last + 1))
    moved = sum(by_year[y]["arrived"] - by_year[y]["left"] for y in range(first, last + 1))
    gained = [p["year"] for p in people if p["year"] < running and p["arrived"] > p["left"]]
    ages = data["ages"]
    unknown = sum(y["unknown"] for y in years)
    large = sorted((p for p in data["flats"]["large"] if p["year"] >= first), key=lambda p: (-p["flats"], -p["year"]))[:LARGEST]
    streets = data["streets"]
    most = max(p["born"] for p in people)
    peaks = [str(p["year"]) for p in people if p["born"] == most]
    kids, seniors, everyone = (sum(row[i] for row in streets["listed"]) for i in (2, 3, 4))
    counted = " ".join(
        f"Pri stavbe {escape(c['name'])} z roku {c['year']} úrad počet bytov neuviedol. Započítali sme {num(c['flats'])} bytov podľa stavebného povolenia ({num(c['permits'][0])})"
        f" a jeho neskoršej zmeny ({', '.join(signed(n) for n in c['permits'][1:])})."
        for c in data["counted"])
    note = f"Šrafovaný rok {running} ešte nie je úplný. Údaje máme do {day(updated)}."

    flats_table = table(
        ["Rok", "V bytových domoch", "V rodinných domoch", "Spolu", "V stavebných povoleniach"],
        [[str(y["year"]), num(y["bd"]), num(y["rd"]), num(y["bd"] + y["rd"]), num(y["permits"])] for y in reversed(years)])
    people_table = table(
        ["Rok", "Obyvatelia", "Narodení", "Zomrelí", "Prisťahovaní", "Odsťahovaní"],
        [[str(p["year"])] + [num(p[k]) for k in ("residents", "born", "died", "arrived", "left")] for p in reversed(people)])
    projects = "".join(f"<tr><td>{p['year']}</td><td title=\"{escape(p['name'])}\">{escape(short(p['name']))}</td><td>{num(p['flats'])}</td></tr>" for p in large)
    street_rows = "".join(
        f"<tr><td>{escape(n)}</td><td>{num(r)}</td><td data-l=\"Deti\">{share(k, c)}\u00a0%</td><td data-l=\"Seniori\">{share(s, c)}\u00a0%</td></tr>"
        for n, r, k, s, c in streets["listed"])

    return f"""<div class="wrap intro">
<h1>{"V Trnave pribúdajú byty, no ubúda prihlásených obyvateľov" if now < before else "V Trnave pribúdajú byty aj prihlásení obyvatelia"}</h1>
<p class="lead">V rokoch {first} až {last} stavebný úrad povolil užívať <strong>{num(finished)} nových bytov</strong> v bytových domoch. Počet obyvateľov s trvalým pobytom sa za ten čas {"znížil" if now < before else "zvýšil"} o <strong>{num(abs(before - now))}</strong>.</p>
<dl class="figures">
  <div><dt>nových bytov v bytových domoch v rokoch {first} až {last}</dt><dd>{num(finished)}</dd></div>
  <div><dt>prihlásených obyvateľov k {day(updated)}</dt><dd>{num(people[-1]["residents"])}</dd></div>
  <div><dt>narodených detí v roku {last}, najviac ich bolo v {"rokoch" if len(peaks) > 1 else "roku"} {joined(peaks)} ({"po " if len(peaks) > 1 else ""}{num(most)})</dt><dd>{num(by_year[last]["born"])}</dd></div>
</dl>
<p class="note">Príčiny z týchto údajov nevyčítate. Nový byt môže byť prázdny alebo prenajatý a ľudia, ktorí v Trnave bývajú bez trvalého pobytu, v počte obyvateľov chýbajú.</p>
</div>

<section>
<h2>Koľko bytov sa dokončilo</h2>
<p class="key"><span class="a">v bytových domoch</span><span class="b">v rodinných domoch v Trnave a v Zavare</span></p>
{finished_chart(years, running)}
<p>V rokoch {first} až {last} pribudlo aj {num(houses)} bytov v rodinných domoch. Časť z nich môže stáť v obci Zavar, ktorá má s Trnavou spoločný stavebný úrad. Pri väčšine rodinných domov totiž úrad neuvádza, kde stoja.</p>
<p class="note">Byt počítame v roku, keď úrad povolil stavbu užívať. {counted} {note}</p>
{flats_table}
</section>

<section>
<h2>Najväčšie dokončené bytové domy od roku {first}</h2>
<table class="projects"><thead><tr><th>Rok</th><th>Stavba podľa rozhodnutia</th><th>Byty</th></tr></thead><tbody>{projects}</tbody></table>
</section>

{builders_section(data["builders"], first, last)}

{permits_section(data["permits"], updated)}

{extra}

{rentals_section(rentals)}

<section>
<h2>Ako sa mení počet obyvateľov</h2>
<p>V rokoch {first} až {last} {"zomrelo" if natural < 0 else "sa narodilo"} o {num(abs(natural))} obyvateľov viac, ako {"sa narodilo" if natural < 0 else "zomrelo"}. {"Odsťahovalo" if moved < 0 else "Prisťahovalo"} sa o {num(abs(moved))} ľudí viac, ako sa {"prisťahovalo" if moved < 0 else "odsťahovalo"}. {f"V rokoch {people[0]['year']} až {last} sťahovaním obyvateľov pribudlo iba v rokoch {', '.join(map(str, gained[:-1]))} a {gained[-1]}." if len(gained) > 1 else ""}</p>
<p class="key"><span class="b">narodení mínus zomrelí</span><span class="a">prisťahovaní mínus odsťahovaní</span></p>
{movement_chart(people, running)}
<p class="note">Stĺpec pod čiarou znamená úbytok obyvateľov. {note}</p>
{people_table}
</section>

<section>
<h2>Koľko rokov majú Trnavčania</h2>
<p>V Trnave je prihlásených {num(sum(ages[:18]))} ľudí mladších ako 18 rokov. Obyvateľov vo veku 65 a viac rokov je {num(sum(ages[65:]))}, teda {share(sum(ages[65:]), sum(ages))}\u00a0% obyvateľov.</p>
{ages_chart(ages)}
</section>

{children_section(ages, schools)}

{map_section(data, places, schools, first)}

<section>
<h2>Vaša ulica</h2>
<form id="hladanie" role="search" data-shown="15" data-words="ulica|ulice|ulíc" data-none="Žiadna ulica nevyhovuje. Skúste kratší názov.">
  <label>Názov ulice <input name="q" type="search" autocomplete="off"></label>
  <label>Zoradiť <select name="zoradit"><option value="1">Najviac obyvateľov</option><option value="2">Najvyšší podiel detí</option><option value="3">Najvyšší podiel seniorov</option><option value="0">Podľa názvu</option></select></label>
</form>
<p id="pocet" aria-live="polite">{plural(len(streets["listed"]), "ulica", "ulice", "ulíc")}</p>
<table class="streets"><thead><tr><th>Ulica</th><th>Obyvatelia</th><th>Deti</th><th>Seniori</th></tr></thead><tbody id="zoznam">{street_rows}</tbody></table>
<p class="more"><button type="button" id="viac" hidden>Zobraziť všetky ulice</button></p>
<p class="note">Za deti považujeme obyvateľov v predproduktívnom veku, za seniorov obyvateľov v poproduktívnom veku. Presné vekové hranice mesto pri týchto údajoch neuvádza, preto podiel seniorov neporovnávajte s podielom ľudí vo veku 65 a viac rokov za celé mesto. V celom zozname tvoria deti {share(kids, everyone)}\u00a0% a seniori {share(seniors, everyone)}\u00a0%. V stĺpci Obyvatelia sú len ľudia s trvalým pobytom, podiely zahŕňajú aj prechodný pobyt. Do zoznamu sme nezaradili {plural(streets["small"].get("streets", 0), "ulicu", "ulice", "ulíc")} s menej ako 50 obyvateľmi, aby sa nedali spoznať jednotlivé domácnosti. Ďalších {num(streets["without_address"])} ľudí má trvalý pobyt v Trnave bez uvedenej ulice.</p>
</section>

<section id="metodika" class="text">
<h2>Ako údaje čítať</h2>
<ul>
  <li><strong>Čo je nový byt.</strong> Počítame byty v nových bytových a rodinných domoch a byty, ktoré vznikli prestavbou. Úpravy existujúcich bytov nepočítame.</li>
  <li><strong>Trnava a Zavar.</strong> Stavebný úrad je <a href="https://uupv.sk/vystavba/zoznam-spolocnych-obecnych-uradov-a-obci">spoločný pre Trnavu a Zavar</a>. Rozhodnutia, v ktorých sa spomína Zavar, sme vynechali. Pri väčšine rodinných domov a pri niekoľkých menších bytových domoch však úrad miesto neuviedol, takže časť z nich môže stáť v Zavare. Roky 2006 a 2007 v grafe nie sú, lebo vtedy sa v Zavare dokončovali aj veľké bytové domy.</li>
  <li><strong>Čo môže chýbať.</strong> Pri {plural(unknown, "dokončenej stavbe", "dokončených stavbách", "dokončených stavbách")} od roku {years[0]["year"]} úrad neuviedol počet bytov. Ak sa dom dokončoval po častiach, niektorý byt môže byť výnimočne započítaný dvakrát.</li>
  <li><strong>Stavebné povolenia.</strong> Počty povolených bytov nájdete v tabuľke pod prvým grafom. K dokončeným bytom ich nepripočítavajte, lebo ten istý dom najprv dostane povolenie a neskôr sa dokončí. Niektoré povolené domy sa nikdy nepostavia.</li>
  <li><strong>Obyvatelia.</strong> Počítame ľudí, ktorí mali na konci roka v Trnave trvalý pobyt.</li>
  {PRIVACY}
</ul>
<p>Mená súkromných osôb nezverejňujeme. Stavebníkov uvádzame iba pri väčších bytových domoch, a to len firmy.</p>
</section>"""


def summary(folder: Path) -> tuple[str, int]:
    """The figure on the overview of cities."""
    data = json.loads((folder / "housing.json").read_text("utf-8"))
    running = date.fromisoformat(data["updated"]).year
    flats = sum(y["bd"] for y in data["flats"]["years"] if running - 10 <= y["year"] < running)
    return f"nové byty v bytových domoch v rokoch {running - 10} až {running - 1}", flats


def pages(folder: Path) -> dict[str, Page]:
    load = lambda name: json.loads((folder / f"{name}.json").read_text("utf-8"))
    data, rentals = load("housing"), load("rentals")
    rows = [r for g in rentals["groups"] for r in g["rows"]]
    if (sum(r[1] for r in rows), sum(r[2] or 0 for r in rows)) != (rentals["total"], rentals["total_free"]):
        raise SystemExit("cities/trnava/rentals.json does not add up to the totals of the city")
    return {"": Page(
        title="Byty a obyvatelia Trnavy",
        description="Koľko bytov v Trnave pribudlo, koľko ľudí je v meste prihlásených a ako sa mesto mení.",
        body=render(data, rentals, load("schools"), load("map"), homes.city_sections(load("homes"), "v Trnave", None)),
        updated=date.fromisoformat(data["updated"]),
        scripts=("table.js", "map.js"),
    )}
