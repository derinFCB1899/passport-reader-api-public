import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from passport_reader import api


def image_bytes(fmt="PNG"):
    with BytesIO() as data:
        Image.new("RGB", (320, 200), "white").save(data, fmt)
        return data.getvalue()


class PassportApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def post(self, data, media_type="image/png"):
        return self.client.post(
            "/v1/passports/extract", content=data, headers={"Content-Type": media_type}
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
