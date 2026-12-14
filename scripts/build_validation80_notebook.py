"""Reproduce the paired comparison in Colab from verified, categorical validation outcomes."""
import csv
import json
from pathlib import Path
from scripts.validation80_report import RESULTS, MODELS, VIEWS, MRZ_FIELDS


def build():
    with (RESULTS / "documents.csv").open(encoding="utf8") as handle:
        rows=list(csv.DictReader(handle))
    payload={}
    for view in VIEWS:
        payload[view]={}
        for name in MODELS:
            group=[r for r in rows if r["model"]==name and r["view"]==view]
            if [int(r["doc"]) for r in group]!=list(range(1,81)):
                raise ValueError("Pairing lost")
            payload[view][name]=" ".join("".join(r[k] for k in MRZ_FIELDS) for r in group)

    cells=[]
    def add(source,kind="code"):
        cell=dict(cell_type=kind,id=f"validation-{len(cells)}",metadata={},
                  source=source.strip().splitlines(keepends=True))
        if kind=="code":
            cell.update(outputs=[], execution_count=None)
            if source.startswith("#@title"):
                cell["metadata"]["cellView"]="form"
        cells.append(cell)

    add("""# 80 pasaportta eşleştirilmiş doğrulama

**Araştırma sorusu** · Birleşik kural iki tekil okuyucuya göre kaç ek alan getiriyor? Yanlış değer sayısı değişiyor mu?

[ MIDV-2020 ](https://zenodo.org/records/18786808) veri setinden 80 kurgusal pasaportun aynı iki görünümü incelendi. Her ülkeden 20 belge var. 20 belgeli pilot ve 298 belgeli test kümesi dışarıda tutuldu. Bu defter kaydedilmiş alan sonuçlarını analiz eder. Model çıkarımı yerelde yapıldı. Konumları etiketli MRZ satırları kullanıldı.

İki okuyucu dolu bir alanda çelişirse tüm belge incelemeye ayrıldı ve yedi alan boş sayıldı. Diğer durumlarda bir okuyucunun eksiği diğerininkiyle tamamlandı. Bu kuralın çıktıları da kayıtlıdır. Ham OCR metni paylaşılmadığı için birleştirme işlemi bu defterde tekrarlanmaz.""","markdown")
    add("""#@title Kaydedilmiş sonuçları hazırla
import numpy as np
veri = """+json.dumps(payload,ensure_ascii=False,indent=1)+"""
modeller = list(veri['photo'])
matris = {(g,m):np.array([list(d) for d in s.split()]) for g,mod in veri.items() for m,s in mod.items()}
assert len(matris)==6 and all(a.shape==(80,7) and np.isin(a,list('DYB')).all() for a in matris.values())
# D doğru, Y yanlış, B boş. Satırlar ülke bazında yirmişer belge içeriyor.
print(modeller)""")
    add("""## 1 · Alan ve belge bazında karşılaştırma

Oran, doğru alan sayısının 560'a bölümüdür. 7/7 sütunu, yedi alanı da doğru dönen pasaportların sayısını gösterir.""","markdown")
    add("""for g in ('template','photo'):
    print(g)
    print(f"{'Yöntem':23} {'Doğru':>6} {'Yanlış':>7} {'Boş':>5} {'Oran %':>8} {'7/7':>5}")
    for m in modeller:
        a=matris[g,m]
        d,y,b=[int((a==s).sum()) for s in 'DYB']
        print(f"{m:23} {d:6} {y:7} {b:5} {100*d/a.size:8.2f} {(a=='D').all(axis=1).sum():5}")""")
    add("""## 2 · Birleşik yöntemin telefon fotoğraflarındaki farkı

Aynı ülke içindeki 20 pasaportu yerine koyarak 10.000 kez örnekliyoruz. Her belge çekildiğinde iki modelin ve birleşik yöntemin sonuçları birlikte çekiliyor. Aralık sıfırı kapsıyorsa üstünlük yönü belirsizdir.""","markdown")
    add("""rng=np.random.default_rng(20261214)
ix=(rng.integers(0,20,(10000,4,20))+20*np.arange(4)[None,:,None]).reshape(-1,80)
def say(m):
    return (matris['photo',m]=='D').sum(axis=1)

for m in modeller[:2]:
    fark=say(modeller[2])-say(m)
    alt,ust=np.quantile((100*fark[ix]/7).mean(axis=1),[.025,.975])
    print(f'Birleşik − {m} = {100*fark.mean()/7:+.2f} yüzde puan, %95 aralık [{alt:+.2f}, {ust:+.2f}]')
    print('Daha iyi, eşit, daha kötü',int((fark>0).sum()),int((fark==0).sum()),int((fark<0).sum()))""")
    add("""## 3 · Hangi alanlarda katkı sağlandı?""","markdown")
    add("""alanlar=['Ad','Soyadı','Pasaport no','Uyruk','Doğum tarihi','Cinsiyet','Son geçerlilik']
print('Alan başına doğru sayıları (80 fotoğraf)')
print(f"{'Alan':17}", *(f"{m:>18}" for m in modeller))
for i,k in enumerate(alanlar):
    print(f"{k:17}", *(f"{(matris['photo',m][:,i]=='D').sum():18}" for m in modeller))""")
    return dict(cells=cells, nbformat=4, nbformat_minor=5,
                metadata=dict(kernelspec=dict(name="python3",display_name="Python 3",language="python")))


if __name__ == "__main__":
    notebook=build()
    dest=Path("notebooks/07_mrz_dogrulama_80.ipynb")
    dest.write_text(json.dumps(notebook,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
