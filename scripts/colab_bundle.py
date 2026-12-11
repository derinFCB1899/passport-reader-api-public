"""Bundle the current source and the frozen synthetic fixtures for Colab."""

import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "datasets/manifest.json"
FIXTURE_MANIFEST_SHA256 = "8c9986fa79f691363a885e8272ab2d8e5591274712a85436e680d71368330814"
SOURCE = (
    "passport_reader/__init__.py", "passport_reader/api.py", "passport_reader/config.py",
    "passport_reader/engine.py", "passport_reader/ocr.py", "passport_reader/registry.py",
    "passport_reader/reliability.py", "passport_reader/schema.py", "passport_reader/td3.py",
    "passport_reader/vlm.py", "benchmarks/__init__.py", "benchmarks/evaluate.py",
    "benchmarks/metrics.py", "benchmarks/reporting.py", "scripts/fetch_model.py",
    "requirements.txt", "requirements-dev.txt", "requirements-vlm.txt", "requirements-report.txt",
)


def bundle(output):
    # The published v1 reports hash the original Windows CRLF manifest bytes.
    local_manifest = (ROOT / MANIFEST).read_bytes()
    manifest_bytes = local_manifest.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if hashlib.sha256(manifest_bytes).hexdigest() != FIXTURE_MANIFEST_SHA256:
        raise ValueError("Fixture manifest differs from the reviewed synthetic set")
    inputs = {MANIFEST: manifest_bytes}
    for name in SOURCE:
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Expected regular project file: {name}")
        data = path.read_bytes()
        if name.startswith("requirements"):
            for line in data.decode("utf-8").splitlines():
                if line and not line.startswith("#") and not (
                    line in {"-r requirements.txt", "-r requirements-dev.txt"}
                    or re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*==[a-zA-Z0-9.]+", line)
                ):
                    raise ValueError(f"Unpinned or external requirement in {name}: {line}")
        inputs[name] = data
    for case in json.loads(manifest_bytes)["cases"]:
        fixture = PurePosixPath(case["file"])
        if fixture.parent != PurePosixPath("samples") or fixture.suffix not in {".png", ".jpg"}:
            raise ValueError("Expected a generated image in datasets/samples")
        name = (PurePosixPath("datasets") / fixture).as_posix()
        path = ROOT / name
        data = path.read_bytes()
        if path.resolve() != path or hashlib.sha256(data).hexdigest() != case["sha256"]:
            raise ValueError(f"Synthetic fixture differs from the reviewed manifest: {name}")
        inputs[name] = data

    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Choose a new output path or use the existing bundle: {output}")
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
            for name, data in sorted(inputs.items()):
                archive.writestr(name, data)
        with ZipFile(temporary) as archive:
            if archive.testzip() is not None or set(archive.namelist()) != inputs.keys():
                raise ValueError("Generated bundle failed its integrity check")
        # A competing writer cannot replace an existing bundle.
        with output.open("xb") as destination:
            destination.write(temporary.read_bytes())
    finally:
        temporary.unlink(missing_ok=True)
    print(f"{output.resolve()}  ({len(inputs)} files)")
    print("SHA-256", hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("private/colab-source.zip"))
    bundle(parser.parse_args().output)
