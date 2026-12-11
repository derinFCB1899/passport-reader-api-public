# Pasaport okuma API’si

Bir TD3 pasaportun kimlik sayfasını JPEG veya PNG olarak gönderin. API, sayfanın altındaki iki satırlı makine-okunur bölgeden (MRZ) ad, soyad, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve son geçerlilik tarihini JSON olarak döndürür. Yeterli kanıt bulamadığı her alan için `null` verir.

[Ölçüm sonuçları](evaluation/README.md#sonuçlar)

## Windows’ta çalıştırma

Python 3.13, Tesseract 5 ve İngilizce model dosyası (`eng.traineddata`) ile denendi. Windows’ta okuyucu, PATH’e eklenen Tesseract’ı veya standart kurulum klasörünü bulur. Özel bir konum için `$env:TESSERACT_CMD` değişkenine çalıştırılabilir dosyanın yolunu verin. [Tesseract kurulum kılavuzu](https://tesseract-ocr.github.io/tessdoc/Installation.html)

Proje klasöründe PowerShell açın.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn passport_reader.api:app --host 127.0.0.1 --port 8000
```

Ayrı bir PowerShell penceresinde aynı klasörden kaynak görseli gönderin. Uç nokta gövdede doğrudan dosya baytlarını bekler. Etkileşimli API belgesi de servis açıkken kullanılabilir. [Yerel API belgesi](http://127.0.0.1:8000/docs)

```powershell
curl.exe --fail-with-body -H "Content-Type: image/jpeg" --data-binary "@evaluation/samples/de-2005.jpg" http://127.0.0.1:8000/v1/passports/extract
```

Bu örneğin ölçülen yanıtında uyruk boş kalır.

```json
{
  "given_names": "ERIKA",
  "surname": "MUSTERMANN",
  "passport_number": "122066666",
  "nationality": null,
  "birth_date": "640812",
  "sex": "F",
  "expiry_date": "151101"
}
```

Ad ve soyad kapatıldığında ne olduğunu görmek için aynı sentetik örneğin iki sürümünü karşılaştırın.

```powershell
curl.exe --fail-with-body -H "Content-Type: image/png" --data-binary "@evaluation/samples/kaya.png" http://127.0.0.1:8000/v1/passports/extract
curl.exe --fail-with-body -H "Content-Type: image/png" --data-binary "@evaluation/samples/kaya-names-hidden.png" http://127.0.0.1:8000/v1/passports/extract
```

## Alanların anlamı

| JSON alanı | Dönen değer |
| --- | --- |
| `given_names`, `surname` | MRZ üzerindeki büyük harfli adlar ve soyadı. Birden fazla ad boşlukla ayrılır. |
| `passport_number` | Kontrol basamağını geçen numara. Baştaki sıfırları korumak için metin olarak döner. |
| `nationality` | Pasaporta basılan MRZ uyruk kodu. Örneğin Alman örneğindeki `D<<`, dolgu işaretleri çıkarılınca `D` olur. |
| `birth_date`, `expiry_date` | MRZ’de basıldığı şekliyle altı hane, `YYMMDD`. Örneğin `640812`, son iki hanesi 64 olan yılın 12 Ağustos günüdür. Yüzyıl bu bölgeden belirlenemez. |
| `sex` | MRZ’de açıkça okunabilen `M` veya `F`. |

Okunabilir bir görüntüde MRZ bulunamazsa servis HTTP 200 ve yedi `null` verir. Dosya sınırı 8 MiB ve 16 milyon pikseldir (413). Yanlış içerik türü 415, bozuk veya çok kareli görüntü 422, OCR çalıştırma hatası 503 üretir.

## Okuyucu nasıl karar veriyor?

1. FastAPI dosyayı bellekte açar. Pillow, EXIF yön bilgisini uygular. Okuyucu sayfanın alt yarısında düzenli aralıklarla basılmış 44 karakterlik satırları arar.
2. Tesseract’ın hazır İngilizce LSTM modeli, alanlara karşılık gelen görüntü parçalarını farklı ön işleme koşullarında okur. Uygulama ham görüntüyü veya çıkarılan kişisel alanları kaydetmez. Çıkarım yerel makinede çalışır. [Tesseract model seçenekleri](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html)
3. Okuyucu karakter sayısını, izin verilen karakterleri ve OCR güven puanını kontrol eder. Numarada ve tarihlerde ICAO’nun 7–3–1 ağırlıklı kontrol basamağını da sınar. İsimlerde böyle bir basamak bulunmadığı için okuma tutarlılığı özellikle önemlidir. [ICAO Doc 9303, Bölüm 4](https://www.icao.int/publications/Documents/9303_p4_cons_en.pdf)

Sonuçlar görüntünün doğru yönde olmasına, MRZ’nin kadrajda kalmasına ve karakterlerin ayrılabilmesine bağlıdır. Üstteki basılı metin tek başına görünüyorsa bu sürüm alanları boş bırakabilir. OCR tekrarları aynı modelden geldiği için aynı yanlışı tekrarlayabilir. Kontrol basamakları okuma hatası yakalamaya yardımcı olur. Belgenin gerçekliğini doğrulamak ayrı bir işlemdir.

## Test ve başarı ölçümü

Servis çalışırken ikinci PowerShell penceresinde aşağıdaki iki komutu çalıştırın. Birim testleri yanıt sözleşmesini ve kabul kurallarını kontrol eder. İkinci komut, gönderilen görüntülerin **gerçek HTTP yanıtlarını** sabit referans değerlerle alan alan karşılaştırır.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m evaluation.measure --url http://127.0.0.1:8000/v1/passports/extract
```

Geliştirme kümesi iki resmî Alman pasaport örneği, beş sentetik görüntü ve bir boş kontrolden oluşur. Finlandiya örneğinin etiketleri ayrı tutuldu ve okuyucu sabitlendikten sonra denendi. [Veri kaynakları, etiketler ve metrik tanımları](evaluation/README.md)

| HTTP üzerinden ölçülen sonuç | 8 geliştirme görüntüsü | Ayrı Finlandiya örneği |
| --- | ---: | ---: |
| Doğru değer / okunabilir alan | 36/47 (%76,6) | 7/7 |
| Doğru değer / dolu yanıt | 36/36 | 7/7 |
| Doğru `null` / kapalı veya olmayan alan | 9/9 | Böyle bir alan yok |

Geliştirme kümesinde okunabilir 11 alan boş kaldı. Bunların yedisi, MRZ kapatıldığında üstteki metnin hâlâ görünür olduğu tek örnekten geliyor. Ayrı denenen Finlandiya pasaportu tek belgedir. Daha geniş bir başarı tahmini için daha fazla ülke, belge tasarımı ve çekim koşulu gerekir. [Geliştirme raporu](evaluation/results.json) · [Finlandiya raporu](evaluation/holdout/results.json)

Finlandiya örneğini aynı servis üzerinde bu komutla tekrar ölçebilirsiniz.

```powershell
.\.venv\Scripts\python.exe -m evaluation.measure --url http://127.0.0.1:8000/v1/passports/extract --labels evaluation/holdout/labels.json
```

## Yapay zekâ kullanımı

| Çalışma | Kullanılan araç ve katkısı |
| --- | --- |
| Çalışma anında karakter tanıma | Tesseract’ın önceden eğitilmiş LSTM modeli, görüntüdeki karakterleri okur. Proje için model eğitimi yapılmadı. |
| Mimari ve kod | Codex, MRZ tabanlı kapsamı seçti ve API, OCR işleme, doğrulama kuralları ile hata yönetiminin ilk uygulamasını yazdı. |
| Deney ve testler | Codex, kamuya açık örnekleri seçti, referans etiketlerini hazırladı, sentetik görüntüleri ve ölçüm kodunu oluşturdu, testleri ve ölçümleri çalıştırdı. |
| Dokümantasyon ve sunum | Kurulum, çalışma planı ve görüşme sunumu Codex ile hazırlandı. |

Görüşmeye hazırlanırken kendi yaptığınız değişiklikleri ve bizzat tekrarladığınız deneyleri bu tabloya ekleyebilirsiniz.

## Bir haftalık hazırlık

| Gün | Somut çıktı |
| --- | --- |
| 1 | Servisi yerelde başlatın. Resmî örneği gönderip dönen JSON’u görsel üzerindeki bilgilerle karşılaştırın. |
| 2 | Bir pasaport numarasının kontrol basamağını elle hesaplayın. Kodda bu kontrolün nerede yapıldığını bulun. |
| 3 | Temiz ve adları kapalı örnekleri deneyin. Hangi alanların neden `null` olduğunu kendi sözcüklerinizle açıklayın. |
| 4 | Ölçümü HTTP üzerinden tekrarlayın. Dönen değerlerin doğruluğu ile okunabilir alanların ne kadarının döndüğünü ayrı ayrı hesaplayın. |
| 5 | Yeni bir kamuya açık örneği kendiniz etiketleyin, API’ye gönderin ve beklenen ile gerçekleşen sonucu karşılaştırın. Deneyi ayrı commit’e alın. |
| 6 | Sunumu beş dakikada prova edin. Bir doğru okuma, bir kaçırılan alan ve bir doğru `null` gösterin. |
| 7 | Temiz bir klasöre depoyu klonlayıp README’deki komutları deneyin. Görüşmecilerin özel depoya erişebildiğini kontrol edin. |
