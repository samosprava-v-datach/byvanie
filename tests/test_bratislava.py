import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cities.bratislava import collect as update  # noqa: E402
from cities.bratislava import page  # noqa: E402


class Helpers(unittest.TestCase):
    def test_district_key_normalises_prefixes_and_diacritics(self):
        for raw, expected in (
            ("Bratislava - mestská časť Staré Mesto", "stare mesto"),
            ("Bratislava - Nové Mesto", "nove mesto"),
            ("Podunajské Biskupice", "podunajske biskupice"),
        ):
            self.assertEqual(update.district_key(raw), expected)

    def test_mojibake_fix_restores_slovak_diacritics(self):
        self.assertEqual(update.fix_mojibake("Hany Melièkovej 11/A,B,C"), "Hany Meličkovej 11/A,B,C")
        self.assertEqual(update.fix_mojibake("Kopèianska 88"), "Kopčianska 88")
        self.assertEqual(update.fix_mojibake("Ulica Ondreja Štefanka è.5"), "Ulica Ondreja Štefanka č.5")
        self.assertEqual(update.fix_mojibake("Èeská 4, ¼.Fullu"), "Česká 4, Ľ.Fullu")
        self.assertEqual(update.fix_mojibake("Rezedova 3"), "Rezedova 3")

    def test_slugify_generates_url_safe_district_slugs(self):
        self.assertEqual(update.slugify("Staré Mesto"), "stare-mesto")
        self.assertEqual(update.slugify("Devínska Nová Ves"), "devinska-nova-ves")
        self.assertEqual(update.slugify("Čunovo"), "cunovo")


class Aggregation(unittest.TestCase):
    def test_ages_2021_combines_negative_men_and_positive_women(self):
        rows = [
            {"POHLAVIE": "muži", "VEK": "0", "POCET_OBYVATELOV": "-100"},
            {"POHLAVIE": "ženy", "VEK": "0", "POCET_OBYVATELOV": "95,5"},
            {"POHLAVIE": "muži", "VEK": "1", "POCET_OBYVATELOV": "-50"},
        ]
        self.assertEqual(update.ages_2021(rows), [195.5, 50])

    def test_city_owned_flats_skips_summary_row(self):
        rows = [
            {"Objekty_vo_vlastníctve": "Rezedova 3", "Počet_bytov": 193},
            {"Objekty_vo_vlastníctve": "Spolu", "Počet_bytov": 193},
        ]
        found = update.city_owned_flats(rows)
        self.assertEqual(found["total"], 193)
        self.assertEqual(found["buildings"], 1)

    def test_flats_of_a_borough_are_found_by_its_code_in_statdata(self):
        row = {"NAZOV_UTJ": "Rača", "ZUJ": 529354, "OKRES": "103", "NAZOV_OKR": "Bratislava III"}
        found = update.district_summary([row], [], [], {"SK0103529354": {1991: 7694, 2011: 9396, 2021: 11543}})[0]
        self.assertEqual((found["flats_2011"], found["flats_2021"], found["flats_growth"]), (9396, 11543, 2147))
        self.assertEqual([r["year"] for r in found["flats_series"]], [1991, 2011, 2021])


class Validation(unittest.TestCase):
    def test_check_rejects_wrong_district_count_or_shrinking_rows(self):
        good = {
            "districts": [{"name": f"D{i}", "residents_2021": 28000, "mean_age_2021": 42.0, "flats_2011": 12000, "flats_2021": 14600} for i in range(17)],
            "ages": [476000],
            "housing_stock": [{"year": 2011, "flats": 204000}, {"year": 2021, "flats": 248200}],
            "rows": {"districts": 17},
        }
        update.check(good, {"rows": {"districts": 17}})
        with self.assertRaises(update.Rejected):
            update.check(good | {"districts": good["districts"][:16]}, None)
        with self.assertRaises(update.Rejected):
            update.check(good, {"rows": {"districts": 20}})
        with self.assertRaises(update.Rejected):  # occupied flats beside all flats
            update.check(good | {"housing_stock": [{"year": 2011, "flats": 196910}, {"year": 2021, "flats": 248200}]}, None)


class Render(unittest.TestCase):
    def test_render_escapes_html_and_includes_17_district_elements(self):
        data = {
            "updated": "2026-12-25",
            "population": [{"year": 2011, "residents": 413000, "arrived": 6000, "left": 5000, "moved": 1000, "change": 0}],
            "housing_stock": [{"year": 2011, "flats": 204168}, {"year": 2021, "flats": 248199}],
            "ages": [5000] * 90,
            "districts": [{
                "code": "528595",
                "slug": "stare-mesto",
                "name": "Staré Mesto <b>",
                "okres": "Bratislava I",
                "residents_2011": 38655,
                "residents_2021": 46080,
                "residents_growth": 7425,
                "pop_series": [{"year": 2011, "residents": 38655}, {"year": 2021, "residents": 46080}],
                "flats_2011": 22287,
                "flats_2021": 28248,
                "flats_growth": 5961,
                "flats_series": [{"year": 2011, "flats": 22287}, {"year": 2021, "flats": 28248}],
                "mean_age_2000": 43.26,
                "mean_age_2021": 43.66,
            }],
            "city_flats": {"date": "2020-09-30", "total": 10, "buildings": 1, "rows": [["Ulica <1>", 10]]},
        }
        data["districts"] += [data["districts"][0] | {"code": str(i), "slug": f"cast-{i}", "name": f"Časť {i}", "flats_growth": i} for i in (1, 2)]
        schools = {
            "year": 2026,
            "series": [{"year": 2025, "capacity": 19000, "children": 17000, "applied": 11000, "refused": 3655}],
            "series_by_district": {
                "Staré Mesto <b>": [{"year": 2025, "capacity": 60, "children": 50, "applied": 40, "refused": 10}]
            },
            "kindergartens": [{"district": "Staré Mesto <b>", "address": "A 1", "founder": "mestská", "children": 50}],
            "primary": [{"district": "Staré Mesto <b>", "address": "B 2", "founder": "mestská", "children": 300}],
            "by_district": {
                "Staré Mesto <b>": {
                    "kindergartens": 1, "kg_children": 50, "kg_capacity": 60, "kg_refused": 10,
                    "primary": 1, "primary_children": 300,
                }
            },
        }
        places = {
            "width": 1000,
            "height": 1100,
            "water": "",
            "districts": {"528595": {"name": "Staré Mesto <b>", "d": "M0 0L10 0L10 10Z", "label": [5, 5]}},
        }
        html = page.render(data, schools, places)
        self.assertIn("Staré Mesto &lt;b&gt;", html)
        self.assertNotIn("Staré Mesto <b>", html)
        self.assertIn("Ulica &lt;1&gt;", html)
        self.assertIn("44\u00a0031 bytov", html)
        self.assertIn("v mestských častiach Staré Mesto &lt;b&gt;, Časť 2 a Časť 1.", html)
        self.assertIn("zamietli <strong>3\u00a0655 žiadostí</strong>", html)
        self.assertIn('href="mc/stare-mesto/"', html)

        detail = page.render_district(data["districts"][0], data, schools, places)
        self.assertIn("<h1>Staré Mesto &lt;b&gt;</h1>", detail)
        self.assertIn("MŠ A 1", detail)
        self.assertIn("ZŠ B 2", detail)
        self.assertIn('href="../../"', detail)


if __name__ == "__main__":
    unittest.main()
