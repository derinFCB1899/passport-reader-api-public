# Eğik ve yansımalı fotoğraflarda MRZ okuma

15 Aralık 2026 · MIDV-2020 · Yedi alanlı API · Yerel HTTP ölçümü

**298 fotoğrafta alan doğruluğu %85,23’ten %90,60’a yükseldi.** Önceki sürümde boş kalan 112 alan doğru okundu. Önceden doğru olan 1.778 alanın tamamı korundu. 12 yanlış alanın durumu değişmedi.

Bu bir **geliştirme karşılaştırmasıdır**. İlk bağımsız test tamamlandıktan sonra bu 298 fotoğraftaki hatalar incelendi. Aynı fotoğrafların tekrar kullanılması, yeni belgelerde %90’ın aşılacağını göstermeye yetmez. Önceki ölçüm ve [iki olası referans hatası](../holdout298/analysis.md) olduğu gibi korundu.

## Ölçüm sonuçları

| 298 fotoğraf | Önce | Sonra |
|---|---:|---:|
| Doğru alan / beklenen | 1.778 / 2.086 | 1.890 / 2.086 |
| Doğru alan oranı | %85,23 | %90,60 |
| Dolu alanlarda doğruluk | %99,33 | %99,37 |
| Yanlış alan | 12 | 12 |
| Boş alan | 296 | 184 |
| Yedi alanı doğru belge | 250 (%83,89) | 266 (%89,26) |
| Hiçbir alanı dolmayan belge | 42 | 26 |
| En az bir yanlış alan içeren belge | 4 | 4 |
| Ortalama süre | 2,88 sn | 2,66 sn |
| Medyan süre | 2,47 sn | 2,16 sn |
| p95 | 5,55 sn | 5,91 sn |

Medyan düşerken en yavaş istekleri yansıtan p95 yükseldi. Bu sürüm yalnızca zor örneklerde ek işlem yapıyor. Ölçümler farklı zamanlarda, paylaşılan bir Windows bilgisayarda yapıldı. Bu nedenle medyandaki düşüşü yöntemin hız kazancı olarak yorumlamıyoruz. Bulut gecikmesi ölçülmedi.

## Kazanç nereden geldi?

| Koşul | Belge | Önce doğru alan | Sonra doğru alan | Yeni tam doğru belge | Hâlâ tamamen boş |
|---|---:|---:|---:|---:|---:|
| Perspektif | 60 | 306/420 (%72,86) | 369/420 (%87,86) | 9 | 7 |
| Yansıma | 28 | 63/196 (%32,14) | 77/196 (%39,29) | 2 | 17 |
| Yazılı zemin | 32 | 203/224 | 224/224 | 3 | 0 |
| Dış mekân | 28 | 174/196 | 181/196 | 1 | 2 |
| Kumaş | 31 | 209/217 | 216/217 | 1 | 0 |
| Klavye, masa ve düşük ışık | 119 | 823/833 | 823/833 | 0 | 0 |

Eğik çekimlerde 16 boş belgeden 9’u tamamen okundu. Yansıma çekimlerinde bu sayı 19’da 2 oldu. Kalan 26 boş belgenin 17’si yansımalı. Görüntüde bilgi kalmadığında yeni çekim istemek en önemli sonraki deney. İlk ve ikinci çekim aynı belgeye ait olmalı. İlk deneme başarısı ile yeniden çekim sonrası başarı ayrı raporlanmalı.

## Uygulama

1. Önceki aşamalar hiçbir doğrulanmış okuma üretmezse [yeni yöntem](../../passport_reader/mrz_geometry.py) çalışır. Kısmi sonuçlar korunur. Önceki aşamadaki adaylar çelişirse işlem durur.
2. Yerel parlaklık ve kontrastla koyu karakter adayları bulunur. Hough dönüşümüyle iki satır aranır. Satırların yönü ve karakter aralığı, sayfa kenarları görünmese bile perspektif dönüşümünü hesaplamak için kullanılır. Boş konumlardaki karakterler doldurulmaz.
3. Farklı yüksekliklerde kırpım ve yerel kontrast düzeltmesi denenir. Bu son aşamada iki görüntüde de tam ve aynı MRZ, geçerli TD3 kontrolleri ve çelişkisiz sonuç gerekir. Görsel bölgedeki uyuşmazlıklar yine ilgili alanı boş bırakabilir.
4. Bu ölçüm birleşik değişikliği değerlendirir. Yansımalı fotoğraflardaki iki ek başarıyı tek başına kontrast filtresine atfedemeyiz.

## Karşılaştırma koşulları

- **80 geliştirme fotoğrafı** üzerinde doğruluk 508/560’tan 529/560’a (%94,46) çıktı. Tam doğru belge sayısı 71’den 74’e çıktı. Tek yanlış alan kaldı. Dört belge tamamen boştu.
- **298 fotoğraf** üzerinde belge düzeyinde, ülkeye göre tabakalı 10.000 bootstrap örneklemesinde %95 aralık %87,20–%93,72 oldu. Bu aralık aynı belgelerin geliştirmede kullanılması nedeniyle oluşabilecek yanlılığı kapsamaz.
- [Ölçüm aracı](../../benchmarks/geometry_comparison.py) sıralı fotoğraf özetlerini, referansları ve çalışma ortamını kontrol eder. Yalnızca `POST /v1/passports/extract` ölçüldü. 378 özgün JPEG sunucuya tek tek gönderildi ve tüm yanıtların HTTP durumu 200 oldu. Etiket, hazır satır kırpımı ve belge köşeleri servise gönderilmedi.
- 112 otomatik test geçti. Paket kontrolünde maskelenen dokuz alan boş kaldı. Çelişkili pasaport numarası iki yolda da boş bırakıldı. İsimleri örtülü örnekte görünen diğer beş alan da hâlâ boş kaldı.

[80 fotoğrafın ölçümü](validation.json) · [298 fotoğrafın ölçümü ve alan geçişleri](test.json) · [İlk bağımsız test](../holdout298/README.md) · [Yapay zekâ katkısı](../../docs/AI_USAGE.md)
