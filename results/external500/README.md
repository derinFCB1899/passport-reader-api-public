# Yeni pasaportlarda %90 eşiği aşıldı mı?

15 Aralık 2026 · MIDV-500 · FastMRZ · Yerel yedi alanlı API

**Hayır.** Önceden belirlenen ana testte 560 alanın 427’si doğru okundu (**%76,25**). 80 karenin 61’inde yedi alanın tamamı doğruydu. Kalan 19 karede API tüm alanları boş bıraktı. Yanlış bir değer döndürmedi. %90’ı aşmak için 78 doğru alan daha gerekiyordu.

[Önceki %92,14](../glare/README.md) aynı belgeler üzerinde geliştirme yapılırken ölçülmüştü. Yeni testte farklı çekimler, farklı cihazlar ve farklı belge örnekleri var. İki ölçüm arasındaki 15,89 yüzde puanlık farkı tek bir değişkenle açıklayamayız. API, model ağırlıkları ve çalışma ayarları iki koşuda aynıydı.

## Hangi çekimlerde okunabildi?

[Önceden belirlenen protokole](protocol.md) göre 10 ülkeden birer yeni pasaport kullanıldı. Her pasaportun sekiz ana ve iki ek çekimi var. Bu nedenle **bağımsız belge sayısı 10**. Arşivden her video için 15. kare seçildi. Tekrarlanan çekimler birbirinden bağımsız belge sayılmadı.

| Koşul | Tam doğru kare | Doğru alan | Yanlış | Boş | Alan doğruluğu |
|---|---:|---:|---:|---:|---:|
| Masa | 19/20 | 133/140 | 0 | 7 | %95,00 |
| Klavye | 15/20 | 105/140 | 0 | 35 | %75,00 |
| Karmaşık arka plan | 15/20 | 105/140 | 0 | 35 | %75,00 |
| Elde | 12/20 | 84/140 | 0 | 56 | %60,00 |
| **Ana test** | **61/80** | **427/560** | **0** | **133** | **%76,25** |
| Kadraj dışına çıkabilen çekimler | 3/20 | 27/140 | 1 | 112 | %19,29 |
| **Tüm çekimler** | **64/100** | **454/700** | **1** | **245** | **%64,86** |

Ana testte dönen 427 değerin hepsi referansla eşleşti. Ancak 133 alan boş kaldığı için %100’ü genel başarı olarak kullanamayız. Ek testte bir karede altı doğru alanla beraber yanlış soyad döndü. Bu nedenle tüm çekimlerde dönen değerler arasındaki doğruluk 454/455 (%99,78). Ek testteki 20 görüntü, sayfanın kısmen kadraj dışında olabileceği çekim koşulundan geliyor. Her karenin ne kadarının görünür olduğu ayrı etiketlenmedi.

### Ülke ve belge çeşitliliği

| MIDV-2020 ile ilişki | Pasaport | Tam doğru kare | Alan doğruluğu |
|---|---:|---:|---:|
| Önceden görülen ülkelerden yeni belgeler | 4 | 25/32 | %78,125 |
| Yeni ülkelerden yeni belgeler | 6 | 36/48 | %75,00 |

Önceden görülen ülkeler Azerbaycan, Yunanistan, Letonya ve Sırbistan. Yeni ülkeler Brezilya, Çekya, Hırvatistan, Macaristan, Moldova ve Ukrayna. İki grupta da %90 aşılmadı. Her pasaport en az dört ana karede tamamen okundu. Sadece bir pasaportun sekiz çekimi de tam doğruydu. Ülke başına bir pasaport bulunduğundan ülke bazında genelleme yapılamaz.

Belge düzeyinde 10.000 bootstrap tekrarında ana alan doğruluğu için %95 aralık **%67,50–%85,00** çıktı. Her tekrarda bir pasaportun sekiz çekimi birlikte örneklendi. Bu aralık küçük örneklemin değişkenliğini özetler. Dünya genelindeki pasaportlara ilişkin bir güvence vermez.

### İkinci çekim neden denenmeli?

