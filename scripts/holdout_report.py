"""Make a Turkish report from aggregate results. No OCR and no input photographs required."""
import json
from pathlib import Path

import numpy as np

ROOT = Path("results/holdout298")
RAW, MULTI = "/v1/passports/extract", "/extract"
COUNTRIES = {"aze": "Azerbaycan", "grc": "Yunanistan", "lva": "Letonya", "srb": "Sırbistan"}
CONDITIONS = {"perspective": "Perspektif", "glare": "Yansıma", "low_light": "Düşük ışık",
              "text": "Yazılı zemin", "cloth": "Kumaş", "keyboard": "Klavye",
              "outdoors": "Dış mekân", "table": "Masa"}
FIELDS = {"given_names": "Ad", "surname": "Soyad", "passport_number": "Pasaport numarası",
          "nationality": "Uyruk", "birth_date": "Doğum tarihi", "sex": "Cinsiyet",
          "expiry_date": "Son geçerlilik tarihi"}


def fmt(number):
    return f"{number:.2f}".replace(".", ",")


def pct(n, d):
    return "%" + fmt(100 * n / d) if d else "—"


def seconds(ms):
    return fmt(ms / 1000)


def validate(run, previous):
    if run["n"] != 298 or previous["n"] != 80:
        raise ValueError("Unexpected split sizes")
    for key in ("model_id", "limits", "transport", "python", "packages", "cpu", "os"):
        if run[key] != previous[key]:
            raise ValueError(f"Different environment: {key}")
    for route in (RAW, MULTI):
        result = run[route]
        n_ok = result["http"].get("200", 0)
        if sum(result["http"].values()) != 298 or set(result["fields"]) != set(FIELDS):
            raise ValueError("Incomplete responses")
        for row in result["fields"].values():
            if sum(row.values()) != n_ok:
                raise ValueError("Missing field scores")
        for group, labels in [("country", COUNTRIES), ("condition", CONDITIONS)]:
            if set(result[group]) != set(labels) or sum(r["n"] for r in result[group].values()) != 298:
                raise ValueError("Incomplete groups")
            for k, total in result["totals"].items():
                if (sum(r[k] for r in result["fields"].values()) != total or
                        sum(r["totals"][k] for r in result[group].values()) != total):
                    raise ValueError("Score totals differ")


def histogram(rows):
    """Counts by country and number of correct fields (0..7), including HTTP failures."""
    counts = {c: [0] * 8 for c in COUNTRIES}
    for row in rows:
        n = sum(v == "correct" for v in row["codes"].values())
        counts[row["country"]][n] += 1
    return counts


def bootstrap(counts, result):
    rng = np.random.default_rng(20261215)
    draws = np.zeros((10000, 8), dtype=int)
    for country in COUNTRIES:
        freq = np.asarray(counts[country])
        group = result["country"][country]
        if (freq.sum() != group["n"] or freq @ np.arange(8) != group["totals"]["correct"]
                or freq[7] != group["documents"]["complete"]):
            raise ValueError("Inconsistent histogram")
        draws += rng.multinomial(group["n"], freq / group["n"], len(draws))
    return np.percentile(draws @ np.arange(8) * 100 / (7 * result["n"]), [2.5, 97.5])


def table(columns, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in
                     [columns, ["---"] + ["---:"] * (len(columns) - 1), *rows])


def score_row(name, row, n):
    t, d = row["totals"], row["documents"]
    return [name, n, t["correct"], t["wrong"], t["empty"], pct(t["correct"], 7 * n),
            d["complete"], d["all_empty"], seconds(row["median_ms"]), seconds(row["p95_ms"])]


