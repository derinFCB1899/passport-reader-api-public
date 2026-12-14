"""Local paired MIDV-2020 follow-up. All inference is offline. See docs/STUDY8.md."""
import argparse
from pathlib import Path

CACHE = Path(".cache/study8")
DATA = Path("private/midv2020")
OUT = DATA / "study8"
JOBS = {
    "PP-OCRv6-small": ("PaddlePaddle/PP-OCRv6_small_rec_onnx",
        "b8f84f0b80c529de40b4fbb3544b84fa7233a513",
        ["inference.yml", "inference.onnx"]),
    "TrOCR": ("onnx-community/trocr-base-printed-ONNX",
        "7658e0ecf5b564a119a00f4233eabc999b5e07d1",
        ["config.json", "tokenizer.json", "onnx/encoder_model_uint8.onnx", "onnx/decoder_model_merged_int8.onnx"]),
    "Nuqta-0.8B": ("SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF",
        "65f1372ac46f891145b453606af0659fd87e5913",
        ["nuqta-ocr-0.8b-Q4_K_M.gguf", "nuqta-ocr-0.8b-mmproj-f16.gguf"]),
    "PaddleOCR-VL-1.8": ("PaddlePaddle/PaddleOCR-VL-1.8-GGUF",
        "160d75aebaf1c56c6bd3b8b195e14d2a2b9b52a2",
        ["PaddleOCR-VL-1.8-GGUF.gguf", "PaddleOCR-VL-1.8-GGUF-mmproj.gguf"]),
    "DeepSeek-OCR-2": ("sabafallah/DeepSeek-OCR-2-GGUF",
        "d08e5af400c64fa8a9b89b04ba373b600b02e05d",
        ["deepseek-ocr-2-Q4_K_M.gguf", "mmproj-deepseek-ocr-2-q8_0.gguf"]),
    "Qianfan-OCR": ("Abiray/Qianfan-OCR-GGUF",
        "f5b4a9a09ce925074ac9834d33a7ecb5cd01d548",
        ["qianfan-ocr-4b-Q4_K_M.gguf", "qianfan-ocr-mmproj.gguf"]),
    "Nemotron-OCR-v2": ("nvidia/nemotron-ocr-v2",
        "0e83e83f17943524b90afa6c0fd82ac2bc1a40ca",
        ["v2_english/recognizer.pth", "v2_english/detector.pth"]),
    "TeleOCR": ("XingChen-AGI/TeleOCR",
        "a32e21d4f766317a6f42f341be57d374362bf843",
        ["added_tokens.json", "chat_template.jinja", "config.json", "generation_config.json", "merges.txt", "preprocessor_config.json", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.json", "model.safetensors"]),
}
PAGE = ("Nuqta-0.8B", "Qianfan-OCR")
PROMPTS = {"PaddleOCR-VL-1.8": "OCR:", "DeepSeek-OCR-2": "Free OCR.",
           "Nuqta-0.8B": "OCR:", "Qianfan-OCR": "OCR:"}


def trocr(root):
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
    from tokenizers import Tokenizer

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    opts.inter_op_num_threads = 1
    opts.log_severity_level = 3

    def session(file):
        return ort.InferenceSession(str(root / file), opts, providers=["CPUExecutionProvider"])

    enc = session("encoder_model_uint8.onnx")
    dec = session("decoder_model_merged_int8.onnx")
    tok = Tokenizer.from_file(str(root / "tokenizer.json"))
    cache_keys = [x.name for x in dec.get_inputs() if x.name.startswith("past_key_values.")]
    outputs = [x.name for x in dec.get_outputs() if x.name.startswith("present.")]
    assert [x.replace("present.", "past_key_values.") for x in outputs] == cache_keys

    def read(image):
        image = image.convert("RGB").resize((384, 384), Image.Resampling.BILINEAR)
        a = (np.asarray(image, dtype=np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        features = enc.run(None, {enc.get_inputs()[0].name: a})[0]
        cache = {k: np.empty((1, 16, 0, 64), np.float32) for k in cache_keys}
        token, ids = 2, []
        for step in range(80):
            logits, *present = dec.run(None, dict(cache, input_ids=np.array([[token]], np.int64),
                encoder_hidden_states=features, use_cache_branch=np.array([step > 0])))
            token = int(logits[0, -1].argmax())
            if token == 2:
                break
            ids.append(token)
            for k, tensor in zip(cache_keys, present, strict=True):
                if not step or ".decoder." in k:
                    cache[k] = tensor
        return tok.decode(ids, skip_special_tokens=True).strip()

    return lambda lines: tuple(read(im) for im in lines)


def run(name, device="Vulkan1", page=False):
    from .page_gguf import server
    from .fullpage import full_pages, run_pages, page_summary
    from .midv_data import prepare_midv
    from .midv_run import MIDV_READERS, run_midv
    from .hf_mrz import make_reader

    repo, rev, files = JOBS[name]
    root = CACHE / repo.split("/")[-1]
    args = (name, device, Path(".cache/page-vulkan/llama-server.exe"), OUT)
    weights = [repo, rev, *files]
    if page:
        if name not in PAGE:
            raise ValueError("No JSON experiment for this reader")
        cases = full_pages(DATA)
        with server(*args, weights=weights, cache=CACHE) as reader:
            result = run_pages(cases, name, OUT, reader, weights + ["llama.cpp b13267", device])
        print(page_summary({name: result})[0])
        return

    cases = prepare_midv(DATA, "pilot", photos=True)

    def measure(reader):
        MIDV_READERS[name] = lambda: reader
        return run_midv(cases, [name], OUT, "pilot")

    if name in PROMPTS:
        with server(*args, weights=weights, cache=CACHE, instruction=PROMPTS[name], tokens=90) as read:
            return measure(lambda lines: tuple(read(im).strip() for im in lines))
    if name == "PP-OCRv6-small":
        return measure(make_reader(name, folder=root))
    if name == "TrOCR":
        return measure(trocr(root))
    from .study8_torch import load_reader
    return measure(load_reader(name, root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=JOBS)
    parser.add_argument("--device", default="Vulkan1")
    parser.add_argument("--page", action="store_true")
    args = parser.parse_args()
    run(args.model, args.device, args.page)
