from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import demo
from passport_reader import api
from passport_reader.config import Settings


class DemoTests(TestCase):
    def test_phone_picker_generic_or_stale_heic_header_with_real_jpeg(self):
        buf = BytesIO()
        Image.new("RGB", (320, 200), "white").save(buf, "JPEG")
        data = buf.getvalue()
        with patch.object(api, "warm_ocr"), patch.object(demo.app.state, "demo_reads", demo.deque()), \
                patch.object(api, "extract", return_value=dict.fromkeys(api.Passport.model_fields)), \
                TestClient(demo.app) as client:
            for mime in ("", "application/octet-stream", "image/heic", "image/heif"):
                headers = {"X-Passport-Demo": "1"}
                if mime:
                    headers["Content-Type"] = mime
                with self.subTest(mime=mime):
                    response = client.post("/demo/read", headers=headers, content=data)
                    self.assertEqual(response.status_code, 200)
                    invalid = client.post("/demo/read", headers=headers, content=b"not a photo")
                    self.assertEqual(invalid.status_code, 415)
                    self.assertEqual(client.post("/v1/passports/extract", headers=headers,
                                                 content=data).status_code, 415)

    def test_public_demo_does_not_expose_keys_or_unlock_private_routes(self):
        key = "test-only-" + "x" * 33
        with patch.dict("os.environ", {"PASSPORT_API_KEY": key, "PASSPORT_ENV": "production"}, clear=True):
            settings = Settings.from_env()
        with patch.object(api, "settings", settings), patch.object(demo, "settings", settings), \
                patch.object(api, "warm_ocr"), TestClient(demo.app) as client:
            page = client.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertNotIn('type="password"', page.text)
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
            self.assertNotIn('id="token"', client.get("/").text)
            route = "/v1/passports/extract"
            self.assertEqual(client.post(route, content=b"video", headers={"Content-Type": "video/mp4"}).status_code, 415)
            reader.assert_not_called()
            reader.return_value = dict.fromkeys(api.Passport.model_fields)
            image = client.get("/demo/masked.png").content
            response = client.post(route, content=image, headers={"Content-Type": "image/png"})
            reader.assert_called_once_with(image, "image/png", date_format="mrz")
            self.assertEqual(response.json(), reader.return_value)

    def test_demo_reads_jpeg_without_key_in_production_and_checks_image_contents(self):
        with patch.dict("os.environ", {"PASSPORT_API_KEY": "a"*40, "PASSPORT_ENV": "production"}, clear=True):
            settings = Settings.from_env()
        with patch.object(api, "settings", settings), patch.object(api, "warm_ocr"), \
                patch.object(api, "extract", return_value=dict.fromkeys(api.Passport.model_fields)), \
                patch.object(demo.app.state, "demo_reads", demo.deque()), TestClient(demo.app) as client:
            buf = BytesIO()
            Image.new("RGB", (320, 200), "white").save(buf, "JPEG")
            headers = {"X-Passport-Demo": "1", "Sec-Fetch-Site": "same-origin"}
            for mime in ("image/jpeg", "image/jpg", "image/pjpeg"):
                h = headers | {"Content-Type": mime}
                r = client.post("/demo/read", headers=h, content=buf.getvalue())
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers["cache-control"], "no-store")
                self.assertEqual(len(r.json()), 7)
                self.assertEqual(client.post("/v1/passports/extract", headers=h, content=buf.getvalue()).status_code, 401)
            def post(mime, data):
                return client.post("/demo/read", headers=headers | {"Content-Type": mime}, content=data).status_code
            self.assertEqual(post("image/png", buf.getvalue()), 415)
            self.assertEqual(post("image/jpeg", b"invalid"), 422)
            self.assertEqual(post("video/mp4", b"video"), 415)
            with patch.object(api, "MAX_BYTES", 5):
                self.assertEqual(post("image/jpeg", buf.getvalue()), 413)

    def test_public_limit_and_shared_worker(self):
        h = {"Content-Type": "image/png", "X-Passport-Demo": "1"}
        with patch.object(api, "warm_ocr"), patch.object(demo, "DEMO_PER_MINUTE", 1), \
                patch.object(demo.app.state, "demo_reads", demo.deque()), patch.object(demo, "monotonic") as clock, \
                patch.object(demo, "read_passport", return_value=dict.fromkeys(api.Passport.model_fields)) as reader, \
                TestClient(demo.app) as client:
            def send(headers):
                return client.post("/demo/read", headers=headers, content=b"image")
            clock.return_value = 1
            self.assertEqual(send({}).status_code, 403)
            self.assertEqual(send(h | {"Sec-Fetch-Site": "cross-site"}).status_code, 403)
            with client.app.state.slots:
                self.assertEqual(send(h).status_code, 503)
            self.assertEqual(send(h).status_code, 200)
            reader.assert_called_once_with(b"image", "image/png", date_format="tr")
            self.assertEqual(send(h).status_code, 429)
            clock.return_value = 61
            self.assertEqual(send(h).status_code, 200)
