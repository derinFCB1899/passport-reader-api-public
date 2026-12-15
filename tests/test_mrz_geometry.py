from importlib.util import find_spec
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

import numpy as np


@skipUnless(find_spec("fastmrz") and find_spec("cv2"), "Requires FastMRZ")
class GeometryTests(TestCase):
    def setUp(self):
        from passport_reader import mrz_geometry, fast_td3
        self.geometry = mrz_geometry
        self.ocr = fast_td3

    def test_project_with_clutter_and_missing_centers(self):
        import cv2
        transform = np.array([[16., 5., 45.], [-1., 32., 220.], [.004, -.006, 1.]])

        def points(x, y):
            xy = np.column_stack((x, y)).astype(np.float32)
            return cv2.perspectiveTransform(xy[None], transform)[0]

        def centers(slots, y):
            return np.column_stack((points(slots, np.full(len(slots), y)),
                                    np.full(len(slots), 14, dtype=np.float32)))

        u = np.arange(46)
        v = np.delete(np.arange(44), [4, 9, 22])
        a, b = centers(u, 0), centers(v, 1)
        lines = self.geometry._project(a, b, u, v, 1)
        for y, line in enumerate(lines):
            expected = points([-1, 44, 44, -1], [y - .43, y - .43, y + .43, y + .43])
            np.testing.assert_allclose(line, expected, atol=.1)

    def test_saturated_region_does_not_create_text(self):
        blank = np.full((32, 640), 255, np.uint8)
        self.assertEqual(np.ptp(self.geometry._normalize_light(blank)), 0)
        self.assertEqual(list(self.geometry.geometry_views(np.full((500, 800), 255, np.uint8))), [])

    def test_local_contrast_retains_dark_strokes(self):
        data = np.full((32, 640), 250, np.uint8)
        data[5:25, 24:28] = 230
        normalized = self.geometry._normalize_light(data)
        self.assertGreater(int(normalized[15, 10]) - int(normalized[15, 25]), 20)

    def test_incomplete_or_conflicting_geometry_cannot_fill_fields(self):
        upper = "P<UTOERIKSSON<<ANNA<MARIA".ljust(44, "<")
        lower = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
        alt = upper.replace("ANNA", "AMNA")
        gray = np.zeros((400, 600), np.uint8)
        batch = (gray, None, False, [])
        for texts in ([[upper, lower, alt, lower]],
                      [[upper, lower] * 2, [alt, lower] * 2],
                      [[upper, lower[:-1] + "1"] * 2]):
            reader = Mock(side_effect=[[(t,) for t in group] for group in texts])
            with patch.object(self.ocr, "retry_regions", return_value=[]), \
                    patch.object(self.ocr, "geometry_views", return_value=[batch] * len(texts)):
                self.assertIsNone(self.ocr._retry(gray, reader, []))
                self.assertEqual(reader.call_count, len(texts))

    def test_paired_scoring_separates_gains_and_regressions(self):
        from benchmarks.geometry_comparison import paired_changes
        from benchmarks.midv_scoring import MRZ_FIELDS
        row = dict(index=0, country="grc", condition="glare", elapsed_ms=100)
        before = dict(row, codes=dict.fromkeys(MRZ_FIELDS, "empty"))
        after = dict(row, codes=dict.fromkeys(MRZ_FIELDS, "correct"))
        result = paired_changes([before], [after])
        self.assertEqual(result["fields"], {"empty_to_correct": 7})
        self.assertEqual(result["recovered"], {"glare": 1})
        with self.assertRaises(ValueError):
            paired_changes([before], [dict(after, index=1)])
