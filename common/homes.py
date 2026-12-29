"""Sections about finished flats and about what the flats are like, the same for every city. The data is from homes.py."""

from html import escape

from common import statdata
from common.charts import bars, columns, dec, num, share, table

STATDATA = f'<a href="{statdata.SOURCE}">Štatistický úrad SR, STATdata</a>'
CENSUS = '<a href="https://www.scitanie.sk/byty/rozsirene-vysledky">sčítanie obyvateľov, domov a bytov 2021</a>'
NEW_REGISTER = 2025  # since the third quarter the office counts finished flats in another way
YEARS = 10
LABELS = {
    "buildings": ("V akých domoch sú", {"apartment": "bytový dom (4 a viac bytov)", "family": "rodinný dom (najviac 3 byty)", "other": "iná budova alebo nezistené"}),
    "rooms": ("Koľko majú izieb", {"1": "1 izba", "2": "2 izby", "3": "3 izby", "4": "4 izby", "5": "5 a viac izieb", "unknown": "nezistené"}),
    "area": ("Aké sú veľké", {"0": "menej ako 40 m²", "40": "40 až 60 m²", "60": "60 až 80 m²", "80": "80 až 100 m²", "100": "100 m² a viac", "unknown": "nezistené"}),
    "owners": ("Komu patria", {"flat": "vlastný byt (nie rodinný dom)", "house": "byt vo vlastnom rodinnom dome", "city": "obecný byt", "cooperative": "družstevný byt",
                               "rented": "byt v nájme", "other": "iná forma užívania", "unknown": "nezistené"}),
}


def decade(homes: dict) -> list[dict]:
    """The ten newest years counted in the same way."""
    return [r for r in homes["finished"] if r["year"] < NEW_REGISTER][-YEARS:]


def finished_per_thousand(homes: dict) -> float:
    """Finished flats a year for 1 000 residents of the district."""
    rows = decade(homes)
    years = {r["year"] for r in rows}
    return sum(r["flats"] for r in rows) * 1000 / sum(r["residents"] for r in homes["around"] if r["year"] in years)


def without_residents(found: dict) -> float:
    return found["registered"]["no"] * 100 / sum(found["registered"].values())


def finished_section(homes: dict, area: str) -> str:
    """area says what the figures cover."""
    rows, last = homes["finished"], decade(homes)
    total = sum(r["flats"] for r in last)
    best = max(last, key=lambda r: r["flats"])
    chart = columns([{"year": r["year"], "title": f"{r['year']}: {num(r['flats'])} bytov", "parts": [("a", 0, r["flats"])]} for r in rows],
                    "Dokončené byty podľa roku. Čísla sú v tabuľke pod grafom.", NEW_REGISTER)
    return f"""<section id="dokoncene">
<h2>Koľko bytov sa dokončilo</h2>
<p>V rokoch {last[0]["year"]} až {last[-1]["year"]} sa dokončilo <strong>{num(total)} bytov</strong>, v priemere {num(total / len(last))} ročne. V tomto období ich bolo najviac v roku {best["year"]} ({num(best["flats"])}). {area}</p>
{chart}
{table(["Rok", "Dokončené byty"], [[str(r["year"]), num(r["flats"])] for r in reversed(rows)])}
<p class="note">Od tretieho štvrťroka {NEW_REGISTER} berie štatistický úrad údaje z nového registra. Údaje za druhý polrok {NEW_REGISTER} ešte spresní. Šrafovaný rok {NEW_REGISTER} preto s predchádzajúcimi neporovnávajte. Zdroj: {STATDATA}.</p>
</section>"""


def kinds(found: dict) -> str:
    total = sum(found["registered"].values())
    few = "&lt;\u00a01"  # a share that would be rounded to zero
    percent = lambda n: f"{num(n)} ({share(n, total) or few}\u00a0%)"
    blocks = ""
    for kind, (heading, labels) in LABELS.items():
        blocks += f"<div><h3>{heading}</h3>{bars([(label, found[kind][key], percent(found[kind][key])) for key, label in labels.items() if found[kind][key]])}</div>"
    return f'<div class="homes">{blocks}</div>'


def kinds_note(found: dict) -> str:
    rented = found["owners"]["rented"]
    listed = f"ako byt v nájme ich uvádza len {num(rented)}, ďalšie môžu byť zarátané inde" if rented else "neuvádza tu žiadny byt v nájme, môžu však byť zarátané inde"
    return ("<p class=\"note\">Za izbu sa počíta obytná miestnosť s plochou aspoň 8 m². Veľkosť je celková podlahová plocha bytu, bez balkóna, terasy a pivnice. "
            f"Koľko bytov sa súkromne prenajíma, zo sčítania nezistíte: {listed}. Počet obecných bytov sa môže líšiť od evidencie mesta. "
            f"Zdroj: {STATDATA}, sčítanie k 1. januáru 2021.</p>")


def registered_text(found: dict, inside: str) -> str:
    none, total = found["registered"]["no"], sum(found["registered"].values())
    return (f"V čase sčítania v roku 2021 nemal nikto trvalý pobyt v <strong>{num(none)} {'byte' if none == 1 else 'bytoch'}</strong>. "
            f"Je to {share(none, total)}\u00a0% zo všetkých {num(total)} bytov {inside}.")


REGISTERED_NOTE = ("Neznamená to, že sú tieto byty prázdne. Môže v nich bývať nájomník alebo vlastník, ktorý má trvalý pobyt inde. "
                   f"Zdroj: {CENSUS}, byty podľa obývanosti na trvalý pobyt.")


def city_sections(homes: dict, inside: str, area: str | None, links: dict[str, str] | None = None) -> str:
    """inside: v Nitre. Without area the section about finished flats is left out. links lead to the pages of boroughs."""
    city, boroughs = homes["city"], ""
    if links:
        rows = sorted(homes["boroughs"].items(), key=lambda item: -without_residents(item[1]))
        boroughs = '<h3>Podiel podľa mestských častí</h3><div class="homes one">' + bars([
            (f'<a href="{links[name]}">{escape(name)}</a>', without_residents(b), f"{dec(without_residents(b))}\u00a0%") for name, b in rows]) + "</div>"
    return f"""{finished_section(homes, area) if area else ""}

<section id="ake-byty">
<h2>Aké byty sú {inside}</h2>
{kinds(city)}
{kinds_note(city)}
</section>

<section id="bez-obyvatelov">
<h2>Byty bez trvalo prihlásených obyvateľov</h2>
<p>{registered_text(city, inside)}</p>
{boroughs}
<p class="note">{REGISTERED_NOTE}</p>
</section>"""


def borough_section(homes: dict, name: str) -> str:
    own, city = homes["boroughs"][name], homes["city"]
    return f"""<section id="ake-byty">
<h2>Aké byty tu sú</h2>
{kinds(own)}
{kinds_note(own)}
<h3>Byty bez trvalo prihlásených obyvateľov</h3>
<p>{registered_text(own, "v tejto mestskej časti")} V celom meste je to {share(city["registered"]["no"], sum(city["registered"].values()))}\u00a0%.</p>
<p class="note">{REGISTERED_NOTE}</p>
</section>"""
