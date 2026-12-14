# TD3 pasaportlarında MRZ okuma için Hugging Face modelleri

14 Aralık 2026 · **PP-OCRv6 Medium'u doğrulama turuna alırdım.** Önceki en iyi okuyucuya göre telefon fotoğraflarında 35 ek alanı doğru çıkardı. Bu pilotta yanlış döndürdüğü alan yok. İncelediğimiz model kartlarında aynı TD3 fotoğraflarında aynı yedi alanı ölçen bir sıralama bulamadık.

## Aynı görüntülerde yerel ölçüm

[MIDV-2020 pilotunda](../results/midv-pilot.md) Azerbaycan, Yunanistan, Letonya ve Sırbistan'dan toplam 20 kurgusal pasaportun hem temiz görüntüsünü hem telefon fotoğrafını kullandık. Her grupta 20 × 7 = 140 alan var. Alan oranı doğru dönen alanların tüm referans alanlara bölünmesiyle hesaplanıyor. Öğrenmek istediğimiz şey, okuyucunun **ortak kontrollerden sonra** kaç doğru değer verebildiği.

| Okuyucu | Temiz doğru / 140 | Telefonda doğru / 140 | Telefonda doğru alan oranı | Yanlış | Boş | 7/7 doğru fotoğraf |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **PP-OCRv6 Medium** | 138 | 122 | **%87,14** | **0** | 18 | 16/20 |
| FastMRZ 3.1.1 | 140 | 124 | %88,57 | 2 | 14 | 16/20 |
| PP-OCRv4 | 99 | 87 | %62,14 | 0 | 53 | 1/20 |
| EasyOCR | 97 | 74 | %52,86 | 0 | 66 | 5/20 |
| Qwen3-VL-2B | 52 | 64 | %45,71 | 0 | 76 | 1/20 |
| Tesseract | 91 | 48 | %34,29 | 0 | 92 | 3/20 |
| OcrDoc Run 6 | 53 | 48 | %34,29 | 1 | 91 | 0/20 |

Yanlış, boş ve 7/7 sütunları telefon fotoğraflarını kapsıyor. Temiz görüntülerde hiçbir okuyucu yanlış alan döndürmedi. Kaydedilen ham okumaları yeniden puanladık. Tüm modeller için görüntü piksellerinin ve referansların SHA-256 özetlerini karşılaştırdık. [Ayrıntılı CSV](../results/hf-mrz-pilot.csv) · [Colab defterinde](../notebooks/04_midv2020_colab.ipynb) 4. bölümde `KISA_TUR = True` ile ilk üç modeli çalıştırabilirsin.

**Kazanç nereden geldi?** PP-OCRv4 telefonda 20 adın ve 20 soyadın yalnızca birer tanesini doğru döndürdü. PP-OCRv6 Medium her ikisinde 16'ya çıktı. Kazanılan 35 alanın 30'u buradan geliyor. Kalan beş alanda doğru sayısı alan başına 17'den 18'e yükseldi. Yedi alanın birlikte doğru olduğu fotoğraf sayısı 1'den 16'ya çıktı.

**Kapsam.** Satırlar veri setinin koordinatlarıyla kesildi. Tam sayfada MRZ bulma, görünen metinle (VIZ) karşılaştırma ve HTTP hizmeti bu sayılara dahil değil. Ortak ayrıştırıcı uzunluk ve kontrol basamağı gibi kuralları uyguluyor. İki satırın 88 karakterini birebir okumakla yedi alanın doğru olması farklı ölçümler. Örneğin PP-OCRv6'da bu iki sayı telefonda 15 ve 16. Görüntüde parlamayla kapanmış alanlar da paydada. Bu küçük örneklemde yanlış gözlenmemesi, gelecekte yanlış olmayacağını göstermez.

