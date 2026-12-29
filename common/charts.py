"""Number formats, charts and tables."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from html import escape


def num(value: float) -> str:
    return f"{int(rounded(value)):,}".replace(",", "\u00a0")


def signed(value: int) -> str:
    return ("+" if value > 0 else "−" if value < 0 else "") + num(abs(value))


def rounded(value: float, digits: int = 0) -> Decimal:
    """Halves go up, as people expect. round() of Python takes 12.5 to 12."""
    return Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)


def dec(value: float, digits: int = 1) -> str:
    return str(rounded(value, digits)).replace(".", ",")


def day(value: date) -> str:
    return f"{value.day}.\u00a0{value.month}.\u00a0{value.year}"


def plural(n: int, one: str, few: str, many: str) -> str:
    return f"{num(n)} {one if n == 1 else few if 2 <= n <= 4 else many}"


def short(name: str, size: int = 90) -> str:
    return name if len(name) <= size else name[:size].rsplit(" ", 1)[0].rstrip(" ,-–:") + "…"


def share(part: int, whole: int) -> int:
    return int(rounded(part * 100 / whole)) if whole else 0


def pct_growth(before: int, after: int) -> int:
    return int(rounded((after - before) * 100 / before)) if before else 0


def table(head: list[str], rows: list[list[str]], summary: str = "Čísla v tabuľke", open_by_default: bool = False) -> str:
    cells = "".join(
        f'<tr><th scope="row">{r[0]}</th>{"".join(f"<td>{c}</td>" for c in r[1:])}</tr>' for r in rows
    )
    inner = (
        f'<div class="scroll"><table class="numbers"><thead><tr>'
        f'{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{cells}</tbody></table></div>'
    )
    if open_by_default:
        return inner
    return f"<details><summary>{escape(summary)}</summary>{inner}</details>"


def columns(rows: list[dict], label: str, running: int | None = None) -> str:
    """Stacked or diverging columns, hatched for the running year. Each row has `year`, `title` and `parts`: [(class, from, to)]."""
    low = min([0] + [part[1] for r in rows for part in r["parts"]])
    high = max([1] + [part[2] for r in rows for part in r["parts"]])
    span = high - low
    place = lambda value: f"{(value - low) / span * 100:.2f}%"
    mark = lambda year: ' class="part"' if year == running else ""
    items = "".join(
        f'<li{mark(r["year"])} title="{escape(r["title"])}"><span class="plot">'
        + "".join(
            f'<i class="{c}" style="bottom:{place(a)};height:{(b - a) / span * 100:.2f}%"></i>'
            for c, a, b in r["parts"]
        )
        + f'</span><span class="year"><span>{str(r["year"])[:2]}</span>{str(r["year"])[2:]}</span></li>'
        for r in rows
    )
    zero = f'<span class="zero" style="--zero:{(0 - low) / span:.4f}"></span>' if low < 0 else ""
    return f'<div class="chart" role="img" aria-label="{escape(label)}">{zero}<ol>{items}</ol></div>'


def bars(rows: list[tuple[str, int, str]]) -> str:
    """Horizontal bar list: (label_html, value, formatted_value)."""
    top = max((n for _, n, _ in rows), default=1)
    return '<ul class="bars">' + "".join(
        f'<li><span>{label}</span><span class="track"><i style="width:{n / top * 100:.1f}%"></i></span><b>{text}</b></li>'
        for label, n, text in rows
    ) + "</ul>"


def ages_chart(ages: list[int]) -> str:
    groups = [(a, sum(ages[a : a + 5])) for a in range(0, 85, 5)] + [(85, sum(ages[85:]))]
    top = max(n for _, n in groups)
    return '<ul class="ages">' + "".join(
        f'<li><span>{a}{"–" + str(a + 4) if a < 85 else " a viac"}</span><span class="track"><i style="width:{n / top * 100:.1f}%"></i></span><b>{num(n)}</b></li>'
        for a, n in groups
    ) + "</ul>"


def young_chart(ages: list[int], label: str) -> str:
    """Children by age. Those who have not reached kindergarten have the second colour."""
    top = max(ages[:15])
    items = "".join(
        f'<li title="{a} r.: {num(n)}"><span class="plot"><i class="{"b" if a < 3 else "a"}" style="bottom:0;height:{n / top * 100:.1f}%"></i></span><span class="year">{a}</span></li>'
        for a, n in enumerate(ages[:15])
    )
    return f'<div class="chart low" role="img" aria-label="{escape(label)}"><ol>{items}</ol></div>'


def places_chart(rows: list[dict], label: str) -> str:
    """Places and children in kindergartens by year."""
    high = max((max(r.get("capacity") or 0, r.get("children") or 0) for r in rows), default=1) or 1
    bars_html = "".join(
        f'<li title="{r["year"]}: {num(r.get("children") or 0)} detí, {num(r.get("capacity") or 0)} miest">'
        f'<span class="plot"><i class="b half" style="bottom:0;height:{(r.get("capacity") or 0) / high * 100:.1f}%"></i>'
        f'<i class="a half right" style="bottom:0;height:{(r.get("children") or 0) / high * 100:.1f}%"></i></span>'
        f'<span class="year"><span>20</span>{str(r["year"])[2:]}</span></li>'
        for r in rows
    )
    return f'<div class="chart low" role="img" aria-label="{escape(label)}"><ol>{bars_html}</ol></div>'
