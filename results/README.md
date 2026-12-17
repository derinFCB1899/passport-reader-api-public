# Pasaport okuma deneyleri

Güncel API’nin yeni pasaportlarda nasıl çalıştığı için [MIDV-500 bağımsız testiyle](external500/README.md) başlayın. Protokol ve sayısal sonuçlar aynı klasörde. [Ana sayfada](../README.md) kurulum ve örnek istek var.

## Hangi ölçüm hangi soruyu yanıtlıyor?

| Soru | Deney | Girdi |
|---|---|---|
| Modeli nasıl seçtik? | [Eşleştirilmiş pilot](../docs/STUDY8.md) ve [model puanları](study8/summary.csv) | 20 belgenin şablonları ve fotoğrafları |
| İki okuyucuyu birlikte kullanmak faydalı mı? | [FastMRZ, PP-OCRv6 Medium ve birleşik yöntem](validation80/README.md) | 80 belgenin etiketli MRZ kırpımları |
| Konumu otomatik bulunca ne değişiyor? | [İlk tam sayfa deneyi](validation80/fastmrz-release.md) ve [yeniden okuma](validation80/fastmrz-retry.md) | Aynı 80 belgenin özgün fotoğrafları |
| İlk sürüm yeni belgelerde ne yaptı? | [İlk bağımsız test](holdout298/README.md) ve [referans incelemesi](holdout298/analysis.md) | 298 farklı MIDV-2020 pasaportu |
| Hata incelemesinden sonra ne kazandık? | [Perspektif düzeltme](geometry/README.md) ve [yansıma analizi](glare/README.md) | Aynı 298 fotoğraf, geliştirme amaçlı tekrar |
| Son sürüm başka belgelere genellendi mi? | [Yeni test protokolü](external500/protocol.md), [rapor](external500/README.md) ve [ölçümler](external500/scores.json) | 10 yeni MIDV-500 pasaportu, 80 ana ve 20 ek çekim |
| Demo yolu kayıtlı JPEG’leri okuyabildi mi? | [Yöntem ve kapsam](validation80/demo-phone.md) ve [sonuçlar](validation80/demo-phone.json) | MIDV-2020’deki 80 doğrulama fotoğrafıyla yerel tekrar. HEIC dönüşümü ve Render bu ölçümün dışında. |

## Sonuçları okuma

- **Alan doğruluğu** doğru değer sayısının beklenen toplam alan sayısına oranıdır. Yedi alanlı testte bu payda görüntü sayısının yedi katıdır.
- **Dolu alanlarda doğruluk** yalnızca değer dönen alanları kapsar. Okunamayan alanların sayısını da inceleyin.
- **Tam doğru çekim** yedi alanın da referansla eşleştiği görüntüdür. Bir belgenin farklı çekimleri birden fazla kimlik sayılmaz.
- **Hazır kırpımlar** satır bulma aşamasını atlar. Tam sayfa API ölçümlerinde servis görüntüden MRZ konumunu kendisi bulur.

## Diğer deneyler

[Ön işleme](preprocessing.md) · [Tesseract ve görsel dil modelleri](comparison.md) · [Yedi alanla sınırlı karşılaştırma](seven-fields.md) · [Örnek belgelerin kaynakları](../evaluation/README.md) · [Colab defterleri](../notebooks/)

Yeni MIDV deneylerinin kaynak fotoğrafları ve istek başına ara kayıtları yerel `private/` klasöründe kalır. Depoda yayımlanan toplu raporlar [ölçüm betiklerine](../benchmarks/) ve ilgili protokollere eşlik eder.
