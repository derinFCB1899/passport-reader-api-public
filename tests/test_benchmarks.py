import json
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.evaluate import MANIFEST, load_cases
from benchmarks.metrics import FIELDS, IDENTITY_FIELDS, classify, score, summarize
from benchmarks.reporting import comparison


class BenchmarkTests(unittest.TestCase):
    def test_metric_denominators_distinguish_misses_from_unsupported_values(self):
        totals = summarize({"exact": 2, "normalized_only": 1, "wrong": 1, "missed": 2,
                            "unsupported_fill": 1, "correct_null": 3})
        self.assertEqual((totals["eligible"], totals["unavailable"], totals["returned"]), (6, 4, 5))
        self.assertEqual(totals["precision"], .6)
        self.assertEqual(totals["recall"], .5)
        self.assertEqual(totals["false_acceptance_rate"], .2)
        self.assertEqual(totals["hallucination_proxy_rate"], .25)
        self.assertIsNone(summarize({})["precision"])

    def test_normalization_preserves_diacritics_and_identifier_zeros(self):
        self.assertEqual(classify("surname", "ÉVA", "e\u0301va"), "normalized_only")
        self.assertEqual(classify("surname", "ÉVA", "EVA"), "wrong")
        self.assertEqual(classify("passport_number", "00123", "123"), "wrong")
        self.assertEqual(classify("mrz", ["ABC<", "123"], ["ABC", "123"]), "wrong")

    def test_cross_zone_replay_keeps_only_corroborated_returns(self):
        expected = dict.fromkeys(FIELDS)
        expected["surname"] = "EXAMPLE"
        case = dict(expected=expected, actual=expected.copy(), sources=dict.fromkeys(FIELDS, ["mrz"]),
                    condition="clean", unavailable={key: "absent" for key, value in expected.items() if value is None})
        self.assertEqual(score([case])["full_documents"], 1)
        self.assertEqual(score([case], cross_zone=True)["overall"]["missed"], 1)
        case["sources"]["surname"] = ["visual", "mrz"]
        self.assertEqual(score([case], cross_zone=True)["full_documents"], 1)

    def test_fixtures_and_cross_split_group_guard(self):
        self.assertEqual(len(load_cases(MANIFEST, "test")[1]), 10)
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        manifest["cases"][1]["split"] = "test"
        with patch.object(Path, "read_text", return_value=json.dumps(manifest)):
            with self.assertRaisesRegex(ValueError, "multiple splits"):
                load_cases(MANIFEST, "test")

    def test_reports_require_same_split(self):
        with self.assertRaisesRegex(ValueError, "identical manifest"):
            comparison([dict(dataset={"split": "test"}), dict(dataset={"split": "validation"})])

    def test_seven_field_report_excludes_unrequested_decisions(self):
        expected = dict.fromkeys(FIELDS)
        expected.update(surname="LARA", document_type="passport", place_of_birth="TOWN")
        case = dict(expected=expected, actual={**expected, "document_type": None, "place_of_birth": None},
                    condition="clean", unavailable={})
        summary = score([case], keys=IDENTITY_FIELDS)
        self.assertEqual(summary["overall"]["decisions"], 7)
        self.assertEqual(summary["overall"]["eligible"], 1)
        self.assertEqual(summary["full_documents"], 1)
        self.assertEqual(score([case])["overall"]["missed"], 2)
