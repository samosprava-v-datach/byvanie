"""The page that compares the cities. Every figure is from the same source for all of them."""

from datetime import date

from common import homes as h
from common.charts import bars, dec, num, pct_growth, signed, table
from common.city import City, Page

PATH = "porovnanie/"


def compare_page(cities: list[tuple[City, dict]]) -> Page:
    """cities: the city and its homes.json."""
    flats, census = (lambda d, y: d["flats"][str(y)]), (lambda d, y: d["census"][str(y)])
    first, last = (h.decade(cities[0][1])[i]["year"] for i in (0, -1))
    people, ages = cities[0][1]["residents"]["year"], cities[0][1]["mean_age"]["year"]
    measures = [
        ("Koľko bytov pripadá na 1 000 obyvateľov", lambda d: flats(d, 2021) * 1000 / census(d, 2021), lambda v: num(v),
         "Všetky byty a obyvatelia s trvalým pobytom podľa sčítania v roku 2021. Vysoké číslo môže znamenať aj to, že v meste žije veľa ľudí bez trvalého pobytu."),
        ("O koľko vzrástol počet bytov", lambda d: (flats(d, 2021) - flats(d, 2011)) * 100 / flats(d, 2011), lambda v: f"{dec(v)}\u00a0%",
         "Rozdiel medzi sčítaniami v rokoch 2011 a 2021. Nie je to počet dokončených bytov."),
        ("Koľko bytov sa dokončí za rok na 1 000 obyvateľov", h.finished_per_thousand, lambda v: dec(v),
         f"Priemer rokov {first} až {last}. V Bratislave a Košiciach ide o celé mesto, v ostatných mestách o celý okres vrátane okolitých obcí."),
        ("V koľkých bytoch nemá nikto trvalý pobyt", lambda d: h.without_residents(d["city"]), lambda v: f"{dec(v)}\u00a0%",
         "Sčítanie v roku 2021. Neznamená to, že sú tieto byty prázdne, môže v nich bývať niekto s trvalým pobytom inde."),
        ("Aký je priemerný vek", lambda d: d["mean_age"]["age"], lambda v: f"{dec(v)} roka", f"Obyvatelia s trvalým pobytom v roku {ages}."),
    ]
    sections = ""
    for heading, value, text, note in measures:
        rows = sorted(((c, value(d)) for c, d in cities), key=lambda row: -row[1])
        sections += f"""<section>
<h2>{heading}</h2>
<div class="homes one">{bars([(f'<a href="../{c.slug}/">{c.name}</a>', v, text(v)) for c, v in rows])}</div>
<p class="note">{note}</p>
</section>
"""
    head = ["Mesto", f"Obyvatelia na konci roka {people}", "Zmena počtu obyvateľov 2011 až 2021", "Byty v roku 2021", "Zmena počtu bytov 2011 až 2021", "Obyvateľov na jeden byt"]
    rows = [[f'<a href="../{c.slug}/">{c.name}</a>', num(d["residents"]["count"]), f"{signed(pct_growth(census(d, 2011), census(d, 2021)))}\u00a0%", num(flats(d, 2021)),
             f"{signed(pct_growth(flats(d, 2011), flats(d, 2021)))}\u00a0%", dec(census(d, 2021) / flats(d, 2021), 2)]
            for c, d in sorted(cities, key=lambda item: -item[1]["residents"]["count"])]
    body = f"""<div class="wrap intro">
<p class="crumb"><a href="../">← Všetky mestá</a></p>
<h1>Porovnanie krajských miest</h1>
<p class="lead">Každý údaj je pre všetky mestá z rovnakého zdroja a z rovnakého obdobia. Dokončené byty sú však pri šiestich mestách známe len za celý okres.</p>
{table(head, rows, open_by_default=True)}
<p class="note">Obyvatelia sú ľudia s trvalým pobytom. Zmeny a počet obyvateľov na byt sú zo sčítaní. Počet obyvateľov na konci roka je zo štatistického úradu a môže sa líšiť od evidencie mesta, ktorú uvádza napríklad stránka Trnavy. Zdroj: {h.STATDATA}.</p>
</div>

{sections}<section class="text">
<h2>Odkiaľ sú údaje</h2>
<p>{h.STATDATA} a {h.CENSUS}. Miesta v materských školách porovnáva <a href="../">úvodná stránka</a>.</p>
</section>"""
    return Page("Porovnanie krajských miest", "Byty, výstavba a obyvatelia ôsmich krajských miest vedľa seba.", body,
                max(date.fromisoformat(d["updated"]) for _, d in cities))
