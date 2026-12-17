from unittest import TestCase
from unittest.mock import Mock

from benchmarks.fullpage_validation import common_fields, measure
from benchmarks.midv_scoring import MRZ_FIELDS


class FullPageValidationTests(TestCase):
    def test_demo_compares_both_display_date_lengths_with_printed_digits(self):
        client = Mock()
        data = dict.fromkeys(MRZ_FIELDS)
        data.update(birth_date="11.04.1988", expiry_date="21.03.31")
        response = Mock(status_code=200)
        response.json.return_value = data
        client.post.return_value = response
        expected = dict.fromkeys(MRZ_FIELDS, "REF")
        expected.update(birth_date="880411", expiry_date="310321")
        report = measure(client, "/demo/read", {"a": b"jpeg"}, {"a": expected})
        self.assertEqual(report["totals"], {"wrong": 0, "empty": 5, "correct": 2})
        self.assertEqual(client.post.call_args.kwargs["headers"]["X-Passport-Demo"], "1")

    def test_projection_only_compares_printed_date_digits(self):
        data = dict.fromkeys(MRZ_FIELDS)
        data.update(date_of_birth="1988-04-11", date_of_expiry=None)
        self.assertEqual(common_fields({"data": data}), dict(dict.fromkeys(MRZ_FIELDS), birth_date="880411"))

    def test_separate_http_failures_wrong_and_empty(self):
        client = Mock()
        ok = Mock(status_code=200)
        ok.json.return_value = dict(dict.fromkeys(MRZ_FIELDS), surname="OTHER")
        client.post.side_effect = [ok, Mock(status_code=413)]
        report = measure(client, "/v1/passports/extract", {"a": b"a", "b": b"b"},
                         {k: dict.fromkeys(MRZ_FIELDS, "REF") for k in "ab"})
        self.assertEqual(report["http"], {"200": 1, "413": 1})
        self.assertEqual(report["totals"], {"wrong": 1, "empty": 6, "correct": 0})
        self.assertEqual(report["documents"]["any_wrong"], 1)
        self.assertEqual(report["documents"]["all_empty"], 0)
