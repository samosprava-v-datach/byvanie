"""The page about Bratislava and the pages of its 17 boroughs."""

import json
from datetime import date
from html import escape
from pathlib import Path

from common import homes, statdata
from common.charts import ages_chart, bars, columns, day, dec, num, pct_growth, places_chart, plural, share, signed, table, young_chart
from common.city import City, Page
from common.texts import PRIVACY

CATALOGUE = "https://data.bratislava.sk/"
CITY = City(
    slug="bratislava", name="Bratislava", genitive="Bratislavy",
    sources=f'<a href="{CATALOGUE}">Open Data Bratislava</a> (CC BY 4.0), <a href="{statdata.SOURCE}">Štatistický úrad SR</a> (CC BY 4.0), <a href="https://skoly-obce.cvtisr.sk/">CVTI SR</a> a '
            '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL)',
)
# Choropleth class cutoffs (5 buckets: 0..4) tailored to the 17 Bratislava districts
CLASSES = {
    "flats": [20, 26, 40, 80],
    "pop": [10, 16, 25, 60],
    "age": [39.5, 41.5, 42.8, 43.4],
    "schools": [500, 1500, 4000, 8000],
}


def stock_chart(series: list[dict], label: str = "Počet bytov podľa sčítaní obyvateľov, domov a bytov.") -> str:
    rows = [
        {"year": s["year"], "title": f'{s["year"]}: {num(s["flats"])} bytov', "parts": [("a", 0, s["flats"])]}
        for s in series
    ]
    return columns(rows, label)


def pop_series_chart(series: list[dict], label: str) -> str:
    rows = [
        {"year": s["year"], "title": f'{s["year"]}: {num(s["residents"])} obyvateľov', "parts": [("a", 0, s["residents"])]}
        for s in series
    ]
    return columns(rows, label)


def migration_chart(people: list[dict]) -> str:
    rows = [
        {
            "year": p["year"],
            "parts": [("a", min(p["moved"], 0), max(p["moved"], 0))],
            "title": f'{p["year"]}: prisťahovaných {num(p["arrived"])}, odsťahovaných {num(p["left"])}, rozdiel {signed(p["moved"])}',
        }
        for p in people
    ]
    return columns(rows, "Rozdiel medzi počtom prisťahovaných a odsťahovaných v Bratislave podľa rokov.")


