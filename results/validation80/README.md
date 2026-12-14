# MIDV-2020 doğrulama çalışması

Bu sayfadaki deney, konumları etiketlenmiş MRZ satırlarını kullanır. Aynı fotoğrafların tamamından JSON üretme başarısı için [FastMRZ API ölçümüne](fastmrz-release.md) bakın.

[İki sayfalık rapor](Pasaport-Dogrulama-80.pdf) · [Colab analiz defteri](../../notebooks/07_mrz_dogrulama_80.ipynb) · [Önceki pilotun yöntem ve kaynakları](../../docs/STUDY8.md)

**Araştırma sorusu** — PP-OCRv6 Medium, FastMRZ'nin kaçırdığı alanları 80 yeni belgede tamamlayabildi mi? Telefon fotoğraflarında FastMRZ 523/560, PP-OCRv6 Medium 508/560, birleşik yöntem 523/560 doğru alan verdi. Medium'un doğru çıkardığı her değeri FastMRZ de doğru çıkardı. Çalışma, ikinci okuyucunun ek faydasını bu örneklemde göstermedi. Bu durum farklı örneklerde hata yakalayamayacağı anlamına gelmez. Örneğin 20 belgeli keşif pilotunda bir çelişki vardı. İki kümenin sonuçları birleştirilmedi.

## Yöntem

- [MIDV-2020](https://zenodo.org/records/18786808), Bulatov ve ark., CC BY-SA 2.5, Generated Photos. Önceden tanımlı doğrulama kümesinde Azerbaycan, Yunanistan, Letonya ve Sırbistan için numarası 1 veya 7 ile biten 20'şer kurgusal pasaport var. 20 belgeli pilot ve 298 belgeli son test dışarıda tutuldu.
- Her kimlik için şablon ve bir telefon görüntüsü kullanıldı. Görüntü başına ad, soyadı, numara, uyruk, doğum tarihi, cinsiyet ve geçerlilik bitiş tarihi puanlandı. Veri setindeki konumlar kullanılarak kırpılan iki MRZ satırı okuyuculara verildi. Referanslar, model girdilerinin SHA-256 özetleri ve kayıtlı sonuçlar denetlendi.
- Pilot sürümü `36142ad` içindeki `fusion(..., "review")` kuralı korundu. Dolu alanlarda çelişki varsa tüm belge incelemeye ayrılır ve yedi alan boş sayılır. Aksi durumda yalnız bir okuyucunun verdiği değer de kabul edilir. Bu yüzden tek okuyucunun hatalı bir değer verdiği senaryolarda risk devam eder.
- [Özet](summary.csv) ve [farklar](contrasts.csv) ülke içinde belge bazında 10.000 kez yerine koyarak örnekleme ve %95 yüzdelik aralıkları içerir. Tohum 20261214. Aynı belge indeksleri iki görünüm ve tüm yöntemler arasında korundu. Pilotla aynı ölçüt kullanıldı. Birincil ölçüt doğru alan / 560. **complete** yedi alanı birden doğru dönen belgeler, **docs_wrong** en az bir yanlış alanı olan belgeler, **review** çelişki nedeniyle ayrılan belgelerdir. **all_empty**, çelişki olmasa da hiç değer çıkmayan belgeleri de sayar. [Koşullar](conditions.csv), [alanlar](fields.csv), [karar kaynakları](fusion_audit.csv) ve [belge kodları](documents.csv) ayrı kaydedildi. D doğru, Y yanlış, B boş.
- [Deney kodu](../../benchmarks/validation80.py) önceki yerel ONNX modellerini kullandı. FastMRZ 3.1.1 seri, PP-OCRv6 Medium temiz şablonlarda beş, telefonda dört çalışanla yürütüldü. Bu yüzden gecikme sıralaması yapılmadı. Defter kayıtları yeniden analiz eder. Model çıkarımı yerel Windows ortamında yapıldı.

## Tekrar üretim

Depo kökünde [pilot ortamını](../../docs/STUDY8.md) kullanın. FastMRZ 3.1.1 ile PP-OCRv6 Medium ağırlıklarının sağlama toplamları [okuyucu kodunda](../../benchmarks/hf_mrz.py) doğrulanır. Fotoğraflar doğrulama kimliklerine göre Zenodo arşivinden aralıklarla okunur. Ara kayıtlar ve görüntüler `private/` altında kalır. PDF için ReportLab, Arial ve Georgia gerekir.

```powershell
python -m benchmarks.validation80 template --workers 5
python -m benchmarks.validation80 photo --workers 4
python -m scripts.validation80_report
python -m scripts.build_validation80_notebook
python -m scripts.validation80_pdf
python -m unittest discover -s tests -q
```

PDF'nin yorumları bu çalışmaya özgüdür. Farklı sonuçlarla tekrar üretirken metni de gözden geçirin. Kullanıcı model listesini ve uyuşmazlık ilkesini belirledi. Codex deneyi kodladı, yürüttü, doğrulama analizini ve raporları hazırladı.
