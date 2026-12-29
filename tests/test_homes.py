import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build  # noqa: E402
import homes as update  # noqa: E402
from common import homes as page  # noqa: E402
from common.checks import Rejected  # noqa: E402
from common.compare import compare_page  # noqa: E402

DATA = {m.CITY: json.loads((folder / "homes.json").read_text("utf-8")) for folder, m in build.city_modules().items()}
GROUPS = {"small": ("A", "B"), "large": ("C",)}


def table(*rows: str) -> bytes:
    return "\n".join(("e_nuts15_code,e_size_code,hodnota", *rows)).encode()


class Source(unittest.TestCase):
    def test_groups_must_add_up_and_items_must_be_known(self):
        rows = ["SK1,TOTAL,10.0", "SK1,A,3.0", "SK1,B,2.0", "SK1,C,5.0"]
        self.assertEqual(update.grouped("x", table(*rows), "e_size", GROUPS), {"SK1": {"small": 5, "large": 5}})
        for bad in (rows[:-1], [*rows, "SK1,D,1.0"]):
            with self.assertRaises(Rejected):
                update.grouped("x", table(*bad), "e_size", GROUPS)

    def test_a_year_without_one_district_is_rejected(self):
        head = "e_nuts14_code,e_year_code,hodnota\n"
        body = (head + "SK1,2024,5.0\nSK2,2024,7.0\nSK1,2023,1.0\nSK2,2023,2.0").encode()
        self.assertEqual(update.finished(body, ("SK1", "SK2")), [{"year": 2023, "flats": 3}, {"year": 2024, "flats": 12}])
        with self.assertRaises(Rejected):
            update.finished(body[:-11], ("SK1", "SK2"))

    def test_the_meaning_of_the_census_columns_is_checked(self):
        body = json.dumps({"table": {"names": {"1": {"name": "nie"}, "2": {"name": "áno"}}, "data": {}}}).encode()
        with self.assertRaises(Rejected):
            update.registered([body])


class Stored(unittest.TestCase):
    def test_boroughs_add_up_to_the_city(self):
        for city, data in DATA.items():
            for kind in (*update.KINDS, "registered"):
                for key, value in data["city"][kind].items() if data["boroughs"] else ():
                    self.assertEqual(sum(b[kind][key] for b in data["boroughs"].values()), value, f"{city.slug} {kind} {key}")


class Pages(unittest.TestCase):
    def test_the_year_with_another_way_of_counting_is_left_out(self):
        data = {"finished": [{"year": y, "flats": 10 if y < page.NEW_REGISTER else 9999} for y in range(2001, 2027)]}
        self.assertEqual([r["year"] for r in page.decade(data)], list(range(2015, 2025)))
        self.assertIn("<strong>100 bytov</strong>, v priemere 10 ročne", page.finished_section(data, ""))

    def test_every_city_is_in_every_comparison_from_the_highest(self):
        html = compare_page(list(DATA.items())).body
        self.assertEqual(len(re.findall(r'<ul class="bars">', html)), 5)
        for part in html.split("<section>")[1:]:
            widths = [float(w) for w in re.findall(r"width:([\d.]+)%", part)]
            self.assertEqual((len(widths), widths), (len(DATA), sorted(widths, reverse=True)))


if __name__ == "__main__":
    unittest.main()
