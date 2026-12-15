from unittest import TestCase, skipUnless
from importlib.util import find_spec
from unittest.mock import Mock, patch

import numpy as np


@skipUnless(find_spec("fastmrz") and find_spec("cv2"), "Requires FastMRZ")
class RetryTests(TestCase):
    upper = "P<UTOERIKSSON<<ANNA<MARIA".ljust(44, "<")
    lower = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"

    def setUp(self):
        from passport_reader import fast_td3
        self.ocr = fast_td3
        self.page = np.full((180, 400), 255, dtype=np.uint8)
        quad = np.array([[10, 90], [380, 90], [380, 110], [10, 110]], np.float32)
        self.pair = [quad, quad + np.float32([0, 25])]
        self.candidate = {"quads": self.pair}
        self.batch = [(self.page, "direct", [self.candidate])]
        self.views = [None] * 4
        self.valid = [self.upper, self.lower] * 2
        self.invalid = [self.upper, self.lower[:-1] + "1"] * 2

    @staticmethod
    def reader(*results):
        return Mock(side_effect=[[(s,) for s in result] for result in results])

    def run_first(self, reader, batch=None):
        with patch.object(self.ocr, "regions", return_value=batch or self.batch), \
                patch.object(self.ocr, "strips", return_value=[(self.views, self.pair, False)]):
            return self.ocr.locate(self.page, reader)

    def test_partial_and_complete_never_retry(self):
        for name in ("ANNA", "AMNA"):
            texts = self.valid.copy()
            texts[2] = self.upper.replace("ANNA", name)
            with patch.object(self.ocr, "_retry") as retry:
                obs, stage, _ = self.run_first(self.reader(texts))
                retry.assert_not_called()
                self.assertEqual(stage, "direct")
                self.assertEqual("surname" in obs.agreed_mrz_fields, name == "ANNA")

    def test_invalid_first_pass_can_recover_with_two_tighter_views(self):
        reader = self.reader(self.invalid, self.valid)
        with patch.object(self.ocr, "retry_regions") as search:
            obs, stage, _ = self.run_first(reader)
            search.assert_not_called()
        self.assertEqual(stage, "tight")
        self.assertEqual(obs.agreed_mrz_fields["surname"], "ERIKSSON")
        self.assertEqual(len(reader.call_args.args[0]), 4)

    def test_lower_disagreement_after_retry_is_still_rejected(self):
        with patch.object(self.ocr, "retry_regions", return_value=[]):
            result = self.run_first(self.reader(self.invalid, self.valid[:2] + self.invalid[2:]))
        self.assertIsNone(result)

    def test_conflict_in_first_pass_does_not_retry(self):
        other = [self.upper.replace("ANNA", "AMNA"), self.lower] * 2
        with patch.object(self.ocr, "_retry") as retry:
            self.assertIsNone(self.run_first(self.reader(self.valid, other),
                                              [(self.page, "direct", [self.candidate] * 2)]))
            retry.assert_not_called()

    def test_conflict_in_retry_does_not_advance_to_later_stage(self):
        other = [self.upper.replace("ANNA", "AMNA"), self.lower] * 2
        with patch.object(self.ocr, "retry_regions", return_value=[
            (self.page, "smaller", [self.candidate]), (self.page, "outline", [self.candidate])
        ]):
            self.assertIsNone(self.run_first(self.reader(self.valid, other), [(self.page, "direct", [])]))

    def test_no_candidates_and_no_plausible_page(self):
        with patch.object(self.ocr, "retry_regions") as search:
            self.assertIsNone(self.ocr.locate(self.page[:10], self.reader()))
            search.assert_not_called()

    def test_rediscovery_after_empty_detection(self):
        with patch.object(self.ocr, "retry_regions", return_value=[
            (self.page, "smaller", []), (self.page, "outline", [self.candidate])
        ]):
            obs, stage, _ = self.run_first(self.reader(self.invalid, self.valid), [(self.page, "direct", [])])
            self.assertEqual(stage, "outline")
            self.assertEqual(obs.mrz, (self.upper, self.lower))
