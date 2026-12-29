import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cities.kosice import collect, page  # noqa: E402
from test_shared import school_functions  # noqa: E402

FOLDER = ROOT / "cities" / "kosice"
NBSP = "\u00a0"


def text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))


class Words(unittest.TestCase):
    def test_a_change_agrees_with_its_number_and_direction(self):
        for before, after, expected in ((10, 12_000, f"pribudlo 11{NBSP}990 bytov"), (166, 163, "ubudli 3 byty"), (7460, 7459, "ubudol 1 byt"),
                                        (10, 11, "pribudol 1 byt"), (10, 14, "pribudli 4 byty"), (10, 5, "ubudlo 5 bytov"), (10, 10, "sa počet bytov nezmenil")):
            self.assertEqual(page.change(before, after, page.FLATS), expected)

    def test_a_small_change_is_not_called_zero(self):
        self.assertEqual(page.pct(7460, 7459), f"menej ako 1{NBSP}%")
        self.assertEqual(page.moved_by(7460, 7459), f"sa znížil o menej ako 1{NBSP}%")
        self.assertEqual(page.moved_by(100, 100), "sa nezmenil")
        self.assertEqual(page.css_class("flats", page.growth(7460, 7459)), "d2")
        self.assertEqual(page.css_class("flats", page.growth(9044, 9068)), "c0")

    def test_mean_age_can_fall_or_stay(self):
        self.assertEqual(page.age_change(37.96, 35.54), "o 2,4 roka nižší ako v roku 2001")
        self.assertEqual(page.age_change(36.84, 36.84), "rovnaký ako v roku 2001")

    def test_schools_of_a_borough_without_one_kind(self):
        school = {"children": 20}
        self.assertEqual(page.attendance([], [], 2026), "Bežnú materskú ani základnú školu tu CVTI SR neuvádza.")
        self.assertIn("Bežnú základnú školu", page.attendance([school], [], 2026))
        self.assertIn("Bežnú materskú školu", page.attendance([], [school], 2026))
        self.assertNotIn("neuvádza", page.attendance([school], [school], 2026))


class Boroughs(unittest.TestCase):
    def test_pages_never_describe_a_fall_as_a_rise(self):
        found = page.pages(FOLDER)
        self.assertEqual(len(found), 23)
        lunik = text(found["mc/lunik-ix/"].body)
        self.assertIn("Počet bytov sa za desať rokov znížil o 17", lunik)
        self.assertIn("o 94 menej ako v roku 2011", lunik)
        self.assertIn("tu pribudlo 1", lunik)
        self.assertNotIn("bytov pribudlo", lunik)
        old_town = text(found["mc/stare-mesto/"].body)
        self.assertIn("Počet bytov sa za desať rokov zvýšil o 17", old_town)
        self.assertIn("tu ubudlo 459 obyvateľov", old_town)


class Labels(unittest.TestCase):
    def test_a_name_waits_for_the_zoom_where_it_has_room(self):
        labels = [("Staré Mesto", 100, 100), ("Džungľa", 110, 110), ("Šebastovce", 900, 900)]
        self.assertEqual(page.label_zooms(labels, 24), [1, 4, 1])


class Data(unittest.TestCase):
    def test_boroughs_must_add_up_to_the_city_in_every_census(self):
        values = {collect.CITY: {1991: 7, 2011: 10, 2021: 12}, "a": {1991: 3, 2011: 4, 2021: 5}, "b": {1991: 4, 2011: 6, 2021: 7}}
        collect.adds_up("flats", values, ("a", "b"))
        with self.assertRaises(collect.Rejected):
            collect.adds_up("flats", values | {"b": {1991: 5, 2011: 6, 2021: 7}}, ("a", "b"))
        with self.assertRaises(collect.Rejected):
            collect.adds_up("flats", values | {"b": {2011: 6, 2021: 7}}, ("a", "b"))

    def test_a_missing_or_renamed_borough_is_rejected(self):
        features = [{"attributes": {"IDN4": number, "NM4": f"Košice-{name}", "NM3": "Košice I", "LAU2_CODE": f"SK0422{number}"}} for number, name in collect.SCHOOLS.codes.items()]
        body = lambda rows: json.dumps({"features": rows}).encode()
        self.assertEqual(len(collect.boroughs(body(features))), 22)
        with self.assertRaises(collect.Rejected):
            collect.boroughs(body(features[1:]))
        features[0]["attributes"]["NM4"] = "Košice-Iná"
        with self.assertRaises(collect.Rejected):
            collect.boroughs(body(features))

    def test_schools_are_given_to_the_right_borough(self):
        borough, known = school_functions()["borough"], list(collect.SCHOOLS.codes.values())
        for place, expected in (("Košice-Dargovských hrdino", "Dargovských hrdinov"), ("Košice-Sídlisko Ťahanovce", "Sídlisko Ťahanovce"),
                                ("Košice-Ťahanovce", "Ťahanovce"), ("Košice-Luník IX", "Luník IX"), ("Košice-Sídlisko KVP", "Sídlisko KVP")):
            self.assertEqual(borough(place, known), expected)
        schools = json.loads((FOLDER / "schools.json").read_text("utf-8"))
        self.assertLessEqual({s["district"] for kind in ("kindergartens", "primary") for s in schools[kind]}, set(known))


if __name__ == "__main__":
    unittest.main()
