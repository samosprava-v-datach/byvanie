import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cities.nitra.collect import parts  # noqa: E402
from common.checks import Rejected  # noqa: E402

HEAD = ('Názov časti obce;"Kód ZÚJ \r\n(obec/mestská časť/vojenský obvod)";Počet obyvateľov spolu ;"Počet obyvateľov\r\nv predproduktívnom veku (0 – 14) ";'
        '"Počet obyvateľov\r\nv produktívnom veku (15 – 64)";"Počet obyvateľov \r\nv poproduktívnom veku (65+) ";Typ územnej úrovne')
ROWS = ("a;b;1;5;6;7;h", ";500011;1 240;210;800;230;obec", "Kynek;500011;200;40;130;30;časť obce", "Kynek;500011;200;40;130;30;základná sídelná jednotka",
        "Čermáň;500011;1 000;165;640;195;časť obce", "Lesy;500011;40;5;30;5;časť obce", "Zobor;500012;77;7;60;10;časť obce")


def lexicon(*rows: str, head: str = HEAD) -> bytes:
    return "\r\n".join((head, *rows)).encode("cp1250")


class Lexicon(unittest.TestCase):
    def test_only_parts_of_nitra_are_read_with_all_age_groups(self):
        found = parts(lexicon(*ROWS))
        self.assertEqual(found["listed"], [["Čermáň", 1000, 165, 195, 1000], ["Kynek", 200, 40, 30, 200]])
        self.assertEqual(found["small"], {"streets": 1, "residents": 40})

    def test_parts_that_do_not_make_the_whole_city_are_rejected(self):
        for rows in (ROWS[:-2], (ROWS[0], *ROWS[2:]), ()):
            with self.assertRaises(Rejected):
                parts(lexicon(*rows))

    def test_a_missing_column_is_rejected(self):
        with self.assertRaises(Rejected):
            parts(lexicon(*ROWS, head=HEAD.replace("(65+)", "")))


if __name__ == "__main__":
    unittest.main()
