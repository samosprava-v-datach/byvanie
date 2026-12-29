import ast
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build  # noqa: E402
from cities.bratislava.collect import SCHOOLS  # noqa: E402
from common.city import City  # noqa: E402

MODULES = build.city_modules()
CITIES = [m.CITY for m in MODULES.values()]


class Pages(unittest.TestCase):
    def test_links_between_the_pages_lead_to_written_files(self):
        written = {f"{m.CITY.slug}/{path}": html for folder, m in MODULES.items() for path, html in build.render_city(m.CITY, m.pages(folder)).items()}
        known = {(build.SITE / path).resolve() for path in written} | {build.SITE.resolve(), (build.SITE / build.COMPARISON).resolve()}
        for path, html in written.items():
            for link in set(re.findall(r'(?:href|src|data-href)="([^"#:]+)"', html)):
                target = (build.SITE / path / link).resolve()
                self.assertTrue(target in known or target.is_file(), f"{path}: {link}")

    def test_the_footer_does_not_grow_with_the_number_of_cities(self):
        for city in (*CITIES, City("nove-mesto", "Nové Mesto", "Nového Mesta", "")):
            footer = build.footer_links("../", city)
            for other in CITIES:
                self.assertNotIn(f'href="../{other.slug}/"', footer)
            self.assertIn('href="../"', footer)  # the overview lists every city
            self.assertEqual(f"rozpocty/{city.slug}/" in footer, city.slug != "nove-mesto")
            self.assertEqual(f"{city.slug}-crzp/" in footer, city.slug in ("bratislava", "trnava"))

    def test_the_overview_leads_to_every_city(self):
        shown = [(m.CITY, m.summary(folder), json.loads((folder / "schools.json").read_text("utf-8"))) for folder, m in MODULES.items()]
        html = build.overview(shown, date(2026, 12, 29)).body
        for city in CITIES:
            self.assertIn(f'<a href="{city.slug}/">', html)

    def test_places_of_the_boroughs_add_up_to_the_city(self):
        data = json.loads((ROOT / "cities/bratislava/schools.json").read_text("utf-8"))
        for ours, field in (("kg_capacity", "capacity"), ("kg_refused", "refused")):
            self.assertEqual(sum(b[ours] for b in data["by_district"].values()), data["series"][-1][field])


def school_functions() -> dict:
    """schools.py needs packages that the tests do not have, so only its own functions are loaded."""
    tree = ast.parse((ROOT / "schools.py").read_text("utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.Import) and n.names[0].name in ("httpx", "xlrd")) and getattr(n, "name", "") not in ("table_rows", "main")]
    space = {"__name__": "schools", "__file__": str(ROOT / "schools.py")}
    exec(compile(tree, "schools.py", "exec"), space)
    return space


class Schools(unittest.TestCase):
    def test_boroughs_with_a_similar_name_are_kept_apart(self):
        borough, names = school_functions()["borough"], list(SCHOOLS.codes.values())
        for place, expected in (("Bratislava - mestská časť Devín", "Devín"), ("Bratislava-Devínska Nová Ves", "Devínska Nová Ves"),
                                ("Bratislava - Devínska", "Devínska Nová Ves"), ("Bratislava - mestská časť Nové Mesto", "Nové Mesto")):
            self.assertEqual(borough(place, names), expected)

    def test_a_short_list_is_rejected(self):
        space = school_functions()
        row = {"okres": "101", "miesto": "Bratislava - Rača", "rok": "2026", "ulica": "A 1", "zriadz": "5", "ziaci": "20.0"}
        with self.assertRaises(space["Rejected"]):
            space["listed"]([row] * 49, SCHOOLS, 2026)
        with self.assertRaises(space["Rejected"]):  # not silently a municipal school
            space["listed"]([row | {"zriadz": "9"}] * 50, SCHOOLS, 2026)
        self.assertEqual(space["listed"]([row] * 50, SCHOOLS, 2026)[0], {"district": "Rača", "address": "A 1", "founder": "súkromná", "children": 20})


if __name__ == "__main__":
    unittest.main()
