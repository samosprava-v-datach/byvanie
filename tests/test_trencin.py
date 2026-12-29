import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cities.trencin.collect import named  # noqa: E402
from common.checks import Rejected  # noqa: E402


def row(street: str, part: str) -> dict[str, str]:
    return {"Ulica": street, "Časť obce": part, "Na trvalom pobyte": "1 100", "V predproduktívnom veku": "100",
            "V produktívnom veku": "700", "V poproduktívnom veku": "300"}


class Streets(unittest.TestCase):
    def test_names_are_written_as_people_search_for_them(self):
        found = named([row("I.Krasku", "Kubra"), row("10.apríla", "Trenčín"), row("Gen. Goliana", "Trenčín")])
        self.assertEqual([street[0] for street in found["listed"]], ["10. apríla", "Gen. Goliana", "Ivana Krasku"])

    def test_a_street_in_two_parts_of_the_city_is_rejected(self):
        with self.assertRaises(Rejected):
            named([row("Niva", "Opatová"), row("Niva", "Kubra")])


if __name__ == "__main__":
    unittest.main()
