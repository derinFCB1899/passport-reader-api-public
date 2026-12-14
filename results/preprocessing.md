# Pasaport OCR deneyinde ön işlemenin etkisi

**Öneri** · API'nin mevcut akışını koruyalım. İlk 14 görüntüde üç ayar ikişer doğru alan kazandırdı. Ayrı 10 sentetik görüntüde iki büyütme ayarı mevcut sonuçla aynı kaldı, kontrast bir alan kaybettirdi. Bu küçük deney evrensel bir sıralama vermiyor.

## 1. Finlandiya örneğinde aynı iki satır

Tesseract tüm sayfayı okudu. İki MRZ satırında toplam 88 referans karakteri var. Karakter hata oranı (CER) için satır başına ekleme, silme ve değiştirme sayılarını topladık. Boşlukları çıkardık, `<` işaretlerini ve kontrol basamaklarını saydık. Daha az hata daha iyi.

| Görüntü | İlk + ikinci satır hatası | CER | Orijinale göre puan farkı | API'de doğru alan |
| --- | ---: | ---: | ---: | ---: |
| Orijinal | 11 + 0 | %12,50 | — | 7/7 |
| Gri ton | 19 + 2 | %23,86 | +11,36 | 7/7 |
| 2× büyütme | 13 + 1 | %15,91 | +3,41 | 7/7 |
| Otsu eşikleme | 19 + 2 | %23,86 | +11,36 | 6/7 |
| Medyan filtre 3×3 | 23 + 11 | %38,64 | +26,14 | 0/7 |
| Kontrast 1,5× | 18 + 3 | %23,86 | +11,36 | 7/7 |
| Gri ton → 2× | 6 + 1 | %7,95 | −4,55 | 7/7 |

Orijinalin ikinci satırı kusursuzdu. Gri ton → 2×, ilk satırdaki hataları azalttı ama ikinci satırdaki `FIN` kodunu `F1N` okudu. API kendi MRZ kesitlerini ve doğrulama adımlarını kullanarak iki durumda da yedi alanı doğru döndürdü.

2× büyütmede OCR, alttaki desenlerden fazladan bir satır üretti. Çıktının son iki satırını almak 82 hata veriyordu. Bu yüzden her yöntemde, aynı görselin önceden işaretlenen satır konumlarına düşen kelimeleri puanladık. Bu koordinatları sadece deneyde kullandık. [JSON](preprocessing.json) her iki ölçümü de içeriyor.

| MRZ hata sayısı | Finlandiya | Almanya 2005 | Almanya 2017 | Toplam / 264 |
| --- | ---: | ---: | ---: | ---: |
| Orijinal | 11 | 28 | 32 | 71 |
| Gri ton | 21 | 31 | 28 | 80 |
| 2× büyütme | 14 | 30 | 26 | 70 |
| Otsu eşikleme | 21 | 47 | 54 | 122 |
| Medyan filtre 3×3 | 34 | 31 | 44 | 109 |
| Kontrast 1,5× | 21 | 31 | 39 | 91 |
| Gri ton → 2× | 7 | 34 | 21 | 62 |

## 2. Yedi alanı döndüren API

Her ayarı orijinal görüntüye ayrı ayrı uygulayıp kayıpsız PNG olarak `POST /v1/passports/extract` uç noktasına gönderdik. API kendi gri tonlama, ölçekleme, yerel kontrast ve tutarlılık kontrollerini her koşulda çalıştırdı. Deney, girişe ek bir işlem uygulamanın etkisini ölçüyor.

İlk karşılaştırmada [Finlandiya örneği ve sekiz geliştirme görüntüsü](../evaluation/README.md) ile [beş sentetik doğrulama görüntüsü](../datasets/README.md) yer aldı. 98 kararın 79'unda alan okunabilir, 19'unda beklenen yanıt `null` idi. Aşağıdaki oran, doğru dönen alan sayısının okunabilir alan sayısına bölümüdür. Farklar yuvarlamadan önce hesaplandı.

| İşlem | Doğru | Oran | Puan farkı | Kazanılan / kaybedilen | Ayrı testte doğru |
| --- | ---: | ---: | ---: | ---: | ---: |
| Orijinal | 66/79 | %83,54 | — | — | 40/60 |
| Gri ton | 66/79 | %83,54 | 0,00 | 0 / 0 | — |
| 2× büyütme | 68/79 | %86,08 | +2,53 | 3 / 1 | 40/60 |
| Otsu eşikleme | 59/79 | %74,68 | −8,86 | 2 / 9 | — |
| Medyan filtre 3×3 | 61/79 | %77,22 | −6,33 | 3 / 8 | — |
| Kontrast 1,5× | 68/79 | %86,08 | +2,53 | 4 / 2 | 39/60 |
| Gri ton → 2× | 68/79 | %86,08 | +2,53 | 3 / 1 | 40/60 |

- İki büyütme seçeneği de `val-a-blur_jpeg.jpg` üzerinde adı ve pasaport numarasını geri kazandı. Almanya 2005 örneğinde uyruğu kazandı, doğum tarihini kaybetti.
- Kontrast, Demir'in bulanık görüntüsünde iki tarihi kazandı, temiz görüntüsünde aynı iki tarihi kaybetti. Almanya 2005'te uyruğu, bulanık doğrulama belgesinde adı kazandı.
- Otsu, Finlandiya örneğinde adı boş bıraktı. Medyan filtre bu örnekte yedi alanın hepsini boş bıraktı.

Yanlış değer üretmeden en çok doğru alanı veren üç aday [ayrı testte](preprocessing-test.json) orijinalle karşılaştırıldı. Diğer yöntemlerdeki çizgi, bu turda denenmediklerini gösterir. Büyütmelerin alan bazında sonucu da orijinalle aynıydı. Kontrast, perspektifli görüntüde cinsiyeti boş bıraktı. İki turdaki tüm ayarlarda yanlış değer sayısı sıfırdı. Boş kalması gereken 19 ve 10 alanın tamamı boş kaldı.

Testte üç sentetik kimliğin farklı görüntüleri ve bir negatif kontrol bulunuyor. Orijinalin kaçırdığı 20 alanın 14'ü, biri döndürülmüş ve diğerinde MRZ kapatılmış iki görüntüden geliyor. MRZ kapalı örnekte görsel alandan okunabilen bilgiler değerlendirmeye dahil.

## Tekrar çalıştırma

Proje kökünde geliştirme bağımlılıkları ve İngilizce Tesseract modeliyle çalışır. Ölçümde Tesseract 5.4.0.20240606 ve Pillow 12.3.0 kullanıldı. Ham OCR ayarları `-l eng --oem 1 --psm 6`, büyütme yöntemi Lanczos. V1 için adlar MRZ yazımına, tarihler YYMMDD biçimine göre karşılaştırıldı.

```powershell
.\.venv\Scripts\python.exe -m evaluation.preprocessing
.\.venv\Scripts\python.exe -m evaluation.preprocessing --confirm lanczos_2x contrast_1.5 gray_then_2x
```

Kullanıcı aynı belge üzerinde yöntemlerin karşılaştırılmasını istedi. Codex [deney kodunu](../evaluation/preprocessing.py) ve [testleri](../tests/test_preprocessing.py) yazdı, ölçümleri yerel olarak çalıştırdı ve sonuçları yorumladı. API kodu değişmedi.
