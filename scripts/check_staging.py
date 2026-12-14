"""Check the local worker or a designated Render demo with specimen controls only."""
import json
import os
import re
from pathlib import Path

import httpx


def require(condition, check):
    if not condition:
        raise SystemExit(f"Failed staging check: {check}")


def target():
    url = os.getenv("PASSPORT_DEMO_URL", "http://127.0.0.1:8000").rstrip("/")
    if not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}|https://[a-z0-9-]+\.onrender\.com", url):
        raise SystemExit("Expected an explicit HTTPS Render host or local loopback address")
    return url


def main():
    key = os.environ.get("PASSPORT_API_KEY")
    if not key:
        raise SystemExit("Inject PASSPORT_API_KEY into the client environment")
    with httpx.Client(base_url=target(), trust_env=False, timeout=120, follow_redirects=False) as client:
        for path in ("/health", "/ready"):
            require(client.get(path).status_code == 200, path)
        for path in ("/docs", "/redoc", "/openapi.json"):
            require(client.get(path).status_code == 404, path)
        for path in ("/extract", "/v1/passports/extract"):
            require(client.post(path).status_code == 401, "unauthenticated upload")
        require(client.get("/models").status_code == 401, "model catalog")
        require(client.get("/models", headers={"Authorization":"Bearer invalid"}).status_code == 401,
                "incorrect credentials")
        client.headers["Authorization"] = "Bearer " + key
        require(client.get("/models").status_code == 200, "authenticated catalog")
        specimen = Path("evaluation/holdout/samples/fin.png").read_bytes()
        result = client.post("/v1/passports/extract", content=specimen, headers={"Content-Type": "image/png"})
        require(result.status_code == 200 and result.headers.get("cache-control") == "no-store", "raw upload")
        labels = json.loads(Path("evaluation/holdout/labels.json").read_bytes())
        require(result.json() == labels["profiles"]["fi"], "seven specimen fields")
        masked = Path("evaluation/samples/kaya-names-hidden.png").read_bytes()
        response = client.post("/v1/passports/extract", content=masked, headers={"Content-Type":"image/png"})
        require(response.status_code == 200 and all(response.json()[k] is None for k in
                ("given_names", "surname")), "masked names must remain null")
        print("Visible fields returned on masked example:", sum(x is not None for x in response.json().values()))
        require(client.post("/v1/passports/extract", content=b"invalid",
                            headers={"Content-Type":"image/jpeg"}).status_code == 422, "invalid JPEG")
        control = Path("datasets/samples/test-b-conflict.png").read_bytes()
        result = client.post("/extract", files={"file": ("control.png", control, "image/png")})
        require(result.status_code == 200 and result.headers.get("cache-control") == "no-store", "multipart")
        payload = result.json()
        require(payload["data"]["passport_number"] is None and
                payload["validation"]["fields"]["passport_number"]["state"] == "conflicting",
                "contradictory passport number")
    print("Staging checks passed")


if __name__ == "__main__":
    main()
