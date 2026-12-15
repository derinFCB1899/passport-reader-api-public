# Yansıma altında hangi alanlar okunabildi?

15 Aralık 2026 · MIDV-2020 · FastMRZ · Yerel API

[Önceki sürümün](../geometry/README.md) yansımalı çekimlerde tamamen boş bıraktığı **17 fotoğrafın 6’sından 32 doğru alan** alındı. Bu 17 örnekte yanlış alan çıkmadı. Kalan 87 alan boş bırakıldı. En zor alan ad oldu. Adın nerede bittiğini gösteren işaretler görünmeyince sistem okunabilen harflerle yetinip bir isim üretmiyor.

| Sonuç | Belge | Doğru alan |
|---|---:|---:|
| Yedi alanın tamamı | 2 | 14 |
| Ad dışında altı alan | 1 | 6 |
| Soyad, pasaport numarası, uyruk ve doğum tarihi | 3 | 12 |
| Hiçbir alan doğrulanamadı | 11 | 0 |
| **Toplam** | **17** | **32 / 119 (%26,89)** |

Bu grupta en az bir alanı doğru okuma oranı %35,29, yedi alanın tamamını doğru okuma oranı %11,76 oldu. Yedi alanın doğru olması, 88 karakterlik MRZ’nin tümünün doğrulandığı anlamına gelmez.

## Tüm fotoğraflarda etkisi

| Ölçüt | Önce | Sonra |
|---|---:|---:|
| Yansımalı 28 fotoğraftaki doğru alan | 77/196 (%39,29) | 109/196 (%55,61) |
| Yansımalı fotoğraflarda yedi alanı doğru belge | 11/28 | 13/28 |
| 298 fotoğraftaki doğru alan | 1.890/2.086 (%90,60) | 1.922/2.086 (%92,14) |
| Dolu alanlarda doğruluk | %99,37 | %99,38 |
| Referanstan farklı alan | 12 | 12 |
| Boş alan | 184 | 152 |
| Yedi alanı doğru belge | 266/298 (%89,26) | 268/298 (%89,93) |
| Tamamen boş belge | 26 | 20 |

Tam sayfa fotoğrafların tümü aynı sırayla `POST /v1/passports/extract` yoluna gönderildi. 298 yanıtın tamamı HTTP 200 döndü. Fotoğrafların, referansların ve model ağırlıklarının özet değerleri karşılaştırıldı. Önceden doğru olan 1.890 alanın tamamı korundu. Yalnızca 32 boş alan doğruya döndü. Önceki [referans uyuşmazlıkları](../holdout298/analysis.md) aynı şekilde puanlandı.

Yuvarlama öncesi sayılarla alan doğruluğu yansımalı grupta **16,33 yüzde puan**, tüm grupta **1,53 yüzde puan** yükseldi. Yedi alanı doğru belge oranının %90’ı aşması için 298 belgede en az 269 tam doğru sonuç gerekir. Bu ölçümde bir belge eksik kaldı.

## Yansıma ve okunabilirlik

17 fotoğraf ayrıca `POST /extract` üzerinden gönderildi. `validation.quality` içinde **17 yansıma şüphesi ve 17 yeniden çekim önerisi** geldi. Altı görüntüde MRZ kısmen okunabildi, 11’inde okunamadı. Hiçbirinde ham MRZ döndürülmedi. İki fotoğrafta istenen yedi alan okunabilse de MRZ’nin kalan kısmı belirsiz olduğu için çekim önerisi korundu. Genişletilmiş yanıtta dört haneli yıl doğrulama kuralı devam ediyor.

Bu 17 fotoğraf özellikle yansıma grubundan seçildi. Buradan algılayıcının yanlış alarm oranını veya tüm çekimlerdeki doğruluğunu hesaplayamayız.

## Görüntü iyileştirme tek başına ne sağladı?

Ayrı bir tanı deneyinde, sağlanan köşeler ve satır koordinatlarıyla aynı 17 fotoğraftan 34 satır kırpıldı. Her satır 640 × 32 piksele getirildi. Her yöntemde aynı FastMRZ ağı bir kez çalıştı. Karakter hata oranı, satır bazındaki ekleme, silme ve değiştirme sayılarının 1.496 referans karaktere bölünmesiyle hesaplandı. Bu deneydeki hazır kırpımlar API’ye verilmedi.

| Görüntü | Hata | Karakter hata oranı | Kusursuz satır | Griye göre daha iyi / eşit / daha kötü belge |
|---|---:|---:|---:|---:|
| Gri tonlama | 148 | %9,89 | 5/34 | — |
| Yerel detay güçlendirme | 150 | %10,03 | 4/34 | 5 / 4 / 8 |
| Morfolojik kontrast (black-hat) | 164 | %10,96 | 2/34 | 2 / 7 / 8 |

