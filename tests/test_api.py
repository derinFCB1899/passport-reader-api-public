import unittest
from dataclasses import replace
from io import BytesIO
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from PIL import Image

from passport_reader import api
from passport_reader.reliability import Observations


def image_bytes(fmt="PNG"):
    with BytesIO() as data:
        Image.new("RGB", (320, 200), "white").save(data, fmt)
        return data.getvalue()


class PassportApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def post(self, data, media_type="image/png", **params):
        return self.client.post(
            "/v1/passports/extract", content=data, headers={"Content-Type": media_type}, params=params
        )

    def test_blank_png_yields_seven_nulls_with_real_engine(self):
        response = self.post(image_bytes())
        self.assertEqual(response.status_code, 200, response.text)
        fields = ("given_names", "surname", "passport_number", "nationality",
                  "birth_date", "sex", "expiry_date")
        self.assertEqual(response.json(), dict.fromkeys(fields))

    def test_unsupported_media(self):
        self.assertEqual(self.post(b"abc", "application/pdf").status_code, 415)

    def test_conflict_removes_only_the_disputed_mrz_value(self):
        fields = dict(given_names=None, surname="KAYA", passport_number="XK4836729",
                      nationality="UTO", birth_date="930615", sex="F", expiry_date="320831")
        visual = dict(given_names="LARA", passport_number="XK4836728",
                      date_of_birth="1993-06-15", date_of_expiry="320901")
        with patch.object(api, "extract", return_value=fields), \
                patch.object(api, "visual_views", return_value=(visual, visual)):
            response = self.post(image_bytes())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {**fields, "passport_number": None, "expiry_date": None})

    def test_tr_dates_use_confirmed_years_and_preserve_default_contract(self):
        fields = dict.fromkeys(api.Passport.model_fields) | dict(birth_date="000229", expiry_date="320831")
        visual = dict(date_of_birth="29 FEB 2000", date_of_expiry="31.08.2032")
        with patch.object(api, "extract", return_value=fields), \
                patch.object(api, "visual_views", return_value=(visual, visual)):
            self.assertEqual(self.post(image_bytes()).json(), fields)
            result = self.post(image_bytes(), date_format="tr")
            self.assertEqual(result.json(), fields | dict(birth_date="29.02.2000", expiry_date="31.08.2032"))
            self.assertEqual(self.post(image_bytes(), date_format="invalid").status_code, 422)

    def test_tr_fastmrz_dates_do_not_guess_or_override_conflicts(self):
        settings = replace(api.settings, default=api.FAST_ID, enabled=(api.FAST_ID,))
        registry = api.AdapterRegistry(settings)
        registry._id, registry._adapter = api.FAST_ID, Mock()
        obs = Observations(agreed_mrz_fields=dict(date_of_birth="071105", date_of_expiry="320831"),
                           visual=dict(date_of_birth="1907-11-05", date_of_expiry="2032-08-30"))
        registry._adapter.observe.return_value = obs
        with patch.object(api, "settings", settings), patch.object(api, "registry", registry):
            result = self.post(image_bytes(), date_format="tr").json()
            self.assertEqual(result["birth_date"], "05.11.07")
            self.assertIsNone(result["expiry_date"])
            obs.visual_confirmed = dict(date_of_birth="2007-11-05")
            obs.visual.pop("date_of_expiry")
            result = self.post(image_bytes(), date_format="tr").json()
            self.assertIsNone(result["birth_date"])
            self.assertEqual(result["expiry_date"], "31.08.32")

    def test_tr_invalid_chronology(self):
        fields = dict.fromkeys(api.Passport.model_fields) | dict(birth_date="980101", expiry_date="320831")
        for birth, expiry, expected in [("2098-01-01", "2132-08-31", "31.08.2132"),
                                        ("1998-01-01", "1932-08-31", None)]:
            visual = dict(date_of_birth=birth, date_of_expiry=expiry)
            with patch.object(api, "extract", return_value=fields), \
                    patch.object(api, "visual_views", return_value=(visual, visual)):
                result = self.post(image_bytes(), date_format="tr").json()
                self.assertIsNone(result["birth_date"])
                self.assertEqual(result["expiry_date"], expected)

    def test_incorrect_mime(self):
        self.assertEqual(self.post(image_bytes("JPEG")).status_code, 415)

    def test_invalid_or_empty_input(self):
        for data in (b"", b"not an image"):
            with self.subTest(data=data):
                self.assertEqual(self.post(data).status_code, 422)

    def test_byte_limit(self):
        with patch.object(api, "MAX_BYTES", 10):
            self.assertEqual(self.post(image_bytes()).status_code, 413)

    def test_pixel_limit(self):
        with patch.object(api, "MAX_PIXELS", 10):
            self.assertEqual(self.post(image_bytes()).status_code, 413)

    def test_ocr_failure_is_a_service_error(self):
        with patch.object(api, "extract", side_effect=api.OcrUnavailable("local detail")):
            response = self.post(image_bytes("JPEG"), "image/jpeg")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("local detail", response.text)


if __name__ == "__main__":
    unittest.main()