Sonuçlar alındıktan sonra her pasaportun aynı tür sahnede farklı telefonlarla çekilen iki karesini eşleştirdik. 40 çiftin 23’ünde iki çekim de tam doğruydu. 15 çiftte yalnızca bir çekim başarılı oldu. Kalan iki çiftte hiçbir alan okunamadı. Böylece **19 boş karenin 15’inin eşinde yedi alan da doğru çıktı**.

Bu gözlem, çekim biçiminin önemli olabileceğini gösteriyor. Farklı telefonlar ve açılar kullanıldığı için yeniden çekim uyarısının etkisini ölçmez. Önerilen takip deneyinde yeni belgeler aynı telefonla çekilmeli. İlk sonuç boşsa kullanıcıya yeniden çekim önerilmeli. İlk deneme, ikinci deneme sonrasındaki toplam başarı, yanlış değerler ve toplam süre ayrı raporlanmalı. Bu 10 belge bundan sonra yalnızca geliştirme ve geriye dönük kontrollerde kullanılmalı.

## İşlem süresi

| Yerel HTTP istekleri | Medyan | Ortalama | p95 |
|---|---:|---:|---:|
| 80 ana çekim | 3,55 sn | 4,93 sn | 11,47 sn |
| 20 zor kadraj | 8,98 sn | 8,44 sn | 12,82 sn |
| 100 çekim | 3,95 sn | 5,63 sn | 11,68 sn |

100 isteğin tümü HTTP 200 ile sonuçlandı. Kayıpsız TIFF–PNG dönüşümü ölçülen sürenin dışında. Süreler Windows üzerinde tek işçili yerel HTTP servisine ait. Bulut performansı ölçülmedi.

## Denetim ve kaynaklar

- [MIDV-500 arşivleri](https://zenodo.org/records/18504926) ve [Arlazarov ve diğerleri, 2019, Tablo 2](https://arxiv.org/pdf/1807.05786#page=3) çekim türlerini ve iki telefonu tanımlar. Referans MRZ satırları yayıncının etiketlerinden alındı. Önceki MIDV-2020 pasaportlarının 400 etiketi ve yerel geliştirme profilleriyle numara veya ad, soyad, doğum tarihi eşleşmesi bulunmadı. Üçüncü taraf model eğitim verilerinin tamamını denetleyemedik.
- [Çalışma koşulları ve dosya özetleri](frozen.json) ilk API isteğinden önce kaydedildi. TIFF kareleri arşivden CRC kontrolüyle okundu, PNG dönüşümünde piksel eşitliği doğrulandı. API yalnızca tam görüntüyü aldı. Etiketler, hazır kırpımlar veya koordinatlar gönderilmedi.
- [Ana ve ek sonuçlar](scores.json) · [Çekim çiftleri](pairs.json) · [Yapay zekâ katkısı](../../docs/AI_USAGE.md)

### Ölçümü yerelde tekrarlama

[Windows kurulumundaki](../../docs/RELEASE_PLAN.md#rehearse-on-windows) korumalı FastMRZ servisi 8000 portunda çalışırken aynı ortam değişkenleriyle aşağıdaki komutları kullanın. Başlatma örneğinde bu adımları `try` bloğunda, `scripts.check_staging` sonrasında çalıştırabilirsiniz. İlk komut önceki belgelerle çakışmayı denetlemek için MIDV-2020 şablon arşivini doğrular ve yoksa indirir. İkinci komut MIDV-500 arşivlerinden yalnızca gereken bölümleri alır.

```powershell
.\.venv-release\Scripts\python.exe -c "from benchmarks.midv_data import midv_archive; midv_archive('private/midv2020', 'templates')"
.\.venv-release\Scripts\python.exe -m benchmarks.external_fetch
.\.venv-release\Scripts\python.exe -m benchmarks.external_midv --replay
.\.venv-release\Scripts\python.exe -m scripts.external_pairs --replay
```

`--replay` ölçümleri `private/external/replay/` altında tutar ve yayımlanmış sonuçların üzerine yazmaz. Okuyucu, paketler, Tesseract sürümü, görseller ve referanslar [sabitlenmiş koşullarla](frozen.json) uyuşmalıdır. Bu tekrar bağımsız test sayılmaz. Eşleştirme betiği ilk ölçümde gözlenen tam doğru veya tamamen boş yanıtları incelemek için yazıldı. Karma sonuçlar oluşursa hesaplama durur.
