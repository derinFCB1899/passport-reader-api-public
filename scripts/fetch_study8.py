"""Download ONE pinned model and verify all artifacts. Never evaluates downloaded code."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from urllib.request import Request, urlopen

from benchmarks.study8 import JOBS, CACHE
from benchmarks.study8_torch import SOURCES


def stage(repo, rev, files):
    info = f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
    with urlopen(info, timeout=30) as stream:
        meta = json.load(stream)
    if meta["sha"] != rev:
        raise ValueError("Model revision mismatch")
    entries = {r["rfilename"]: r for r in meta["siblings"]}
    for file in files:
        entry = entries[file]
        path = CACHE / repo.split("/")[-1] / Path(file).name
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix+".part")
        if not path.exists():
            offset = temp.stat().st_size if temp.exists() else 0
            if shutil.disk_usage(path.parent).free < entry["size"] - offset + 2_100_000_000:
                raise OSError("Insufficient disk space")
            if offset < entry["size"]:
                headers = {"Range": f"bytes={offset}-"} if offset else {}
                req = Request(f"https://huggingface.co/{repo}/resolve/{rev}/{file}", headers=headers)
                with urlopen(req, timeout=120) as response:
                    with temp.open("ab" if offset and response.status == 206 else "wb") as dst:
                        shutil.copyfileobj(response, dst, 1024*1024)
        data = path if path.exists() else temp
        size = data.stat().st_size
        if size != entry["size"]:
            raise ValueError(f"Incomplete file {data}")
        if "lfs" in entry:
            with data.open("rb") as stream:
                ok = hashlib.file_digest(stream, "sha256").hexdigest() == entry["lfs"]["sha256"]
        else:
            ok = hashlib.sha1(f"blob {size}\0".encode()+data.read_bytes()).hexdigest() == entry["blobId"]
        if not ok:
            raise ValueError(f"Corrupt file {data}")
        if path != data:
            temp.replace(path)
        print("Verified", file)


def definitions(name, repo, rev):
    if name not in ("TeleOCR", "Nemotron-OCR-v2"):
        return
    for file, digest in SOURCES.items():
        if (name == "TeleOCR") != (file == "modeling_naviocr.py"):
            continue
        src = file if name == "TeleOCR" else ("v2_english/charset.txt" if file == "charset.txt"
                   else "nemotron-ocr/src/nemotron_ocr/inference/models/"+file)
        path = CACHE / "notes" / (Path(file).name+".txt")
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(f"https://huggingface.co/{repo}/raw/{rev}/{src}", timeout=30) as stream:
            data = stream.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Upstream source mismatch in {file}")
        path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=JOBS)
    name = parser.parse_args().name
    repo, rev, files = JOBS[name]
    definitions(name, repo, rev)
    stage(repo, rev, files)
