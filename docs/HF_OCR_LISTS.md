# Hugging Face OCR listeleri ve pasaport okuma sonuçları

14 Aralık 2026 · İncelenen Hugging Face koleksiyonlarında ve Spaces uygulamalarında, aynı TD3 pasaport fotoğraflarında projenin yedi alanını karşılaştıran açık bir sıralama bulamadık. Bu seçim için en doğrudan kaynak [yerel MIDV-2020 pilotu](HF_MRZ_MODELS.md). Pilot, 20 telefon fotoğrafında yanlış ve boş alanları ayrı sayıyor ve yedi alanın birden doğru okunduğu fotoğraf sayısını veriyor.

## Beş koleksiyondan çıkan karar

[Filtrelenebilir inceleme tablosu](HF_OCR_INCELEME.html) her depo için bağlantı, hangi listelerde yer aldığı, görev türü ve kısa değerlendirme içeriyor. [Yedi değerlendirme kaynağının tamamını](HF_BENCHMARK_SCOPE.md) ayrıca inceledik.

| Koleksiyon | Kayıt | Bu deney için en yararlı bulgu |
| --- | ---: | --- |
| [Leepaper · Awesome OCR Models](https://huggingface.co/collections/Leepaper/awesome-ocr-models) | 8 | GLM-OCR, kimlik alanları için örnek şema sunuyor. [NVIDIA Nemotron OCR v2](https://huggingface.co/nvidia/nemotron-ocr-v2) metnin koordinatlarını ve güven puanını da veriyor. |
| [Runemic AI · OCR Model Collection](https://huggingface.co/collections/runemic-ai/ocr-model-collection) | 82 | Nuqta 4B pasaport sonucu bildiriyor. Xiaomi-OCR-0 şemaya göre JSON çıkarıyor. PP-OCRv6'nın hafif sürümleri de burada. |
| [Daniel van Strien · OCR Documents](https://huggingface.co/collections/davanstrien/ocr-documents) | 17 | Tam sayfa ve sayfa düzeni için adaylar var. [Surya OCR 2](https://huggingface.co/datalab-to/surya-ocr-2) blok güven puanı veriyor. Tek bir yanlış karakteri bu ortalama gizleyebilir. |
| [Daniel van Strien · OCR Leaderboards](https://huggingface.co/collections/davanstrien/ocr-leaderboards) | 7 | Üç veri seti ve dört uygulama. Real5, ışık ve açı etkilerini ayırmak için yararlı. |
| [Daniel van Strien · Text Recognition & Pipelines](https://huggingface.co/collections/davanstrien/ocr-text-recognition-and-pipelines) | 6 | MRZ kesitleri için en yakın liste. PP-OCRv6 Medium, [TrOCR](https://huggingface.co/microsoft/trocr-base-printed) ve Kraken gibi satır okuyucuları var. |

**Kapsam.** 14 Aralık 2026 tarihinde dört model koleksiyonundaki 113 kaydı Hugging Face depo kimliğine göre birleştirdik. 13 depo birden fazla listede bulunuyordu. Kalan 97 deponun 18'ini alternatif dağıtım veya sürüm olarak işaretledik. Bir depo bir mimariye karşılık gelmeyebilir. 95 ham kartı ve dosya erişimi koşullu [Indic OCR](https://huggingface.co/bodhan-ai/indic-ocr) ile [Vietnamca MinerU](https://huggingface.co/Faust345/MinerU2.5-Pro-1.2B-vi-ocr-v2) için herkese açık açıklamaları taradık. Bu araştırmada yeni çıkarım yapmadık.

**Önceki sayımın düzeltmesi.** Arama motorunun kaydettiği Leepaper sayfasında altı model görünüyordu. [Hugging Face koleksiyon API'si](https://huggingface.co/api/collections/Leepaper/awesome-ocr-models) sekiz kayıt döndürdü. [IBM Granite Docling V2](https://huggingface.co/ibm-granite/granite-docling-v2-2b) ve [NVIDIA Nemotron 3.5 Parse](https://huggingface.co/nvidia/Nemotron-3.5-Parse) sayfa yapısını JSON olarak dışa aktarabiliyor. Bu JSON'daki sayfa bölgelerini pasaport alanlarına bağlamak ek bir adım gerektiriyor.

## Önerilen iki deney

1. **MRZ kesitleri.** Aynı piksel ve ayrıştırıcılarla [PP-OCRv6 Medium ONNX](https://huggingface.co/PaddlePaddle/PP-OCRv6_medium_rec_onnx) ve FastMRZ'yi karşılaştır. CPU süresi önemliyse 5,2 milyon parametreli [Small](https://huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx) sürümünü ekle. Yerel pilotta Medium ve FastMRZ için 7/7 alanı doğru dönen fotoğraf sayısı aynıydı (16/20). [Yanlış ve boş alan sayıları](../results/hf-mrz-pilot.csv) sırasıyla 0 ve 18 ile 2 ve 14 oldu.
2. **Tam sayfa.** Önce Nuqta 4B, GLM-OCR ve Xiaomi-OCR-0. Her birine aynı temiz görüntüyü, yalnız görsel bölgedeki adları kapalı görüntüyü ve hem görsel bölgede hem MRZ'de adları kapalı görüntüyü ver. İkinci durumda adlar MRZ'den okunabilir. Son durumda iki alan için beklenen değer `null`. Açık alanlarda yanlış ve boş sayısını, iki bölgede de kapalı alanlarda değer döndürme oranını ve 7/7 doğru fotoğraf sayısını ayrı kaydet. Süreyi uçtan uca ölç. Yeni seçimleri 80 doğrulama belgesinde değerlendir, 298 test belgesini ayarlar sabitlenene dek ayır.

## Tam sayfadan JSON üretmek için yeni adaylar

1. [GLM-OCR](https://huggingface.co/zai-org/GLM-OCR) 0,9 milyar parametreli. Model kartında ad, soyad, belge numarası ve tarihler için doğrudan kimlik JSON şeması var. Yedi alanı istediğimiz şemaya uyarlayıp önce temiz, sonra adları hem VIZ hem MRZ'de kapalı örnekte sınayabiliriz. Alan çıkarmak için kart doğrudan model çağrısını öneriyor.
2. [Baidu Qianfan-OCR](https://huggingface.co/baidu/Qianfan-OCR) geliştiricisinin yayımladığı beş bilgi çıkarma ölçümünün ortalaması 87,9 puan. Nanonets sütununda F1 puanı 86,5. [Nanonets veri setindeki](https://huggingface.co/datasets/nanonets/nn-auto-bench-ds) 1.000 belge pasaport, fatura, fiş ve banka ekstresi içeriyor. Pasaporta özel bir puan çıkaramıyoruz. [AutoBench](https://github.com/NanoNets/nn-auto-bench) güven puanlarıyla insan incelemesine yönlendirmeyi değerlendiriyor.

3. [Xiaomi-OCR-0](https://huggingface.co/xiaomi-research/Xiaomi-OCR-0) 0,8 milyar parametreli. Şema verildiğinde doğrudan JSON nesnesi üretiyor. [Real5'in aynı tablosunda](https://huggingface.co/datasets/PaddlePaddle/Real5-OmniDocBench#1-overall) Xiaomi 92,73, TeleOCR 90,72 ve GLM-OCR 90,32 genel sayfa puanı alıyor. Bu yüzden Xiaomi'yi ilk tam sayfa turuna eklemeyi öneriyoruz. Pasaportta hangisinin daha iyi olduğunu bu puanlardan çıkaramayız.

Qianfan-OCR'u ikinci tura bırakma gerekçesi, ilk turda pasaporta özel sonuç sunan bir model ile şema destekli iki küçük modeli karşılaştırabilmek. Kırpılmış MRZ pilotunun puanları ayrı tutulmalı.

## Pasaport ve kimlik için yayımlanan ölçümler

İncelenen 97 depoda doğrudan pasaport alanı ve geçerli MRZ yüzdesini birlikte bulabildiğimiz tek kart Nuqta 4B oldu. Aşağıdaki 0.8B ve OcrDoc kayıtları önceki araştırmadan karşılaştırma için eklendi. Nuqta'nın kartında MIDV-LAIT de veri kaynakları arasında geçiyor. MIDV-2020 pilotuyla olası örtüşmeyi belge düzeyinde doğrulayamadık.

| Geliştiricinin model kartı | Bildirilen sonuç | Kapsam |
| --- | --- | --- |
| [Nuqta-Arabic-OCR-4B](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-4B) | Pasaportlarda %87,2 doğru alan ve %85,7 geçerli MRZ. | Eğitimden ayrı tutulmuş gerçek belgelerde yayımlayıcı ölçümü. Yerel yedi alanla paydanın eşleştiği belirtilmemiş. |
| [SalahALHaismawi · Nuqta-Arabic-OCR-0.8B](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-0.8B#beyond-the-benchmarks) | Pasaportlarda alan doğruluğu %84,9 ve geçerli MRZ oranı %85,7. Kimlik kartlarında alan doğruluğu %79,2. | MRZ, makinece okunabilir bölgedir. Kontrol basamaklarının tutması, bu bölgedeki her karakterin doğru okunduğunu göstermez. |
| [truonggiabao7 · OcrDoc](https://huggingface.co/truonggiabao7/ocrdoc-models) | Run 5b ve Run 6 için MRZ sonucu 148/150. | Ölçüm Vietnam kimlik kartlarının arkasındaki TD1 satırlarına ait. Kartta TD3 pasaport desteği de belirtiliyor ancak bu sayı TD3 performansını ölçmüyor. |

## Genel belge OCR sıralamaları

| Liste ve yayımlayan | Ölçülen görev | İnceleme tarihinde görülen sonuç |
| --- | --- | --- |
| [olmOCR-bench · Ai2](https://huggingface.co/datasets/allenai/olmOCR-bench) | 1.403 İngilizce PDF'nin Markdown'a dönüşümünde metin ve yapıya ilişkin 7.010 kontrol | Hugging Face tablosunda ilk iki sıra SoMarkAI/OXR-1.0 (87,84) ve Infinity-Parser2-Pro (87,60). |
| [Real5-OmniDocBench · PaddlePaddle](https://huggingface.co/datasets/PaddlePaddle/Real5-OmniDocBench) | 1.355 sayfanın tarama, bükülme, ekrandan çekim, ışık ve eğiklik koşullarında 6.775 görüntüsü | Yayımlayıcının [Overall tablosunda](https://huggingface.co/datasets/PaddlePaddle/Real5-OmniDocBench#1-overall) PaddleOCR-VL-1.8 (94,67) ilk sırada. Üstte görünen [Uzhi-OCR-Luma-3.1](https://huggingface.co/Uzhi-AI/Uzhi-OCR-Luma-3.1) puanı 95,57. Model kartı 243 sayfalık kendi değerlendirmesini bildiriyor. Kapsam farkı nedeniyle doğrudan kıyaslamadık. |
| [TurkishOCR-Bench · MoganAI](https://huggingface.co/datasets/moganai/TurkishOCR-Bench) | 488 Türkçe sayfada metin, tablo ve formül okuma | [18 modelin sonuçlarında](https://github.com/moganai/TurkishOCR-Bench#sonuçlar) en yüksek TOB-Skor 96,2 ile GPT-6.1 Sol'a ait. Türkçe karakter hataları için Metin_TR sütununa bakılabilir. |

Bu puanların her biri kendi testine özgü. Telefon fotoğrafları için aday seçerken Real5'in ışık ve eğiklik sonuçları yararlı olabilir. Adayları karşılaştırırken aynı pasaport fotoğraflarında yanlış alan, boş alan ve 7/7 doğru belge sayılarını ölçmek gerekir.

Koleksiyon üyeliğini ve açık model kartlarını Codex taradı. Görev sınıfları ve deney önceliği proje için yapılan yorumlardır. Genel listelerdeki puanları model sağlayıcıları ve test yayımlayıcıları bildirdi.