def map_section(data: dict, schools: dict, places: dict) -> str:
    level = lambda kind, value: sum(value >= limit for limit in CLASSES[kind])
    by_dist_schools = schools["by_district"]
    drawn = []
    labels = []
    for d in data["districts"]:
        code = d["code"]
        geom = places["districts"].get(code)
        if not geom:
            continue
        f_pct = pct_growth(d["flats_2011"], d["flats_2021"])
        p_pct = pct_growth(d["residents_2011"], d["residents_2021"])
        age = d["mean_age_2021"]
        sc = by_dist_schools.get(d["name"], {})
        sc_kids = sc.get("kg_children", 0) + sc.get("primary_children", 0)
        txt_flats = f"{d['name']}: {num(d['flats_2021'])} bytov v roku 2021 ({signed(d['flats_growth'])}, {signed(f_pct)} % od roku 2011)"
        txt_pop = f"{d['name']}: {num(d['residents_2021'])} obyvateľov v roku 2021 ({signed(d['residents_growth'])}, {signed(p_pct)} % od roku 2011)"
        txt_age = f"{d['name']}: priemerný vek {dec(age)} roka v roku 2021 (v roku 2000: {dec(d['mean_age_2000'])})"
        txt_schools = (
            f"{d['name']}: {sc.get('kindergartens', 0)} MŠ ({num(sc.get('kg_children', 0))} detí, "
            f"{num(sc.get('kg_refused', 0))} zamietnutých žiadostí) a {sc.get('primary', 0)} ZŠ ({num(sc.get('primary_children', 0))} žiakov)"
        )
        drawn.append(
            f'<path class="district" d="{geom["d"]}" '
            f'data-href="mc/{d["slug"]}/" '
            f'data-f="{level("flats", f_pct)}" data-p="{level("pop", p_pct)}" '
            f'data-a="{level("age", age)}" data-sc="{level("schools", sc_kids)}" '
            f'data-flats="{escape(txt_flats)}" data-pop="{escape(txt_pop)}" '
            f'data-age="{escape(txt_age)}" data-schools="{escape(txt_schools)}" '
            f'data-text="{escape(txt_flats)}"/>'
        )
        lx, ly = geom["label"]
        labels.append(f'<text x="{lx}" y="{ly}">{escape(d["name"])}</text>')

    def legend_html(kind: str, label: str, unit: str = " %") -> str:
        cuts = CLASSES[kind]
        fmt = lambda v: dec(v) if isinstance(v, float) else num(v)
        spans = (
            [f"menej ako {fmt(cuts[0])}{unit}"]
            + [f"{fmt(a)} až {fmt(b)}{unit}" for a, b in zip(cuts, cuts[1:])]
            + [f"{fmt(cuts[-1])}{unit} a viac"]
        )
        return (
            f'<p class="legend" data-for="{kind}"><span>{label}:</span>'
            + "".join(f'<span><i class="c{i}"></i>{text}</span>' for i, text in enumerate(spans))
            + "</p>"
        )

    water = f'<path class="water" d="{places["water"]}"/>' if places.get("water") else ""
    return f"""<section id="mapa">
<h2>Mapa mestských častí</h2>
<fieldset class="modes"><legend class="sr">Čo má mapa ukázať</legend>
<label><input type="radio" name="mapa" value="flats" checked> Rast počtu bytov</label>
<label><input type="radio" name="mapa" value="pop"> Rast počtu obyvateľov</label>
<label><input type="radio" name="mapa" value="age"> Priemerný vek</label>
<label><input type="radio" name="mapa" value="schools"> Deti v škôlkach a školách</label>
</fieldset>
<div class="map" data-mode="flats" data-zoom-to="4">
<svg viewBox="0 0 {places['width']} {places['height']}" role="img" aria-label="Mapa 17 mestských častí Bratislavy. Rovnaké údaje sú v tabuľke pod mapou.">
<g class="districts-layer">{"".join(drawn)}</g>
{water}
<g class="names">{"".join(labels)}</g>
</svg>
<div class="zoom"><button type="button" data-zoom="in" aria-label="Priblížiť">+</button><button type="button" data-zoom="out" aria-label="Oddialiť">−</button></div>
</div>
<p class="picked" aria-live="polite">Kliknite na mestskú časť.</p>
{legend_html("flats", "Rast počtu bytov od roku 2011 do roku 2021", " %")}
{legend_html("pop", "Rast počtu obyvateľov od roku 2011 do roku 2021", " %")}
{legend_html("age", "Priemerný vek v roku 2021", " r.")}
{legend_html("schools", "Deti v škôlkach a školách", "")}
<p class="note">Hranice 17 mestských častí: <a href="{CATALOGUE}">Open Data Bratislava</a> (CC BY 4.0). Počty bytov a obyvateľov sú zo sčítaní v rokoch 2011 a 2021, priemerný vek zo štatistiky obyvateľstva za rok 2021. Počty detí v školách sú z CVTI SR k 15. septembru {schools["year"]}.</p>
</section>"""


