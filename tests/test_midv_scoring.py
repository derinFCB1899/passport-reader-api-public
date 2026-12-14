import unittest

from benchmarks.midv_scoring import score_mrz, summarize_mrz


FIRST = "P<FINVIRTANEN<<MARIA<OLIVIA".ljust(44, "<")
SECOND = "XP82716024FIN7112214F1108213211271<426U<<<04"
REFERENCE = (FIRST, SECOND)


class MidvScoringTests(unittest.TestCase):
    def test_exact_allows_whitespace_and_all_filler_optional_field(self):
        row = score_mrz(REFERENCE, [FIRST, SECOND[:10] + " " + SECOND[10:]])
        self.assertTrue(row["exact"] and row["valid"])
        self.assertEqual(row["actual"]["given_names"], "MARIA OLIVIA")
        self.assertEqual(row["actual"]["birth_date"], "711221")
        german = ("P<D<<MUSTERMANN<<ERIKA".ljust(44, "<"), "1220666665D<<6408125F1511011<<<<<<<<<<<<<<<0")
        self.assertEqual(score_mrz(german, german)["actual"]["nationality"], "D")

    def test_no_ocr_is_not_missing_from_denominators(self):
        row = score_mrz(REFERENCE, None)
        summary = summarize_mrz([dict(row, seconds=0.12)])
        self.assertEqual((summary["cer_pct"], summary["missed"], summary["recall_pct"]), (100, 7, 0))
        self.assertIsNone(summary["precision_pct"])
        with self.assertRaises(ValueError):
            summarize_mrz([])

    def test_case_filler_and_line_boundaries_are_observable(self):
        row = score_mrz(REFERENCE, (FIRST[:-1].replace("MARIA", "mARIA"), SECOND))
        self.assertEqual(row["edits"], 2)
        self.assertIsNone(row["actual"]["surname"])
        self.assertEqual(row["actual"]["passport_number"], "XP8271602")
        self.assertFalse(row["valid"])
        self.assertEqual(score_mrz(REFERENCE, [FIRST])["edits"], 44)
        self.assertEqual(score_mrz(REFERENCE, [*REFERENCE, "***"])["edits"], 3)

    def test_failed_numeric_check_prevents_unsupported_returns(self):
        row = score_mrz(REFERENCE, (FIRST, SECOND.replace("XP8", "XP9")))
        self.assertFalse(row["valid"])
        answers = {name for name, value in row["actual"].items() if value is not None}
        self.assertEqual(answers, {"birth_date", "expiry_date"})
        self.assertFalse(score_mrz(REFERENCE, (FIRST, SECOND[:-1] + "1"))["valid"])
        impossible = SECOND[:13] + "7113314" + SECOND[20:]  # Check digit 4 matches, but month 13 is invalid.
        self.assertIsNone(score_mrz(REFERENCE, (FIRST, impossible))["actual"]["birth_date"])

    def test_valid_does_not_imply_correct(self):
        row = score_mrz(REFERENCE, (FIRST.replace("MARIA", "MARIE"), SECOND))
        self.assertTrue(row["valid"])
        self.assertFalse(row["exact"])
        scores = summarize_mrz([dict(row, seconds=0.1), dict(score_mrz(REFERENCE, None), seconds=0.2)])
        self.assertEqual((scores["correct"], scores["wrong"], scores["missed"]), (6, 1, 7))
        self.assertEqual((scores["precision_pct"], scores["recall_pct"]), (85.71, 42.86))
        self.assertEqual((scores["cer_pct"], scores["median_ms"]), (50.57, 150))

    def test_ambiguous_last_name_component_is_excluded_from_field_score_only(self):
        truncated = ("P<FINVIRTANEN<<MARIA".ljust(44, "A"), SECOND)
        row = score_mrz(truncated, truncated)
        self.assertIsNone(row["expected"]["given_names"])
        self.assertEqual(row["expected"]["surname"], "VIRTANEN")
        self.assertTrue(row["exact"])
        self.assertEqual(summarize_mrz([dict(row, seconds=1)])["readable"], 6)
        with self.assertRaises(ValueError):
            score_mrz((FIRST[:-1], SECOND), REFERENCE)
