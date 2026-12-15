# Pasaport OCR çalışması | Eşleştirilmiş pilot

[Altı sayfalık araştırma raporu](../results/study8/Pasaport-OCR-Pilot.pdf) · [Colab için analiz defteri](../notebooks/06_mrz_eslestirilmis_analiz.ipynb) · [Toplu ölçümler](../results/study8/summary.csv)

## Araştırma sorusu

Pasaport konumu ve MRZ satırları bulunduğunda hangi okuyucu, yanlış alan döndürme riskini sınırlayarak en fazla bilgiyi çıkarıyor? Tam sayfadan belirli bir JSON şemasına doğrudan geçildiğinde ne değişiyor?

**Örneklem.** [Bulatov ve ark.](https://arxiv.org/abs/2107.00396) tarafından sunulan [MIDV-2020](https://zenodo.org/records/18786808) veri setinin kurgusal pasaportları kullanıldı. Kaynak [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/), yüzler [Generated Photos](https://generated.photos/). Azerbaycan, Yunanistan, Letonya ve Sırbistan için 00, 40, 55, 65 ve 80 kimlikleri sabit. Her kimliğin şablonu ve bir telefon fotoğrafı var. Aynı ülke ve belge çiftleri bütün okuyucularda korundu. 20 kimlik, 40 görüntü, iki görünümün her biri için 140 referans alanı. Örnekler amaçlı seçildi. Etki tahminleri bu pilotla sınırlıdır.

**Satır deneyi.** Fotoğraf, veri setindeki dört köşeyle şablona hizalandı. İki satır şablondaki kutulardan, satır yüksekliğinin %32’si kadar kenar payıyla RGB kırpıldı. Model yalnızca kırpımları gördü. Kırpım öncesi belge bulma başarısı ölçülmedi. Sekiz yeni model ve yedi kayıtlı okuyucu aynı kodla değerlendirildi. Boşluk karakterleri kaldırıldı, eksik karakter eklenmedi. Satırlara tahmine dayalı düzeltme uygulanmadı. Ortak [ayrıştırıcı](../benchmarks/midv_scoring.py) alt satır 44 karakter değilse alanları boş bırakır. Numarayı ve iki tarihi kendi kontrol basamakları ile ayrı sınar. Üçü de doğrulanırsa uyruk ve cinsiyetin biçimini kontrol eder. Adlar için ayrıca üst satırın uzunluğu ve biçimi gerekir. Bileşik kontrol tam MRZ geçerliliğini etkiler. Değerin tek başına doğru olduğunu kanıtlamaz.

**Tam sayfa deneyi.** Aynı belgelerin orijinal görüntülerinde arka plan korunur, uzun kenar en fazla 1.440 piksel olur. Nuqta 0.8B ve Qianfan-OCR ile önceki üç model ortak [istem ve JSON okuyucusunu](../benchmarks/fullpage.py) kullandı. Tek obje, tam yedi anahtar, değerler string veya null. Tek Markdown kod bloğu kabul edilir. Şemaya uymayan yanıta yedi ret yazılır. Boş string ve null ayrı bir boş alan kategorisinde toplanır. Harfler büyütülür, isim içi boşluklar teke indirilir, YYYY-MM-DD tarihleri YYMMDD biçimine çevrilir. Yüzyıl ve VIZ varyantları bu ölçüte dahil değildir. İstem, yanıt uzunluğu ve sayfa görüntüsü sabit tutuldu. Başarıya bölge bulma ve şema uyumu da etki eder.

## Ölçüm ve belirsizlik

- [Tarih biçimi incelemesi](../results/study8/date_patterns.csv) ana puanlama sonrasında yalnız geçerli JSON içindeki yanlış tarihleri inceler. GGAAyyyy veya GG.AA.yyyy biçimlerinin son iki yıl rakamı, ay ve gün bilgisi MRZ ile eşleşiyorsa `dmy`, yyyyAAGG biçimindeki eşleşmeler `ymd` sayılır. Bu işlem düzeltme yapmaz, ana sonucu değiştirmez ve yüzyılı doğrulamaz. Qianfan-OCR telefon grubundaki 39 yanlış tarihin 25’i ilk, 2’si ikinci desene uydu.
- Doğru alan oranı = doğru / 140. Kesinlik = doğru / (doğru + yanlış). Kapsama = (doğru + yanlış) / 140. Sıfır paydada kesinlik tanımsızdır.
- **7/7** yedi alanı doğru belge sayısıdır. **Tam MRZ** iki satırdaki 88 karakterin tümünün aynı olmasını gerektirir. CER, satır bazında Levenshtein mesafeleri toplamı / 1.760 olarak hesaplanır. Ek metinler de hata sayılır.
- [Eşleştirilmiş farklar](../results/study8/contrasts.csv) soldaki modelden sağdakinin veya fotoğraftan temiz örneğin çıkarılmasıyla yüzde puan cinsinden hesaplandı. Ülke içi belge örneklemesiyle %95 yüzdelik bootstrap aralıkları üretildi. Aynı çekilişlerde her kimliğin yedi alanı, iki görünümü ve bütün modelleri birlikte tutuldu. 10.000 tekrar, NumPy default_rng ve 20261214 tohumu kullanıldı. Bunlar küçük pilotun betimleyici aralıklarıdır. Tümü sıfır veya tam olan hücrelerin aralıklarının çökmesi kesinlik anlamına gelmez.
- [Belge kodları](../results/study8/documents.csv) yalnızca D doğru, Y yanlış, B boş ve R ret içerir. [Girdi denetimi](../results/study8/alignment.csv) aynı görev ve görünüm için tek özet vermelidir. [Alanlar](../results/study8/fields.csv) ve [çekim koşulları](../results/study8/conditions.csv) alt grup sonuçlarını gösterir. Medyan süreler eşzamanlı sistem yükü, donanım ve ısınma farklılıkları nedeniyle hız sıralaması için kullanılmadı.
- [İki okuyucu deneyi](../results/study8/exploratory.csv) sonuçlar görüldükten sonra tasarlandı. PP-OCRv6 Medium ve FastMRZ çıktıları etiketler kullanılmadan birleştirildi. `agree` yalnızca ortak değerleri döndürür. `review` herhangi iki dolu değer çeliştiğinde belgenin yedi alanını da incelemeye ayırır. Diğer durumlarda birinin boşunu diğerinden doldurur. Bağımsız doğrulama bekleyen bu kural çalışan servise eklenmedi.
- [Validation on 80 additional identities](../results/validation80/README.md) is complete for annotated crops. The [release review](RELEASE_PLAN.md) separates these results from full-page API testing. The [298 remaining identities](../results/holdout298/README.md) were evaluated with the frozen FastMRZ API. [Split exclusions](../benchmarks/midv_data.py) cover two incomplete references.

## Yerel çıkarımın tekrarı

Deney Windows üzerinde RTX 4060 Laptop 8 GB ile çalıştırıldı. Her modelin ağırlık ve kaynak sürümü [JOBS](../benchmarks/study8.py) içinde sabittir. Orijinal model ailelerinin farklı nicemlemeleri, ikili dosyaları, istemleri ve işlemcileri farklı sonuç verebilir.

| Okuyucu | Ağırlık sürümü | Çalıştırma |
| --- | --- | --- |
| PP-OCRv6-small | [PaddlePaddle/PP-OCRv6_small_rec_onnx](https://huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx/tree/b8f84f0b80c529de40b4fbb3544b84fa7233a513) | ONNX, CPU, CTC, 48 piksel yükseklik |
| TrOCR | [onnx-community/trocr-base-printed-ONNX](https://huggingface.co/onnx-community/trocr-base-printed-ONNX/tree/7658e0ecf5b564a119a00f4233eabc999b5e07d1) | Microsoft Base Printed, ONNX UINT8 kodlayıcı ve INT8 çözücü, 384 × 384, 80 belirteç |
| Nuqta-0.8B | [SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF/tree/65f1372ac46f891145b453606af0659fd87e5913) | Q4_K_M, `OCR:`, ayrıca tam sayfa |
| PaddleOCR-VL-1.8 | [PaddlePaddle/PaddleOCR-VL-1.8-GGUF](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8-GGUF/tree/160d75aebaf1c56c6bd3b8b195e14d2a2b9b52a2) | Yayıncı GGUF, `OCR:` |
| DeepSeek-OCR-2 | [sabafallah/DeepSeek-OCR-2-GGUF](https://huggingface.co/sabafallah/DeepSeek-OCR-2-GGUF/tree/d08e5af400c64fa8a9b89b04ba373b600b02e05d) | Q4_K_M, Q8_0 görüntü bileşeni, `Free OCR.` |
| Qianfan-OCR | [Abiray/Qianfan-OCR-GGUF](https://huggingface.co/Abiray/Qianfan-OCR-GGUF/tree/f5b4a9a09ce925074ac9834d33a7ecb5cd01d548) | 4B Q4_K_M, `OCR:`, ayrıca tam sayfa |
| Nemotron-OCR-v2 | [nvidia/nemotron-ocr-v2](https://huggingface.co/nvidia/nemotron-ocr-v2/tree/0e83e83f17943524b90afa6c0fd82ac2bc1a40ca) | İngilizce, FP32, özel dört bölgeli uyarlama |
| TeleOCR | [XingChen-AGI/TeleOCR](https://huggingface.co/XingChen-AGI/TeleOCR/tree/a32e21d4f766317a6f42f341be57d374362bf843) | BF16, her seferinde bir belgenin iki satırı, yayıncının metin istemi |

Satır deneyinde Python 3.11.6, Pillow 12.3.0, NumPy 2.4.6, OpenCV 4.13, PyYAML, ONNX Runtime 1.22.1, torch 2.9.1+cu128, torchvision 0.24.1+cu128, Transformers 4.57.3 ve Accelerate kullanıldı. GGUF deneyleri için [llama.cpp b13267](https://github.com/ggml-org/llama.cpp/releases/tag/b13267) Vulkan dağıtımının çalıştırılabilir dosyası ve DLL'leri `.cache/page-vulkan/` içinde olmalıdır. Doğru GPU numarası için `llama-server --list-devices` çıktısını inceleyin. GGUF yerel sunucusu yalnız 127.0.0.1 dinler, sıcaklık 0, tohum 42, satır yanıt sınırı 90 ve sayfa sınırı 180 belirteçtir. Model dosyaları yüklemeden önce Hugging Face sürüm tanımıyla karşılaştırılır. PyTorch sınıflarının kaynakları ayrıca SHA-256 ile sabitlenmiştir.

Nemotron için [yayımlanan İngilizce tanıyıcının](https://huggingface.co/nvidia/nemotron-ocr-v2/blob/0e83e83f17943524b90afa6c0fd82ac2bc1a40ca/v2_english/model_config.json) çıkış genişliği 32 olduğu için 44 karakterli her satır dört eşit pencereye ayrıldı. NVIDIA algılayıcısının özellikleri PyTorch grid_sample ile 8 × 32 bölgelere örneklendi. Yerleşim çözümleme, kutu önerisi ve yerel C++ bileşenleri çalıştırılmadı. Bu ölçüm özel uyarlamanın performansıdır. [TeleOCR metin istemi](https://github.com/caipeng328/TeleOCR/blob/main/TeleOCR/vlm_utils/TeleOCR_client.py) ve [TrOCR görüntü önişlemesi](https://huggingface.co/microsoft/trocr-base-printed/blob/main/preprocessor_config.json) yayıncı tanımlarından alındı.

Kök dizinde her model için örnek komutlar aşağıdadır. Alan kazanmak için bir modeli tamamlayıp ham kaydı doğruladıktan sonra geçici ağırlıkları kaldırabilirsiniz. İlk çalıştırmada MIDV arşivleri ve ağırlıklar için ağ gerekir. Test verileri `private/midv2020` altında saklanır.

```powershell
python -m scripts.fetch_study8 PP-OCRv6-small
python -m benchmarks.study8 PP-OCRv6-small
python -m scripts.fetch_study8 Qianfan-OCR
python -m benchmarks.study8 Qianfan-OCR --device Vulkan1
python -m benchmarks.study8 Qianfan-OCR --device Vulkan1 --page
```

Aynı iki komutu tablodaki diğer modeller için de çalıştırın. Tam sayfa seçeneği Qianfan-OCR ve Nuqta-0.8B için tanımlıdır. Önceki yedi satır ve üç sayfa kaydı eksikse önce aşağıdaki karşılaştırmaları üretin. Eski okuyucular için ayrıca Tesseract, EasyOCR, rapidocr-onnxruntime, FastMRZ 3.1.1 ve Hugging Face erişimi gerekir.

```powershell
python -m benchmarks.midv_run --photos --models Tesseract EasyOCR PP-OCRv4 Qwen3-VL-2B
python -m benchmarks.hf_mrz --fastmrz
python -m benchmarks.page_gguf Xiaomi GLM Nuqta --download
```

Ölçüm tabloları, bileşen sınamaları ve çıktıların tekrar üretimi için aşağıdaki adımlar kullanıldı. Rapor üreticisi Windows Arial ve Georgia yazı tiplerine ve ReportLab paketine bağlıdır. PDF’nin yorumu bu pilotun ölçümlerine özgüdür. Farklı koşullarda yeniden çalıştırılırsa metindeki çıkarımlar ayrıca güncellenmelidir.

```powershell
python -m scripts.study8_report
python -m scripts.build_study8_notebook
python -m scripts.study8_pdf
python -m unittest discover -s tests -q
```

## Katkı beyanı

Kullanıcı ortak veri üzerinde model karşılaştırması yapılmasını istedi ve uyuşmazlıklarda inceleme ilkesini önerdi. Codex uyarlamaları ve deney kodunu yazdı, çıkarımı yerelde çalıştırdı, ölçümleri hesapladı, iki okuyucu simülasyonunu tasarladı ve Türkçe metinlerle analiz defterini hazırladı. Veri seti etiketleri yayıncıdan geldi. Sonuçlar bağımsız bir insan tarafından doğrulanmadı. Defter kayıtları yeniden analiz eder, Colab üzerinde model çıkarımı yapıldığı anlamına gelmez.