def children_section(ages: list[int], schools: dict, slug_by_name: dict[str, str]) -> str:
    small, middle = sum(ages[:3]), sum(ages[3:6])
    rows = schools["series"]
    last = rows[-1]
    now_kg = sum(s["children"] for s in schools["kindergartens"])
    now_prim = sum(s["children"] for s in schools["primary"])
    history = table(
        ["Jeseň", "Miesta", "Deti", "Žiadosti", "Zamietnuté žiadosti"],
        [
            [
                str(r["year"]),
                num(r["capacity"]),
                num(r["children"]),
                num(r["applied"]) if r["applied"] is not None else "–",
                num(r["refused"]),
            ]
            for r in reversed(rows)
        ],
    )
    by_dist_rows = [
        [
            f'<a href="mc/{slug_by_name[name]}/">{escape(name)}</a>' if name in slug_by_name else escape(name),
            str(info["kindergartens"]),
            num(info["kg_children"]),
            num(info["kg_capacity"]),
            num(info["kg_refused"]),
            str(info["primary"]),
            num(info["primary_children"]),
        ]
        for name, info in sorted(
            schools["by_district"].items(),
            key=lambda kv: -(kv[1]["kg_children"] + kv[1]["primary_children"]),
        )
    ]
    dist_table = table(
        ["Mestská časť", "MŠ", "Deti v MŠ", f"Kapacita MŠ ({last['year']})", f"Zamietnuté ({last['year']})", "ZŠ", "Žiaci v ZŠ"],
        by_dist_rows,
        "Škôlky a školy podľa mestských častí",
    )
    return f"""<section id="deti">
<h2>Deti, škôlky a školy</h2>
<p>V polovici roka 2021 malo v Bratislave trvalý pobyt {num(middle)} detí vo veku 3 až 5 rokov a {num(small)} mladších.</p>
<p class="key"><span class="b">deti mladšie ako 3 roky</span><span class="a">deti od 3 do 14 rokov</span></p>
{young_chart(ages, "Počet obyvateľov Bratislavy vo veku 0 až 14 rokov v roku 2021")}
<p class="note">Počty detí podľa veku v polovici roka 2021. Zdroj: Open Data Bratislava.</p>
<h3>Miesta v materských školách</h3>
<p>Na jeseň {last["year"]} mali bratislavské škôlky spolu <strong>{num(last["capacity"])} miest</strong> a chodilo do nich {num(last["children"])} detí. Za predchádzajúci školský rok pritom pre nedostatok miesta zamietli <strong>{num(last["refused"])} žiadostí</strong>. Detí bez škôlky mohlo byť menej, lebo rodičia môžu podať žiadosť do viacerých škôlok. Voľné miesta navyše nemusia byť v mestskej časti, kde rodina býva.</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
{places_chart(rows, "Miesta a deti v bratislavských materských školách podľa roka.")}
{history}
<h3>Koľko detí chodí do škôlok a škôl</h3>
<p>K 15. septembru {schools["year"]} chodilo do {len(schools["kindergartens"])} materských škôl {num(now_kg)} detí a do {len(schools["primary"])} základných škôl {num(now_prim)} žiakov. Započítané sú aj deti, ktoré do Bratislavy dochádzajú z okolia.</p>
{dist_table}
<p class="note">Zdroj: Centrum vedecko-technických informácií SR, <a href="https://skoly-obce.cvtisr.sk/data/materske-skoly/">Školy-obce</a> a <a href="https://www.cvtisr.sk/informacie-o-skolstve/registre/zoznamy-skol-a-skolskych-zariadeni">zoznamy škôl</a>. Špeciálne školy v údajoch nie sú.</p>
</section>"""


