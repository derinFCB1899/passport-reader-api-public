from contextlib import contextmanager
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from passport_reader import api
from passport_reader.config import Settings


TOKEN = "a" * 48
ENV = {"PASSPORT_ENV": "production", "PASSPORT_API_KEY": TOKEN}
AUTH = {"Authorization": "Bearer " + TOKEN}
ROUTES = ("/extract", "/v1/passports/extract")


@contextmanager
def protected(error=None):
    with patch.dict(os.environ, ENV, clear=True), patch.object(api, "settings", Settings.from_env()), \
            patch.object(api, "warm_ocr", side_effect=error):
        with TestClient(api.create_app()) as client:
            yield client


class ReleaseTests(unittest.TestCase):
    def test_real_ocr_startup(self):
        with TestClient(api.app) as client:
            self.assertEqual(client.get("/ready").status_code, 200)

    def test_invalid_configuration_stops_startup(self):
        for overrides in ({"PASSPORT_ENV": "prod"}, {"PASSPORT_API_KEY": ""},
                          {"PASSPORT_API_KEY": "x" * 31}, {"PASSPORT_API_KEY": " " * 32},
                          {"PASSPORT_MAX_INFLIGHT": "0"},
                          {"PASSPORT_MODELS": "tesseract-td3,qwen3-vl-2b"}):
            with self.subTest(keys=list(overrides)), patch.dict(os.environ, ENV | overrides, clear=True):
                with self.assertRaises(ValueError):
                    Settings.from_env()

    def test_only_probes_are_public(self):
        with protected() as client:
            self.assertNotIn(TOKEN, repr(api.settings))
            for url in ("/health", "/ready"):
                self.assertEqual(client.get(url).status_code, 200)
            for url in ("/docs", "/redoc", "/openapi.json"):
                self.assertEqual(client.get(url).status_code, 404)
            self.assertEqual(client.get("/models").status_code, 401)
            self.assertEqual(client.get("/models", headers=AUTH).status_code, 200)
            for route in ROUTES:
                for headers in ({}, {"Authorization": "Bearer wrong"}, list(AUTH.items()) * 2):
                    reply = client.post(route, headers=headers)
                    self.assertEqual(reply.status_code, 401)
                    self.assertEqual(reply.headers["cache-control"], "no-store")
                    self.assertNotIn(TOKEN, reply.text)

    def test_shared_limit_rejects_before_parsing_and_recovers_after_errors(self):
        with protected() as client:
            with client.app.state.slots:
                for route in ROUTES:
                    response = client.post(route, headers=AUTH)
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.headers["retry-after"], "2")
                self.assertEqual(client.get("/ready").status_code, 200)
            for route in ROUTES:
                self.assertEqual(client.post(route, headers=AUTH).status_code, 415)

    def test_failed_ocr_probe_blocks_both_routes_without_exposing_details(self):
        with protected(api.OcrUnavailable("private detail")) as client:
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/ready").status_code, 503)
            for route in ROUTES:
                response = client.post(route, headers=AUTH)
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private detail", response.text)
