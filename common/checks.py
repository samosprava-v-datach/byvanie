"""What every collect.py needs to refuse a broken download."""

import unicodedata


class Rejected(Exception):
    """The downloaded data must not be used."""


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def check_rows(new: dict, old: dict | None) -> None:
    """Stop when a source has lost more than 5 % of its rows since the last time."""
    for name, count in (old or {"rows": {}})["rows"].items():
        if new["rows"].get(name, 0) < count * 0.95:
            raise Rejected(f"{name}: {new['rows'].get(name, 0)} rows, last time {count}")
