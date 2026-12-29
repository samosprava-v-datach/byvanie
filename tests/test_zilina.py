import unittest

from cities.zilina.page import since_census


class SinceCensusTest(unittest.TestCase):
    def test_direction_of_the_change(self):
        before = [{"year": 2020, "residents": 1}, {"year": 2021, "residents": 500}]
        self.assertIn("<strong>40 menej</strong>", since_census([*before, {"year": 2025, "residents": 460}]))
        self.assertIn("<strong>40 viac</strong>", since_census([*before, {"year": 2025, "residents": 540}]))


if __name__ == "__main__":
    unittest.main()
