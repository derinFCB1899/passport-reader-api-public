"""Verify all four local MIDV runs before publishing only aggregate results."""

import hashlib
import json
import tarfile
from pathlib import Path

from benchmarks.midv_data import midv_annotations, midv_archive, midv_reference, midv_split
from benchmarks.midv_run import MIDV_READERS, export_midv
from benchmarks.midv_scoring import MRZ_FIELDS, score_mrz


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "private" / "midv2020"
OUTPUT = ROOT / "results"
VIEWS = {"template": "Temiz", "photo": "Telefon"}
CONDITIONS = {"perspective": "Perspektif", "outdoors": "Açık hava", "table": "Masa",
              "glare": "Parlama", "low_light": "Az ışık"}


def verified_runs():
    with tarfile.open(midv_archive(DATA, "templates"), "r:") as tar:
        meta = midv_annotations(tar)
    keys = midv_split(meta)["pilot"]
    inputs = [(key, view) for key in keys for view in VIEWS]
    runs = {}
    for model in MIDV_READERS:
        path = DATA / "paired" / f"pilot-{model}.json"
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["split"] != "pilot" or [(r["key"], r["view"]) for r in run["rows"]] != inputs:
            raise ValueError(f"Not the full paired pilot: {model}")
        for row in run["rows"]:
            reference = midv_reference(meta[row["key"]])
            observed = ["".join(line.split()) for line in row["raw"]]
            row["upper_exact"] = reference[0] == observed[0]
            row["lower_exact"] = reference[1] == observed[1]
            row["upper_padding_only"] = (not row["upper_exact"] and
                                         reference[0].rstrip("<") == observed[0].rstrip("<"))
            digest = hashlib.sha256("".join(reference).encode()).hexdigest()
            scores = score_mrz(reference, row["raw"])
            if digest != row["reference_sha256"] or any(row[k] != v for k, v in scores.items()):
                raise ValueError(f"Inconsistent results: {model}, {row['key']}")
        runs[model] = run
    return runs


def _pct(value):
    return "—" if value is None else f"%{value:.2f}".replace(".", ",")


def _counts(rows):
    return [sum(r["actual"][key] == r["expected"][key] and r["expected"][key] is not None
                for r in rows) for key in MRZ_FIELDS]


