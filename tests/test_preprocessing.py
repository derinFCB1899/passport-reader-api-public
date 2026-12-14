import unittest

from PIL import Image

from evaluation.preprocessing import FIN_MRZ, ROW_BANDS, cases, otsu, score_lines, select_rows, synthetic_cases


class PreprocessingTest(unittest.TestCase):
    def test_bottom_noise_does_not_displace_the_two_printed_rows(self):
        words = [(1, 690, "P<"), (1, 690, "FIN"), (2, 750, "XP8"), (3, 800, "***")]
        tsv = "header\n" + "\n".join(
            f"5\t1\t1\t1\t{line}\t1\t0\t{top}\t20\t20\t0\t{word}"
            for line, top, word in words
        )
        rows, last_two = select_rows(tsv, 852, ROW_BANDS["fin.png"])
        self.assertEqual(rows, ["P<FIN", "XP8"])
        self.assertEqual(last_two, ["XP8", "***"])

    def test_cer_counts_fillers_insertions_and_substitutions(self):
        first, second = FIN_MRZ
        observed = [first[:-1], second.replace("FIN", "F1N") + "<"]
        scores = score_lines(FIN_MRZ, observed)
        self.assertEqual(scores["edits_by_line"], [1, 2])
        self.assertEqual(scores["cer_pct"], 3.41)

    def test_otsu_preserves_blank_control_and_separates_two_levels(self):
        blank = Image.new("RGB", (3, 1), "white")
        self.assertEqual(otsu(blank).getextrema(), (255, 255))
        blank.putpixel((0, 0), (60, 60, 60))
        self.assertEqual(otsu(blank).tobytes(), bytes((0, 255, 255)))

    def test_scoring_pools_are_disjoint_and_keep_hidden_fields_null(self):
        tuning = {path.name: labels for _, path, labels in cases()}
        test = {path.name: labels for _, path, labels in synthetic_cases("test")}
        self.assertTrue(tuning.keys().isdisjoint(test))
        for pool, readable, unavailable in ((tuning, 79, 19), (test, 60, 10)):
            values = [v for labels in pool.values() for v in labels.values()]
            self.assertEqual(values.count(None), unavailable)
            self.assertEqual(len(values) - values.count(None), readable)
        self.assertIsNone(tuning["val-a-conflict.png"]["passport_number"])
        self.assertIsNone(test["test-a-names_hidden.png"]["surname"])
        self.assertEqual(test["test-a-clean.png"]["given_names"], "EVA LOU")
        self.assertEqual(tuning["val-a-clean.png"]["birth_date"], "840819")
