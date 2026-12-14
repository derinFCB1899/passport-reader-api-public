"""Paired MIDV full-page benchmark. No coordinates or labels go to a reader."""

import csv
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path
from statistics import median
from time import perf_counter

from PIL import Image, ImageOps

if __package__:
    from .midv_data import (midv_annotations, midv_archive, midv_image, midv_photo_subset, midv_regions,
                            midv_reference, midv_split, photo_condition)
    from .midv_scoring import MRZ_FIELDS, score_mrz


PAGE_MODELS = {
    "Xiaomi": ("xiaomi-research/Xiaomi-OCR-0", "bbd8cf8d21f256b3644b44cb860f3a7cecb93c30"),
    "GLM": ("zai-org/GLM-OCR", "2e85a62840ccac27daa451df36c736c4636b8628"),
    "Nuqta": ("SalahALHaismawi/Nuqta-Arabic-OCR-4B", "fc8aea831e4280bbe6bd34418ad7d4bcd321e516"),
}
SCHEMA = json.dumps(dict.fromkeys(MRZ_FIELDS, ""))
INSTRUCTION = (
    "Extract key information in the image. Read this passport. Use only visible text. "
    "Return just one JSON object using exactly the keys below. "
    "If unreadable, missing, uncertain or conflicting, use JSON null. Never guess. "
    "Use Latin names as printed in the MRZ with spaces between words, nationality as "
    "the 3-letter MRZ code, sex as M or F and dates as YYMMDD. JSON schema:\n" + SCHEMA
)
LIMIT = 1440


def full_pages(folder):
    """Use original photographs including background. Never rectify with test labels."""
    folder = Path(folder)
    with tarfile.open(midv_archive(folder, "templates"), "r:") as tar:
        meta = midv_annotations(tar)
        selected = midv_split(meta)["pilot"]
        try:
            _, photos = midv_photo_subset(folder, tar, selected)
        except (OSError, ValueError) as exc:
            print(f"Seçili fotoğraflar alınamadı ({exc}). Doğrulanmış tam arşiv kullanılacak (4 GB).")
            with tarfile.open(midv_archive(folder,"photo"), "r:") as camera:
                photos = {key:camera.extractfile("images/"+key+".jpg").read() for key in selected}
        cases = []
        for key in selected:
            ref = midv_reference(meta[key])
            expected = score_mrz(ref, ref)["expected"]
            if None in expected.values():
                raise ValueError(f"Incomplete reference: {key}")
            for view in ("template", "photo"):
                if view == "template":
                    page = midv_image(tar, key)
                else:
                    with Image.open(io.BytesIO(photos[key])) as photo:
                        page = ImageOps.exif_transpose(photo).convert("RGB")
                page.thumbnail((LIMIT, LIMIT), Image.Resampling.LANCZOS)
                digest = hashlib.sha256(str(page.size).encode() + page.tobytes()).hexdigest()
                cases.append(dict(key=key, view=view, page=page, expected=expected, pixels=digest,
                                  condition=photo_condition(key.split("/")[1]) if view == "photo" else "clean"))
    return cases


def _unique_object(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate key")
    return dict(pairs)


def page_object(raw):
    """Accept one JSON object only. Do not repair or reinterpret broken syntax."""
    raw = raw.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.S | re.I)
    try:
        result = json.loads(fenced[1] if fenced else raw, object_pairs_hook=_unique_object)
    except ValueError:
        return None
    return result if isinstance(result, dict) else None


def read_json(raw):
    """An invalid reply is tracked separately and earns no correct fields."""
    result = page_object(raw)
    if (result is None or set(result) != set(MRZ_FIELDS)
            or any(v is not None and not isinstance(v, str) for v in result.values())):
        return None
    return result


def schema_diagnostic(raw, expected):
    """Secondary count for exact keys inside rejected objects. No aliases or repairs."""
    obj = page_object(raw)
    if obj is None or read_json(raw) is not None:
        return 0
    return sum(isinstance(obj.get(k), str) and canonical(k,obj[k]) == canonical(k,expected[k])
               for k in MRZ_FIELDS)


def canonical(key, value):
    if value is None or not value.strip():
        return None
    value = value.strip().upper()
    if key in ("given_names", "surname"):
        return " ".join(value.split())
    if key in ("birth_date", "expiry_date") and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return value[2:].replace("-", "")
    return value


def field_scores(raw, expected):
    obj = read_json(raw)
    if obj is None:
        return dict.fromkeys(MRZ_FIELDS, "invalid")
    scores = {}
    for k in MRZ_FIELDS:
        actual = canonical(k, obj[k])
        scores[k] = "empty" if actual is None else "correct" if actual == canonical(k, expected[k]) else "wrong"
    return scores


def page_reader(name, local=None):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor

    if not torch.cuda.is_available():
        raise RuntimeError("GPU gerekli. Colab'da T4 veya daha büyük bir GPU seç.")
    repo, rev = PAGE_MODELS[name]
    kwargs = dict(local_files_only=True) if local else dict(revision=rev)
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    processor = AutoProcessor.from_pretrained(local or repo, trust_remote_code=False, **kwargs)
    model = AutoModelForImageTextToText.from_pretrained(
        local or repo, trust_remote_code=False, use_safetensors=True, dtype=dtype,
        device_map={"": "cuda"}, attn_implementation="sdpa", **kwargs).eval()

    @torch.inference_mode()
    def predict(page):
        chat = [{"role": "user", "content": [
            {"type": "image", "image": page}, {"type": "text", "text": INSTRUCTION}]}]
        inputs = processor.apply_chat_template(chat, add_generation_prompt=True, tokenize=True,
                                               return_dict=True, return_tensors="pt",
                                               enable_thinking=False).to("cuda", dtype=dtype)
        outputs = model.generate(**inputs, do_sample=False, num_beams=1, max_new_tokens=180)
        return processor.batch_decode(outputs[:, inputs.input_ids.shape[1]:], skip_special_tokens=True,
                                      clean_up_tokenization_spaces=False)[0]
    return predict