def render(data: dict, schools: dict, places: dict, extra: str = "") -> str:
    """extra are the sections about finished flats and what the flats are like."""
    stock = data["housing_stock"]
    flats_2011 = next(s["flats"] for s in stock if s["year"] == 2011)
    flats_2021 = next(s["flats"] for s in stock if s["year"] == 2021)
    flats_added = flats_2021 - flats_2011

    districts = data["districts"]
    slug_by_name = {d["name"]: d["slug"] for d in districts}
    pop_2011 = sum(d["residents_2011"] for d in districts)
    pop_2021 = sum(d["residents_2021"] for d in districts)
    pop_added = pop_2021 - pop_2011

    people = data["population"]
    total_moved = sum(p["moved"] for p in people if p["year"] >= 2011)
    last_school = schools["series"][-1]
    ages = data["ages"]
    city_flats = data["city_flats"]

    growth_bars = [
        (
            f'<a href="mc/{d["slug"]}/">{escape(d["name"])}</a>',
            d["flats_growth"],
            f"{signed(d['flats_growth'])} ({signed(pct_growth(d['flats_2011'], d['flats_2021']))}\u00a0%)",
        )
        for d in sorted(districts, key=lambda x: (-x["flats_growth"], x["name"]))
    ]

    stock_table = table(
        ["Rok sčítania", "Počet bytov", "Zmena od predchádzajúceho sčítania"],
        [
            [
                str(s["year"]),
                num(s["flats"]),
                signed(s["flats"] - stock[i - 1]["flats"]) if i > 0 else "–",
            ]
            for i, s in enumerate(stock)
        ],
    )

    people_table = table(
        ["Rok", "Obyvatelia (31. 12.)", "Prisťahovaní", "Odsťahovaní", "Rozdiel"],
        [
            [str(p["year"]), num(p["residents"]), num(p["arrived"]), num(p["left"]), signed(p["moved"])]
            for p in reversed(people)
        ],
    )

    city_flats_table = table(
        ["Objekt", "Byty"],
        [[escape(addr), num(cnt)] for addr, cnt in city_flats["rows"]],
        "Zoznam objektov vo vlastníctve hlavného mesta",
    )

    by_dist_schools = schools["by_district"]
    district_rows = []
    for d in districts:
        sc = by_dist_schools.get(d["name"], {})
        sc_kids = sc.get("kg_children", 0) + sc.get("primary_children", 0)
        f_pct = pct_growth(d["flats_2011"], d["flats_2021"])
        p_pct = pct_growth(d["residents_2011"], d["residents_2021"])
        district_rows.append(
            f'<tr data-name="{escape(d["name"])}">'
            f'<td><strong><a href="mc/{d["slug"]}/">{escape(d["name"])}</a></strong><span class="meta">{escape(d["okres"])}</span></td>'
            f'<td data-v="{d["residents_2021"]}">{num(d["residents_2021"])}</td>'
            f'<td data-v="{d["residents_growth"]}">{signed(d["residents_growth"])}<span class="meta">{signed(p_pct)}\u00a0%</span></td>'
            f'<td data-v="{d["flats_2021"]}">{num(d["flats_2021"])}</td>'
            f'<td data-v="{d["flats_growth"]}">{signed(d["flats_growth"])}<span class="meta">{signed(f_pct)}\u00a0%</span></td>'
            f'<td data-v="{d["mean_age_2021"]}">{dec(d["mean_age_2021"])}</td>'
            f'<td data-v="{sc_kids}">{num(sc_kids)}</td>'
            f"</tr>"
        )

    youngest = min(districts, key=lambda d: d["mean_age_2021"])
    oldest = max(districts, key=lambda d: d["mean_age_2021"])
    most = [d["name"] for d in sorted(districts, key=lambda d: -d["flats_growth"])[:3]]
    fastest_flats = max(districts, key=lambda d: pct_growth(d["flats_2011"], d["flats_2021"]))

    return f"""<div class="wrap intro">
<h1>V Bratislave pribúdajú byty aj obyvatelia</h1>
<p class="lead">Medzi sčítaniami v rokoch 2011 a 2021 pribudlo v Bratislave <strong>{num(flats_added)} bytov</strong> (+{pct_growth(flats_2011, flats_2021)}\u00a0%) a <strong>{num(pop_added)} obyvateľov</strong> s trvalým pobytom (+{pct_growth(pop_2011, pop_2021)}\u00a0%).</p>
<dl class="figures">
  <div><dt>nárast počtu bytov medzi sčítaniami v rokoch 2011 a 2021</dt><dd>{num(flats_added)}</dd></div>
  <div><dt>obyvateľov podľa sčítania v roku 2021</dt><dd>{num(pop_2021)}</dd></div>
  <div><dt>zamietnutých žiadostí o miesto v škôlke (údaj z jesene {last_school["year"]})</dt><dd>{num(last_school["refused"])}</dd></div>
</dl>
<p class="note">Stavebný úrad má v Bratislave každá zo 17 mestských častí a mesto nezverejňuje spoločný zoznam povolení. Porovnávame preto sčítania. Rozdiel medzi nimi nie je počet dokončených bytov. Každá mestská časť má na tomto webe aj vlastnú stránku, otvoríte ju kliknutím na jej názov.</p>
</div>

<section>
<h2>Ako pribúdajú byty</h2>
<p>V roku 2011 bolo v Bratislave {num(flats_2011)} bytov, o desať rokov neskôr už <strong>{num(flats_2021)}</strong>. Najviac ich pribudlo v mestských častiach {escape(most[0])}, {escape(most[1])} a {escape(most[2])}. V pomere k pôvodnému počtu bytov najrýchlejšie rástla mestská časť {escape(fastest_flats["name"])} (+{pct_growth(fastest_flats["flats_2011"], fastest_flats["flats_2021"])}\u00a0%).</p>
{stock_chart(stock)}
{stock_table}
<h3>Koľko bytov pribudlo v mestských častiach (2011 až 2021)</h3>
{bars(growth_bars)}
<p class="note">Počítame všetky byty, aj neobývané. Zdroj: <a href="{statdata.SOURCE}">Štatistický úrad SR, STATdata</a>, sčítania z rokov 1980 až 2021.</p>
</section>

{extra}

<section>
<h2>Koľko bytov vlastní hlavné mesto</h2>
<p>K {day(date.fromisoformat(city_flats["date"]))} spravovalo hlavné mesto <strong>{num(city_flats["total"])} bytov</strong> v {city_flats["buildings"]} objektoch. V roku 2025 mesto dokončilo na Muchovom námestí <a href="https://bratislava.sk/spravy/bratislava-dokoncila-stavbu-mestskej-najomnej-bytovky-so-103-najomnymi-bytmi">bytový dom so 103 bytmi</a>. Ďalších <a href="https://bratislava.sk/spravy/dalsi-krok-k-zvyseniu-dostupnosti-byvania-v-hlavnom-meste">vyše 1 000 bytov</a> majú v správe mestské časti.</p>
{city_flats_table}
<p class="note">Zdroj zoznamu: Open Data Bratislava, súbor o bytoch hlavného mesta, ktoré nie sú zverené mestským častiam.</p>
</section>

<section>
<h2>Ako sa mení počet obyvateľov</h2>
<p>V rokoch 2011 až 2021 sa do Bratislavy prisťahovalo o <strong>{num(total_moved)} ľudí</strong> viac, ako sa z nej odsťahovalo. Počet obyvateľov sa výrazne zmenil v rokoch 2002, 2011 a 2021, najmä preto, že ho štatistici spresnili podľa sčítania. Pokles medzi rokmi 2001 a 2002 vyplýva zo sčítania v roku 2001: mesto pri roku 2001 uvádza ešte počet pred spresnením.</p>
<p class="key"><span class="a">prisťahovaní mínus odsťahovaní</span></p>
{migration_chart(people)}
<p class="note">Stĺpec pod čiarou znamená, že sa viac ľudí odsťahovalo, ako prisťahovalo. Zdroj: Open Data Bratislava, roky 2000 až 2021.</p>
{people_table}
</section>

<section>
<h2>Koľko rokov majú Bratislavčania</h2>
<p>V polovici roka 2021 žilo v Bratislave {num(sum(ages[:18]))} ľudí mladších ako 18 rokov. Obyvateľov vo veku 65 a viac rokov bolo {num(sum(ages[65:]))}, teda {share(sum(ages[65:]), sum(ages))}\u00a0%. Najnižší priemerný vek mala mestská časť {escape(youngest["name"])} ({dec(youngest["mean_age_2021"])} roka), najvyšší {escape(oldest["name"])} ({dec(oldest["mean_age_2021"])} roka).</p>
{ages_chart(ages)}
</section>

{children_section(ages, schools, slug_by_name)}

{map_section(data, schools, places)}

<section>
<h2>Vaša mestská časť</h2>
<form id="hladanie" role="search" data-words="mestská časť|mestské časti|mestských častí" data-none="Žiadna mestská časť nevyhovuje.">
  <label>Názov mestskej časti <input name="q" type="search" autocomplete="off" placeholder="Napr. Petržalka, Ružinov…"></label>
  <label>Zoradiť <select name="zoradit">
    <option value="1">Najviac obyvateľov</option>
    <option value="4">Najväčší nárast počtu bytov</option>
    <option value="2">Najviac nových obyvateľov</option>
    <option value="3">Najviac bytov spolu</option>
    <option value="5">Najvyšší priemerný vek</option>
    <option value="6">Najviac detí v MŠ a ZŠ</option>
    <option value="0">Podľa názvu</option>
  </select></label>
</form>
<p id="pocet" aria-live="polite">17 mestských častí</p>
<div class="scroll">
<table class="districts">
<thead><tr><th>Mestská časť</th><th>Obyvatelia (2021)</th><th>Zmena od roku 2011</th><th>Byty (2021)</th><th>Zmena počtu bytov od roku 2011</th><th>Priemerný vek</th><th>Deti v MŠ a ZŠ ({schools["year"]})</th></tr></thead>
<tbody id="zoznam">{"".join(district_rows)}</tbody>
</table>
</div>
<p class="note">Kliknutím na názov otvoríte stránku mestskej časti. Počty obyvateľov a bytov sú zo sčítaní v rokoch 2011 a 2021, priemerný vek zo štatistiky obyvateľstva za rok 2021. Počty detí v materských a základných školách sú za školský rok {schools["year"]}/{str(schools["year"] + 1)[2:]} z CVTI SR.</p>
</section>

<section id="metodika" class="text">
<h2>Ako údaje čítať</h2>
<ul>
  <li><strong>Mestské časti namiesto ulíc.</strong> Počty obyvateľov podľa ulíc Bratislava pre ochranu osobných údajov nezverejňuje. Povolenia a kolaudácie vydáva 17 mestských častí a spoločný otvorený zoznam nemajú.</li>
  <li><strong>Počet bytov.</strong> Údaje sú zo sčítaní obyvateľov, domov a bytov v rokoch 1980 až 2021 a zahŕňajú všetky byty, obývané aj prázdne. Za mestské časti sú dostupné od roku 1991. Rozdiel medzi sčítaniami nie je počet dokončených bytov, lebo niektoré byty medzitým zanikli alebo sa začali používať inak a mohol sa zmeniť aj spôsob, akým sa byty sčítavali. Mesto na portáli Open Data Bratislava uvádza do roku 2011 len obývané byty, ale za rok 2021 všetky, preto sme použili údaje Štatistického úradu SR.</li>
  <li><strong>Obyvatelia.</strong> Počítame ľudí s trvalým pobytom v Bratislave. V skutočnosti v meste žije viac ľudí, lebo niektorí tu trvalý pobyt prihlásený nemajú.</li>
  <li><strong>Škôlky a školy.</strong> Počty miest a zamietnutých žiadostí sme sčítali za všetkých 17 mestských častí z portálu Školy-obce (CVTI SR).</li>
  {PRIVACY}
</ul>
</section>"""


