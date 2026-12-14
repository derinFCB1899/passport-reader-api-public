"""Rebuild standalone Colab experiment 05 without embedding data or local paths."""
import json
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "notebooks/05_pasaport_tam_sayfa.ipynb"


def build():
    cells = []

    def add(source, kind="code", hidden=False):
        source = dedent(source).strip()
        cell = {"cell_type": kind, "id": f"page-{len(cells):02}",
                "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            compile(source, cell["id"], "exec")
            cell.update(execution_count=None, outputs=[])
            if hidden:
                cell["metadata"] = {"cellView":"form", "jupyter":{"source_hidden": True}}
        cells.append(cell)

    def md(text):
        add(text, "markdown")

    md("""
        # 05 · Tam sayfadan pasaport bilgileri
        **Xiaomi-OCR-0 · GLM-OCR · Nuqta-Arabic-OCR-4B**  |  MIDV-2020

        Dört ülkeden 20 kurgusal pasaportu hem temiz şablonda hem telefon fotoğrafında okuyacağız.
        Hedef, tahmin yapmadan yedi alanı JSON olarak çıkarmak. Referanslar MRZ'den geliyor.
        Fotoğrafta arka plan kalır. Modele belge köşesi, MRZ kesiti ve doğru cevap verilmez.

        **Çalıştırma** — Colab'da yeni bir GPU oturumu seç (T4 veya daha yüksek). Tüm hücreleri çalıştır.
        İndirmeler yaklaşık 15 GB. Seçili fotoğraflar ayrı alınamazsa tam arşiv için 4 GB daha gerekir.
        Kişisel belge, GitHub erişimi ve Drive bağlantısı gerekmez.
        Oturumda her görüntüden sonra ilerleme kaydedilir. Oturum silinirse bu kayıtlar da silinir.
        Son hücre yalnız özetleri bilgisayarına indirir.

        [Veri kaynağı](https://zenodo.org/records/18786808) · [MIDV-2020 makalesi](https://doi.org/10.18287/2412-6179-CO-1006)
        · [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/) · [Generated Photos](https://generated.photos/)
        · [Xiaomi](https://huggingface.co/xiaomi-research/Xiaomi-OCR-0)
        · [GLM](https://huggingface.co/zai-org/GLM-OCR)
        · [Nuqta](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-4B)
    """)
    md("## 1 · GPU ve kurulum")
    add("""
        import subprocess, sys, os
        subprocess.run(["nvidia-smi", "--query-gpu=name,memory.free", "--format=csv"], check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers==5.17.0",
                        "accelerate>=1.12", "safetensors>=0.8.0"], check=True)
        import torch, transformers, gc, json
        from pathlib import Path
        assert transformers.__version__ == "5.17.0", "Oturumu yeniden başlatıp hücreleri tekrar çalıştır."
        assert torch.cuda.is_available(), "GPU seç."
        print(torch.cuda.get_device_name(), torch.__version__, transformers.__version__)
        DATA = Path("midv2020")
        OUT = DATA / "fullpage"
        REPORT = Path("rapor")
    """)
    for name, label in [("midv_data", "MIDV verisi"), ("midv_scoring", "MRZ referansı"),
                        ("fullpage", "Tam görüntü, üç okuyucu ve puanlama")]:
        src = (ROOT / f"benchmarks/{name}.py").read_text(encoding="utf8")
        if name == "fullpage":
            src = src[:src.index("if __package__:")] + src[src.index("PAGE_MODELS ="):]
        add("#@title " + label + "\n" + src, hidden=True)
    md("""
        ## 2 · Girdileri kontrol et
        EXIF yönünü uygularız ve en uzun kenarı en fazla 1.440 piksele indiririz.
        Örnekteki iki çekim aynı pasaporta aittir. Her model kendi görsel işlemcisini kullanır.
    """)
    add("""
        from IPython.display import display
        cases = full_pages(DATA)
        assert len(cases) == 40 and len({c["key"] for c in cases}) == 20
        for c in cases[:2]:
            preview = c["page"].copy()
            preview.thumbnail((540, 400))
            display(preview)
        print(INSTRUCTION)
    """)
    md("""
        ## 3 · Modelleri sırayla çalıştır
        Her okuma aynı İngilizce talimatı ve JSON şemasını kullanır. Bu, modellerin kutudan çıktığı
        haliyle aynı talimata uyma deneyi. Üreticilerin özel son işleme araçlarını kullanmıyoruz.
        GPU belleğinde bir seferde yalnız bir model tutulur. Hata olursa hücreyi tekrar çalıştır.
    """)
    add("""
        runs = {}
        for name, (repo, rev) in PAGE_MODELS.items():
            version = [repo, rev, torch.__version__, transformers.__version__, torch.cuda.get_device_name()]
            model_reader = page_reader(name)
            try:
                runs[name] = run_pages(cases, name, OUT, model_reader, version)
                print(page_summary({name:runs[name]})[0])
            finally:
                del model_reader
                gc.collect()
                torch.cuda.empty_cache()
    """)
    md("""
        ## 4 · Hangi model kaç doğru değer verdi?
        Her grupta 140 alan var. **Doğru %** = doğru / 140 × 100. **7/7** aynı görüntüde
        yedi alanın da doğru olduğu belge sayısı. **Boş** yalnız geçerli şemadaki null ve boş dizgiler.
        **Geçersiz** şema veya JSON hatasından kaybedilen alanlar. Bu alanlar da paydada kalır.
        **Reddedilenlerde doğru** şemaya uymayan JSON nesnelerinde doğru anahtar ve değerle gelen
        alan sayısıdır. Bu ek analiz ana puanı değiştirmez.
        İsimler MRZ yazımıyla değerlendirilir. Büyük-küçük harf ve fazla boşluk farkı yok sayılır.
        Tarihler YYMMDD, ISO tarihleri de bu biçime çevrilir. Yüzyıl doğruluğu ölçülmez.
        Parlama altında görünmeyen alanlar da referansta var. Bu test kasıtlı maskeleme başarısını ölçmez.
    """)
    add("""
        import pandas as pd
        assert set(runs) == set(PAGE_MODELS)
        scores, fields = export_pages(runs, REPORT)
        df = pd.DataFrame(scores)
        assert (df.total == 140).all() and (df.n == 20).all()
        assert (df.correct+df.wrong+df["empty"]+df.invalid == df.total).all()
        df["view"] = df["view"].replace({"template":"Temiz", "photo":"Telefon"})
        display(df.rename(columns={"model":"Model", "view":"Girdi", "n":"Adet", "correct":"Doğru",
            "wrong":"Yanlış", "empty":"Boş", "invalid":"Geçersiz", "total":"Toplam", "correct_pct":"Doğru %",
            "all_seven":"7/7", "invalid_responses":"Geçersiz yanıt", "median_s":"Medyan sn",
            "correct_in_rejected":"Reddedilenlerde doğru"}))
        import matplotlib.pyplot as plt
        ax = df.pivot(index="model", columns="view", values="correct_pct")[["Temiz","Telefon"]].plot.barh(
            figsize=(9,4), color=["#267965","#38529c"], width=0.72)
        for bars in ax.containers:
            ax.bar_label(bars, fmt="%.1f%%", padding=4)
        ax.set(xlim=(0,112), xlabel="Doğru alan / 140 (%)", ylabel="", title="Tam sayfada yedi alanın doğruluğu")
        ax.set_xticks([0,25,50,75,100])
        ax.legend(loc="lower center", bbox_to_anchor=(0.5,-0.36), ncols=2)
        plt.show()
        display(pd.DataFrame(fields).pivot(index=["view","model"],columns="field",values="correct"))
    """)
    md("""
        ### Puan kaybının ne kadarı biçimden kaynaklanıyor?
        Bu ikincil inceleme yerel denemeden sonra eklendi. **strict** ana puanın doğru sayısı,
        **correct_in_rejected** reddedilen nesnelerde doğru anahtarla eşleşen ek alanlar,
        **viz_only** yalnız sayfanın görünen bölümündeki etiketle eşleşen ek değerlerdir.
        **matched** bu üçünün toplamıdır. Bu bir API başarı oranı değildir.
        Örneğin doğum tarihinin noktalı yazımı VIZ ile eşleşebilir. Farklı anahtarları eşlemiyoruz.
    """)
    add("display(pd.DataFrame(visual_diagnostic(runs, DATA, REPORT)))")
    md("""
        **Ek tarih kontrolü** · Sekiz rakamla dönen tarihlerin son altı hanesi referansla uyuşuyor mu?
        Bu tanı amaçlı hesap yüzyılı doğrulamaz, VIZ tablosuna eklenmez ve ana puanı değiştirmez.
    """)
    add("""
        dates = []
        for name, run in runs.items():
            for view in ("template","photo"):
                pairs = [(obj[k], c["expected"][k])
                         for c,r in zip(run["config"]["inputs"],run["rows"])
                         if c["view"] == view
                         for obj in [read_json(r["raw"])] if obj
                         for k in ("birth_date","expiry_date") if re.fullmatch("[0-9]{8}",obj[k] or "")]
                dates.append({"Model":name,"Girdi":view,"8 haneli":len(pairs),
                              "Son 6 hane doğru":sum(a[2:]==b for a,b in pairs)})
        display(pd.DataFrame(dates))
    """)
    md("## 5 · Tek görüntüdeki kararları karşılaştır")
    add("""
        i = 1  # 0-39 arası. Çift sıra temiz, tek sıra telefon.
        page = cases[i]["page"].copy()
        page.thumbnail((690,500))
        display(page)
        print("Referans", cases[i]["expected"])
        for name, run in runs.items():
            raw = run["rows"][i]["raw"]
            print(name, raw, field_scores(raw, cases[i]["expected"]), sep=chr(10))
    """)
    md("## 6 · Üç CSV ve deney bilgilerini kaydet")
    add("""
        import shutil
        from google.colab import files
        settings = dict(prompt=INSTRUCTION, limit=LIMIT, versions={k:v["config"]["version"] for k,v in runs.items()},
                        images=[c["pixels"] for c in cases])
        (REPORT/"settings.json").write_text(json.dumps(settings, indent=2), encoding="utf8")
        files.download(shutil.make_archive("pasaport-sonuclari", "zip", REPORT))
    """)
    return dict(cells=cells, nbformat=4, nbformat_minor=5, metadata=dict(
        accelerator="GPU", kernelspec=dict(name="python3", display_name="Python 3"),
        language_info=dict(name="python"), colab=dict(name=DEST.name)))


if __name__ == "__main__":
    DEST.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n", encoding="utf8")
