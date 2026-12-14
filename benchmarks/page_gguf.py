"""Local low-memory companion to Colab 05. Requires GGUF files and llama-server."""
import argparse
import base64
import hashlib
import io
import json
import secrets
import socket
import subprocess
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from .fullpage import INSTRUCTION, full_pages, page_summary, run_pages

WEIGHTS = {
    "Xiaomi": ("prithivMLmods/Xiaomi-OCR-0-GGUF", "7bbfa072e0f3d70ac722e26fbccef5b9f64b7121",
               "Xiaomi-OCR-0.Q4_K_M.gguf", "Xiaomi-OCR-0.mmproj-bf16.gguf"),
    "GLM": ("ggml-org/GLM-OCR-GGUF", "65a42de1148dbed2297e922b5dbc7d9b70c36578",
               "GLM-OCR-Q8_0.gguf", "mmproj-GLM-OCR-Q8_0.gguf"),
    "Nuqta": ("SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF", "4b464825e9cd34d0a03de04d9905136f8f3d0401",
               "nuqta-ocr-4b-Q4_K_M.gguf", "nuqta-ocr-4b-mmproj-f16.gguf"),
}

EXPECTED = {
    "Xiaomi": [(529297664, "1e497ff06b91a3d822c543066df3e9ef69c62c5423be09d739dfa1db55630d3a"),
               (207346624, "634d6bc95781ebf4a3f06570a59859fa5082d488db540fd474bc6b4061aec90e")],
    "GLM": [(950433408, "45bc244a6446aff850521dc41f18bc8d7105ad5f0c2c8c28af04e7cc4f4d50b1"),
            (484403648, "9c4b58e33e316ed142eb5dcb41abec3844d3e6e5dc361ffb782c3fa9d175141f")],
    "Nuqta": [(2899676000, "f404e54dbedd6984058b512c5401fa3288b3debf14f4213cd1bc2ce31e961e5e"),
              (672423072, "69499fb23498321a16c6467084e55cf9a294d69b49809c8b962df5db4ab11026")],
}


def verify_weights(name, wait):
    repo, _, *files = WEIGHTS[name]
    until = time.monotonic()+wait
    for file, (size, digest) in zip(files, EXPECTED[name], strict=True):
        path = Path(".cache/page-models") / repo.split("/")[-1] / file
        while not path.exists() or path.stat().st_size != size:
            if time.monotonic() >= until:
                raise FileNotFoundError(f"Missing or incomplete: {path}")
            time.sleep(5)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum mismatch: {path}")


@contextmanager
def server(name, device, exe, folder, *, weights=None, cache=Path(".cache/page-models"),
           instruction=INSTRUCTION, tokens=180):
    repo, _, model, vision = weights or WEIGHTS[name]
    root = cache / repo.split("/")[-1]
    key = secrets.token_hex(24)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    args = [str(exe), "-m", str(root/model), "--mmproj", str(root/vision),
            "--host", "127.0.0.1", "--port", str(port), "--offline", "--api-key", key,
            "--device", device, "-ngl", "99", "-c", "4096", "-np", "1",
            "--jinja", "--reasoning", "off", "--no-warmup", "--image-max-tokens", "2048"]
    if name == "Qianfan-OCR" and instruction == INSTRUCTION:
        args.extend(["--cache-ram", "0"])

    def predict(page):
        buf = io.BytesIO()
        page.save(buf, "PNG", compress_level=1)
        image = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        payload = dict(model="local", temperature=0, max_tokens=tokens, seed=42,
                       chat_template_kwargs={"enable_thinking":False},
                       messages=[dict(role="user", content=[
                           dict(type="image_url", image_url={"url":image}),
                           dict(type="text", text=instruction)])])
        req = urllib.request.Request(url+"/v1/chat/completions", json.dumps(payload).encode(), headers)
        try:
            with opener.open(req, timeout=300) as response:
                answer = json.load(response)["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as err:
            raise RuntimeError(err.read(350).decode("utf8", "replace")) from err
        return answer or ""

    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{name}.log").open("ab") as log:
        proc = subprocess.Popen(args, stdout=log, stderr=log,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            until = time.monotonic()+240
            while time.monotonic() < until:
                if proc.poll() is not None:
                    raise RuntimeError(f"llama-server failed to load. See {name}.log")
                try:
                    with opener.open(urllib.request.Request(url+"/health",headers=headers), timeout=3) as r:
                        if json.load(r).get("status") == "ok":
                            break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError("Model server startup timed out")
            yield predict
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", choices=WEIGHTS)
    parser.add_argument("--device", default="Vulkan1")
    parser.add_argument("--wait", type=int, default=0)
    parser.add_argument("--download", action="store_true", help="Fetch the pinned files with huggingface_hub")
    parser.add_argument("--exe", type=Path, default=Path(".cache/page-vulkan/llama-server.exe"))
    args = parser.parse_args()
    data = Path("private/midv2020")
    folder = data / "fullpage-gguf"
    print("Preparing paired pages", flush=True)
    cases = full_pages(data)
    for name in args.models:
        if args.download:
            from huggingface_hub import hf_hub_download
            repo, rev, *files = WEIGHTS[name]
            for file in files:
                hf_hub_download(repo, file, revision=rev,
                                local_dir=Path(".cache/page-models") / repo.split("/")[-1])
        verify_weights(name, args.wait)
        version = [*WEIGHTS[name], "llama.cpp b13267", args.device]
        print(f"Loading {name}", flush=True)
        with server(name, args.device, args.exe, folder) as reader:
            record = run_pages(cases, name, folder, reader, version)
        print(page_summary({name:record})[0], flush=True)