def in_schools(n: int, one: str, many: str) -> str:
    return f"jednej {one}" if n == 1 else f"{n} {many}"


def render_district(d: dict, data: dict, schools: dict, places: dict, extra: str = "") -> str:
    districts = data["districts"]
    city_pop_2021 = sum(x["residents_2021"] for x in districts)
    city_pop_2011 = sum(x["residents_2011"] for x in districts)
    city_flats_2021 = sum(x["flats_2021"] for x in districts)
    city_flats_2011 = sum(x["flats_2011"] for x in districts)

    f_pct = pct_growth(d["flats_2011"], d["flats_2021"])
    p_pct = pct_growth(d["residents_2011"], d["residents_2021"])
    city_f_pct = pct_growth(city_flats_2011, city_flats_2021)
    city_p_pct = pct_growth(city_pop_2011, city_pop_2021)
    per_flat = d["residents_2021"] / d["flats_2021"] if d["flats_2021"] else 0.0
    city_per_flat = city_pop_2021 / city_flats_2021 if city_flats_2021 else 0.0
    age_delta = d["mean_age_2021"] - d["mean_age_2000"]

    pop_rank = next(i for i, x in enumerate(sorted(districts, key=lambda r: -r["residents_2021"]), 1) if x["code"] == d["code"])
    age_rank = next(i for i, x in enumerate(sorted(districts, key=lambda r: r["mean_age_2021"]), 1) if x["code"] == d["code"])

    sc = schools["by_district"].get(d["name"], {})
    sc_series = schools.get("series_by_district", {}).get(d["name"], [])
    sc_kids = sc.get("kg_children", 0) + sc.get("primary_children", 0)
    last_kg = sc_series[-1] if sc_series else None

    kgs = [s for s in schools["kindergartens"] if s["district"] == d["name"]]
    prims = [s for s in schools["primary"] if s["district"] == d["name"]]

    flats_series = d.get("flats_series") or [{"year": 2011, "flats": d["flats_2011"]}, {"year": 2021, "flats": d["flats_2021"]}]
    pop_series = d.get("pop_series") or [{"year": 2011, "residents": d["residents_2011"]}, {"year": 2021, "residents": d["residents_2021"]}]

    flats_table = table(
        ["Rok sčítania", "Byty", "Zmena od predchádzajúceho sčítania"],
        [
            [
                str(s["year"]),
                num(s["flats"]),
                signed(s["flats"] - flats_series[i - 1]["flats"]) if i > 0 else "–",
            ]
            for i, s in enumerate(flats_series)
        ],
    )
    pop_table = table(
        ["Rok sčítania", "Obyvatelia", "Zmena od predchádzajúceho sčítania"],
        [
            [
                str(s["year"]),
                num(s["residents"]),
                signed(s["residents"] - pop_series[i - 1]["residents"]) if i > 0 else "–",
            ]
            for i, s in enumerate(pop_series)
        ],
    )

    kg_block = ""
    if sc_series:
        kg_history = table(
            ["Jeseň", "Miesta", "Deti", "Žiadosti", "Zamietnuté žiadosti"],
            [
                [
                    str(r["year"]),
                    num(r["capacity"] or 0),
                    num(r["children"] or 0),
                    num(r["applied"]) if r.get("applied") is not None else "–",
                    num(r["refused"] or 0),
                ]
                for r in reversed(sc_series)
            ],
        )
        count = last_kg["refused"] or 0
        refused = (
            f"Za predchádzajúci školský rok zamietli pre nedostatok miesta <strong>{plural(count, 'žiadosť', 'žiadosti', 'žiadostí')}</strong>."
            if count else "Za predchádzajúci školský rok nezamietli pre nedostatok miesta žiadnu žiadosť."
        )
        kg_block = f"""<h3>Miesta v materských školách</h3>
<p>Na jeseň {last_kg["year"]} bolo v miestnych materských školách <strong>{num(last_kg["capacity"] or 0)} miest</strong> a chodilo do nich {num(last_kg["children"] or 0)} detí. {refused}</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
{places_chart(sc_series, f"Miesta a deti v materských školách v mestskej časti {d['name']} podľa roka.")}
{kg_history}"""

    school_rows = [
        [f"MŠ {escape(s['address'])}", escape(s["founder"]), num(s["children"])] for s in kgs
    ] + [
        [f"ZŠ {escape(s['address'])}", escape(s["founder"]), num(s["children"])] for s in prims
    ]
    schools_list_html = (
        table(["Škola", "Zriaďovateľ", "Deti / žiaci"], school_rows, "Zoznam škôlok a škôl", open_by_default=len(school_rows) <= 15)
        if school_rows
        else "<p>CVTI SR v tejto mestskej časti neuvádza žiadnu bežnú materskú ani základnú školu.</p>"
    )

    # Locator SVG: all 17 districts, current highlighted, others clickable
    loc_paths = []
    for other in districts:
        geom = places["districts"].get(other["code"])
        if not geom:
            continue
        if other["code"] == d["code"]:
            loc_paths.append(f'<path class="loc-active" d="{geom["d"]}"><title>{escape(other["name"])}</title></path>')
        else:
            loc_paths.append(
                f'<a href="../{other["slug"]}/"><path class="loc-other" d="{geom["d"]}"><title>{escape(other["name"])}</title></path></a>'
            )
    current_attr = ' aria-current="page"'
    other_links = "".join(
        f'<li><a href="../{o["slug"]}/"{current_attr if o["code"] == d["code"] else ""}>{escape(o["name"])}</a></li>'
        for o in sorted(districts, key=lambda x: x["name"])
    )

    return f"""<div class="wrap intro">
<p class="crumb"><a href="../../">← Všetky mestské časti Bratislavy</a> · {escape(d["okres"])}</p>
<h1>{escape(d["name"])}</h1>
<p class="lead">V roku 2021 tu malo trvalý pobyt <strong>{num(d["residents_2021"])} obyvateľov</strong>, teda {dec(d["residents_2021"] / city_pop_2021 * 100)}\u00a0% obyvateľov mesta. V poradí 17 mestských častí podľa počtu obyvateľov je na {pop_rank}. mieste. Bytov bolo <strong>{num(d["flats_2021"])}</strong>, o {num(d["flats_growth"])} viac ako v roku 2011.</p>
<dl class="figures">
  <div><dt>obyvateľov v roku 2021 ({signed(d["residents_growth"])}, {signed(p_pct)}\u00a0%)</dt><dd>{num(d["residents_2021"])}</dd></div>
  <div><dt>nárast počtu bytov medzi sčítaniami v rokoch 2011 a 2021 ({signed(f_pct)}\u00a0%)</dt><dd>{num(d["flats_growth"])}</dd></div>
  <div><dt>detí v MŠ a ZŠ (jeseň {schools["year"]})</dt><dd>{num(sc_kids)}</dd></div>
</dl>
</div>

<section>
<h2>Byty</h2>
<p>Počet bytov sa za desať rokov zvýšil z {num(d["flats_2011"])} na <strong>{num(d["flats_2021"])}</strong>, čiže o {f_pct}\u00a0%. V celej Bratislave ich pribudlo {city_f_pct}\u00a0%. Na jeden byt tu v roku 2021 pripadalo v priemere <strong>{dec(per_flat, 2)} obyvateľa</strong>, v celom meste {dec(city_per_flat, 2)}.</p>
{stock_chart(flats_series, f"Počet bytov v mestskej časti {d['name']} podľa sčítaní.")}
{flats_table}
<p class="note">Rozdiel medzi sčítaniami nie je počet dokončených bytov. <a href="../../#metodika">Ako údaje čítať</a></p>
</section>

{extra}

<section>
<h2>Obyvatelia a vek</h2>
<p>Medzi sčítaniami v rokoch 2011 a 2021 tu pribudlo <strong>{num(d["residents_growth"])} obyvateľov</strong> ({signed(p_pct)}\u00a0%, v celej Bratislave +{city_p_pct}\u00a0%). Priemerný vek bol v roku 2021 <strong>{dec(d["mean_age_2021"])} roka</strong>, o {dec(abs(age_delta))} roka {"vyšší" if age_delta > 0 else "nižší"} ako v roku 2000. V poradí od najmladšej mestskej časti po najstaršiu je na {age_rank}. mieste.</p>
{pop_series_chart(pop_series, f"Počet obyvateľov v mestskej časti {d['name']} podľa sčítaní.")}
{pop_table}
</section>

<section>
<h2>Škôlky a školy</h2>
<p>K 15. septembru {schools["year"]} tu bolo <strong>{num(sc.get("kg_children", 0))} detí</strong> v {in_schools(len(kgs), "materskej škole", "materských školách")}{f" a <strong>{num(sc['primary_children'])} žiakov</strong> v " + in_schools(len(prims), "základnej škole", "základných školách") if prims else ". Bežnú základnú školu tu CVTI SR neuvádza"}.</p>
{kg_block}
<h3>Zoznam škôlok a škôl ({schools["year"]})</h3>
{schools_list_html}
<p class="note">Zdroj: CVTI SR (<a href="https://skoly-obce.cvtisr.sk/data/materske-skoly/">Školy-obce</a> a zoznamy škôl). Špeciálne školy v údajoch nie sú.</p>
</section>

<section>
<h2>Poloha a ostatné mestské časti</h2>
<div class="locator-grid">
  <div class="locator">
    <svg viewBox="0 0 {places['width']} {places['height']}" role="img" aria-label="Poloha mestskej časti {escape(d['name'])} v Bratislave">
      {"".join(loc_paths)}
    </svg>
  </div>
  <ul class="district-links">{other_links}</ul>
</div>
</section>"""