Hiçbir yöntem tek başına iki satırı da kusursuz okuyamadı. Her iki filtre de bazı fotoğraflarda fayda sağladı, toplamda hata sayısı arttı. Bu nedenle gri tonlama ilk okuma olarak kaldı. API’deki kazanım, ek görünümler, bölgesel kırpma ve alan bazında doğrulamanın birlikte uygulandığı sürüme aittir. Her adımın katkısını ayrı belirlemek için aynı API akışında adımları tek tek devre dışı bırakmak gerekir.

## Sistem neyi kabul ediyor?

1. Olağan okuma ve perspektif düzeltme sonuç vermediğinde en fazla dört olası MRZ konumu incelenir. İki satırdaki 44’er konumun parlaklığı ve yerel kontrastı özgün görüntüde ölçülür. Yan yana soluk hücreler olası yansımayı işaretler.
2. İki kırpım yüksekliği kullanılır. Her birinin özgün ve iki farklı kontrast ayarlı hali okunur. Örtülü hücreler devre dışı kalır. Hizalanan okumalar uyuşmalı ve karakter en az üç okumada 0,98 veya üstünde model puanı almalıdır. Bu eşik doğruluk olasılığı vermez.
3. Satır sonu bozulmuşsa ilk 28 veya 20 konum ayrıca denenir. Bu parçanın iki özgün okumayla da uyuşması gerekir. Pasaport numarası, doğum ve son geçerlilik tarihinden en az ikisi biçim ve kontrol basamağı koşullarını geçmelidir. Birleşik kontrol başarısızsa aday reddedilir. Hesaplanamadığında sonucu bilinmiyor olarak kalır.
4. Görünen ayraçlar adların sınırlarını belirler. Farklı adaylar çeliştiğinde sonuç üretilmez. Görsel alandaki çelişki ilgili değeri boş bırakır. Eksik karakterler üretilmez. [Karar kuralları](../../docs/RELIABILITY.md) ve [uygulama](../../passport_reader/glare.py) bu adımları açıklar.

## İşlem süresi ve ölçüm sınırı

| Yerel HTTP süresi | Önce | Sonra |
|---|---:|---:|
| 298 fotoğraf, medyan | 2,16 sn | 3,05 sn |
| 298 fotoğraf, ortalama | 2,66 sn | 3,73 sn |
| 298 fotoğraf, p95 | 5,91 sn | 7,93 sn |
| Zor 17 fotoğraf, medyan | 4,18 sn | 5,30 sn |
| Önceden tam doğru 266 fotoğraf, medyan | 2,12 sn | 2,92 sn |

Ölçümler aynı Windows bilgisayarda farklı zamanlarda, tek işçiyle yapıldı. Önceden tam okunan belgelerde de süre arttı. Tüm gecikmeyi yansıma işlemine yükleyemeyiz. Render’da ölçüm yapılmadı.

**Bu bir geliştirme karşılaştırmasıdır.** Önceki testteki hatalar tasarıma yön verdi. Ülkeye göre tabakalı, belge düzeyinde 10.000 bootstrap örneklemesiyle alan doğruluğunun %95 aralığı %89,12–%94,92 oldu. Bu aralık aynı fotoğraflarla geliştirme yapılmasının yaratabileceği yanlılığı kapsamaz. Yeni belgelerde %90 eşiğinin aşıldığı henüz gösterilmedi. [İlk bağımsız ölçüm](../holdout298/README.md) %85,23 olarak korunuyor.

Bir sonraki deneyde farklı belgelerle ilk çekim ve yansıma uyarısından sonraki ikinci çekim eşleştirilmeli. Yansımasız kontrol görüntüleri de eklenerek gereksiz yeniden çekim oranı ölçülmeli.

## Tekrarlanabilirlik

- [API ölçümü](comparison.json) ve [kırpım ölçümü](crops.json) sayısal sonuçları içerir. Belge metinleri ve görüntüler bu dosyalara yazılmaz.
- [API deneyi](../../benchmarks/glare_study.py) için MIDV arşivleri, önceki sürümün yerel `private/midv2020/geometry/test.jsonl` kaydı ve aynı anahtarla yapılandırılmış yerel FastMRZ sunucusu gerekir. `python -m benchmarks.glare_study` komutu 298 fotoğrafı ve ek 17 kalite isteğini çalıştırır. [Filtre deneyi](../../benchmarks/glare_crops.py) için `python -m benchmarks.glare_crops` kullanılır. Mevcut sonuçların üzerine yazılmaz. Yeni deneme için ayrı bir çıktı dizini seçin.
- 122 otomatik test geçti. Yerel paket kontrolünde gizlenen 9 alanın tümü boş kaldı. Görünen 47 alanın 35’i doğru, 12’si boştu. Çelişkili pasaport numarası döndürülmedi.
- [Yapay zekâ katkısı](../../docs/AI_USAGE.md) · [Yayın durumu](../../docs/RENDER.md)
