import io
from unittest import TestCase

from PIL import Image

from benchmarks.external_midv import (GROUPS, MRZ_FIELDS, SCENES, analysis, check_disjoint,
                                      counts, measure, png, study_summary)
from scripts.external_pairs import audit


def fake_row(group, correct, scene="TA"):
    return dict(group=group, scene=scene, status=200, elapsed_ms=5.,
                codes={key: "correct" if i < correct else "empty" for i, key in enumerate(MRZ_FIELDS)})


class ExternalStudyTests(TestCase):
    def test_primary_and_partial_frames_are_reported_separately(self):
        rows = [fake_row(group, 0 if scene.startswith("P") else 7, scene)
                for group in GROUPS for scene in SCENES]
        result = study_summary(rows)
        self.assertEqual(result["primary"]["totals"]["correct"], 560)
        self.assertEqual(result["partial"]["totals"]["empty"], 140)
        self.assertEqual(result["all"]["accuracy_percent"], 80)
        exposure = result["primary"]["by_country_exposure"]
        self.assertEqual(exposure["in_midv2020"]["n"], 32)
        self.assertEqual(exposure["outside_midv2020"]["n"], 48)
        self.assertEqual(audit(rows)["complete_views_per_primary_pair"], {"2": 40})
        rows[-1] = rows[0]
        for summarize in (study_summary, audit):
            with self.assertRaises(ValueError):
                summarize(rows)

    def test_no_duplicate_on_number_or_identity(self):
        old = dict.fromkeys(MRZ_FIELDS, "A")
        second = dict(old, passport_number="B")
        for other in (second, dict(old, surname="B")):
            with self.assertRaises(ValueError):
                check_disjoint({"a": old, "b": other}, [], [])
        with self.assertRaises(ValueError):
            check_disjoint({"b": second}, [], [("A", "A", "A")])
        with self.assertRaises(ValueError):
            check_disjoint({"a": old}, ["A"], [])

    def test_empty_fields_and_failed_requests_stay_in_denominator(self):
        rows = [fake_row("a", 7) for _ in range(9)]
        rows.append(dict(status=503, elapsed_ms=1., codes={}))
        stats = counts(rows)
        self.assertEqual(stats["failed_fields"], 7)
        self.assertEqual(stats["accuracy_percent"], 90)
        self.assertFalse(stats["above_90"])
        rows[-1] = fake_row("b", 1)
        self.assertTrue(counts(rows)["above_90"])
        self.assertEqual(counts(rows)["totals"]["empty"], 6)

    def test_repeated_frames_do_not_artificially_narrow_interval(self):
        frames = [fake_row(group, 7 if i < 8 else 0) for i, group in enumerate(GROUPS)]
        a, b = analysis(frames), analysis(frames*8)
        self.assertEqual(a["cluster_bootstrap_95_percent"], b["cluster_bootstrap_95_percent"])
        self.assertEqual(a["accuracy_percent"], 80)
        self.assertLess(a["cluster_bootstrap_95_percent"][0], 80)
        with self.assertRaises(ValueError):
            analysis(frames[1:])

    def test_tiff_to_png_keeps_original_pixels_and_dimensions(self):
        with Image.new("RGB", (41, 32), "grey") as image:
            image.putpixel((40, 30), (33, 5, 143))
            buf = io.BytesIO()
            image.save(buf, "TIFF")
            with Image.open(io.BytesIO(png(buf.getvalue()))) as actual:
                self.assertEqual(actual.format, "PNG")
                self.assertEqual(image.size, actual.size)
                self.assertEqual(image.tobytes(), actual.tobytes())

    def test_request_includes_only_the_image_scoring_keeps_only_outcomes(self):
        import httpx
        def example(request):
            self.assertEqual(request.url.path, "/v1/passports/extract")
            self.assertEqual(request.content, b"image-only")
            self.assertEqual(request.headers["Content-Type"], "image/png")
            return httpx.Response(200, json=dict(ref, given_names=None, sex="Z"))
        ref = dict.fromkeys(MRZ_FIELDS, "example")
        with httpx.Client(transport=httpx.MockTransport(example), base_url="http://localhost") as client:
            result = measure(client, b"image-only", ref)
        self.assertEqual(result["codes"]["given_names"], "empty")
        self.assertEqual(result["codes"]["sex"], "wrong")
        self.assertEqual(result["codes"]["surname"], "correct")
        self.assertNotIn("example", str(result))
