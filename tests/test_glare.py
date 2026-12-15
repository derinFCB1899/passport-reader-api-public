from importlib.util import find_spec
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

import numpy as np

from passport_reader.reliability import resolve
from passport_reader.schema import ModelInfo


UPPER = "P<UTOERIKSSON<<ANNA<MARIA".ljust(44, "<")
LOWER = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def read(text, score=.999):
    return text, [[score, 1 - score] for _ in text], score


@skipUnless(find_spec("fastmrz") and find_spec("cv2"), "Requires FastMRZ")
class GlareTests(TestCase):
    def setUp(self):
        from passport_reader import glare
        self.g = glare
        self.strip = np.full((32, 640), 210, dtype=np.uint8)
        self.strip[:, ::3] = 40
        self.clear = np.zeros(44, dtype=bool)

    def test_glare_mask_separates_visible_strokes_from_saturation(self):
        self.assertFalse(self.g.glare_mask(self.strip).any())
        self.strip[:, 320:] = 255
        np.testing.assert_array_equal(self.g.glare_mask(self.strip), np.arange(44) >= 22)
        self.assertEqual(np.ptp(self.g.enhance(self.strip[:, 320:])), 0)

    def test_consensus_blocks_masked_disputed_and_weak_positions(self):
        blocked = self.clear.copy()
        blocked[1] = True
        third = read(LOWER[:2] + "0" + LOWER[3:])
        third[1][3] = [.95, .05]
        text = self.g.consensus([read(LOWER), read(LOWER), third], blocked)
        self.assertEqual(text, "L???" + LOWER[4:])
        reads = [read(LOWER[:-1])] + [read(LOWER)] * 4
        self.assertEqual(self.g.consensus(reads, self.clear), "?" * 44)

    def test_prefix_requires_unmasked_cells_and_both_original_readings(self):
        blocked = np.arange(44) >= 20
        prefix = LOWER[:20]
        reader = Mock(return_value=[read(prefix)] * 4)
        originals = [read(LOWER[:21]), read(LOWER)]
        views = [self.strip] * 2
        self.assertEqual(self.g.checked_prefix(views, reader, blocked, originals), prefix + "?" * 24)
        originals[1] = read("X" + LOWER[1:])
        self.assertEqual(self.g.checked_prefix(views, reader, blocked, originals), "?" * 44)
        blocked[15] = True
        self.assertEqual(self.g.checked_prefix(views, reader, blocked, originals), "?" * 44)
        self.assertEqual(reader.call_count, 2)

    def test_partial_row_preserves_checks_but_never_releases_raw_mrz(self):
        masks = [np.arange(44) >= stop for stop in (30, 28)]
        reader = Mock(return_value=[read(UPPER), read(LOWER)] * 6)
        obs = self.g.read_visible([self.strip] * 4, reader, masks)
        self.assertIsNone(obs.mrz)
        self.assertTrue(obs.agreed_mrz_checks.date_of_expiry)
        self.assertIsNone(obs.agreed_mrz_checks.composite)
        self.assertIsNone(obs.agreed_mrz_checks.optional_data)
        self.assertEqual(obs.agreed_mrz_fields["given_names"], "ANNA MARIA")
        self.assertEqual(obs.agreed_mrz_fields["date_of_birth"], "740812")

    def test_obscured_name_cannot_be_finished_from_a_partial_word(self):
        obs = self.g.supported_fields(UPPER[:19] + "?" * 25, LOWER[:20] + "?" * 24)
        self.assertEqual(obs.agreed_mrz_fields["surname"], "ERIKSSON")
        for key in ("given_names", "date_of_expiry", "sex"):
            self.assertNotIn(key, obs.agreed_mrz_fields)
        obs = self.g.supported_fields(UPPER.replace("SS", "??"), LOWER[:28] + "?" * 16)
        self.assertNotIn("surname", obs.agreed_mrz_fields)
        self.assertNotIn("given_names", obs.agreed_mrz_fields)

    def test_reject_missing_marker_single_valid_check_and_invalid_composite(self):
        self.assertIsNone(self.g.supported_fields("?" + UPPER[1:], LOWER))
        self.assertIsNone(self.g.supported_fields(UPPER, LOWER[:19] + "?" * 25))
        self.assertIsNone(self.g.supported_fields(UPPER, LOWER[:-1] + "1"))

    def test_conflicting_candidates_withhold_all_fields(self):
        review = self.g.GlareReview()
        review.candidates = [(3, None, [], False)] * 2
        observations = [self.g.supported_fields(row, LOWER[:28] + "?" * 16)
                        for row in (UPPER, UPPER.replace("ANNA", "AMNA"))]
        self.strip[:, 550:] = 255
        with patch.object(self.g, "sample_pair", return_value=[self.strip] * 4), \
                patch.object(self.g, "read_visible", side_effect=observations):
            self.assertIsNone(review.recover(Mock()))
        self.assertEqual(review.quality().mrz_readability, "unreadable")
        self.assertTrue(review.quality().glare_suspected)

    def test_quality_and_retake_in_extended_response_preserve_date_policy(self):
        review = self.g.GlareReview()
        self.assertIsNone(review.quality().glare_suspected)
        self.assertEqual(review.quality().mrz_readability, "unlocated")
        obs = self.g.supported_fields(UPPER, LOWER[:28] + "?" * 16)
        review.suspected = True
        obs.quality = review.quality(partial=True)
        obs.visual = {"passport_number": "A12345678"}
        obs.visual_confirmed = obs.visual.copy()
        result = resolve(obs, ModelInfo(id="test", revision="1"), 12)
        self.assertTrue(result.validation.quality.retake_recommended)
        self.assertEqual(result.validation.quality.mrz_readability, "partial")
        self.assertIsNone(result.data.mrz)
        self.assertIsNone(result.data.date_of_birth)
        self.assertIsNone(result.data.passport_number)
        self.assertEqual(result.data.surname, "ERIKSSON")

    def test_focus_selection_uses_only_previous_successful_empty_glare_requests(self):
        from benchmarks.glare_study import empty_glare
        row = dict(index=1, condition="glare", status=200, codes={"surname": "empty"})
        self.assertEqual(empty_glare([row, dict(row, index=2, condition="perspective"),
                                      dict(row, index=3, status=500),
                                      dict(row, index=4, codes={"surname": "correct"})]), [1])

    def test_crop_scores_compare_errors_on_paired_documents(self):
        from benchmarks.glare_crops import compare
        scores = compare(dict(grayscale=[[5, 1], [1, 0], [2, 3]],
                              local_detail=[[0, 0], [1, 2], [3, 2]]))
        self.assertEqual(scores["local_detail"], dict(edits=8, cer_percent=3.03, exact_pairs=1,
                                                      exact_lines=2, fewer_edits=1,
                                                      equal_edits=1, more_edits=1))
