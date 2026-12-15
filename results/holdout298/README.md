# FastMRZ · 298 belgede bağımsız test

15 Aralık 2026 · MIDV-2020 · Tam sayfa JPEG · Windows üzerinde yerel HTTP

Yedi alanlı API **1778/2.086 alanı doğru okudu (%85,23)**. 80 belgeli doğrulama sonucuna göre fark -5,48 yüzde puan. Yedi alanı da doğru olan belge sayısı 250/298 (%83,89). En az bir yanlış değer içeren belge sayısı 4.

Dolu alanlarda doğruluk %99,33. Beklenen alanların %85,81 kadarı dolduruldu. Tüm alanlardaki doğru oranı için belge düzeyinde %95 bootstrap aralığı %81,16–%89,12.

[Hata analizi ve iki şüpheli referans eşleşmesi](analysis.md)

## Önceki doğrulama ve ayrılmış test

| Örneklem | Belge | Doğru | Yanlış | Boş | Doğru oranı | Tam doğru | Tümü boş | Medyan (sn) | p95 (sn) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| /v1/passports/extract · Doğrulama | 80 | 508 | 1 | 51 | %90,71 | 71 | 7 | 3,91 | 9,39 |
| /v1/passports/extract · Test | 298 | 1778 | 12 | 296 | %85,23 | 250 | 42 | 2,47 | 5,55 |
| /extract · Doğrulama | 80 | 362 | 1 | 197 | %64,64 | 0 | 7 | 3,93 | 9,41 |
| /extract · Test | 298 | 1270 | 8 | 808 | %60,88 | 0 | 42 | 2,50 | 5,49 |

İki yol aynı belgeleri işler. Genişletilmiş yol dört haneli yılı doğrulayamadığında tarihi boş bırakır. Karşılaştırmada her iki yol için yalnızca yedi ortak alan ve tarihlerde MRZ üzerinde yazılı altı hane kullanıldı.

| Yol | HTTP durum dağılımı | Ortalama (sn) | Medyan (sn) | p95 (sn) | Toplam (dk) |
| --- | ---: | ---: | ---: | ---: | ---: |
| /v1/passports/extract | 200 × 298 | 2,88 | 2,47 | 5,55 | 14,31 |
| /extract | 200 × 298 | 2,91 | 2,50 | 5,49 | 14,45 |

## Yedi alanlı yol

| Alan | Doğru | Yanlış | Boş | Doğru / 298 |
| --- | ---: | ---: | ---: | ---: |
| Ad | 254 | 2 | 42 | %85,23 |
| Soyad | 250 | 4 | 44 | %83,89 |
| Pasaport numarası | 254 | 2 | 42 | %85,23 |
| Uyruk | 256 | 0 | 42 | %85,91 |
| Doğum tarihi | 254 | 2 | 42 | %85,23 |
| Cinsiyet | 256 | 0 | 42 | %85,91 |
| Son geçerlilik tarihi | 254 | 2 | 42 | %85,23 |

### Ülke

| Ülke | Belge | Doğru | Yanlış | Boş | Doğru oranı | Tam doğru | Tümü boş | Medyan (sn) | p95 (sn) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Azerbaycan | 74 | 462 | 0 | 56 | %89,19 | 66 | 8 | 2,49 | 5,31 |
| Yunanistan | 75 | 445 | 1 | 79 | %84,76 | 61 | 11 | 2,43 | 6,71 |
| Letonya | 74 | 438 | 10 | 70 | %84,56 | 62 | 10 | 2,46 | 5,14 |
| Sırbistan | 75 | 433 | 1 | 91 | %82,48 | 61 | 13 | 2,55 | 5,78 |

### Çekim koşulu

| Çekim koşulu | Belge | Doğru | Yanlış | Boş | Doğru oranı | Tam doğru | Tümü boş | Medyan (sn) | p95 (sn) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Perspektif | 60 | 306 | 2 | 112 | %72,86 | 42 | 16 | 3,01 | 6,03 |
| Yansıma | 28 | 63 | 0 | 133 | %32,14 | 9 | 19 | 3,92 | 6,05 |
| Düşük ışık | 60 | 410 | 10 | 0 | %97,62 | 58 | 0 | 2,17 | 2,60 |
| Yazılı zemin | 32 | 203 | 0 | 21 | %90,62 | 29 | 3 | 3,21 | 6,61 |
| Kumaş | 31 | 209 | 0 | 8 | %96,31 | 29 | 1 | 2,53 | 4,35 |
| Klavye | 32 | 224 | 0 | 0 | %100,00 | 32 | 0 | 2,38 | 2,99 |
| Dış mekân | 28 | 174 | 0 | 22 | %88,78 | 24 | 3 | 2,42 | 5,75 |
| Masa | 27 | 189 | 0 | 0 | %100,00 | 27 | 0 | 2,33 | 2,61 |

## Yöntem ve sınırlar

1. [MIDV-2020](https://zenodo.org/records/18786808) içindeki 398 uygun kimlik 20 pilot, 80 doğrulama ve 298 test belgesine ayrıldı. Kimlik, referans MRZ ve JPEG özetleriyle çakışma denetlendi. Şablon arşivinin sağlama toplamı kontrol edildi. Fotoğraf arşivinden seçilen bölümlerin başlıkları ve boyutları denetlendi. Tüm fotoğraf arşivinin özeti doğrulanmadı.
2. FastMRZ 3.1.1 ve Tesseract ile çalışan servis, fotoğraf başına her yol için bir istek aldı. Belge köşeleri ve alan etiketleri isteklere eklenmedi. HTTP hataları başarı paydasında yer alır. Boş alanlar yalnızca 200 yanıtlarındaki null değerlerdir.
3. Süreler ısınmış tek işçide sıralı gönderilen yerel isteklerin tamamını kapsar. p95 sıralı 298 sürenin 284. değeridir. Fotoğraf indirme ve servis açılışı dahil değildir. İşlemci yükü değişebildiğinden süreler bulut performansını göstermez.
4. Belirsizlik için her ülkenin belge sayısı sabit tutularak 10.000 kez yerine koymalı örnekleme yapıldı. Her belgenin yedi alanı birlikte tutuldu. Yüzdelik aralık bu örneklemin değişkenliğini gösterir. Dört ülkenin örnek pasaportlarından çıkan sonuçlar farklı ülkelere veya gerçek belgelere doğrudan genellenemez.
5. Bu sonuçlar görüldükten sonra yeni bir yöntemi aynı 298 belge üzerinde geliştirmek bağımsızlık avantajını ortadan kaldırır. Bir sonraki bağımsız değerlendirme için yeni belgeler ayrılmalıdır.

[Toplu veriler](fullpage-fastmrz.json) · [Belge dağılımı](histogram.json) · [Ölçüm kodu](../../benchmarks/fullpage_holdout.py) · [Önceki 80 belge](../validation80/fastmrz-retry.md) · [Yapay zekâ katkısı](../../docs/AI_USAGE.md)