def report(runs, table):
    lines = [
        "# MIDV-2020 · Dört okuyucunun pilot karşılaştırması",
        "",
        "Azerbaycan, Yunanistan, Letonya ve Sırbistan'dan beşer kurgusal pasaport kullandık. "
        "20 kimliğin her birinde temiz bir sayfa ve bir telefon fotoğrafı var. "
        "Her grupta 140 referans alanı ve 1.760 MRZ karakteri bulunuyor. "
        "İki çekim aynı kimliğe ait olduğu için 40 bağımsız belge saymıyoruz.",
        "",
        "## Doğru dönen alanlar ve karakter hataları",
        "",
        "| Girdi | Model | Doğru / 140 | Yanlış | Boş | Recall | Precision | CER ↓ | Tam MRZ | Medyan ms |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for view, label in VIEWS.items():
        for r in sorted((r for r in table if r["view"] == view), key=lambda r: -r["correct"]):
            lines.append(f"| {label} | {r['model']} | {r['correct']} | {r['wrong']} | {r['missed']} | "
                         f"{_pct(r['recall_pct'])} | {_pct(r['precision_pct'])} | {_pct(r['cer_pct'])} | "
                         f"{round(r['exact_pct'] * r['n'] / 100)}/{r['n']} | {r['median_ms']:.0f} |")
    lines.extend([
        "",
        "Recall, referans alanların ne kadarını doğru çıkarabildiğimizi gösterir. "
        "Precision, boş olmayan yanıtların doğru olan kısmıdır. "
        "CER, her satırdaki ekleme, silme ve değiştirmelerin toplamının referans karakter sayısına oranıdır. "
        "Boşlukları çıkardık. Dolgu karakterlerini ve harf büyüklüğünü koruduk. "
        "Tam MRZ için iki satır da birebir eşleşmelidir.",
        "",
        "## Alan başına doğru sayısı",
        "",
        "Her hücre en fazla 20 olabilir. Bu tabloya OCR ve ortak alan kontrolleri birlikte etki eder.",
        "",
        "| Girdi | Model | Ad | Soyad | Pasaport no. | Uyruk | Doğum | Cinsiyet | Bitiş |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for view, label in VIEWS.items():
        for model, run in runs.items():
            counts = _counts([r for r in run["rows"] if r["view"] == view])
            lines.append(f"| {label} | {model} | " + " | ".join(map(str, counts)) + " |")
    lines.extend([
        "",
        "## Çekim koşuluna göre doğru alan sayısı",
        "",
        "Her koşulda yalnız dört telefon fotoğrafı ve 28 alan var. "
        "Koşullar arasındaki farkların bir bölümü kimlik ve kamera farklılıklarından kaynaklanabilir.",
        "",
        "| Model | " + " | ".join(CONDITIONS.values()) + " |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for model, run in runs.items():
        counts = [sum(_counts([r for r in run["rows"] if r["condition"] == c])) for c in CONDITIONS]
        lines.append(f"| {model} | " + " | ".join(map(str, counts)) + " |")
    lines.extend([
        "",
        "## Telefon fotoğrafında hangi satır sorunlu?",
        "",
        "İlk satır adları taşır. Alt satırda numara, uyruk, doğum tarihi, cinsiyet ve bitiş tarihi bulunur. "
        "Son sütun, ilk satırın yalnız sondaki `<` sayısı yüzünden eşleşmediği örnekleri sayar. "
        "Bu kayıtları puanlamada düzeltmedik.",
        "",
        "| Model | İlk satır tam / 20 | Alt satır tam / 20 | Yalnız son dolgu sayısı farklı |",
        "| --- | ---: | ---: | ---: |",
    ])
    for model, run in runs.items():
        photos = [r for r in run["rows"] if r["view"] == "photo"]
        counts = [sum(row[k] for row in photos) for k in ("upper_exact", "lower_exact", "upper_padding_only")]
        lines.append(f"| {model} | " + " | ".join(map(str, counts)) + " |")
    lines.extend([
        "",
        "Sonraki doğrulamada ilk ve ikinci satırı ayrı puanlayın. Adların boş kalma nedenini "
        "ham metin ve ayrıştırıcı üzerinden inceleyin. Aynı belgede satır başına farklı okuyucu "
        "kullanmak denenebilir. Böyle bir yöntemi bu pilotta ölçmedik.",
    ])
    lines.extend([
        "",
        "## Ölçümün sınırları",
        "",
        "- Şablon etiketleriyle MRZ satırlarını kestik. Telefon fotoğraflarında önce EXIF yönünü, "
        "ardından verilen köşe konumlarıyla perspektifi düzelttik. Okuyuculara yalnız iki satırın "
        "görüntüleri gitti. Modeller arasında aynı piksel ve referans özetlerini doğruladık.",
        "- Puanlar otomatik MRZ bulmayı, VIZ kontrolünü veya API'nin uçtan uca başarısını kapsamıyor. "
        "Tarihler YYMMDD, adlar MRZ biçiminde. Numarayı ve tarihleri ayrı kontrol basamaklarıyla sınadık. "
        "Ortak ayrıştırıcı bazı karakter hatalarında alanları boş bırakır. Özellikle ilk satır hizası "
        "ve alt satırdaki kontroller adların döndürülmesini etkiler.",
        "- Parlamayla kapanan metinler dahil tüm etiketli alanlar paydada. "
        "Gizli bilgiyi tahmin etme riskini ölçmek için ayrıca maskeli kontrol örnekleri gerekir.",
        "- Yerel Windows ölçümleri. Tesseract 5.4.0 (İngilizce, PSM 7), EasyOCR 1.7.2 "
        "(İngilizce) ve PP-OCRv4 (RapidOCR ONNX 1.4.4) CPU kullandı. "
        "Qwen3-VL-2B-Instruct, FP16 ile RTX 4060 Laptop GPU kullandı. "
        "Medyan süre bir ısınmadan sonra iki satırı kapsar. Tesseract için iki işlem başlatma süresi dahildir. "
        "Model yükleme ve görüntü hazırlama hariçtir. Süreler Colab donanımında değişebilir.",
        "- Model seçimi için 80 doğrulama belgesi, son değerlendirme için 298 belge ayrıldı. "
        "Bu raporda yalnızca pilot var.",
        "",
        "[Colab defteri](../notebooks/04_midv2020_colab.ipynb) · [Özet CSV](midv-pilot.csv) · "
        "[Veri seçimi](../docs/PASSPORT_DATASETS.md) · "
        "[Bulatov ve ark., MIDV-2020](https://doi.org/10.18287/2412-6179-CO-1006) · "
        "[Zenodo](https://zenodo.org/records/18786808) · [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/) · "
        "[Generated Photos](https://generated.photos/)",
    ])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    runs = verified_runs()
    table = export_midv(runs, OUTPUT / "midv-pilot.csv")
    (OUTPUT / "midv-pilot.md").write_text(report(runs, table), encoding="utf-8")
