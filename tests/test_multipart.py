import json
import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from passport_reader import api
from passport_reader.config import OCR_ID, Settings
from passport_reader.registry import AdapterRegistry, ModelUnavailable
from passport_reader.reliability import Observations
from passport_reader.schema import ModelInfo
from passport_reader.vlm import KEYS, QwenAdapter, parse_reply


def png():
    out = BytesIO()
    Image.new("RGB", (200, 120), "white").save(out, "PNG")
    return out.getvalue()


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def post(self, data, mime="image/png", **params):
        return self.client.post("/extract", files={"file": ("specimen.png", data, mime)}, params=params)

    def test_schema_model_catalog_and_health(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        catalog = self.client.get("/models").json()
        self.assertIn(OCR_ID, [row["id"] for row in catalog["models"] if row["enabled"]])
        spec = self.client.get("/openapi.json").json()["paths"]["/extract"]["post"]
        self.assertIn("multipart/form-data", spec["requestBody"]["content"])

    def test_image_validation(self):
        self.assertEqual(self.post(b"not an image").status_code, 422)
        self.assertEqual(self.post(png(), "image/jpeg").status_code, 415)
        self.assertEqual(self.post(png(), "application/pdf").status_code, 415)
        self.assertEqual(self.post(png(), model="not-enabled").status_code, 422)
        with patch.object(api, "MAX_BYTES", 12):
            self.assertEqual(self.post(png()).status_code, 413)
        with patch.object(api, "MAX_PIXELS", 100):
            self.assertEqual(self.post(png()).status_code, 413)

    def test_multipart_contract(self):
        self.assertEqual(self.client.post("/extract", content=png()).status_code, 415)
        self.assertEqual(self.client.post("/extract", files={"other": ("s.png", png())}).status_code, 422)
        self.assertEqual(self.client.post("/extract", files=[("file", ("a.png", png())),
                                                              ("file", ("b.png", png()))]).status_code, 422)
        self.assertEqual(self.client.post("/extract", content=b"abc",
                         headers={"Content-Type": "multipart/form-data"}).status_code, 422)

    def test_offline_real_engine_negative(self):
        result = self.post(png())
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["status"], "unreadable")
        self.assertTrue(all(v is None for v in result.json()["data"].values()))
        self.assertEqual(result.headers["cache-control"], "no-store")

    def test_backend_error_keeps_details_private(self):
        with patch.object(api.registry, "predict", side_effect=ModelUnavailable("private text")):
            result = self.post(png())
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private text", result.text)


class ModelTests(unittest.TestCase):
    def test_reuse_single_adapter(self):
        settings = Settings(OCR_ID, (OCR_ID,), "cpu", "fp32", 1000, 1000)
        registry = AdapterRegistry(settings)
        with patch("passport_reader.registry.TesseractAdapter") as factory:
            factory.return_value.observe.return_value = Observations()
            factory.return_value.info = ModelInfo(id=OCR_ID, revision="test")
            import time
            for _ in range(2):
                registry.predict(Image.new("RGB", (8, 8)), OCR_ID, time.perf_counter())
            factory.assert_called_once()
            self.assertEqual(factory.return_value.observe.call_count, 2)

    def test_malformed_responses_cannot_supply_evidence(self):
        blank = dict.fromkeys(KEYS)
        for reply in ("text", "{}", "[]", '{"mrz":null,"mrz":null}',
                      json.dumps({**blank, "surname": 123}), json.dumps({**blank, "confidence": 1.0}),
                      json.dumps({**blank, "mrz": ["P<", "garbage"]})):
            self.assertEqual(parse_reply(reply, KEYS), {})
        self.assertEqual(parse_reply(json.dumps(blank), KEYS), blank)

    def test_vlm_single_view_cannot_supply_mrz(self):
        adapter = object.__new__(QwenAdapter)
        with patch.object(adapter, "_generate", side_effect=[{"mrz": ["A" * 44, "B" * 44]}, {"mrz": None}]):
            evidence = adapter.observe(Image.new("RGB", (400, 200)))
        self.assertEqual(evidence, Observations())
