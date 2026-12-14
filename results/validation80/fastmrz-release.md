# Pasaport fotoğrafından JSON'a · FastMRZ API ölçümü

**15 Aralık 2026 · Yerel HTTP deneyi**

Görüşme demosu için önerilen yol `POST /v1/passports/extract`. Tam sayfa fotoğraflarda **459/560 alan doğru (%81,96)**. 64 belgede yedi alanın tamamı doğru, 14 belgede yedi alanın tamamı boş. En az bir yanlış değer içeren belge sayısı 1. Bu sonuçla kullanım kapsamını örnek belgelerle sınırlıyoruz.

## Deney

[MIDV-2020](https://zenodo.org/records/18786808) doğrulama kümesinden Azerbaycan, Yunanistan, Letonya ve Sırbistan'a ait 80 farklı örnek pasaport kullanıldı. Aynı 80 özgün JPEG iki API yoluna sırayla gönderildi. Bunlar 80 farklı belgeye ait 160 istek. Modele alan etiketi, köşe koordinatları veya hazır MRZ kırpımı verilmedi. Referanslar yalnız puanlama için kullanıldı.

FastMRZ 3.1.1 iki MRZ satırını arar ve iki farklı kırpımla okur. Bunlar aynı modelin ilişkili ölçümleridir. Alt satırlar uyuşmalı ve TD3 kontrol basamakları geçmelidir. Üst satırdaki belirsizlik isimlerin boş bırakılmasına yol açabilir. Tesseract, sayfanın görsel bölümünü okur. Yedi alanlı yolda görsel çelişki varsa ilgili alan boş bırakılır. Bu kontroller belgenin gerçekliğini doğrulamaz.

## Sonuçlar

| Yol | HTTP 200 | Doğru | Yanlış | Boş | Doğru / 560 | Tam belge | Medyan / p95 (sn) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `/v1/passports/extract` | 80/80 | 459 | 1 | 100 | %81,96 | 64/80 | 3,00 / 11,02 |
| `/extract` | 80/80 | 327 | 1 | 232 | %58,39 | 0/80 | 2,61 / 3,71 |

Dolu değerler içinde doğruluk sırasıyla %99,78 ve %99,70. Boşlar bu metriği düşürmediği için asıl ölçütü tüm beklenen alanlar üzerinden hesapladık. HTTP hataları tam belge ve alan başarısını düşürür. Boş sayısı yalnızca 200 dönen yanıtlardaki `null` değerleridir. Gecikmeler tek bilgisayarda, ısınmış tek işçiyle, sıralı isteklerde ölçüldü. Aynı makinede başka testler de çalıştığı için süreleri yaklaşık kabul edin. Bulutun ilk açılış süresini içermez.

| Alan | Yedi alanlı doğru | Yanlış | Boş | Genişletilmiş doğru | Yanlış | Boş |
|---|---:|---:|---:|---:|---:|---:|
| Ad | 65 | 0 | 15 | 65 | 0 | 15 |
| Soyad | 64 | 1 | 15 | 64 | 1 | 15 |
| Pasaport numarası | 66 | 0 | 14 | 66 | 0 | 14 |
| Uyruk | 66 | 0 | 14 | 66 | 0 | 14 |
| Doğum tarihi | 66 | 0 | 14 | 0 | 0 | 80 |
| Cinsiyet | 66 | 0 | 14 | 66 | 0 | 14 |
| Son geçerlilik tarihi | 66 | 0 | 14 | 0 | 0 | 80 |

Yedi alanlı yol MRZ'de yazılı altı tarih hanesini döndürür. Genişletilmiş yol yüzyıl doğrulanamadığında tarihi boş bırakabilir. Karşılaştırmada dönen ISO tarihlerin sadece YYMMDD kısmı değerlendirildi. Ek alanlar puanlanmadı.

## Sonucu hangi hatalar belirledi?

- **Boş alanların 98'i aynı 14 belgeden geliyor.** Bunlarda hiçbir alan dönmedi. Otomatik konumlandırma, okuma ve doğrulama adımlarındaki kayıpları ayırmak bir sonraki deneyin önceliği. Toplam sayılar tek başına kök nedeni göstermiyor.
- **İki yolda da bir soyad yanlış kabul edildi.** Ad ve soyadın kendi kontrol basamağı yok. Aynı modelin iki kırpımda anlaşması hatasızlık garantisi vermiyor. Gerçek belge işlemlerinde bu riski gidermeden insan kontrolü kaldırılmamalı.
- **Genişletilmiş yol iki tarihin tamamını boş bıraktı.** Her tarih için 80 boş değer var. Diğer beş alanda iki yolun toplu sayıları aynı. Yedi alanlı yolun fazladan 132 doğru değeri, yazıldığı gibi döndürülen altı haneli tarihlerden geliyor.
- Önceki hazır kırpım deneyine göre tam sayfada 64 daha az doğru alan var (11,43 yüzde puan). Bu fark, modelin yanında kırpım ve kabul kurallarındaki değişiklikleri de içeriyor.

## Yorum ve sınırlar

- [Eski Tesseract sürümü](fullpage-api-baseline.json) aynı sıralı JPEG özetinde iki yolda da 0 doğru alan verdi. Ham yüklemede bir 413, çok parçalı yüklemede bir 413 ve iki 503 görüldü. Sonraki deneyde 8 MiB sınırını aşan tek fotoğraf için sınır 10 MiB oldu. Ayrıca model, konumlandırma, bağımlılıklar ve TestClient yerine yerel HTTP kullanımı değişti. Farkı yalnız modele atfedemeyiz.
- [Önceki çalışmada](summary.csv) hazır kırpımlarla FastMRZ ve birleşik yöntem 523/560 (%93,39), PP-OCRv6 Medium 508/560 (%90,71) doğru verdi. Tam sayfa deneyinde yalnız FastMRZ tabanlı servis ölçüldü. PP-OCRv6 Medium ve birleşik yöntemin tam sayfa performansı henüz ölçülmedi.
- Finlandiya örneği 7/7 doğru. Ad ve soyadı kapalı sentetik örnekte iki isim de boş kaldı, görünen diğer beş alan da kaybedildi. Çelişkili numara kontrolünde genişletilmiş yol numarayı boş bırakıp `conflicting` bildirdi. Bunlar 80 belgelik puana dahil edilmedi.
- Dört ülkeden oluşan doğrulama örneklemi ve az sayıda maskeli kontrol, gerçek kullanımdaki hataları ölçmeye yetmez. 298 belgeli son test kümesine dokunulmadı. Sonraki deneyde yanlış kabul ve gereksiz boş bırakma ayrı izlenmeli.

[Ölçüm çıktısı](fullpage-fastmrz-loopback.json) · [Puanlama kodu](../../benchmarks/fullpage_validation.py) · [Yeniden çalıştırma](../../docs/RELEASE_PLAN.md#rehearse-on-windows) · [Render kurulumu](../../docs/RENDER.md) · [Yapay zekâ katkısı](../../docs/AI_USAGE.md)