def summary(folder: Path) -> tuple[str, int]:
    """The figure on the overview of cities."""
    districts = json.loads((folder / "housing.json").read_text("utf-8"))["districts"]
    return "nárast počtu bytov medzi sčítaniami v rokoch 2011 a 2021", sum(d["flats_growth"] for d in districts)


def pages(folder: Path) -> dict[str, Page]:
    load = lambda name: json.loads((folder / f"{name}.json").read_text("utf-8"))
    data, schools, places = load("housing"), load("schools"), load("map")
    updated = date.fromisoformat(data["updated"])
    flats = load("homes")
    links = {d["name"]: f"mc/{d['slug']}/" for d in data["districts"]}
    extra = homes.city_sections(flats, "v Bratislave", "Údaj je súčtom okresov Bratislava I až V, teda za celé mesto.", links)
    found = {"": Page(
        title="Byty a obyvatelia Bratislavy",
        description="Koľko bytov a obyvateľov pribudlo v 17 mestských častiach Bratislavy a ako sa mesto mení.",
        body=render(data, schools, places, extra),
        updated=updated,
        scripts=("table.js", "map.js"),
    )}
    for d in data["districts"]:
        found[f"mc/{d['slug']}/"] = Page(
            title=f"{d['name']}: byty a obyvatelia",
            description=f"Byty, obyvatelia, priemerný vek a školy v bratislavskej mestskej časti {d['name']}.",
            body=render_district(d, data, schools, places, homes.borough_section(flats, d["name"])),
            updated=updated,
        )
    return found
