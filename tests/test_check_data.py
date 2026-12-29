import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_data import check  # noqa: E402

GOOD = {"음원_ID": "RAIN_001", "파일명": "RAIN_001.wav", "UCS_대분류": "RAIN", "출처": "Freesound",
        "원본_링크": "https://example.com/1", "원작자": "someone", "라이선스": "CC0", "설명": "Rain on a roof",
        "설명_작성자": "원작자", "원본_묶음": "fs1", "판정": "명확", "상태": "수집"}


class CheckDataTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("config", "data"):
            shutil.copytree(ROOT / name, self.root / name)
        self.clips = self.root / "data" / "음원_목록.csv"
        with open(self.clips, encoding="utf-8-sig", newline="") as f:
            self.columns = next(csv.reader(f))

    def write(self, *rows):
        with open(self.clips, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, self.columns)
            w.writeheader()
            w.writerows(rows)

    def append(self, path, row):
        with open(self.root / path, "a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(row)

    def test_repository_tables_are_valid(self):
        self.assertEqual(check(ROOT)[0], [])

    def test_good_row_is_counted(self):
        self.write(GOOD)
        errors, progress = check(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(progress[("RAIN", "Freesound")][0], 1)

    def test_excluded_row_is_not_counted(self):
        self.write({**GOOD, "상태": "제외"})
        self.assertEqual(check(self.root)[1][("RAIN", "Freesound")][0], 0)

    def test_problems_are_reported(self):
        cases = [("라이선스", ""), ("라이선스", "CC BY-NC 4.0"), ("UCS_대분류", "UNKNOWN"),
                 ("판정", "아마도"), ("출처", "어딘가"), ("설명", "")]
        for col, value in cases:
            with self.subTest(col=col, value=value):
                self.write({**GOOD, col: value})
                self.assertTrue(check(self.root)[0])

    def test_duplicates_and_mixed_group(self):
        self.write(GOOD, {**GOOD, "UCS_대분류": "WATER"})
        text = "\n".join(check(self.root)[0])
        self.assertIn("음원_ID", text)
        self.assertIn("파일명", text)
        self.assertIn("섞임", text)

    def test_new_category_needs_only_table_changes(self):
        self.append("config/categories.csv", ["NEWCAT", "새 분류", 3, "예", "", ""])
        self.assertIn("수집 계획 없음: NEWCAT", check(self.root)[0])
        self.append("data/수집_계획.csv", ["NEWCAT", "Freesound", "", 30, "", "", "", "", ""])
        self.write({**GOOD, "UCS_대분류": "NEWCAT"})
        errors, progress = check(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(progress[("NEWCAT", "Freesound")], (1, 30))


if __name__ == "__main__":
    unittest.main()
