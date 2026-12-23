import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True

import espresso


class EspressoTest(unittest.TestCase):
    def test_extraction(self):
        self.assertAlmostEqual(espresso.extraction_yield(18, 36, 10), 20)

    def test_flow_scales_with_area(self):
        self.assertAlmostEqual(espresso.flow_for_diameter(1, 48, 58), 1.46, places=2)

    def test_freezer(self):
        self.assertAlmostEqual(espresso.freeze_factor(22, -18), 16)

    def test_mix_matches_book_table(self):
        self.assertAlmostEqual(espresso.mix_water({"khco3": 80})["kh"], 39.92)

    def test_water_limits(self):
        self.assertEqual(espresso.check_water(7, 50, 50, 5, 5, lsi=0.1), ([], []))
        self.assertEqual(len(espresso.check_water(4, 10, 50, 15, 15, lsi=2)[0]), 4)
        self.assertEqual(espresso.check_water(7, 50, 50, 5, 5, lsi=0.6)[0], [])
        self.assertEqual(len(espresso.check_water(7, 50, 50, 5, 5, lsi=0.6, place="cafe")[0]), 1)

    def test_missing_data_is_reported(self):
        self.assertTrue(espresso.check_water(kh=50)[1])

    def test_basic_recipe_passes(self):
        total = espresso.mix_water({"khco3": 80})
        self.assertEqual(espresso.check_water(**{n: total[n] for n in ("kh", "gh", "cl", "so4")})[0], [])

    def test_student_quantiles(self):
        for df, expected in ((1, 12.706), (4, 2.776), (10, 2.228), (30, 2.042)):
            self.assertAlmostEqual(espresso.t_critical(df), expected, places=2)

    def test_compare(self):
        difference, low, high = espresso.compare_groups([28, 29, 27, 28, 28], [32, 33, 31, 32, 32])
        self.assertAlmostEqual(difference, 4)
        self.assertGreater(low, 0)
        _, low, high = espresso.compare_groups([25, 30, 28], [26, 29, 31])
        self.assertTrue(low < 0 < high)

    def test_csv_with_semicolon_and_comma(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "shots.csv"
            path.write_text("метод;время\nа;28,5\nа;29\nб;30\nб;31\n", encoding="utf-8-sig")
            self.assertEqual(espresso.read_groups(path, "метод", "время"), {"а": [28.5, 29], "б": [30, 31]})
            path.write_text("m,t\na,1\nb,x\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                espresso.read_groups(path, "m", "t")

    def test_find(self):
        text = "--- PDF-страница 5 ---\nПомол и вода\n--- PDF-страница 6 ---\nТемперовка\n"
        self.assertEqual(espresso.find_in_book(text, "помол", 5)[0][1], 5)

    def test_references_exist_and_pages_are_valid(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for name in re.findall(r"references/([\w-]+\.md)", skill):
            self.assertTrue((ROOT / "references" / name).is_file(), name)
        for path in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            for group in re.findall(r"\[с\. ([^\]]+)\]", path.read_text(encoding="utf-8")):
                for page in re.findall(r"\d+", group):
                    self.assertTrue(9 <= int(page) <= 191, f"{path.name}: {page}")


if __name__ == "__main__":
    unittest.main()
