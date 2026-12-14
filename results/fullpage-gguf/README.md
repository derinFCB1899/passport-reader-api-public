# Tam sayfadan yedi pasaport alanı · MIDV-2020

14 Aralık 2026 · Windows, RTX 4060 Laptop, llama.cpp b13267 (Vulkan). Bu tablo yerel, düşük bellekli GGUF denemesi. [Colab defteri](../../notebooks/05_pasaport_tam_sayfa.ipynb) özgün ağırlıklarla ayrı bir ölçüm yapar. Tarayıcı bağlantısı kurulamadığı için Colab sonuçları burada yer almıyor.

## Ana ölçüm

Her satırda 20 görüntü × 7 alan var. **Doğru %** istenen JSON şemasını sağlayan yanıtlardaki doğru alan sayısının 140'a bölümüdür. Yanlış, boş ve geçersiz sütunları alan sayısıdır. 7/7 sütunu yedi alanın tamamı doğru olan görüntüleri sayar.

| Model | Girdi | Doğru | Yanlış | Boş | Geçersiz | Doğru % | 7/7 | Medyan sn |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Xiaomi-OCR-0 | Temiz | 67 | 73 | 0 | 0 | 47,86 | 0/20 | 2,12 |
| Xiaomi-OCR-0 | Telefon | 41 | 50 | 0 | 49 | 29,29 | 0/20 | 1,93 |
| GLM-OCR | Temiz | 39 | 87 | 0 | 14 | 27,86 | 0/20 | 3,38 |
| GLM-OCR | Telefon | 29 | 70 | 6 | 35 | 20,71 | 0/20 | 2,91 |
| Nuqta 4B | Temiz | 71 | 55 | 0 | 14 | 50,71 | 0/20 | 5,08 |
| Nuqta 4B | Telefon | 77 | 46 | 3 | 14 | 55,00 | 0/20 | 4,59 |

**Geçersiz** yanıtlar geçerli JSON üretmeyen, aynı anahtarı tekrarlayan, eksik veya fazladan anahtar veren ya da metin ve `null` dışında değer içeren yanıtlardır. Böyle bir yanıtta yedi alanın tümü geçersiz sütununa girer. **Boş** geçerli yanıttaki `null` veya boş metindir. Bu deney, kasıtlı olarak maskelenen bir bilgiyi tahmin etme oranını ölçmez.

## Okuma ile biçim hatasını ayırmak

Bu ikinci inceleme, ilk sonuçları gördükten sonra eklendi. Üç sütun birbirinden ayrı sayılır. Önce ana ölçümde doğru alanlara, sonra reddedilen JSON nesnelerinde doğru anahtar ve değerle gelen alanlara, son olarak yalnızca belgenin görünen bölümündeki (VIZ) etikete uyan alanlara bakılır. Başka anahtara yazılan değeri doğru alana taşımıyoruz.

| Model | Girdi | Ana ölçüm | Reddedilenlerde doğru | Yalnız VIZ | Toplam / 140 |
| --- | --- | ---: | ---: | ---: | ---: |
| Xiaomi-OCR-0 | Temiz | 67 | 0 | 38 | 105 |
| Xiaomi-OCR-0 | Telefon | 41 | 17 | 15 | 73 |
| GLM-OCR | Temiz | 39 | 6 | 53 | 98 |
| GLM-OCR | Telefon | 29 | 7 | 23 | 59 |
| Nuqta 4B | Temiz | 71 | 0 | 9 | 80 |
| Nuqta 4B | Telefon | 77 | 0 | 4 | 81 |

Örneğin `14.08.1994` yazan bir tarihi aynı biçimde veren model, `940814` istendiği için ana ölçümde puan alamaz. Etiketle eşleşiyorsa son sütundaki toplama katkı sağlar. Bu toplam bir API başarı oranı değildir. Biçim farkları dışında VIZ ve MRZ yazımları arasındaki veri seti farklarını da içerir.

## Nuqta'da tarih biçimi sıralamayı nasıl etkiliyor?

Ana ölçümde tarihleri altı haneli YYMMDD veya tireli ISO biçiminde kabul ettik. Sonuçları gördükten sonra yalnız şemayı geçen yanıtlarda sekiz rakamdan oluşan tarihlere ayrıca baktık. Nuqta temiz sayfalarda 25, telefonda 13 kez bu biçimi kullandı. Son altı hane sırasıyla 25 ve 6 kez referansla eşleşti. Bu tek ek kural kabul edilseydi Nuqta'nın temiz puanı 96/140 (%68,57), telefon puanı 83/140 (%59,29) olurdu. Bu hesap yüzyılı doğrulamaz. VIZ tablosundan bağımsızdır, oradaki sayılara eklenmemelidir.

