import unittest
from copy import deepcopy
from unittest.mock import Mock
import json

from scripts.study8_report import (MRZ_FIELDS, VIEWS, bootstrap, estimate, exploratory, fusion,
                                  verify, document_scores, normalize)


class PairedStudyTests(unittest.TestCase):
    def test_pilot_rejects_stale_page_revision_and_changed_raw_fields(self):
        path = Mock()
        path.read_bytes.return_value = json.dumps({"config": {"version": ["unknown"]}, "rows": []})
        with self.assertRaisesRegex(ValueError, "revision"):
            normalize(path, "GLM", "page")
        path.read_bytes.return_value = json.dumps({"model": "Tesseract", "split": "pilot",
            "rows": [{"raw": ["", ""], "actual": {"surname": "SAMPLE"}, "valid": False}]})
        with self.assertRaisesRegex(ValueError, "parser"):
            normalize(path, "Tesseract", "mrz")

    def test_all_wrong_is_not_all_empty(self):
        sample = dict(expected=dict.fromkeys(MRZ_FIELDS, "A"), actual=dict.fromkeys(MRZ_FIELDS, "B"))
        runs = {("mrz", model): {(i, v): sample for i in range(20) for v in VIEWS}
                for model in ("PP-OCRv6-medium", "FastMRZ-3.1.1")}
        for row in exploratory(runs, range(20), bootstrap()):
            self.assertEqual((row["wrong"], row["empty"], row["all_empty"]), (140, 0, 0))

    def test_resampling_uses_five_whole_documents_per_country(self):
        index = bootstrap()
        self.assertEqual(index.shape, (10000, 20))
        for i in range(4):
            self.assertTrue((index[:, i*5:(i+1)*5]//5 == i).all())
        self.assertEqual(estimate([7]*20,index), {"pct":100, "lo":100, "hi":100})
        self.assertEqual(estimate([0]*20,index), {"pct":0, "lo":0, "hi":0})

    def test_bad_alignment_stops_analysis(self):
        rows = {(f"{i}/{j}", v): dict(expected=dict.fromkeys(MRZ_FIELDS, "A"),
                pixels_sha256=["h1","h2"], reference_sha256="ref", condition=v)
                for i in range(4) for j in range(5) for v in VIEWS}
        other = deepcopy(rows)
        runs = {("mrz","a"): rows, ("mrz","b"): other}
        self.assertEqual(len(verify(runs)),20)
        key = next(iter(other))
        for field in ("pixels_sha256","reference_sha256","condition"):
            with self.subTest(field=field):
                other[key][field] = "mismatched"
                with self.assertRaises(ValueError):
                    verify(runs)
                other[key] = deepcopy(rows[key])
        other.pop(key)
        with self.assertRaises(ValueError):
            verify(runs)

    def test_review_uses_only_non_conflicting_predictions(self):
        a = {"name":"A","id":None,"date":None}
        b = {"name":"A","id":"7","date":None}
        self.assertEqual(fusion(a,b,"agree"), a)
        self.assertEqual(fusion(a,b,"review"), b)
        self.assertEqual(fusion(b,a,"review"), b)
        self.assertEqual(fusion(a,dict(b,name="B"),"review"), dict.fromkeys(a))

    def test_public_rows_are_categorical_and_keep_both_views(self):
        sample = dict(scores=dict.fromkeys(MRZ_FIELDS, "invalid"), condition="clean",
                      raw="PRIVATE", expected={"name":"PRIVATE"})
        rows = {("private-key", v): sample for v in VIEWS}
        result = document_scores({("page","reader"):rows}, ["private-key"])
        self.assertEqual([r["view"] for r in result], list(VIEWS))
        self.assertTrue(all(r["doc"] == 1 and r["surname"] == "R" for r in result))
        self.assertNotIn("private", str(result).lower())
