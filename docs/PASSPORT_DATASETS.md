# Colab’da pasaport OCR testi için veri setleri

14 Aralık 2026 · Amaç, aynı pasaportlardan ad, soyad, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve son geçerlilik tarihini çıkaran modelleri karşılaştırmak. MRZ metnini ve doğru şekilde boş bırakılan alanları ayrıca değerlendireceğiz.

**İlk tercihim [MIDV-2020](https://zenodo.org/records/18786808).** Azerbaycan, Yunanistan, Letonya ve Sırbistan'ın pasaport düzenlerinde 100'er farklı kurgusal belge içeriyor. Bunlardan ayrı olarak [MIDV-500](https://zenodo.org/records/18504926) ile dokuz ülkeden daha örnek ekleyebiliriz. Aynı pasaportun çok sayıda fotoğrafını ve video karesini tek bir belge olarak sayacağız.

## Colab için ilk iki dosya

[Açık Zenodo kaydındaki](https://zenodo.org/records/18786808) aşağıdaki dosyaların bağlantılarını, boyutlarını ve [arşiv dizinini](https://zenodo.org/records/18786808/files/readme.txt?download=1) kontrol ettim. Her iki indirme adresi de oturum açmadan HTTP 200 döndürdü. Tam arşivler bilgisayara kaydedilmedi.

| Dosya | İçerik | Boyut | Zenodo MD5 |
| --- | --- | ---: | --- |
| [templates.tar](https://zenodo.org/records/18786808/files/templates.tar?download=1) | Temiz sayfalar, alan metinleri ve kutuları | 863,3 MB | `5bf6bd22df4808d4c8df9500e01f4f0a` |
| [photo.tar](https://zenodo.org/records/18786808/files/photo.tar?download=1) | Aynı belgelerin telefon fotoğrafları, belge ve yüz konumları | 4,00 GB | `e716b2044a0af872cb21c9dc2f51d752` |

Önce ilk arşiv yeterli. İkinci aşamada iki arşivi ayrı klasörlerde açın. Örneğin fotoğraf arşivindeki `images/aze_passport/70.jpg` için doğru metni şablon arşivindeki `annotations/aze_passport.json` içinden `filename` değeri `70.jpg` olan kayıtta bulun. Belge türü ve dosya numarası birlikte anahtardır. Aynı numara dört ülkede de bulunur. [Yazarların arşiv açıklaması](https://arxiv.org/pdf/2107.00396#page=3) ve [alan sözlüğü](https://arxiv.org/pdf/2107.00396#page=17) bu eşleştirmeyi açıklıyor.

[Verinin lisansı CC BY-SA 2.5](https://zenodo.org/records/18786808/files/license.txt?download=1). Proje deposunda veri kaynağına, makaleye, lisansa ve Generated Photos'a atıf verip indirme kodunu, örnek kimliklerini ve toplu sonuçları paylaşmayı öneriyorum. [La Rochelle Üniversitesi](https://l3i-share.univ-lr.fr/MIDV2020/midv2020.html) ayrıca form ve SFTP üzerinden 124 GB'lık daha geniş bir sürüm sunuyor. İlk deney için özgün TIFF ve video dosyalarına ihtiyacımız yok.

## MIDV-2020 etiket kontrolü

[Şablon arşivinin](https://zenodo.org/records/18786808/files/templates.tar?download=1) başlangıcındaki dört pasaport JSON'unu kısmi HTTP isteğiyle bellekte okudum. Aşağıdaki hesap, arşivdeki etiketler ile [projede kullanılan TD3 okuyucusuna](../passport_reader/td3.py) dayanıyor. OCR çalıştırmadım. Basılı metni her fotoğrafla tek tek karşılaştırmadım.

| Belge grubu | Kayıt | Yedi görsel alan dolu | MRZ biçimi ve kontrol basamakları uygun | İki koşulu da sağlıyor |
| --- | ---: | ---: | ---: | ---: |
| Azerbaycan · `aze_passport` | 100 | 100 | 99 | 99 |
| Yunanistan · `grc_passport` | 100 | 100 | 100 | 100 |
| Letonya · `lva_passport` | 100 | 99 | 100 | 99 |
| Sırbistan · `srb_passport` | 100 | 100 | 100 | 100 |
| **Toplam** | **400** | **399** | **399** | **398** |

Her kayıtta `regions[].region_attributes` içindeki `field_name` ve `value` çiftlerini okudum. Ad, soyad, numara, doğum tarihi, cinsiyet, son geçerlilik ve uyruk için sırasıyla `name`, `surname`, `number`, `birth_date`, `gender`, `expiry_date`, `nationality` alanlarının doluluğunu kontrol ettim. Azerbaycan için uyruk anahtarı `nationality/nationality_eng`. Ayrı bir kişisel kimlik numarası olan `id_number` pasaport numarası yerine geçmez. MRZ'de `mrz_line0` ve `mrz_line1` satırlarının baş ve son boşluklarını kaldırıp 2 × 44 uzunluğu, karakter kümesini, biçimi ve beş kontrolü sınadım. [Belge türüne göre alan isimleri](https://arxiv.org/pdf/2107.00396#page=17) değişebiliyor.

- **`aze_passport/53.jpg`** için ilk MRZ satırı 43, ikinci satır 44 karakter. Kaynak görseli kontrol etmeden dolgu eklemeyin.
- **`lva_passport/92.jpg`** için `number` etiketi yok. MRZ kontrolleri geçti. Eksik referansı modelin boş bırakması gereken bir alan olarak saymayın.

Bu iki kaydı görüntüden doğrulayana kadar ortak ölçüm dışında tutmayı öneriyorum. Geri kalan 398 kayıttaki görsel numara etiketleri de boşluklar kaldırıldığında MRZ numarasıyla eşleşiyor. Bu kontroller diğer tüm içeriklerin doğru olduğunu veya çekimlerde alanların okunabildiğini garanti etmez.

## Telefonla çekilmiş belge örnekleri

| Veri seti | Pasaport kapsamı | Colab’da kullanım ve sınırlar |
| --- | --- | --- |
| [MIDV-500](https://zenodo.org/records/18504926) | 13 ülke, 14 şablon. Her şablonda aynı örnek belgenin farklı çekimleri var. | Zenodo’da şablon başına bir ZIP var. Pasaportlar toplam yaklaşık 9,1 GB. [Alan metinleri belgeye, köşe koordinatları kareye ait JSON dosyalarında](https://arxiv.org/pdf/1807.05786#page=4). Farklı sayfa düzenlerini sınamak için uygun. |
| [MIDV-2019](https://zenodo.org/records/18761371) | Aynı 14 şablonun düşük ışıkta ve eğik açılardan çekilmiş ek videoları. | Pasaport ZIP’leri yaklaşık 11,1 GB. [Karelerin köşe koordinatlarını MIDV-500 şablon etiketleriyle eşleştirin](https://arxiv.org/pdf/1910.04009#page=4). Bu çekimler bağımsız belge sayısını artırmaz. |
| [MIDV-2020](https://arxiv.org/pdf/2107.00396#page=3) | AZE, GRC, LVA ve SRB için yüzer farklı kurgusal pasaport, toplam 400 belge. | [Fotoğraflar](https://arxiv.org/pdf/2107.00396#page=5) için `photo.tar`, alan metinleri için `templates.tar` gerekir. Fotoğraf etiketleri belge sınırını ve yüzü gösterir. Şablon JSON’unu belge türü ve dosya numarasıyla eşleştirin. |

[MIDV-500](https://zenodo.org/records/18504926) ve [MIDV-2019](https://zenodo.org/records/18761371) dosya listelerindeki pasaportlar AZE, BRA, CZE, DEU (eski ve yeni), DZA, GRC, HRV, HUN, LVA, MDA, SRB, UKR ve URY kodlarını taşır. Rusya iç pasaportu ve ABD pasaport kartı bu sayımlara dahil edilmedi. Her iki Zenodo kaydında CC BY-SA 2.5 lisansı belirtiliyor.

[Yayıncı kataloğundaki](https://smartengines.ru/science/dataset/) bu üç setin ülke kapsamları örtüşüyor. [MIDV-2020 belgesine](https://arxiv.org/pdf/2107.00396#page=3) göre MIDV-500'deki 05, 25, 32 ve 41 kodları aynı dört tasarımı temsil ediyor. Sadece yeni ülkeleri almak için Brezilya, Çekya, Almanya (iki sürüm), Cezayir, Hırvatistan, Macaristan, Moldova, Ukrayna ve Uruguay'a ait 10 ZIP yeterli. [Dosya listesindeki](https://zenodo.org/records/18504926) boyutların toplamı yaklaşık 6,54 GB. Türkiye'nin 43 numaralı arşivi kimlik kartı içeriyor. Önceden kullandığımız Alman örnekleriyle çakışmayı ayrıca kontrol edin.

## Sentetik veri setleri

| Veri seti | Neyi sınar? | Erişim ve sınırlamalar |
| --- | --- | --- |
| [DocXPand-25k](https://arxiv.org/html/2407.20662v1) | Tablo 1’deki üç kurgusal TD3 tasarımında toplam 4.314 pasaport görüntüsü var. JSON etiketleri alan konumlarını ve metinlerini içeriyor. Bu tasarımlar gerçek ülkeleri temsil etmiyor. | [Sürümdeki](https://github.com/QuickSign/docxpand/releases/tag/v1.0.0) 12 parçanın tümü gerekli. [Veri seti CC BY-NC-SA 4.0, üretici kodu MIT lisanslı](https://github.com/QuickSign/docxpand). |
| [Syn-IDPass](https://dasec.h-da.de/research/biometrics/hda-dd/) | Polonya, Portekiz ve İspanya için toplam 9.000 görüntü. Her ülkede 1.000 sentetik örnek, 1.000 baskı ve 1.000 ekran görüntüsü var. Farklı sunum biçimlerini karşılaştırmaya uygun. | İmzalı lisans ve araştırma grubundan erişim talebi gerekiyor. Ticari kullanım için önceden yazılı izin isteniyor. Sayfada OCR alan etiketleri belirtilmiyor. |
| [IDNet-2025](https://huggingface.co/datasets/cactuslab/IDNet-2025/blob/main/README.md) | AZE, GRC, LVA ve SRB için sentetik pasaportlar ve tarama benzetimleri var. RUS kaydının uluslararası pasaport biçimi doğrulanmadı. | Hugging Face’te ülke bazında arşivler ve JSON üst verileri var. Lisans CC BY 4.0. İlk ölçümde `positive` klasörünü kullanın. Değiştirilmiş belgeleri ayrı değerlendirin. |
| [Synthetic US Passports Hard](https://huggingface.co/datasets/arnaudstiegler/synthetic_us_passports_hard) | ABD düzeninde sentetik belgeler. Yedi alanı içeren tablo ve geniş bir uyruk listesi var. Uyruk sayısı farklı pasaport tasarımı sayısını göstermez. | Hugging Face kartında Apache 2.0 yazıyor. Gösterilen sütunlar arasında tam MRZ etiketi yok. Görsel alanları sınamak için ek aday. |

## Daha geniş ülke kapsamı ve Türkiye

| Kaynak | Araştırma sonucu | Nasıl kullanırdım? |
| --- | --- | --- |
| [SynthPass sabit örnek listesi](https://github.com/ruledicaprio/SynthPass/blob/66402deb585cf02317e12259bc5569961ff0d688/samples/corpus.jsonl) | 82 düzenleyici kodunda 142 aday. Türkiye dahil 34 koddan 52 kayıt bir referans dosyasına bağlı. Bu 52 kaydın 49'unda lisans kaydı yok, üçünde lisans belirtilmemiş. | Ülke keşfi için yararlı. Düzenleyici kodu sayısını ülke sayısı olarak kullanmayın. Her görselin kaynağı ve izni ayrı doğrulanmalı. [Görseller ayrı bir Git dalında](https://github.com/ruledicaprio/SynthPass/blob/main/samples/README.md). |
| [UniData genel koleksiyonu](https://huggingface.co/datasets/ud-biometrics/passport-dataset) | Yayıncı 100'den fazla ülke ve 100 binden fazla sentetik pasaport görseli bildiriyor. Açık önizleme 15 satır. Genel kartta yalnızca arka plan etiketi açıklanıyor. | Tüm veri için satın alma süreci var. OCR referanslarının kapsamını örnekler üzerinden ayrıca doğrulamak gerekir. |
| [UniData Türkiye](https://huggingface.co/datasets/ud-synthetic/turkish-passports) | Ülkeye özel katalogda ad, soyad, belge numarası, tarihler, cinsiyet, uyruk ve MRZ var. Hugging Face önizlemesi beş satır CSV. | Tam paket ücretli. Kartta CC BY-NC-ND 4.0 yazıyor. Bu önizlemeyi yüzlerce indirilebilir etiketli görsel olarak saymadım. |
| [AB Konseyi PRADO](https://www.consilium.europa.eu/prado/en/prado-start-page.html) | Ülkelerin belge düzenlerini inceleme kaynağı. [Konseyin özel kullanım koşulları](https://www.consilium.europa.eu/en/about-site/copyright/) sayfalara bağlantı vermeye izin veriyor ve materyallerin kopyalanmasını sınırlıyor. | Tasarım kontrolü için sayfa bağlantısı verin. Görselleri toplu şekilde depoya aktarmayın. |

SynthPass sayımı için pasaport klasöründeki `specimen` kayıtlarında MRZ'si bulunan, maskesiz, düzenleyici kodu tanınan ve belge kodu P ile başlayan satırları süzdüm. Etiketli alt grup için `ground_truth_stem` dolu olmalı. Lisans sayımında `origin.licence` kullandım. Aynı belgeye ait farklı fotoğraflar listede ayrı kayıtlar olabilir.

## Bir haftalık çalışma için öneri

1. **Pilot.** Dört ülkenin her birinden 5 farklı kimlik seçin. Örneğin `00`, `40`, `55`, `65`, `80` numaraları [fotoğraf dizinine](https://zenodo.org/records/18786808/files/readme.txt?download=1) göre sırasıyla perspektif, açık hava, masa, parlama ve az ışığı temsil eder. 20 temiz şablon ve bunların 20 telefon fotoğrafıyla 40 görüntü elde edilir. Bu iki çekim türünü ayrı puanlayın.
2. **Ortak değerlendirme.** Pilot belgelerini geliştirmeye ayırın. Kalan 378 adaydan doğrulama ve nihai test bölümlerini, model çıktılarına bakmadan ülke ve çekim koşuluna göre ayırın. Aynı belgenin tüm çekimlerini aynı bölümde tutun. Her modele aynı görüntüyü verin. MRZ ve VIZ ad yazımları için kabul edilecek karşılıkları önceden belirleyin. Uyruğu belgeyi düzenleyen ülkeden çıkarmayın.
3. **Tahmin etmeme.** Her görüntüde, hem MRZ hem görsel alanda okunmayan veya çelişen alanları ayrıca işaretleyin. Referans metni eksik alanları ayrı tutun. Doğru yanıt oranını okunabilir alanlar üzerinden, yanlış doldurma oranını boş kalması gerekenler üzerinden hesaplayın. MRZ karakter hata oranında `<` işaretlerini koruyun.
4. **Ülke çeşitliliği.** MIDV-500'ün ek dokuz ülkesini ayrı bir tabloda gösterin. Ülke başına az sayıda belge bulunduğundan video karelerini bağımsız örnek gibi saymayın. Birkaç yüz kare tek bir pasaporttaki aynı hatayı tekrar edebilir.
