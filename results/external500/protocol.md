# MIDV-500 bağımsız test protokolü

15 Aralık 2026 · İlk HTTP ölçümünden önce belirlenen kurallar

**Soru** — MIDV-2020 üzerinde geliştirilen son sürüm, yeni belgelere ait çekimlerde beklenen yedi alanın %90’ından fazlasını doğru döndürüyor mu?

- Okuyucu, FastMRZ ağırlıkları, Tesseract sürümü ve bağımlılıklar [önceki deney](../glare/comparison.json) ile eşleşmeli. Yeni bir eşik veya ek ön işleme kullanılmayacak. Çıktıları görmeden deney koşulları ve dosya özetleri `frozen.json` içinde sabitlenecek.
- [MIDV-500](https://zenodo.org/records/18504926) örnek pasaportları kullanılacak. İki Alman tasarımı önceki çalışmalarda Almanya örnekleri kullanıldığı için baştan ayrıldı. Cezayir etiketinde doğum tarihi eksik. Uruguay etiketinde ad ve soyad rakam içeriyor. Bu iki örnek önceki ölçümlerde kullanılan [aynı referans denetiminden](../../benchmarks/midv_scoring.py) geçmedi. Kart tipi ve ülke içi kimlik belgeleri kapsam dışı.
- Seçilen 10 ülke Azerbaycan, Brezilya, Çekya, Yunanistan, Hırvatistan, Macaristan, Letonya, Moldova, Sırbistan ve Ukrayna. Her ülkeden bir örnek var. Pasaport numarası veya soyad, ad ve doğum tarihi birleşimi eski etiketlerle ya da başka test örneğiyle eşleşirse deney duracak.
- [Çekim koşulları](https://arxiv.org/pdf/1807.05786#page=3) için her videodan 15. kare alınacak. Tüm kareler tam boyutlu, aynı piksellerle TIFF’ten PNG’ye dönüştürülecek. Servise köşe, satır veya metin verilmeyecek. Zor kareler değiştirilmeyecek.
- **Ana ölçüm** her pasaportta masa, klavye, el ve karmaşık arka plan koşullarının her birinde iki farklı telefonla yapılan çekimleri kapsıyor. Toplam 80 kare, 560 alan. %90’ı aşmak için en az 505 doğru alan gerekiyor.
- **Ek ölçüm** kadraj dışına çıkabilecek belgelerin PA ve PS videolarından aynı sıra numaralı 20 kareyi kapsıyor. Bütün 100 karenin birleşik sonucu da sunulacak. Tamamı aynı 10 belgeye ait.
- Ana test ayrıca MIDV-2020’de bulunan dört ülke ve o sette yer almayan altı ülke için ayrı özetlenecek. Bu ayrım ülke başına tek örnekle pasaport tasarımları arasında bir üstünlük kanıtlamaz.
- Yerel ve anahtar korumalı `POST /v1/passports/extract` uç noktasında her kare için tek istek yapılacak. Ad, soyad, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve son geçerlilik tarihi MRZ referansına göre birebir karşılaştırılacak. Tarihler YYMMDD. Boşlar, yanlışlar ve HTTP hataları başarı paydasında kalacak. Boş bırakılan alan hata üretme riski açısından yanlış dolu alandan ayrı sayılacak.
- Yedi alanı doğru olan **karelerin** oranı, dönen değerlerde doğruluk, medyan süre ve p95 ayrıca gösterilecek. Belge başına tüm çekimler birlikte tutularak 10.000 tekrarlı bootstrap uygulanacak. Rastgelelik tohumu 20261215. Yüzdelik yöntemiyle %95 aralığın alt ucu %90’ı aşmadıkça eşiğin güvenle aşıldığı söylenmeyecek. On örnek ülke düzeyinde çıkarım için yetersizdir.
- Bu bağımsızlık projenin geliştirme verilerine göredir. Üçüncü taraf modellerin tüm eğitim verileri incelenemedi. Açık örnek belgelerden elde edilen sonuçlar gerçek kullanıcı pasaportlarındaki performansı kanıtlamaz.

[Kaynak makale · Arlazarov ve diğerleri](https://arxiv.org/abs/1807.05786) · [Arşiv okuma](../../benchmarks/external_fetch.py) · [Değerlendirme](../../benchmarks/external_midv.py)
