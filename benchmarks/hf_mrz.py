"""Run pinned Hugging Face recognizers on the paired MIDV pilot, locally on CPU."""

import hashlib
import json
import math
from pathlib import Path
from urllib.request import urlopen

from .midv_data import prepare_midv
from .midv_run import MIDV_READERS, export_midv, run_midv


MODELS = {
    "PP-OCRv6-medium": (
        "PaddlePaddle/PP-OCRv6_medium_rec_onnx", "50c7eacafc52fa7bcf4194e8cd08e46f8558504b",
        {"inference.yml": "991b700facf5b50a7de193468207d5f4255b538dde0d312ae3b7c7a9b6873129",
         "inference.onnx": "9c09abf0957f7968c7586464b7397b84ad2387a0497a351af40e9acc71b673ba"}),
    "OcrDoc-run6": (
        "truonggiabao7/ocrdoc-models", "9b5346432fb84a447fdc4d780a7741126b446b0f",
        {"charset.txt": "5d801bf60472c4c1b184b6b6843aa2c754d8daf1429247e07658ee0bd79ab448",
         "recognition.onnx": "767305d37d06728fe9578ff8132595ce23f66139df5e2937fd4131bd1dc34f12"}),
}


def model_dir(name):
    repo, revision, files = MODELS[name]
    folder = Path(".cache/hf-mrz") / repo.split("/")[-1]
    folder.mkdir(parents=True, exist_ok=True)
    for filename, expected in files.items():
        path = folder / filename
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(f"https://huggingface.co/{repo}/resolve/{revision}/{filename}", timeout=120) as response:
                data = response.read(80_000_000)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {path}")
        if not path.exists():
            path.write_bytes(data)
    return folder


def decode_ctc(ids, alphabet, blank):
    """Collapse runs before removing blanks. Keep repeated MRZ fillers separated by a blank."""
    return "".join(alphabet[k] for i, k in enumerate(ids) if k != blank and (not i or ids[i-1] != k))


def make_reader(name, folder=None):
    import cv2
    import numpy as np
    import onnxruntime as ort
    import yaml

    folder = folder or model_dir(name)
    fixed = name == "OcrDoc-run6"
    if fixed:
        vocab = (folder / "charset.txt").read_text(encoding="utf8").splitlines()
        model = folder / "recognition.onnx"
    else:
        config = yaml.safe_load((folder / "inference.yml").read_text(encoding="utf8"))
        vocab = config["PostProcess"]["character_dict"]
        model = folder / "inference.onnx"
    alphabet = [""] + vocab + [" "]
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(model), sess_options=opts, providers=["CPUExecutionProvider"])
    if session.get_outputs()[0].shape[-1] != len(alphabet):
        raise ValueError("Unexpected CTC vocabulary size")

    def read(line):
        scaled = 48 * line.width / line.height
        width = 640 if fixed else max(320, int(scaled))
        content = min(width, math.ceil(scaled))
        bgr = cv2.cvtColor(np.asarray(line), cv2.COLOR_RGB2BGR)
        resized = cv2.resize(bgr, (content, 48)).astype(np.float32)
        tensor = np.zeros((1, 3, 48, width), dtype=np.float32)
        tensor[0, :, :, :content] = (resized.transpose(2, 0, 1) / 255 - .5) / .5
        ids = session.run(None, {"x": tensor})[0][0].argmax(axis=1)
        return decode_ctc(ids, alphabet, 0)

    return lambda lines: tuple(read(line) for line in lines)


def make_fastmrz(interpolation=None):
    """Additional reference from PyPI. No detector, parser or character repair."""
    from importlib.metadata import distribution

    import cv2
    import numpy as np

    path = Path(".cache/hf-mrz/fastmrz.onnx")
    if not path.exists():
        path = distribution("fastmrz").locate_file("fastmrz/model/mrz_rec.onnx")
    if hashlib.sha256(path.read_bytes()).hexdigest() != "a0eb0460d45d30bce02c79d1492c4528ba1b1f9ebcbbcc1f7ccfc3d6edef7318":
        raise ValueError("Expected FastMRZ 3.1.1 model")
    net = cv2.dnn.readNetFromONNX(str(path))
    charset = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ<"
    if interpolation is None:
        interpolation = cv2.INTER_AREA

    def normalize(line):
        gray = cv2.cvtColor(np.asarray(line), cv2.COLOR_RGB2GRAY)
        strip = cv2.resize(gray, (640, 32), interpolation=interpolation).astype(np.float32)
        low, high = np.percentile(strip, (2, 98))
        return np.clip((strip - low) / max(high - low, 1), 0, 1)

    def predict(lines):
        net.setInput(np.stack([normalize(line) for line in lines]).astype(np.float32)[:, None])
        batch = net.forward()[:, :, 0, :].argmax(axis=1)
        return tuple(decode_ctc(ids, charset, len(charset)) for ids in batch)

    return predict


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fastmrz", action="store_true", help="Include optional FastMRZ 3.1.1 reference")
    args = parser.parse_args()
    data = Path("private/midv2020")
    cases = prepare_midv(data, "pilot", photos=True)
    prior = {}
    for name in MIDV_READERS:
        path = data / "paired" / f"pilot-{name}.json"
        if path.exists():
            prior[name] = json.loads(path.read_text(encoding="utf8"))
    readers = {key: lambda key=key: make_reader(key) for key in MODELS}
    if args.fastmrz:
        readers["FastMRZ-3.1.1"] = make_fastmrz
    MIDV_READERS.update(readers)
    runs = run_midv(cases, list(readers), data / "hf-pilot", "pilot")
    target = Path("results/hf-mrz-pilot.csv")
    target.parent.mkdir(exist_ok=True)
    export_midv({**prior, **runs}, target)
