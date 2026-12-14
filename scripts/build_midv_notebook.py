"""Regenerate the self-contained Turkish Colab notebook from the tested reader modules."""

import json
from pathlib import Path
from textwrap import dedent


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "notebooks" / "04_midv2020_colab.ipynb"


def build():
    cells = []

    def cell(kind, text, *, hidden=False):
        source = dedent(text).strip()
        item = {"id": f"midv-{len(cells):02}", "cell_type": kind,
                "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            compile(source, item["id"], "exec")
            item.update(execution_count=None, outputs=[])
            if hidden:
                item["metadata"] = {"cellView": "form", "jupyter": {"source_hidden": True}}
        cells.append(item)

    def md(text):
        cell("markdown", text)

    def code(text):
        cell("code", text)

    def module(name, title):
        text = (ROOT / "benchmarks" / (name + ".py")).read_text(encoding="utf-8")
        if name == "midv_run":
            text = text.split('if __name__ == "__main__":')[0]
            text = text[:text.index("if __package__:")] + text[text.index("def tess_command()"):]
        elif name == "hf_mrz":
            text = text.split('if __name__ == "__main__":')[0]
            text = "\n".join(line for line in text.splitlines() if not line.startswith("from ."))
        cell("code", f"#@title {title}\n" + text, hidden=True)

    md("""
        # Hangi model pasaportun iki MRZ satırını daha iyi okuyor?

        **İlk deney** &nbsp;·&nbsp; 4 ülke &nbsp;·&nbsp; 20 kurgusal pasaport &nbsp;·&nbsp; 40 görüntü

        Temiz şablon ile aynı pasaportun telefon fotoğrafını yan yana inceleyeceğiz. Tüm okuyuculara
        etiketlerdeki konumlarla kesilmiş aynı iki satır verilecek. Doğru metin yalnız puanlama için kullanılacak.
        Bu deney MRZ okumasını ölçer. Tam sayfada MRZ bulma ve görsel alanları karşılaştırma aşamaları ayrı.

        **Başlangıç** · Colab'da yeni bir GPU oturumu aç. Önce 1–3. bölümleri çalıştır.
        Örneği inceledikten sonra modeller için 4–6. bölümlere geç. GitHub erişimi ve ZIP yüklemesi gerekmez.
        Kişisel belge yükleme. İlk üç bölüm için CPU da yeterli.

        [Bulatov ve ark., MIDV-2020](https://doi.org/10.18287/2412-6179-CO-1006) ·
        [Zenodo 18786808](https://zenodo.org/records/18786808) ·
        [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/) ·
        Sentetik yüzler [Generated Photos](https://generated.photos/). İşlemler perspektif düzeltme ve satır kırpmadır.
    """)
    md("""
        ## 1 · Veri kaynağı

        Şablonlar ve metin etiketleri 863 MB. Pilotun 20 telefon fotoğrafı yaklaşık 79 MB.
        İlk çalıştırmada indirilir, aynı oturumda önbellekten okunur.
        Fotoğraf gerekmiyorsa TELEFON değerini False yap.
    """)
    code("""
        from pathlib import Path
        import os
        os.environ["OMP_NUM_THREADS"] = "1"
        KLASOR = Path("midv2020")
        BOLUM = "pilot"
        TELEFON = True
        ORNEK = "aze_passport/00"
    """)
    module("midv_data", "İndirme, belge eşleştirme ve iki MRZ satırının hazırlanması")
    module("midv_scoring", "Ortak kontrol basamakları, karakter hatası ve alan puanları")
    md("""
        ## 2 · Aynı kayıtlar üzerinde çalıştığımızı kontrol edelim

        Azerbaycan, Yunanistan, Letonya ve Sırbistan için 100'er kayıt var. İki etiket sorunu
        yüzünden Azerbaycan 53 ve Letonya 92 ortak puanlama dışında. Her ülkenin 00, 40, 55,
        65, 80 numaraları sırasıyla perspektif, açık hava, masa, parlama ve az ışığı temsil ediyor.
        Tek bir belgenin tüm çekimleri aynı bölümde kalır. Bu aşamada yalnız pilot görüntülerini açıyoruz.
    """)
    code("""
        from collections import Counter
        with tarfile.open(midv_archive(KLASOR, "templates"), "r:") as arsiv:
            etiketler = midv_annotations(arsiv)
        bolumler = midv_split(etiketler)
        print({k: len(v) for k,v in bolumler.items()})
        print("Dışarıda bırakılan kayıtlar", EXCLUDED)
        assert len(set().union(*bolumler.values())) == 398
        assert BOLUM == "pilot", "Doğrulama ve son test için ayrı, sabit bir deney planı kullan."
        ornekler = prepare_midv(KLASOR, BOLUM, TELEFON)
        print("Koşul başına görüntü", Counter(o["condition"] for o in ornekler))
        assert len(ornekler) == 20 * (1 + TELEFON)
    """)
    md("""
        ## 3 · Bir pasaport ve doğru JSON

        Üst satır adları, alt satır numara, uyruk, doğum tarihi, cinsiyet ve bitiş tarihini taşır.
        Aşağıdaki JSON, etiketli MRZ'nin ayrıştırılmasıyla üretilen referanstır.
        Adlar MRZ yazımında ve tarihler YYMMDD biçimindedir. Yüzyıl tahmini yapılmaz.
    """)
    code("""
        from IPython.display import display
        secim = [x for x in ornekler if x["key"] == ORNEK]
        if not secim:
            raise ValueError(bolumler["pilot"])
        with tarfile.open(KLASOR / "templates.tar", "r:") as arsiv:
            tam_sayfa = midv_image(arsiv, ORNEK)
        tam_sayfa.thumbnail((740, 520))
        display(tam_sayfa)
        for kayit in secim:
            print(kayit["view"], kayit["condition"])
            for satir in kayit["lines"]:
                onizleme = satir.copy()
                onizleme.thumbnail((900, 90))
                display(onizleme)
        referans = secim[0]["reference"]
        print(*referans, sep=chr(10))
        dogru = score_mrz(referans, referans)["expected"]
        print(json.dumps(dogru, ensure_ascii=False, indent=2))
    """)
    md("""
        ## 4 · Okuyucuları kuralım

        CPU'da Tesseract, EasyOCR, PP-OCRv4, [PP-OCRv6 Medium](https://huggingface.co/PaddlePaddle/PP-OCRv6_medium_rec_onnx),
        [OcrDoc](https://huggingface.co/truonggiabao7/ocrdoc-models) ve [FastMRZ](https://pypi.org/project/fastmrz/3.1.1/)
        çalışır. FastMRZ'nin yalnız satır okuyucusunu kullanıyoruz. Karakter onarımı kapalı.
        Qwen3-VL-2B, GPU ve yaklaşık 4–5 GB model indirmesi gerektirir. Hızlı bir ilk tur için
        aşağıdaki KISA_TUR değerini True yap. Yalnız PP-OCRv4, PP-OCRv6 Medium ve FastMRZ çalışır.
    """)
    code("""
        import shutil, subprocess, sys
        KISA_TUR = False
        if not shutil.which("tesseract"):
            subprocess.run(["apt-get", "-qq", "update"], check=True)
            subprocess.run(["apt-get", "-qq", "install", "-y", "tesseract-ocr", "tesseract-ocr-eng"], check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "easyocr==1.7.2",
                        "rapidocr-onnxruntime==1.4.4", "onnxruntime==1.22.1",
                        "transformers==4.57.3", "accelerate==1.12.0", "pyyaml"], check=True)
        # Yalnız ONNX ağırlığını okuyacağız. FastMRZ kodunu çalıştırmıyoruz.
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "fastmrz==3.1.1"], check=True)
        import torch
        torch.set_num_threads(1)
        print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU oturumu · Qwen atlanacak")
    """)
    module("midv_ocr", "EasyOCR ve PaddleOCR PP-OCRv4")
    module("midv_qwen", "Qwen3-VL-2B · Sabit sürüm, iki satır, serbest metin")
    module("midv_run", "Tesseract ve her modele uygulanan ortak deney")
    module("hf_mrz", "Hugging Face okuyucuları ve FastMRZ · CPU")
    md("""
        ## 5 · Modelleri aynı görüntülerde çalıştıralım

        Önce her model bir görüntüyle ısınır. Süre iki satırın okunmasını kapsar.
        Tesseract için işlem başlatma süresi de dahildir. Yükleme ve kırpma süreleri dışarıda.
        Her modelin ayrıntılı JSON çıktısı o model bitince oturum diskine yazılır.
    """)
    code("""
        MIDV_READERS.update({ad: lambda ad=ad: make_reader(ad) for ad in MODELS})
        MIDV_READERS["FastMRZ-3.1.1"] = make_fastmrz
        modeller = ["PP-OCRv4", "PP-OCRv6-medium", "FastMRZ-3.1.1"]
        if not KISA_TUR:
            modeller.extend(["Tesseract", "EasyOCR", "OcrDoc-run6"])
        if not KISA_TUR and torch.cuda.is_available():
            modeller.append("Qwen3-VL-2B")
        hedef = KLASOR / ("paired" if TELEFON else "clean")
        sonuclar = run_midv(ornekler, modeller, hedef, BOLUM)
    """)
    md("""
        ## 6 · Hangi hatalar JSON'a yansıdı?

        **CER** düşük olduğunda metin referansa daha yakındır. İki satırdaki ekleme, silme ve
        değiştirmeleri topluyoruz. Boşlukları çıkarıyoruz, dolgu karakterlerini koruyoruz.
        **Tam eşleşme** 88 karakterin tamamının doğru çıktığı belge oranıdır.
        **Geçerli** biçim ve kontrol basamaklarının geçtiğini gösterir. Adlarda da hata olabilir.

        **Precision** dolu dönen değerlerin doğruluk oranı. **Recall** yedi referans alanının doğru
        çıkarılan kısmı. Parlamayla kapanmış olsa bile etiketli alan paydada kalır.
        Bu ölçümde saklı alanda tahmin oranı test edilmiyor. Boş değer ile yanlış değeri ayrı sayıyoruz.
    """)
    code("""
        import pandas as pd
        tablo = pd.DataFrame(export_midv(sonuclar, hedef / "midv-pilot.csv"))
        baslik = {"model":"Model", "view":"Girdi", "n":"Görüntü", "cer_pct":"CER %",
                  "exact_pct":"Tam eşleşme %", "valid_pct":"Geçerli %", "correct":"Doğru",
                  "wrong":"Yanlış", "missed":"Boş", "readable":"Referans",
                  "precision_pct":"Precision %", "recall_pct":"Recall %", "median_ms":"Medyan ms"}
        display(tablo.sort_values(["view","wrong","missed"]).rename(columns=baslik).round(2))
    """)
    md("""
        ### Hangi alanlar kayboldu?

        Her sütun o alanın kaç belgede doğru döndüğünü gösterir. Ad veya soyadı boşsa,
        ilk satırdaki ayırıcıları ve ikinci satırdaki kontrol basamaklarını birlikte incele.
        Karakter doğru okunsa bile ortak doğrulama kuralı alanı saklayabilir.
    """)
    code("""
        alanlar = []
        for model, sonuc in sonuclar.items():
            for tur in ("template", "photo"):
                grup = [r for r in sonuc["rows"] if r["view"] == tur]
                if grup:
                    sayilar = {k: sum(r["actual"][k] == r["expected"][k] for r in grup
                                      if r["expected"][k] is not None) for k in MRZ_FIELDS}
                    tam = sum(r["actual"] == r["expected"] and None not in r["expected"].values() for r in grup)
                    alanlar.append({"Model":model, "Girdi":tur, "Belge":len(grup), "7/7":tam, **sayilar})
        alan_tablosu = pd.DataFrame(alanlar).sort_values(["Girdi","Model"])
        display(alan_tablosu)
        alan_tablosu.to_csv(hedef / "midv-fields.csv", index=False)
    """)
    md("""
        ### Tek belgeyi karşılaştıralım

        Referans satırını her modelin iki çıktısıyla karşılaştır. Ardından MODEL seçimini değiştirerek
        ham okumada hatanın hangi karakterden kaynaklandığını inceleyebilirsin.
    """)
    code("""
        ornek_tablo = []
        for model, sonuc in sonuclar.items():
            for satir in sonuc["rows"]:
                if satir["key"] == ORNEK:
                    ornek_tablo.append({"Model":model, "Girdi":satir["view"], **satir["actual"]})
        display(pd.DataFrame([{"Model":"Referans","Girdi":"MRZ",**dogru}] + ornek_tablo))
    """)
    code("""
        MODEL = "PP-OCRv6-medium"
        for kayit in sonuclar[MODEL]["rows"]:
            if kayit["key"] == ORNEK:
                print(ORNEK, kayit["view"], MODEL, "· hata sayısı", kayit["edits"])
                print(*kayit["raw"], sep=chr(10))
                print(json.dumps(kayit["actual"], ensure_ascii=False, indent=2))
    """)
    md("""
        **Sonuçları sakla.** Sol taraftaki Dosyalar bölümünde midv2020/paired klasöründen
        midv-pilot.csv ve midv-fields.csv dosyalarını indir. TELEFON kapalıysa klasör midv2020/clean olur.
        JSON dosyalarında tek tek kayıtlar yer alır.
        Bu 20 belgeyle nihai model kararı vermiyoruz. Bir sonraki deneyde ayarları
        80 doğrulama belgesinde karşılaştırıp 298 test belgesini son değerlendirmeye ayıracağız.
    """)
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"accelerator": "GPU", "colab": {"name": DEST.name},
                         "kernelspec": {"name": "python3", "display_name": "Python 3"},
                         "language_info": {"name": "python"}}}


if __name__ == "__main__":
    DEST.write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