def run_pages(cases, name, output, reader, version):
    """Resume only an identical run. A runtime failure stops execution without inventing a null."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"{name}.json"
    config = dict(name=name, version=version, prompt=INSTRUCTION, limit=LIMIT,
                  inputs=[{k:v for k,v in c.items() if k != "page"} for c in cases])
    record = json.loads(path.read_text(encoding="utf8")) if path.exists() else dict(config=config, rows=[])
    if record["config"] != config or len(record["rows"]) > len(cases):
        raise ValueError("Incompatible checkpoint. Choose a fresh output directory.")
    rows = record["rows"]
    for i in range(len(rows), len(cases)):
        c = cases[i]
        start = perf_counter()
        raw = reader(c["page"])
        rows.append(dict(raw=raw, seconds=perf_counter()-start))
        tmp = path.with_suffix(".part")
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8")
        tmp.replace(path)
        if i == 0 or (i+1) % 5 == 0:
            print(f"{name} {i+1}/{len(cases)} | {rows[-1]['seconds']:.1f} s", flush=True)
    return record


def page_summary(runs):
    table, fields = [], []
    baseline = None
    for name, record in runs.items():
        config = record["config"]
        inputs = config["inputs"]
        if (config["name"] != name or not inputs or len(inputs) != len(record["rows"])
                or len({(r["key"],r["view"]) for r in inputs}) != len(inputs)
                or config["prompt"] != INSTRUCTION or (baseline is not None and baseline != inputs)):
            raise ValueError("Incomplete or inconsistent inputs")
        baseline = inputs
        for view in ("template", "photo"):
            group = [(field_scores(row["raw"], c["expected"]), row["seconds"])
                     for c,row in zip(inputs,record["rows"]) if c["view"] == view]
            if not group:
                raise ValueError("Missing view")
            labels = [v for scores,_ in group for v in scores.values()]
            n = len(group)
            counts = {k: labels.count(k) for k in ("correct", "wrong", "empty", "invalid")}
            rejected_correct = sum(schema_diagnostic(row["raw"], c["expected"])
                                   for c,row in zip(inputs,record["rows"]) if c["view"] == view)
            full = sum(all(v == "correct" for v in scores.values()) for scores,_ in group)
            table.append(dict(model=name, view=view, n=n, **counts, total=len(labels),
                              correct_pct=round(100*counts["correct"]/len(labels),2),
                              all_seven=full, invalid_responses=counts["invalid"]//7,
                              correct_in_rejected=rejected_correct,
                              median_s=round(median(t for _,t in group),3)))
            for k in MRZ_FIELDS:
                fields.append(dict(model=name, view=view, field=k,
                                   **{label:sum(s[k]==label for s,_ in group) for label in counts}))
    return table, fields


def export_pages(runs, output):
    output = Path(output)
    output.mkdir(exist_ok=True, parents=True)
    tables = page_summary(runs)
    for filename, rows in zip(("fullpage.csv", "fullpage-fields.csv"), tables):
        with (output / filename).open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    return tables


VISUAL_KEYS = {
    "given_names": ("name", "name_eng"), "surname": ("surname", "surname_eng"),
    "passport_number": ("number",), "nationality": ("nationality", "nationality/nationality_eng"),
    "birth_date": ("birth_date",), "sex": ("gender",), "expiry_date": ("expiry_date",),
}


def visible_form(value):
    return re.sub(r"\s*/\s*", "/", " ".join(value.upper().split()))


def visual_diagnostic(runs, data, output):
    """Post-hoc audit only. Keep the primary score independent of VIZ annotations."""
    page_summary(runs)
    with tarfile.open(midv_archive(data, "templates"), "r:") as tar:
        meta = midv_annotations(tar)
    table = []
    for model, run in runs.items():
        for view in ("template", "photo"):
            strict = extra = viz = total = 0
            for c,row in zip(run["config"]["inputs"],run["rows"],strict=True):
                if c["view"] != view:
                    continue
                fields = midv_regions(meta[c["key"]])
                obj = page_object(row["raw"]) or {}
                expected = c["expected"]
                scores = field_scores(row["raw"],expected)
                for k,keys in VISUAL_KEYS.items():
                    total += 1
                    value = obj.get(k)
                    if not isinstance(value,str) or not value.strip():
                        continue
                    if scores[k] == "correct":
                        strict += 1
                    elif canonical(k,value) == canonical(k,expected[k]):
                        extra += 1
                    else:
                        labels = [fields[key]["region_attributes"].get("value") for key in keys if key in fields]
                        if any(visible_form(value) == visible_form(v) for v in labels if isinstance(v,str)):
                            viz += 1
            table.append(dict(model=model,view=view,strict=strict,correct_in_rejected=extra,
                              viz_only=viz,matched=strict+extra+viz,total=total,
                              matched_pct=round(100*(strict+extra+viz)/total,2)))
    with (Path(output)/"fullpage-visual-audit.csv").open("w",newline="",encoding="utf8") as f:
        writer=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    return table
