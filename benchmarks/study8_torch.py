"""Local adapters for the pinned, checked upstream PyTorch modules."""
import hashlib
import importlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

# Model definitions only. Weight downloads, native extensions and package
# initializers are not executed. All code is pinned independently of the weights.
SOURCES = {
    "blocks.py": "969995bbf8b9787240f8df6c5b2e267a59d516dfbb8e28fe490679a8410ef9ac",
    "recognizer.py": "905fc76b9da9d838dc478b78fa7df2c9cfff18306b7123d9bc1d149149752913",
    "detector/aspp.py": "6dd2c47dcb9de56e204ddc3249ee66c55e6a75d40982e8a3c9e48d2f6d70dee0",
    "detector/regnet.py": "42d409f481c5931661bfe1ff1b014bd609f4233c72d15dfa9e5804f616e6781c",
    "detector/fots_detector.py": "b43055f9148d48e2148ed9454cde53dcc499dc25a029019cf203fdc5ac02df59",
    "modeling_naviocr.py": "7adac1cc17009f9f1b8e0c58284d7c0b9989a590f017b9e5964cc42270207922",
    "charset.txt": "ea89947d742839d79ce860477b4bdb110cf9d74bb2f424ae2cf46ced688bae21",
}


def checked(name):
    path = Path(".cache/study8/notes") / (Path(name).name + ".txt")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCES[name]:
        raise ValueError(f"Unverified source {name}")
    return raw


def definitions(tele=False):
    with TemporaryDirectory() as temp:
        for name in SOURCES:
            if name == "charset.txt" or tele != (name == "modeling_naviocr.py"):
                continue
            source = checked(name)
            if name == "detector/regnet.py":
                # Retain published channel counts, skip redundant ImageNet download.
                source = source.replace(b'_regnet("regnet_x_8gf", params, pretrained,',
                                        b'_regnet("regnet_x_8gf", params, False,')
            path = Path(temp) / name if tele else Path(temp) / "nemotron_ocr/inference/models" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source)
        sys.path.insert(0, temp)
        try:
            if tele:
                return importlib.import_module("modeling_naviocr").Qwen2_5_VLForConditionalGeneration
            from nemotron_ocr.inference.models.detector.fots_detector import FOTSDetector
            from nemotron_ocr.inference.models.recognizer import TransformerRecognizer
            return FOTSDetector, TransformerRecognizer
        finally:
            sys.path.remove(temp)


def nemotron(root):
    """English v2 neural weights with a custom fixed-region adapter, not native layout OCR."""
    import numpy as np
    import torch
    from torch.nn.functional import grid_sample
    from PIL import Image
    detector, recognizer = definitions()
    charset = json.loads(checked("charset.txt"))
    det = detector(backbone="regnet_x_8gf", scope=2048, verbose=False)
    rec = recognizer(nic=det.num_features[-1], num_tokens=len(charset)+3, max_width=32,
                     use_final_norm=True, norm_first=True, dim_feedforward=1024)
    for model, file in ((det, "detector.pth"), (rec, "recognizer.pth")):
        model.load_state_dict(torch.load(root / file, map_location="cpu", weights_only=True), strict=True)
        model.inference_mode = True
        model.eval().cuda()

    def decode(ids):
        result = []
        for t in ids:
            if t == 1:
                break
            if t:
                result.append("^" if t == 2 else charset[t - 3])
        return "".join(result)

    @torch.inference_mode()
    def read(lines):
        # TD3 is fixed-pitch. A 32-token recognizer cannot emit a whole 44-char line.
        # Use 4 equal windows per line without consulting text, boxes or confidences.
        inputs, grids = [], []
        for line in lines:
            h = 64
            w = round(line.width * h / line.height)
            arr = np.asarray(line.resize((w, h), Image.Resampling.BILINEAR))
            padded = np.full((128, 2048, 3), 255, dtype=np.uint8)
            padded[32:96, 32:32+w] = arr
            inputs.append(padded)
            margin = 0.32 / 1.64 * h
            for i in range(4):
                xs = 32 + margin + (i + (np.arange(32) + .5)/32) * (w - 2*margin) / 4
                ys = 32 + margin + (np.arange(8) + .5)/8 * (h - 2*margin)
                grids.append(np.stack(np.meshgrid(xs/1024-1, ys/64-1), -1))
        data = torch.tensor(np.stack(inputs), device="cuda").permute(0, 3, 1, 2).float() / 255
        features = det(data)[-1]
        grid = torch.tensor(np.stack(grids), device="cuda", dtype=torch.float32)
        rois = grid_sample(features.repeat_interleave(4, dim=0), grid, align_corners=True)
        predictions = rec(rois)[0].argmax(-1).cpu().tolist()
        return tuple("".join(decode(ids) for ids in predictions[i:i+4]) for i in (0, 4))
    return read


def teleocr(root):
    import torch
    from transformers import Qwen2_5_VLProcessor

    cls = definitions(tele=True)
    processor = Qwen2_5_VLProcessor.from_pretrained(root, local_files_only=True)
    processor.tokenizer.padding_side = "left"
    model = cls.from_pretrained(root, local_files_only=True, use_safetensors=True,
                                dtype=torch.bfloat16, attn_implementation="sdpa",
                                device_map={"": "cuda"}).eval()
    prompt = processor.apply_chat_template([{"role": "user", "content": [
        {"type": "image"}, {"type": "text", "text": "\nPlease output the text content from the image."}]}],
        tokenize=False, add_generation_prompt=True)

    @torch.inference_mode()
    def read(lines):
        batch = processor(text=[prompt]*len(lines), images=list(lines), return_tensors="pt", padding=True)
        batch = batch.to("cuda", dtype=torch.bfloat16)
        ids = model.generate(**batch, do_sample=False, num_beams=1, max_new_tokens=90)
        return tuple(s.strip() for s in processor.batch_decode(
            ids[:, batch.input_ids.shape[1]:], skip_special_tokens=True, clean_up_tokenization_spaces=False))
    return read


def load_reader(name, root):
    if name == "Nemotron-OCR-v2":
        return nemotron(root)
    if name == "TeleOCR":
        return teleocr(root)
    raise ValueError(name)
