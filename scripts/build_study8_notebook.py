"""Create a standalone Colab analysis from categorical outcomes, without OCR text."""
import csv
import json
from pathlib import Path
from benchmarks.study8 import JOBS
from benchmarks.midv_scoring import MRZ_FIELDS
from scripts.study8_report import RESULTS

cells = []
def cell(body, kind="code"):
    entry = dict(cell_type=kind, id=f"study-{len(cells):02}", metadata={},
                 source=body.strip().splitlines(keepends=True))
    if kind == "code":
        entry.update(execution_count=None, outputs=[])
    cells.append(entry)


def md(text):
    cell(text,"markdown")


def build():
    cells.clear()
    md("""# Pasaport okuma modellerini nasıl seçerim?

**Araştırma sorusu** · Telefonla çekilen 20 pasaportta yedi alanın kaçını doğru döndürebiliyorum? Hangi okuyucularda yanlış değer riski gördüm?

Bu defter yerel çıkarımlardan kaydedilmiş sonuçları yeniden hesaplar. Colab’da **Çalışma zamanı → Tümünü çalıştır** yeterli. GPU veya harici dosya gerekmez. Ham belge, isim, numara ve model çıktısı içermez. Yeni bir modele çıkarım yaptırmak için depodaki `docs/STUDY8.md` dosyasını kullan.

**Örneklem** · [Bulatov ve ark.](https://arxiv.org/abs/2107.00396) tarafından oluşturulan [MIDV-2020](https://zenodo.org/records/18786808) veri setinden dört ülke, ülke başına beş kurgusal belge ve her belge için iki görüntü kullanıldı. Satır tanımada 15, tam sayfada 5 yapılandırma var. İki model her iki görevde de yer alıyor. Etiketler, yedi alan için D doğru, Y yanlış, B boş, R reddedilmiş JSON anlamına gelir.""")
    with (RESULTS/"documents.csv").open(encoding="utf8") as handle:
        data = list(csv.DictReader(handle))
    payload = {}
    for row in data:
        n, task, v = row["model"], row["task"], row["view"]
        assert int(row["stratum"]) == (int(row["doc"])-1)//5 + 1
        values = payload.setdefault(task,{}).setdefault(n,{}).setdefault(v,[])
        assert len(values)+1 == int(row["doc"])
        values.append("".join(row[k] for k in MRZ_FIELDS))
    assert len(data)==800
    cell("""#@title Kayıtlı sonuçları yükle ve belge eşleşmelerini denetle
import numpy as np
import matplotlib.pyplot as plt
from collections import Counter
yeni = """+repr(list(JOBS))+"\nalanlar = "+repr(MRZ_FIELDS)+"""
# Dört ülkenin her biri art arda beş belgeyle temsil ediliyor.
kayit = """+json.dumps(payload, ensure_ascii=False, indent=1).replace('",\n     "', '","')+"""
assert len(kayit['mrz']) == 15 and len(kayit['page']) == 5
for modeller in kayit.values():
    for gorunum in modeller.values():
        assert set(gorunum) == {'template', 'photo'}
        for kodlar in gorunum.values():
            assert len(kodlar) == 20
            assert all(len(s) == 7 and set(s) <= set('DYBR') for s in kodlar)
print('20 pasaport, 40 görüntü, 800 model ve görüntü eşleşmesi')""")
    md("""## 1 · Karşılaştırmayı aynı paydada yapmak

Her görüntü grubunda 20 × 7 = 140 alan var. Doğru alan oranı = D / 140. Kesinlik = D / (D + Y). Tüm alanları boş bırakan bir sistemde kesinlik tanımsızdır. 7/7, istenen yedi alanı da eksiksiz dönen belge sayısıdır. **İki farklı görevi kendi içinde karşılaştır.**""")
    cell("""def dogru(model, gorunum='photo', gorev='mrz'):
    return np.array([s.count('D') for s in kayit[gorev][model][gorunum]])

def tablo(gorev):
    modeller = sorted(kayit[gorev], key=lambda m: -dogru(m, 'photo', gorev).sum())
    print(f"{'Model':23} {'Temiz %':>8} {'Foto %':>8} {'D':>4} {'Y':>4} {'B':>4} {'R':>4} {'7/7':>4} {'Kesinlik':>9}")
    for m in modeller:
        c = Counter(''.join(kayit[gorev][m]['photo']))
        dolu = c['D'] + c['Y']
        kesin = f"{100*c['D']/dolu:.2f}" if dolu else '—'
        tam = sum(dogru(m, 'photo', gorev)==7)
        ad = ('* ' if m in yeni else '  ')+m
        temiz = dogru(m,'template',gorev).sum()/1.4
        print(f"{ad:23} {temiz:8.2f} {c['D']/1.4:8.2f} {c['D']:4} {c['Y']:4} {c['B']:4} {c['R']:4} {tam:4} {kesin:>9}")
    return modeller

print('MRZ kırpımları  •  Yıldız yeni modelleri gösteriyor')
sira = tablo('mrz')
print('\\nTam sayfadan JSON  •  R sütununda reddedilen alan sayısı var')
_ = tablo('page')""")
    md("""## 2 · Aynı belgeyi iki kez saymamak

Alanları birbirinden bağımsız kabul etmek belirsizliği küçültebilir. Her ülke içinde beş belgeyi yerine koyarak 10.000 kez çekiyoruz. Her çekiliş tüm modeller ve görünümler için ortak. Çizgiler pilot içi %95 yüzdelik aralığı gösterir. Amaçlı seçilmiş 20 belgeyle farklı ülkelere genelleme yapılamaz.""")
    cell("""rng = np.random.default_rng(20261214)
indeks = (rng.integers(0,5,(10000,4,5)) + np.arange(4)[None,:,None]*5).reshape(-1,20)
def aralik(sayilar):
    puan = 100 * sayilar / 7
    alt, ust = np.quantile(puan[indeks].mean(axis=1), [.025, .975])
    return puan.mean(), alt, ust

ortalama, alt, ust = np.array([aralik(dogru(m)) for m in sira]).T
fig, ax = plt.subplots(figsize=(10,6))
for i,m in enumerate(sira):
    renk = '#006C65' if m in yeni else '#435D71'
    ax.plot([alt[i],ust[i]],[i,i],color=renk,alpha=.6,lw=2)
    ax.scatter(ortalama[i],i,color=renk,s=35,zorder=3)
ax.set(yticks=range(len(sira)),yticklabels=sira,xlim=(-2,102),xlabel='Doğru alan oranı (%)')
ax.invert_yaxis()
ax.grid(axis='x',alpha=.2)
ax.set_title('Telefon fotoğrafları · Aynı MRZ kırpımları ve %95 bootstrap aralıkları',loc='left')
plt.tight_layout()
plt.show()""")
    md("""## 3 · İki modelin farkını doğrudan ölçmek

Aşağıdaki adları değiştirerek iki okuyucuyu aynı pasaportlar üzerinde karşılaştırabilirsin. Önce her belgedeki doğru alan farkı hesaplanıyor. Farka ait aralığın sıfırı içermesi, pilotun farkın yönünü netleştiremediğini gösterir. Çoklu test düzeltmesi uygulanmadı.""")
    cell("""#@title İki okuyucuyu seç
model_a = 'PP-OCRv6-small' #@param """+json.dumps(list(payload['mrz']))+"""
model_b = 'PP-OCRv6-medium' #@param """+json.dumps(list(payload['mrz']))+"""
for g in ('template','photo'):
    fark = dogru(model_a,g)-dogru(model_b,g)
    deger, alt, ust = aralik(fark)
    print(f'{g} • A − B = {deger:+.2f} yüzde puan  [%95 aralık {alt:+.2f}, {ust:+.2f}]')
    print('A daha iyi / eşit / B daha iyi', sum(fark>0),sum(fark==0),sum(fark<0))""")
    md("""## 4 · Hata nerede yoğunlaşıyor?

Satırlar model, sütunlar alan türüdür. Her hücre 20 telefon fotoğrafında elde edilen doğru sayısını verir. Üst MRZ satırındaki uzunluk sorunu her iki ad alanını birden etkileyebilir.""")
    cell("""matris = np.array([list(map(list,kayit['mrz'][m]['photo'])) for m in sira])
say = (matris == 'D').sum(axis=1)
fig, ax = plt.subplots(figsize=(9,6))
ax.imshow(say, cmap='BuGn', vmin=0, vmax=20, aspect='auto')
ax.set(yticks=range(len(sira)),yticklabels=sira,xticks=range(7),
       xticklabels=['Ad','Soyad','No.','Uyruk','Doğum','Cinsiyet','Bitiş'])
for (y,x),n in np.ndenumerate(say):
    ax.text(x,y,str(n),ha='center',va='center',color='white' if n>=13 else '#142C42')
ax.set_title('Doğru alan sayısı / 20 belge',loc='left')
plt.tight_layout()
plt.show()""")
    md("""## 5 · Kararı savunmak

Tek başına sıralama yeterli mi? Yanlış dönen bir pasaport numarasının maliyeti boş dönen bir numaradan fazlaysa sıralama değişebilir. Aşağıdaki duyarlılık analizinde boş alanın maliyetini 1 kabul ettik. Katsayılar örnek senaryolardır. Gerçek maliyetler iş sahibiyle belirlenmelidir.""")
    cell("""for agirlik in (1,2,5,10):
    maliyet = {}
    for m in sira:
        c = Counter(''.join(kayit['mrz'][m]['photo']))
        maliyet[m] = c['B'] + agirlik*c['Y']
    print('Yanlış maliyeti',agirlik,'• en düşük puan',min(maliyet.values()),
          '•', [m for m in sira if maliyet[m] == min(maliyet.values())])""")
    md("""**Sınır** · Tüm MRZ satırları etiketli bölgelerden kırpıldı. Görüntüden bölge bulma ve kapalı alanlarda tahmin yapmama ayrıca test edilmeli. Nemotron v2 için dört bölgeli özel uyarlama kullanıldı. Alan kodları iki hatalı yanıtın aynı değeri verip vermediğini göstermez. Bu nedenle keşifsel birleştirme deneyini tekrarlamak için ham model kayıtları gerekir.

**Katkı** · Kullanıcı model karşılaştırma hedefini ve çelişkide inceleme ilkesini belirledi. Codex bu defterin kodunu ve açıklamalarını hazırladı.""")
    output = Path("notebooks/06_mrz_eslestirilmis_analiz.ipynb")
    for entry in cells:
        if entry["source"][0].startswith("#@title"):
            entry["metadata"]["cellView"] = "form"
    notebook = dict(nbformat=4, nbformat_minor=5, cells=cells,
                    metadata=dict(kernelspec=dict(name="python3",display_name="Python 3",language="python")))
    output.write_text(json.dumps(notebook,ensure_ascii=False,indent=1)+"\n",encoding="utf8")


if __name__ == "__main__":
    build()
