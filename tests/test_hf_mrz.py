import unittest

from benchmarks.hf_mrz import decode_ctc
from benchmarks.mrz_stability import agreement, summarize
from benchmarks.midv_scoring import MRZ_FIELDS


class ReaderTests(unittest.TestCase):
    def test_ctc_preserves_separated_fillers_with_either_blank_index(self):
        self.assertEqual(decode_ctc([1, 1, 2, 0, 2, 2], ["", "P", "<"], 0), "P<<")
        self.assertEqual(decode_ctc([0, 0, 1, 2, 1, 1], "P<", 2), "P<<")

    def test_agreement_requires_every_reader_and_keeps_unrelated_fields(self):
        fields = dict.fromkeys(MRZ_FIELDS, "OK")
        result = agreement([fields, fields, dict(fields, surname="OTHER", given_names=None)])
        self.assertEqual(result, dict(fields, surname=None, given_names=None))
        with self.assertRaises(ValueError):
            agreement([fields])

    def test_consistent_errors_are_counted_as_wrong(self):
        expected = dict.fromkeys(MRZ_FIELDS, "OK")
        wrong = dict(expected, surname="OTHER", given_names=None)
        row = dict(view="photo", rule="agreement", actual=agreement([wrong] * 3), expected=expected)
        result = next(r for r in summarize([row]) if r["n"])
        self.assertEqual((result["correct"], result["wrong"], result["missed"], result["all_seven"]),
                         (5, 1, 1, 0))
