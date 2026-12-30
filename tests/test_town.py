import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import egov, statdata, town  # noqa: E402
from common.charts import dec, pct_growth, share  # noqa: E402
from common.checks import Rejected  # noqa: E402
from common.city import City  # noqa: E402
from cities.banska_bystrica import collect as banska_bystrica  # noqa: E402
from cities.presov import collect as presov  # noqa: E402
from cities.trencin import collect as trencin  # noqa: E402
from cities.zilina import collect as zilina  # noqa: E402

PLACE = town.Town(city=City("mesto", "Mesto", "Mesta", ""), code="SK1", inside="v Meste", into="do Mesta", people="Mešťania", schools="mestské", streets_source="mesto")


def csv(*rows: str) -> bytes:
    return "\n".join(rows).encode()


class Statdata(unittest.TestCase):
    def test_a_missing_municipality_or_column_is_rejected(self):
        body = csv("e_year_code,e_nuts15_code,hodnota", "2021,SK1,10.0")
        self.assertEqual(statdata.flats(lambda *_: body, ("SK1",)), {"SK1": {2021: 10}})
        with self.assertRaises(Rejected):
            statdata.flats(lambda *_: body, ("SK1", "SK2"))
        with self.assertRaises(Rejected):  # the database leaves out a column that has more values in the context
            statdata.people(lambda *_: body, ("SK1",))

    def test_ages_must_add_up(self):
        rows = ["e_age_code,hodnota", "AGE_Y0,3.0", "AGE_Y109,1.0", "AGE_Y_GE110,1.0"]
        found = statdata.ages(lambda *_: csv(*rows, "TOTAL,5.0"), "SK1", 2025)
        self.assertEqual((found[0], found[109], found[110], len(found)), (3, 1, 1, 111))
        with self.assertRaises(Rejected):
            statdata.ages(lambda *_: csv(*rows, "TOTAL,6.0"), "SK1", 2025)

    def test_a_year_without_all_figures_is_rejected(self):
        rows = [f"2025,SK1,{code},{i}.0" for i, code in enumerate(statdata.MOVEMENT.values(), 1)]
        head = "e_year_code,e_nuts15_code,e_indic_code,hodnota"
        self.assertEqual(statdata.people(lambda *_: csv(head, *rows), ("SK1",))["SK1"], [{"year": 2025, "residents": 1, "born": 2, "died": 3, "arrived": 4, "left": 5}])
        with self.assertRaises(Rejected):
            statdata.people(lambda *_: csv(head, *rows[:-1]), ("SK1",))


class Portal(unittest.TestCase):
    PAGE = '<span class="RefreshLabel">Aktualizácia údajov: </span><span class="RefreshText">29.12.2026 05:05</span>'

    def test_the_date_of_the_data_is_from_the_portal(self):
        self.assertEqual(egov.data_date("streets", self.PAGE.encode()), "2026-12-29")

    def test_a_page_without_one_clear_date_is_rejected(self):
        for body in ("<html></html>", self.PAGE.replace("29.12.2026 05:05", ""), self.PAGE.replace("29.12", "31.02"), self.PAGE + self.PAGE.replace("29.12", "28.12")):
            with self.subTest(body), self.assertRaises(Rejected):
                egov.data_date("streets", body.encode())

    def test_every_city_with_the_portal_keeps_its_date(self):
        names = ("Ulica", "Na trvalom pobyte", "V predproduktívnom veku", "V produktívnom veku", "V poproduktívnom veku", "Časť obce")
        columns = "".join(f'<column name="{n}"/>' for n in names)
        export = f'<x>{columns}<row col_0="Hlavná" col_1="100" col_2="10" col_3="70" col_4="20" col_5="Stred"/></x>'
        for city in (banska_bystrica, presov, trencin, zilina):
            with self.subTest(city.__name__):
                found = city.streets(lambda name, address: (export if address.endswith(egov.STREETS) else self.PAGE).encode())
                self.assertEqual((found["date"], found["listed"]), ("2026-12-29", [["Hlavná", 100, 10, 20, 100]]))


class Page(unittest.TestCase):
    DATA = {
        "updated": "2026-12-29", "flats": [{"year": 2011, "flats": 1100}, {"year": 2021, "flats": 1000}],
        "census": [{"year": 2011, "residents": 3000}, {"year": 2021, "residents": 2500}],
        "people": [{"year": y, "residents": 2500, "born": 10, "died": 20, "arrived": 30, "left": 5} for y in range(2014, 2026)],
        "ages": [25] * 100, "streets": {"listed": [[f"Ulica <{i}>", 100 + i, i, 2 * i, 200] for i in range(10)], "small": {"streets": 1, "residents": 9}, "without_address": 7, "date": "2026-12-28"},
    }
    SCHOOLS = {"year": 2026, "series": [{"year": 2025, "capacity": 60, "children": 50, "applied": None, "refused": None}],
               "kindergartens": [{"address": "A 1", "founder": "mestská", "children": 50}], "primary": [{"address": "A 1", "founder": "cirkevná", "children": 300}]}
    MAP = {"width": 1000, "height": 900, "rest": "", "rail": "", "main": "", "ground": {}, "streets": {"0": "M0 0L1 1"}, "schools": {"A 1": [5, 5]}, "labels": [["Časť <x>", 1, 2]]}

    def test_a_fall_is_not_called_growth_and_names_are_escaped(self):
        html = town.render(PLACE, self.DATA, self.SCHOOLS, self.MAP)
        self.assertIn("<h1>V Meste ubudlo za desať rokov 100 bytov</h1>", html)
        self.assertIn("Obyvateľov s trvalým pobytom za ten čas ubudlo <strong>500</strong> (−17\u00a0%)", html)
        self.assertIn("zomrelo o 100 obyvateľov viac", html)
        self.assertNotIn("Ulica <", html)
        self.assertIn('<td>109</td><td data-l="Deti">5\u00a0%</td><td data-l="Seniori">9\u00a0%</td>', html)  # of 200 people in the age groups
        self.assertNotIn("Časť <", html)

    def test_residents_by_street_have_the_date_of_the_portal(self):
        self.assertIn("Stav k 28. 12. 2026", town.render(PLACE, self.DATA, self.SCHOOLS, self.MAP).replace("\u00a0", " "))

    def test_halves_are_rounded_up(self):
        self.assertEqual((share(25, 200), share(1, 3), pct_growth(200, 225), pct_growth(200, 175), dec(34.25)), (13, 33, 13, -13, "34,3"))

    def test_classes_of_the_map_never_overlap(self):
        for values in ([12] * 10, [0, 0, 0, 1], list(range(50))):
            limits = town.cutoffs(values)
            self.assertEqual(limits, sorted(set(limits)))


if __name__ == "__main__":
    unittest.main()
