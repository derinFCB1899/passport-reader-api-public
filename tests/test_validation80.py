import unittest
from copy import deepcopy
import numpy as np
from scripts.validation80_report import compare, metrics, resamples
from benchmarks.midv_scoring import MRZ_FIELDS


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(key="a",view="photo",pixels_sha256=["x","y"],reference_sha256="z",
                      expected=dict.fromkeys(MRZ_FIELDS,"ref"),actual=dict.fromkeys(MRZ_FIELDS),
                      condition="low_light")
        self.b = deepcopy(self.a)

    def test_rule_blocks_whole_document_when_one_field_conflicts(self):
        self.a["actual"].update(passport_number="A",surname="DEMIR")
        self.b["actual"].update(passport_number="B",surname="DEMIR")
        review, (_,_,output) = compare(self.a,self.b)
        self.assertTrue(review)
        self.assertEqual(output,dict.fromkeys(MRZ_FIELDS))

    def test_unilateral_values_not_filtered_by_reference(self):
        self.a["actual"]["sex"]="F"
        self.b["actual"]["nationality"]="UTO"
        review, (_,_,result) = compare(self.a,self.b)
        self.assertFalse(review)
        self.assertEqual(result["sex"],"F")
        self.assertEqual(result["nationality"],"UTO")
        self.assertIsNone(result["birth_date"])

    def test_reject_different_pair(self):
        self.b["pixels_sha256"][1]="other"
        with self.assertRaises(ValueError):
            compare(self.a,self.b)

    def test_inference_denominators(self):
        m=metrics(np.array([list("DDDDDDD"),list("BBBBBBB"),list("DYBDYBB")]))
        self.assertEqual((m["correct"],m["empty"],m["wrong"]),(9,10,2))
        self.assertEqual((m["complete"],m["all_empty"],m["docs_wrong"]),(1,1,1))
        self.assertIsNone(metrics(np.array([list("BBBBBBB")]))["precision"])

    def test_bootstrap_preserves_countries(self):
        ix=resamples()
        self.assertEqual(ix.shape,(10000,80))
        for i in range(4):
            self.assertTrue((ix[:,i*20:i*20+20]//20==i).all())
