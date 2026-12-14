# MIDV-2020 · Dört okuyucunun pilot karşılaştırması

Azerbaycan, Yunanistan, Letonya ve Sırbistan'dan beşer kurgusal pasaport kullandık. 20 kimliğin her birinde temiz bir sayfa ve bir telefon fotoğrafı var. Her grupta 140 referans alanı ve 1.760 MRZ karakteri bulunuyor. İki çekim aynı kimliğe ait olduğu için 40 bağımsız belge saymıyoruz.

## Doğru dönen alanlar ve karakter hataları

| Girdi | Model | Doğru / 140 | Yanlış | Boş | Recall | Precision | CER ↓ | Tam MRZ | Medyan ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Temiz | PP-OCRv4 | 99 | 0 | 41 | %70,71 | %100,00 | %5,06 | 2/20 | 1475 |
| Temiz | EasyOCR | 97 | 0 | 43 | %69,29 | %100,00 | %1,48 | 8/20 | 1233 |
| Temiz | Tesseract | 91 | 0 | 49 | %65,00 | %100,00 | %2,50 | 6/20 | 1128 |
| Temiz | Qwen3-VL-2B | 52 | 0 | 88 | %37,14 | %100,00 | %7,61 | 1/20 | 53722 |
| Telefon | PP-OCRv4 | 87 | 0 | 53 | %62,14 | %100,00 | %8,81 | 1/20 | 1462 |
| Telefon | EasyOCR | 74 | 0 | 66 | %52,86 | %100,00 | %6,19 | 5/20 | 1270 |
| Telefon | Qwen3-VL-2B | 64 | 0 | 76 | %45,71 | %100,00 | %4,60 | 1/20 | 56271 |
| Telefon | Tesseract | 48 | 0 | 92 | %34,29 | %100,00 | %16,99 | 2/20 | 1160 |

Recall, referans alanların ne kadarını doğru çıkarabildiğimizi gösterir. Precision, boş olmayan yanıtların doğru olan kısmıdır. CER, her satırdaki ekleme, silme ve değiştirmelerin toplamının referans karakter sayısına oranıdır. Boşlukları çıkardık. Dolgu karakterlerini ve harf büyüklüğünü koruduk. Tam MRZ için iki satır da birebir eşleşmelidir.

## Alan başına doğru sayısı

Her hücre en fazla 20 olabilir. Bu tabloya OCR ve ortak alan kontrolleri birlikte etki eder.

| Girdi | Model | Ad | Soyad | Pasaport no. | Uyruk | Doğum | Cinsiyet | Bitiş |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Temiz | Tesseract | 11 | 11 | 15 | 13 | 13 | 13 | 15 |
| Temiz | EasyOCR | 9 | 9 | 19 | 10 | 20 | 10 | 20 |
| Temiz | PP-OCRv4 | 2 | 2 | 19 | 19 | 19 | 19 | 19 |
| Temiz | Qwen3-VL-2B | 1 | 1 | 10 | 10 | 10 | 10 | 10 |
| Telefon | Tesseract | 3 | 3 | 9 | 8 | 8 | 8 | 9 |
| Telefon | EasyOCR | 5 | 5 | 14 | 8 | 17 | 8 | 17 |
| Telefon | PP-OCRv4 | 1 | 1 | 17 | 17 | 17 | 17 | 17 |
| Telefon | Qwen3-VL-2B | 1 | 1 | 12 | 12 | 13 | 12 | 13 |

## Çekim koşuluna göre doğru alan sayısı

Her koşulda yalnız dört telefon fotoğrafı ve 28 alan var. Koşullar arasındaki farkların bir bölümü kimlik ve kamera farklılıklarından kaynaklanabilir.

| Model | Perspektif | Açık hava | Masa | Parlama | Az ışık |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tesseract | 10 | 9 | 19 | 0 | 10 |
| EasyOCR | 13 | 18 | 18 | 8 | 17 |
| PP-OCRv4 | 20 | 20 | 22 | 10 | 15 |
| Qwen3-VL-2B | 15 | 15 | 17 | 7 | 10 |

## Telefon fotoğrafında hangi satır sorunlu?

İlk satır adları taşır. Alt satırda numara, uyruk, doğum tarihi, cinsiyet ve bitiş tarihi bulunur. Son sütun, ilk satırın yalnız sondaki `<` sayısı yüzünden eşleşmediği örnekleri sayar. Bu kayıtları puanlamada düzeltmedik.

| Model | İlk satır tam / 20 | Alt satır tam / 20 | Yalnız son dolgu sayısı farklı |
| --- | ---: | ---: | ---: |
| Tesseract | 3 | 6 | 1 |
| EasyOCR | 13 | 7 | 0 |
| PP-OCRv4 | 1 | 15 | 1 |
| Qwen3-VL-2B | 2 | 11 | 16 |

Sonraki doğrulamada ilk ve ikinci satırı ayrı puanlayın. Adların boş kalma nedenini ham metin ve ayrıştırıcı üzerinden inceleyin. Aynı belgede satır başına farklı okuyucu kullanmak denenebilir. Böyle bir yöntemi bu pilotta ölçmedik.

## Ölçümün sınırları

- Şablon etiketleriyle MRZ satırlarını kestik. Telefon fotoğraflarında önce EXIF yönünü, ardından verilen köşe konumlarıyla perspektifi düzelttik. Okuyuculara yalnız iki satırın görüntüleri gitti. Modeller arasında aynı piksel ve referans özetlerini doğruladık.
- Puanlar otomatik MRZ bulmayı, VIZ kontrolünü veya API'nin uçtan uca başarısını kapsamıyor. Tarihler YYMMDD, adlar MRZ biçiminde. Numarayı ve tarihleri ayrı kontrol basamaklarıyla sınadık. Ortak ayrıştırıcı bazı karakter hatalarında alanları boş bırakır. Özellikle ilk satır hizası ve alt satırdaki kontroller adların döndürülmesini etkiler.
- Parlamayla kapanan metinler dahil tüm etiketli alanlar paydada. Gizli bilgiyi tahmin etme riskini ölçmek için ayrıca maskeli kontrol örnekleri gerekir.
- Yerel Windows ölçümleri. Tesseract 5.4.0 (İngilizce, PSM 7), EasyOCR 1.7.2 (İngilizce) ve PP-OCRv4 (RapidOCR ONNX 1.4.4) CPU kullandı. Qwen3-VL-2B-Instruct, FP16 ile RTX 4060 Laptop GPU kullandı. Medyan süre bir ısınmadan sonra iki satırı kapsar. Tesseract için iki işlem başlatma süresi dahildir. Model yükleme ve görüntü hazırlama hariçtir. Süreler Colab donanımında değişebilir.
- Model seçimi için 80 doğrulama belgesi, son değerlendirme için 298 belge ayrıldı. Bu raporda yalnızca pilot var.

[Colab defteri](../notebooks/04_midv2020_colab.ipynb) · [Özet CSV](midv-pilot.csv) · [Veri seçimi](../docs/PASSPORT_DATASETS.md) · [Bulatov ve ark., MIDV-2020](https://doi.org/10.18287/2412-6179-CO-1006) · [Zenodo](https://zenodo.org/records/18786808) · [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/) · [Generated Photos](https://generated.photos/)
