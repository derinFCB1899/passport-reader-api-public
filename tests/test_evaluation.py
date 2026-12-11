import unittest
from collections import Counter

from evaluation.measure import classify, summarize


class EvaluationTest(unittest.TestCase):
    def test_hidden_fields_affect_precision_even_when_visible_values_are_correct(self):
        observations = [("F", "F"), ("M", "F"), ("UTO", None), (None, "F"), (None, None)]
        scores = summarize(Counter(classify(a, b) for a, b in observations))
        self.assertEqual(scores["precision"], 0.3333)
        self.assertEqual(scores["readable_coverage"], 0.6667)
        self.assertEqual(scores["readable_recall"], 0.3333)
        self.assertEqual(scores["unsafe_fill_rate"], 0.5)

    def test_no_answers_does_not_receive_perfect_precision(self):
        scores = summarize({"missed_readable": 1, "correct_null": 1})
        self.assertIsNone(scores["precision"])
        self.assertEqual(scores["readable_coverage"], 0)
