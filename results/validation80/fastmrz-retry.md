# FastMRZ · Tekrar denemelerden önce ve sonra

15 Aralık 2026 · MIDV-2020 doğrulama kümesi · Yerel HTTP ölçümü

Yedi alanlı API, 560 alanda **508 doğru (%90,71)** verdi. Önceki ölçüme göre 49 ek doğru alan var. Yedi alanın tamamı 71 belgede doğru (%88,75).

## `/v1/passports/extract`

| Sürüm | Doğru | Yanlış | Boş | Doğru / 560 | Dolu alanlarda doğruluk | Tam belge | Tümü boş belge | Medyan (sn) | p95 (sn) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Önce | 459 | 1 | 100 | %81,96 | %99,78 | 64/80 | 14 | 3,00 | 11,02 |
| Sonra | 508 | 1 | 51 | %90,71 | %99,80 | 71/80 | 7 | 3,91 | 9,39 |

Doğru alan oranı 8,75 yüzde puan arttı. Medyan 3.000,57 ms’den 3.905,28 ms’ye çıktı (%30,15 artış). p95 bu koşuda %14,79 düştü.

## `/extract`

| Sürüm | Doğru | Yanlış | Boş | Doğru / 560 | Dolu alanlarda doğruluk | Tam belge | Tümü boş belge | Medyan (sn) | p95 (sn) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Önce | 327 | 1 | 232 | %58,39 | %99,70 | 0/80 | 14 | 2,61 | 3,71 |
| Sonra | 362 | 1 | 197 | %64,64 | %99,72 | 0/80 | 7 | 3,93 | 9,41 |

Doğru alan oranı 6,25 yüzde puan arttı. Medyan %50,17 arttı. p95 süresi 5,70 saniye uzadı. İki yoldaki p95 değişimleri zıt yönde olduğundan tek ölçümden genel bir hızlanma sonucu çıkarılamaz.

## Yedi alanlı API sonuçları

| Alan | Önce doğru | Sonra doğru | Sonra yanlış | Sonra boş |
|---|---:|---:|---:|---:|
| Ad | 65 | 72 | 0 | 8 |
| Soyad | 64 | 71 | 1 | 8 |
| Pasaport numarası | 66 | 73 | 0 | 7 |
| Uyruk | 66 | 73 | 0 | 7 |
| Doğum tarihi | 66 | 73 | 0 | 7 |
| Cinsiyet | 66 | 73 | 0 | 7 |
| Geçerlilik sonu | 66 | 73 | 0 | 7 |

## Yöntem

İki sürüm aynı sıralı 80 özgün JPEG üzerinde ölçüldü. Her sürümde iki yola toplam 160 istek gönderildi. Tüm istekler HTTP 200 döndü. Veri özeti, yükleme sınırları (10 MiB ve 16 milyon piksel), Python, kaydedilen paket sürümleri ve işlemci eşleşti. Uygulama Windows üzerinde tek işçi ile çalıştı. İşlem süresi ısınmış yerel servise sıralı HTTP isteğinin gönderilmesinden yanıtın alınmasına kadar ölçüldü. p95, 80 sürenin küçükten büyüğe sıralanmış 76. değeridir.

İlk MRZ okuması doğrulanabilir alan üretmezse okuyucu satır yüksekliğini %78 ve %69 oranlarında koruyan iki dar kırpımı, daha küçük görüntü ölçeklerini ve en fazla beş olası sayfa sınırını dener. Doğrulanmış kısmi sonuç korunur. Çelişen adaylardan alan birleştirilmez. Ek okumalarda da iki görünüm, TD3 kontrol basamakları ve görsel çelişki denetimi kullanılır. Başarılı ilk okumaya yeni OCR çağrısı eklenmez.

Genişletilmiş yol, dört haneli yılı doğrulayamadığında tarihi boş bırakır. Yedi alanlı yol MRZ üzerinde yazılı altı haneyi döndürür. Bu iki yol ayrı değerlendirilmelidir.

## Ek kontroller

104 otomatik test geçti. Ayrı klasördeki paket üzerinden gönderilen Finlandiya örneğinde yedi alan doğruydu. Sekiz geliştirme örneğinde 47 görünür alanın 35’i doğru, 12’si boştu. Dokuz gizli alanın tamamı boş kaldı. Adları maskeli örnekte diğer beş alanı da kaybettik. Çelişkili numara iki yolda da boş kaldı. Bu kontroller 80 fotoğrafın sonuçlarına eklenmedi.

## Sınırlar

Ek denemeler aynı 80 fotoğraftaki kayıplar incelenerek seçildi. Sonuçlar bağımsız test başarısı olarak yorumlanamaz. Ayrılmış 298 belge kullanılmadı. Süreler paylaşılan bilgisayarda ayrı zamanlarda yapılan tekil koşulara aittir. Donanım yükü değişebilir. Bulut performansı ölçülmedi.

[Önceki ham ölçüm](fullpage-fastmrz-loopback.json) · [Yeni ham ölçüm](fullpage-fastmrz-retry.json) · [Ölçüm kodu](../../benchmarks/fullpage_validation.py) · [Yerelde yeniden çalıştırma](../../docs/RELEASE_PLAN.md#rehearse-on-windows)
