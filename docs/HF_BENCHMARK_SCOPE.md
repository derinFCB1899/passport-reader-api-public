# OCR sıralamaları pasaport okuma hakkında ne söylüyor?

14 Aralık 2026 · [Daniel van Strien’in Hugging Face koleksiyonundaki](https://huggingface.co/collections/davanstrien/ocr-leaderboards) yedi kaydın hiçbirinde aynı TD3 pasaport fotoğrafları üzerinde hem yedi alanın doğruluğunu hem de doğrulanamayan alanları boş bırakma başarısını ölçen bir sıralama bulamadık. Hedef alanlar ad, soyadı, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve son geçerlilik tarihi.

| Kaynak | Ölçüm | Pasaport için kullanım |
| --- | --- | --- |
| [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench) | 1.403 PDF’nin Markdown çıktısında metin ve yapı için 7.010 kontrol | Kısmen yararlı. Alanların doğru sırada okunmasını sınamak için örnek sunuyor. Geçen kontrol oranından eksiksiz pasaport sayısı çıkarılamaz. |
| [ParseBench](https://huggingface.co/datasets/llamaindex/ParseBench) | Eksik ve fazladan sözcükler, rakam sıklığı, tablo ve sayfa düzeni | Hata analizi için yararlı. Örneğin `12` ve `21` aynı rakam sıklığına sahip. Numarayı doğrulamak için tam eşleşme gerekir. |
| [Real5-OmniDocBench](https://huggingface.co/datasets/PaddlePaddle/Real5-OmniDocBench) | Aynı sayfaların tarama, eğrilik, ekran fotoğrafı, ışık ve eğik çekim koşullarında okunması | Telefon fotoğraflarındaki hataları ayırmak için en yararlı kaynak. Genel puana formül ve tablo başarısı da giriyor. |
| [BHL OCR](https://huggingface.co/spaces/finebooks/bhl-ocr-leaderboard) | 18. ve 19. yüzyıl kitaplarında karakter hata oranı (CER), tekrarlar ve az metinli sayfalardaki eklemeler | Boş bölgelere metin uydurma testine fikir veriyor. [Tablodaki güven aralıkları](https://finebooks-bhl-ocr-leaderboard.static.hf.space/index.html) kitaplar üzerinden hesaplanıyor. Tek bir alanın doğruluk olasılığını vermiyor. |
| [slOCR](https://huggingface.co/spaces/valira-ai/slo-ocr-benchmark) | Slovence belgelerde karakter ve sözcük hataları, özel harfler ve yapı. [Genel puan altı kategorinin ortalaması](https://huggingface.co/spaces/valira-ai/slo-ocr-benchmark/blame/main/app.py). | Sınırlı. Adlardaki harf hatalarını ayrı incelemek için yararlı. Genel puan pasaport okuyucusu seçmeye yetmez. |
| [Icelandic OCR](https://huggingface.co/spaces/Sigurdur/icelandic-ocr-leaderboard) | İzlandaca belgelerde [iki ayrı CER hesabı](https://sigurdur-icelandic-ocr-leaderboard.static.hf.space/index.html) büyük/küçük harf ve noktalama farklarını koruyor veya normalleştiriyor. | Sınırlı. Karşılaştırma öncesi hangi karakter farklarının kabul edileceğini belirlemek için örnek sunuyor. |
| [Tibetan OCR](https://huggingface.co/spaces/BDRC/tibetan-ocr-leaderboard) | [BDRC’nin canlı tablosu](https://bdrc-tibetan-ocr-leaderboard.static.hf.space/index.html) 472 Tibetçe sayfanın CER ortalamasını alıyor. Çıktısız sayfaya %100 hata yazıyor. | Alan seçimi için uygun değil. Koleksiyon özetindeki satır tanımı yanıltıcı. Sayfayı atlamak ile okunamayan bir alanı boş bırakmak farklı kararlar. |

## Pasaport okuyucularını nasıl karşılaştırmalı?

[MIDV-2020 pilotunda](../results/midv-pilot.md) aynı belgelerin temiz görüntüleriyle telefon fotoğraflarını ayrı inceleyin. Düşük CER tek başına yeterli olmaz. Pasaport numarasındaki tek yanlış karakter bile belgenin 7/7 doğru sayılmasını engeller.

[Yedi alan testinde](../results/seven-fields.md) okunabilir alanlarda doğru, yanlış ve boş sonuçları ayrı sayın. Doğrulanamayan alanlarda ise değer döndürülen alan sayısını bu alanların toplamına bölün. Tüm alanları `null` bırakan bir model bu son ölçümde sıfır hata alabilir ve okunabilir alanların hiçbirini kurtaramayabilir.