**Süre.** Bu bilgisayarda telefondan alınan iki satır için PP-OCRv6 Medium medyan 5,72 sn, PP-OCRv4 1,46 sn sürdü. v6 her satırı ayrı, v4 ikisini toplu işledi. Bu fark modelin yanında çalıştırma yöntemini de içerir. Denemeler ayrı zamanlarda yapıldı, bazıları diğer CPU işleriyle çakıştı. Hız sıralaması için aynı donanımda yük ve toplu işlem boyutu sabitlenmeli.

## Model kartlarındaki kanıtlar

Bu bölümdeki sayılar yayımlayıcıların kendi ölçümleridir. Yüzdeler farklı görevlerden geliyor.

| Model ve kaynak | Yayımlanan sonuç | TD3 açısından anlamı | Lisans |
| --- | --- | --- | --- |
| Nuqta-Arabic-OCR [0.8B](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-0.8B) ve [4B](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-4B) | Ayrı tutulan gerçek pasaportlarda doğru alan oranı sırasıyla %84,9 ve %87,2. İkisinde de geçerli MRZ oranı %85,7. | Pasaport verisi içeren doğrudan kanıt. Kartlar pilotla aynı yedi alanı ve aynı kesitleri kullandığını belirtmiyor. Kontrol basamaklarının geçmesi adların doğruluğunu kanıtlamaz. | Apache-2.0 |
| [PP-OCRv6 Small ONNX](https://huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx) ve [Medium ONNX](https://huggingface.co/PaddlePaddle/PP-OCRv6_medium_rec_onnx) | 5,2 ve 19 milyon parametre. Aynı tabloda basılı İngilizce doğruluğu %93,3 ve %94,1. [PP-OCRv5 Server](https://huggingface.co/PaddlePaddle/PP-OCRv5_server_rec) için v6 tablosundaki sonuç %85,1. | CTC ve NRTR tabanlı satır okuyucuları. Genel testteki kazancın 44 karakterlik satırlara ve tekrarlanan `<` işaretlerine yansıması ayrıca ölçülmeli. | Apache-2.0 |
| [en_PP-OCRv5_mobile_rec](https://huggingface.co/PaddlePaddle/en_PP-OCRv5_mobile_rec) | İngilizce satırların %85,3'ü noktalama dahil birebir doğru. | Hafif bir karşılaştırma modeli. İngilizceye özel sürümün kendi testi, v6 tablosundaki çok dilli Mobile sürümünden ayrı tutulmalı. | Apache-2.0 |
| [ScienceSoft multilingual OCR r4](https://huggingface.co/ScienceSoft/scnsoft-ocr-rec-multilingual) | Eğitimde sentetik TD1, TD2 ve TD3 var. MRZ satırlarında tam eşleşme eş aralıklı yazı tiplerinde %48–71, OCR-B'de %22. | 1,97 milyon parametreli ONNX/CTC okuyucu. Yayımlayıcı kimlik doğrulamada kullanılmamasını öneriyor. | Yalnızca değerlendirme ve sonuçları yeniden üretme. Üretim, değişiklik ve yeniden dağıtım izni verilmiyor. |
| [Microsoft TrOCR Base Printed](https://huggingface.co/microsoft/trocr-base-printed) | Tek satırlık basılı metin için sunuluyor. Kartta TD3 sonucu yok. | MRZ'ye özel eğitim için başlangıç adayı. | HF kartında ağırlık lisansı belirtilmemiş. |
| [OcrDoc Run 6](https://huggingface.co/truonggiabao7/ocrdoc-models) | PP-OCRv6 Medium'dan uyarlanmış. Vietnam kimliklerinin TD1 bölgesinde 148/150 bildiriyor. | Kartta TD3 desteği belirtiliyor. 148/150 pasaport ölçümü değil. | Apache-2.0 |
| [PaddleOCR-VL-1.8](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8) | OmniDocBench v1.6 belge ayrıştırma puanı 97,44. | Tam sayfayı ve düzeni okuma adayı. Bu puan pasaporttaki yedi alanın doğruluk yüzdesini vermiyor. | Apache-2.0 |

## MRZ'ye özel ek karşılaştırma

Hugging Face dışından [FastMRZ 3.1.1](https://pypi.org/project/fastmrz/3.1.1/) içindeki [sentetik MRZ verisiyle eğitilmiş 2,5 MB ONNX modelini](https://github.com/sivakumar-mahalingam/fastmrz) karşılaştırmaya ekledik. Paketin tespit, otomatik karakter onarımı ve ayrıştırma kodunu kullanmadık.

Parlamalı bir fotoğrafta soyadı ve pasaport numarası yanlıştı, tüm kontrol basamakları geçti. Pasaport numarasının ilk karakteri değiştiğinde sayısal değer farkı 10'du. [ICAO Doc 9303 Bölüm 3](https://www.icao.int/publications/documents/9303_p3_cons_en.pdf#page=27) hesabında 7 ile ağırlıklandırınca fark 70 oluyor. 10'a bölümden kalan değişmiyor. Soyadının bağımsız kontrol basamağı yok. Aynı fotoğrafta PP-OCRv6 Medium numarayı doğru döndürdü, soyadını boş bıraktı.

**Ek kontrol.** Hataları gördükten sonra aynı kesiti üç farklı yöntemle boyutlandırdık (alan, doğrusal, kübik). Bir alanı yalnız üç okuma uyuştuğunda kabul ettik. [Sonuç değişmedi](../results/fastmrz-stability.csv). Telefonda 124 doğru, 2 yanlış ve 14 boş alan vardı. Aynı model aynı hatayı tekrarlayabildi. Bu bulgu, bağımsız VIZ okuması ile çelişen alanlarda `null` döndürme ve inceleme işareti koyma politikasını sınamak için gerekçe sağlıyor.

## Yeniden çalıştırma

[Deney kodu](../benchmarks/hf_mrz.py) iki Hugging Face sürümünü sabitler ve dosyaların SHA-256 özetini doğrular. Okuyuculara yalnız pikseller gider. ONNX Runtime CPU, BGR, 48 piksel yükseklik, PP-OCRv6 için dinamik genişlik ve OcrDoc için 640 piksel kullandık. FastMRZ için 640 × 32 gri tonlu görüntü kullandık. Tümünde CTC sonucunu karakter eklemeden ortak ayrıştırıcıya verdik.

Proje kökünde Python 3.11 ile çalıştırılabilir. İlk çalıştırma herkese açık model ve [pilot veri dosyalarını](PASSPORT_DATASETS.md) indirir. FastMRZ'yi hariç tutmak için ilk komutta fastmrz paketini, ikinci komutta `--fastmrz` seçeneğini ve son komutu atlayın.

```bash
python -m pip install numpy==2.4.6 Pillow==12.3.0 opencv-python-headless==4.13.0.92 onnxruntime==1.22.1 PyYAML==6.0.4 fastmrz==3.1.1
python -m benchmarks.hf_mrz --fastmrz
python -m benchmarks.mrz_stability
```

Önceki dört okuyucunun `private/midv2020/paired/pilot-*.json` kayıtları varsa piksel özetleri ve referanslar eşleştiğinde aynı CSV'ye eklenir. Yeni bir ortamda yalnız çalıştırılan modeller listelenir. [Colab defteri](../notebooks/04_midv2020_colab.ipynb) tam GPU turunda yedi okuyucuyu da içerir.

## Sonraki karar

[Pilotun ayırdığı 80 doğrulama belgesinde](../results/midv-pilot.md) aynı kesitleri ve ortak ayrıştırıcıyı kullanın. Ad, soyad, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve bitiş tarihi için doğru, yanlış ve boş sayısını ayrı verin. Yedi alanın birlikte doğru olduğu belge oranını, iki satırdaki 88 karakterin birebir eşleşmesini ve medyan süreyi de ölçün. Tam sayfa sonuçlarını ayrı tabloda tutun. Model ve ayarlar sabitlenince kalan 298 belgeyle son testi yapın.