def render(run, previous, counts):
    validate(run, previous)
    r, v = run[RAW], previous[RAW]
    t, d = r["totals"], r["documents"]
    lo, hi = bootstrap(counts, r)
    diff = 100 * (t["correct"] / 2086 - v["totals"]["correct"] / 560)
    headings = ["Örneklem", "Belge", "Doğru", "Yanlış", "Boş", "Doğru oranı", "Tam doğru", "Tümü boş",
                "Medyan (sn)", "p95 (sn)"]
    sections = [
        "# FastMRZ · 298 belgede bağımsız test",
        "15 Aralık 2026 · MIDV-2020 · Tam sayfa JPEG · Windows üzerinde yerel HTTP",
        f"Yedi alanlı API **{t['correct']}/2.086 alanı doğru okudu ({pct(t['correct'], 2086)})**. "
        f"80 belgeli doğrulama sonucuna göre fark {fmt(diff)} yüzde puan. "
        f"Yedi alanı da doğru olan belge sayısı {d['complete']}/298 ({pct(d['complete'], 298)}). "
        f"En az bir yanlış değer içeren belge sayısı {d['any_wrong']}.",
        f"Dolu alanlarda doğruluk {pct(t['correct'], t['correct'] + t['wrong'])}. "
        f"Beklenen alanların {pct(t['correct'] + t['wrong'], 2086)} kadarı dolduruldu. "
        f"Tüm alanlardaki doğru oranı için belge düzeyinde %95 bootstrap aralığı %{fmt(lo)}–%{fmt(hi)}.",
        "[Hata analizi ve iki şüpheli referans eşleşmesi](analysis.md)",
        "## Önceki doğrulama ve ayrılmış test",
        table(headings, [score_row(f"{route} · {label}", data[route], data["n"])
                         for route in (RAW, MULTI) for label, data in [("Doğrulama", previous), ("Test", run)]]),
        "İki yol aynı belgeleri işler. Genişletilmiş yol dört haneli yılı doğrulayamadığında tarihi boş bırakır. "
        "Karşılaştırmada her iki yol için yalnızca yedi ortak alan ve tarihlerde MRZ üzerinde yazılı altı hane kullanıldı.",
        table(["Yol", "HTTP durum dağılımı", "Ortalama (sn)", "Medyan (sn)", "p95 (sn)", "Toplam (dk)"],
              [[route, ", ".join(f"{k} × {n}" for k, n in run[route]["http"].items()),
                seconds(run[route]["mean_ms"]), seconds(run[route]["median_ms"]),
                seconds(run[route]["p95_ms"]), fmt(run[route]["total_ms"] / 60000)] for route in (RAW, MULTI)]),
        "## Yedi alanlı yol",
        table(["Alan", "Doğru", "Yanlış", "Boş", "Doğru / 298"],
              [[label, row["correct"], row["wrong"], row["empty"], pct(row["correct"], 298)]
               for k, label in FIELDS.items() for row in [r["fields"][k]]])]
    for key, labels, title in [("country", COUNTRIES, "Ülke"), ("condition", CONDITIONS, "Çekim koşulu")]:
        sections.extend(["### " + title, table([title] + headings[1:],
                         [score_row(label, r[key][k], r[key][k]["n"]) for k, label in labels.items()])])
    sections += [
        "## Yöntem ve sınırlar",
        "1. [MIDV-2020](https://zenodo.org/records/18786808) içindeki 398 uygun kimlik 20 pilot, 80 doğrulama ve 298 test belgesine ayrıldı. "
        "Kimlik, referans MRZ ve JPEG özetleriyle çakışma denetlendi. Şablon arşivinin sağlama toplamı kontrol edildi. "
        "Fotoğraf arşivinden seçilen bölümlerin başlıkları ve boyutları denetlendi. Tüm fotoğraf arşivinin özeti doğrulanmadı.\n"
        "2. FastMRZ 3.1.1 ve Tesseract ile çalışan servis, fotoğraf başına her yol için bir istek aldı. "
        "Belge köşeleri ve alan etiketleri isteklere eklenmedi. HTTP hataları başarı paydasında yer alır. Boş alanlar yalnızca 200 yanıtlarındaki null değerlerdir.\n"
        "3. Süreler ısınmış tek işçide sıralı gönderilen yerel isteklerin tamamını kapsar. p95 sıralı 298 sürenin 284. değeridir. "
        "Fotoğraf indirme ve servis açılışı dahil değildir. İşlemci yükü değişebildiğinden süreler bulut performansını göstermez.\n"
        "4. Belirsizlik için her ülkenin belge sayısı sabit tutularak 10.000 kez yerine koymalı örnekleme yapıldı. "
        "Her belgenin yedi alanı birlikte tutuldu. Yüzdelik aralık bu örneklemin değişkenliğini gösterir. "
        "Dört ülkenin örnek pasaportlarından çıkan sonuçlar farklı ülkelere veya gerçek belgelere doğrudan genellenemez.\n"
        "5. Bu sonuçlar görüldükten sonra yeni bir yöntemi aynı 298 belge üzerinde geliştirmek bağımsızlık avantajını ortadan kaldırır. "
        "Bir sonraki bağımsız değerlendirme için yeni belgeler ayrılmalıdır.",
        "[Toplu veriler](fullpage-fastmrz.json) · [Belge dağılımı](histogram.json) · "
        "[Ölçüm kodu](../../benchmarks/fullpage_holdout.py) · [Önceki 80 belge](../validation80/fastmrz-retry.md) · "
        "[Yapay zekâ katkısı](../../docs/AI_USAGE.md)"
    ]
    return "\n\n".join(sections) + "\n"


if __name__ == "__main__":
    run = json.loads((ROOT / "fullpage-fastmrz.json").read_bytes())
    previous = json.loads(Path("results/validation80/fullpage-fastmrz-retry.json").read_bytes())
    path = ROOT / "histogram.json"
    if path.exists():
        counts = json.loads(path.read_bytes())
    else:
        records = Path("private/midv2020/frozen298/raw.jsonl").read_bytes().splitlines()
        counts = histogram(map(json.loads, records))
    report = render(run, previous, counts)
    if not path.exists():
        path.write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    (ROOT / "README.md").write_text(report, encoding="utf-8")
