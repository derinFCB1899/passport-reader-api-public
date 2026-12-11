# Pasaport okuma deneyini tekrarlama

Her görüntü için yedi alan beklenir. Referans değerler [labels.json](labels.json) dosyasında tutulur. Resmî örneklerin etiketleri görselden, sentetik etiketler iki kurmaca kişi kaydından alınmıştır. Etiketler OCR çıktısı çalıştırılmadan önce sabitlenmiştir. Adlar büyük harfli MRZ yazımıyla, tarihler YYMMDD biçiminde karşılaştırılır. Alman pasaportundaki `D<<` kodunun dolgu işaretleri çıkarıldığında `D` kalır.

## Görüntüler

| Dosya | Kaynak ve görülebilen bilgiler |
| --- | --- |
| [de-2005.jpg](samples/de-2005.jpg) | Alman İçişleri Bakanlığının 2005 tarihli Erika Mustermann örneği. Yedi alan görünür. [Kaynak ve kullanım bilgisi](https://commons.wikimedia.org/wiki/File:Mustermann_Reisepass_2005.jpg) |
| [de-2017.jpg](samples/de-2017.jpg) | Aynı kurmaca kişinin 2017 tarihli farklı tasarımı. Yedi alan görünür. [Kaynak ve kullanım bilgisi](https://commons.wikimedia.org/wiki/File:Mustermann_Reisepass_2017.jpg) |
| [kaya.png](samples/kaya.png), [demir.png](samples/demir.png) | İki temiz sentetik görüntü. İkinci kişinin iki ön adı var. Her birinde yedi alan görünür. |
| [demir-blur.jpg](samples/demir-blur.jpg) | DEMİR örneği yarı boyuta küçültüldü, 0,65 piksel Gauss bulanıklığı ve JPEG sıkıştırması uygulandı. Yedi alan gözle okunabiliyor. |
| [kaya-names-hidden.png](samples/kaya-names-hidden.png) | Ad ve soyad, hem basılı alanda hem makinece okunabilir bölgede (MRZ) kapatıldı. Beş alan görünür. |
| [kaya-visual-zone.png](samples/kaya-visual-zone.png) | Yalnızca MRZ kapalı. Yedi alan da üst kısımdan okunabildiği için dönen her `null` kaçırılmış bir alan sayılır. |
| [blank.png](samples/blank.png) | Belge içermeyen beyaz görüntü. Yedi alanda da `null` beklenir. |

İki JPG, Alman makamlarınca yayımlanmış resmî örneklerdir. Wikimedia Commons bunları Almanya'da kamu malı (PD-GermanGov) olarak işaretler. Kaynak görsellerin SHA-256 özetleri aşağıdadır.

```text
56f7b482d22386e0a5d3bbdd68e2ed41ae531a6dee692ed078f169719471221d  de-2005.jpg
10cac226b35d00337bef6725481f91b7c3127b4d7b0901194b26904a1a162f85  de-2017.jpg
```

Sentetik görüntüler repoda hazırdır. Yeniden üretmek için `python -m evaluation.generate_samples` çalıştırılabilir. Birlikte verilen sürüm Windows'ta Consolas kullanılarak çizildi. Başka yazı tipi seçmek için `--font` ile eş aralıklı TrueType yazı tipinin yolunu verin. Yazı tipi değişikliği OCR sonuçlarını etkileyebilir.

## Ölçüm

Proje kökünde aşağıdaki komutlardan birini çalıştırın. İkinci komut için API açık olmalıdır.

```powershell
python -m evaluation.measure --output evaluation/results.json
python -m evaluation.measure --url http://127.0.0.1:8000/v1/passports/extract --output evaluation/results.json
```

Rapor, her görüntünün JSON çıktısını ve alan, görüntü grubu ve toplam düzeyindeki sayımları içerir. Eşleşme tam metin karşılaştırmasıdır.

| Ölçü | Hesap |
| --- | --- |
| Dolu yanıt doğruluğu (`precision`) | Doğru dönen değer / dönen tüm dolu değerler. Kapalı alanlara yazılan değerler paydaya girer. |
| Okunabilir alanlarda doğru okuma oranı (`readable_recall`) | Doğru dolu değer / okunabilir tüm alanlar. |
| Okunabilir alanları doldurma oranı (`readable_coverage`) | Okunabilir alanlarda dönen dolu değer / okunabilir tüm alanlar. |
| Kapalı veya olmayan alanı doldurma oranı (`unsafe_fill_rate`) | Değer dönen kapalı veya olmayan alan / kapalı veya olmayan tüm alanlar. |

Paydası sıfır olan oran `null` olur. Sekiz görüntüde toplam 56 alan vardır. Bunlardan 47'si okunabilir, 9'u kapalı veya boştur. İki resmî görüntü aynı kişinin farklı örnekleridir. Sentetik görüntüler aynı iki kayıttan türetilmiştir. Bu küçük geliştirme kümesindeki sonuçları başka ülkelerin pasaportlarına, telefon fotoğraflarına veya bağımsız bir test kümesine genellemek için ayrı ölçüm gerekir.

## Ayrı tutulan Finlandiya örneği

Finlandiya hükûmetinin PRADO üzerinden yayımladığı, üzerinde “SPECIMEN” yazan sayfa ilk sekiz görüntünün dışında tutuldu. Wikimedia Commons bu dosyayı Finlandiya'da kamu malı olarak işaretler. [Örnek görüntü](holdout/samples/fin.png) · [Kaynak ve kullanım bilgisi](https://commons.wikimedia.org/wiki/File:FINpassportbiodatapage.png)

Yedi alan gözle okunarak [ayrı referans dosyasına](holdout/labels.json) kaydedildi. Motorun geliştirme örneklerindeki ayarları tamamlandıktan sonra bu görüntü ilk kez değerlendirildi. Sonuca göre motor ayarı yapılmadı. Görüntünün SHA-256 özeti `3509fa5c0a09d93a889ac2f3f8173b42857227b95a6414fd04fe322afcbaea20`.

```powershell
python -m evaluation.measure --url http://127.0.0.1:8000/v1/passports/extract --labels evaluation/holdout/labels.json --output evaluation/holdout/results.json
```

## Sonuçlar

Deney Windows'ta Python 3.13.1, Pillow 12.3.0 ve Tesseract 5.4.0.20240606 ile çalıştırıldı. İngilizce `eng.traineddata` dosyasının SHA-256 özeti `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.

| Küme | Doğru dolu / görünür | Hatalı dolu yanıt | Görünürken boş kalan | Gizli veya yokken dolu |
| --- | ---: | ---: | ---: | ---: |
| Geliştirme, 8 görüntü | 36 / 47 (%76,6) | 0 | 11 | 0 / 9 |
| Ayrı test, 1 Finlandiya örneği | 7 / 7 | 0 | 0 | Ölçülemedi |

Geliştirme kümesinde MRZ kapalıyken üst yazılardan okunabilen yedi alanın tamamı boş kaldı. Bulanık örnekte doğum ve bitiş tarihleri, 2005 Alman örneğinde uyruk, 2017 Alman örneğinde pasaport numarası boş döndü. Finlandiya örneğinde yedi alanın tamamı görünür olduğundan gizli alan davranışı yalnızca geliştirme kümesinde ölçüldü. Bir bağımsız belgeyle ülke düzeyinde başarı tahmini yapılamaz.

[Geliştirme sonuçları](results.json) · [Ayrı test sonuçları](holdout/results.json)