Telefon fotoğraflarında Nuqta 17 pasaport numarasını doğru ve birini yanlış döndürdü. İki yanıt şemadan geçmedi. Yanlış numara, alanı ayrıca doğrulamanın neden önemli olduğuna somut bir örnek. Bu üç kurulumdan hiçbiri bir sayfada yedi alanın hepsini ana ölçüme göre doğru döndüremedi.

## Deney tasarımı ve sınırlar

- [MIDV-2020](https://zenodo.org/records/18786808) içindeki Azerbaycan, Yunanistan, Letonya ve Sırbistan kurgusal pasaportlarından ülke başına 5 belge. Her ülke için 00, 40, 55, 65 ve 80 numaralı kayıtlar. 40 görüntü 20 bağımsız belgeyi temsil ediyor. 80 doğrulama ve 298 test belgesi ayrıldı.
- EXIF yönü düzeltilen tam renkli görüntünün uzun kenarı en çok 1.440 piksel. Çerçeve, arka plan ve perspektif korunuyor. Hiçbir okuyucu belge koordinatlarını veya doğru değerleri almıyor. Her model kendi görsel işlemcisini kullanıyor. Aynı pikselleri SHA-256 ile ve aynı etiketleri yeniden hesaplayarak doğruladık.
- Ortak [İngilizce talimat](../../benchmarks/fullpage.py) ve aynı JSON şeması. Her modelin kendi sohbet şablonu, sıcaklık 0, düşünme kapalı, en fazla 180 çıktı belirteci. Otomatik karakter düzeltmesi, ikinci okuma ve JSON zorlaması yok. Kod bloğu içindeki tek JSON nesnesini kabul ediyoruz.
- Adlar ve kodlar MRZ referansıyla karşılaştırılıyor. Büyük-küçük harf farkları ve adlarda fazla boşluklar göz ardı ediliyor. ISO tarihleri YYMMDD'ye dönüştürülüyor. Yüzyıl doğruluğu ölçülmüyor. Sayfa üzerinde farklı biçimde görünse de ana ölçümde uyruk üç harfli kod, cinsiyet M veya F olmalı.
- Her model için medyan süre, görselin kayıpsız PNG'ye çevrilmesi ve yerel sunucu çağrısını içerir. Model yüklemesi hariç, ilk isteğin başlangıç maliyeti dahil. Modeller farklı miktarlarda sıkıştırıldığı için bu bir model mimarisi sıralaması değildir.
- [Önceki MRZ pilotunda](../hf-mrz-pilot.csv) hazır satır kesitleri ve kontrol basamaklı bir ayrıştırıcı kullanıldı. Bu deney tam fotoğraftan doğrudan JSON üretmeyi ölçüyor. İki tablodaki puan farkı tek başına model etkisi değildir.

## Yeniden çalıştırma

Yerelde [Xiaomi Q4_K_M](https://huggingface.co/prithivMLmods/Xiaomi-OCR-0-GGUF), [GLM Q8_0](https://huggingface.co/ggml-org/GLM-OCR-GGUF) ve [Nuqta 4B Q4_K_M](https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF) kullanıldı. [Sürümler ve dosya özetleri](../../benchmarks/page_gguf.py) sabit. Görseller yalnızca yerel makinedeki sunucuya aktarıldı. [llama.cpp b13267](https://github.com/ggml-org/llama.cpp/releases/tag/b13267) Windows Vulkan paketindeki sunucu ve DLL'ler `.cache/page-vulkan/` altında olmalı. Aygıt numarasını `llama-server --list-devices` ile kontrol et. Aşağıdaki örnekte RTX 4060, Vulkan1 olarak görünüyor.

```powershell
python -m pip install pillow huggingface_hub
python -m benchmarks.page_gguf Xiaomi GLM Nuqta --download --device Vulkan1
python -m scripts.fullpage_report
```

Python 3.11 veya daha yeni bir sürüm gerekir. Ara çıktılar `private/midv2020/fullpage-gguf/` altında tutulur. [Puanlar](fullpage.csv) · [Alan bazında sonuçlar](fullpage-fields.csv) · [Biçim incelemesi](fullpage-visual-audit.csv)
