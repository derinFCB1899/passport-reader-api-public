from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

import demo
from passport_reader import api
from passport_reader.config import Settings


class DemoTests(TestCase):
    def test_only_static_examples_are_public(self):
        key = "test-only-" + "x" * 33
        with patch.dict("os.environ", {"PASSPORT_API_KEY": key, "PASSPORT_ENV": "production"}, clear=True):
            settings = Settings.from_env()
        with patch.object(api, "settings", settings), patch.object(demo, "settings", settings), \
                patch.object(api, "warm_ocr"), TestClient(demo.app) as client:
            page = client.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertIn('data-auth="yes"', page.text)
            self.assertNotIn(key, page.text)
            self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
            self.assertEqual(page.headers["cache-control"], "no-store")
            for name, path in demo.ASSETS.items():
                asset = client.get("/demo/" + name)
                self.assertEqual(asset.status_code, 200)
                self.assertEqual(asset.content, path.read_bytes())
                self.assertNotIn(key.encode(), asset.content)
            for name in (".env", "__init__.py", "api.py", "labels.json", "other.png"):
                self.assertEqual(client.get("/demo/" + name).status_code, 404)
            for route in ("/extract", "/v1/passports/extract"):
                self.assertEqual(client.post(route, content=b"file").status_code, 401)

    def test_video_is_rejected_and_image_is_sent_to_the_reader(self):
        with patch.dict("os.environ", {}, clear=True):
            settings = Settings.from_env()
        with patch.object(api, "settings", settings), patch.object(demo, "settings", settings), \
                patch.object(api, "warm_ocr"), patch.object(api, "read_passport") as reader, \
                TestClient(demo.app) as client:
            self.assertIn('data-auth="no"', client.get("/").text)
            route = "/v1/passports/extract"
            self.assertEqual(client.post(route, content=b"video", headers={"Content-Type": "video/mp4"}).status_code, 415)
            reader.assert_not_called()
            reader.return_value = dict.fromkeys(api.Passport.model_fields)
            image = client.get("/demo/masked.png").content
            response = client.post(route, content=image, headers={"Content-Type": "image/png"})
            reader.assert_called_once_with(image, "image/png", date_format="mrz")
            self.assertEqual(response.json(), reader.return_value)
