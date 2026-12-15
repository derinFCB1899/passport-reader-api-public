from unittest import TestCase
from unittest.mock import patch

from benchmarks import fullpage_holdout as holdout
from benchmarks.midv_scoring import MRZ_FIELDS


class HoldoutTests(TestCase):
    def test_summary_counts_documents_and_groups_without_reweighting(self):
        rows = [dict(country="a", condition="x", codes=dict.fromkeys(MRZ_FIELDS, "correct"),
                     elapsed_ms=200, status=200),
                dict(country="b", condition="x", codes=dict.fromkeys(MRZ_FIELDS, "empty"),
                     elapsed_ms=300, status=200),
                dict(country="b", condition="y", codes={}, elapsed_ms=400, status=413)]
        report = holdout.describe(rows)
        self.assertEqual(report["n"], 3)
        self.assertEqual(report["documents"]["complete"], 1)
        self.assertEqual(report["totals"], dict(correct=7, wrong=0, empty=7))
        self.assertEqual(report["country"]["b"]["n"], 2)
        self.assertEqual(report["condition"]["x"]["documents"]["all_empty"], 1)
        self.assertEqual(report["condition"]["y"]["http"], {"413": 1})
        self.assertEqual((report["mean_ms"], report["median_ms"], report["p95_ms"]), (300, 300, 400))

    def test_duplicate_documents_block_test_before_ocr(self):
        split = dict(pilot=list(range(20)), validation=list(range(20, 100)), test=list(range(100, 398)))
        with patch.object(holdout, "midv_split", return_value=split), \
                patch.object(holdout, "midv_reference", return_value=("x", "y")), \
                self.assertRaisesRegex(ValueError, "uniqueness"):
            holdout.split_references({i: i for i in range(398)})

    def test_checkpoint_order_is_checked_and_completed_images_are_skipped(self):
        from unittest.mock import Mock, mock_open
        import json

        log = Mock()
        log.exists.return_value = True
        row = dict(index=0, status=200, codes=dict.fromkeys(MRZ_FIELDS, "correct"),
                   elapsed_ms=1, country="aze", condition="table")
        log.read_bytes.return_value = json.dumps(row).encode()
        log.open = mock_open()
        client = Mock()
        with patch.object(holdout, "WORK") as root, \
                patch.object(holdout, "photos", return_value=[("aze_passport/51", b"x")]):
            root.__truediv__.return_value = log
            args = client, holdout.ROUTES[0], None, {"aze_passport/51": {}}
            self.assertEqual(holdout.run_route(*args)["n"], 1)
            log.read_bytes.return_value = json.dumps(dict(row, index=1)).encode()
            with self.assertRaisesRegex(ValueError, "order"):
                holdout.run_route(*args)
        client.post.assert_not_called()
