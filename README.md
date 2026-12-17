# Passport Intelligence API

Bir TD3 pasaport sayfasından **ad, soyad, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve son geçerlilik tarihini** JSON olarak döndüren FastAPI servisi. FastMRZ sayfanın altındaki iki satırı (MRZ) okur. Tesseract, sayfanın görsel bölümünde (VIZ) çelişki arar. Yeterli kanıt bulunmayan alanlar `null` kalır.

[Bağımsız test](results/external500/README.md) · [Model karşılaştırması](docs/STUDY8.md) · [Karar kuralları](docs/RELIABILITY.md) · [Yapay zekâ katkısı](docs/AI_USAGE.md)

> [Render demosunda](https://passport-reader-demo.onrender.com/) yalnızca sentetik veya resmî olarak yayımlanmış örnek belgeler kullanın. Servis belgenin gerçekliğini doğrulamaz.

**Kısa demo** — Önce “Net pasaport” örneğinde yedi alanı, ardından “Çelişkili” örneğinde JSON yanıtını gösterin. Basılı numara ile MRZ uyuşmadığında `passport_number` alanı `null` kalır. [Demo arayüzü](demo/) anahtar istemez. Korumalı API yolları aşağıda açıklanmıştır.

## Sonuçlar

En güncel bağımsız testte 10 yeni pasaportun 80 çekiminden **61’i tamamen doğru okundu**. Kalan 19 çekimde yedi alan da boş kaldı. Yanlış değer dönmedi. Medyan süre 3,55 saniye oldu. Alan doğruluğu için belge düzeyinde %95 bootstrap aralığı %67,50–%85,00. Bu örneklemde %90 hedefi karşılanmadı.

| Deney | Kapsam | Doğru alan | Yedi alanı doğru çekim |
|---|---|---:|---:|
| [MIDV-500 bağımsız test](results/external500/README.md) | 10 belge, 80 ana çekim | 427/560 (%76,25) | 61/80 |
| [MIDV-500 tüm çekimler](results/external500/protocol.md) | Aynı 80 çekim ve 20 zor kadraj | 454/700 (%64,86) | 64/100 |
| [MIDV-2020 ilk bağımsız test](results/holdout298/README.md) | 298 belge, önceki sürüm | 1.778/2.086 (%85,23) | 250/298 |
| [Perspektif düzeltme](results/geometry/README.md) | Aynı 298 belge üzerinde geliştirme | 1.890/2.086 (%90,60) | 266/298 |
| [Yansıma ve okunabilirlik](results/glare/README.md) | Aynı 298 belge üzerinde geliştirme | 1.922/2.086 (%92,14) | 268/298 |
| [Yerel demo kontrolü](results/validation80/demo-phone.md) | MIDV-2020, daha önce kullanılan 80 JPEG | 534/560 (%95,36) | 74/80 |

Alan doğruluğunda boş ve yanlış alanlar paydada kalır. Aynı belgenin farklı çekimleri bağımsız belge sayılmaz. %92,14 sonucu, hataları daha önce incelenen fotoğrafların yeniden ölçümüdür. [Deneylerin sırası ve kaynakları](results/README.md)

## Windows’ta hızlı başlangıç

Python 3.13 ve İngilizce dil dosyalarıyla [Tesseract 5](https://tesseract-ocr.github.io/tessdoc/Installation.html) kurulu olmalı. Tesseract standart klasörde veya PATH üzerinde değilse `TESSERACT_CMD` ile konumunu belirtin. PowerShell’i depo kökünde açın.

### 1. Kurulum ve test

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-fastmrz.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

### 2. Yerel API’yi başlatma

```powershell
$env:PASSPORT_ENV = "local"
$env:PASSPORT_DEFAULT_MODEL = "fastmrz-td3"
$env:PASSPORT_MODELS = "fastmrz-td3"
$env:PASSPORT_MAX_BYTES = "10485760"
$env:OMP_THREAD_LIMIT = "1"
.\.venv\Scripts\python.exe -m uvicorn passport_reader.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

[Swagger arayüzü](http://127.0.0.1:8000/docs) yerel modda açılır. Yukarıdaki ayarlar FastMRZ ve 10 MiB sınırını seçer. Ayar verilmezse varsayılan okuyucu Tesseract, sınır 8 MiB olur. Anahtarsız yerel servisi yalnızca kendi bilgisayarınızda çalıştırın.

### 3. Örnek istek

İkinci PowerShell penceresinde depo kökünden [Finlandiya örnek sayfasını](evaluation/holdout/samples/fin.png) gönderin. Bu örnekteki tarihler MRZ’deki altı hane ile korunur (`YYMMDD`).

```powershell
$api = "http://127.0.0.1:8000/v1/passports/extract"
Invoke-RestMethod -Method Post -Uri $api -ContentType "image/png" -InFile "evaluation/holdout/samples/fin.png" | ConvertTo-Json
```

```json
{
  "given_names": "MARIA OLIVIA",
  "surname": "VIRTANEN",
  "passport_number": "XP8271602",
  "nationality": "FIN",
  "birth_date": "711221",
  "sex": "F",
  "expiry_date": "110821"
}
```

[Örneğin kaynağı ve referansları](evaluation/README.md) · [Maskeli ad örneği](evaluation/samples/kaya-names-hidden.png) · [Çelişkili numara örneği](datasets/samples/test-b-conflict.png)

Aynı istekte `-InFile` yolunu değiştirerek iki kontrolü deneyebilirsiniz. Maskeli örnekte FastMRZ yedi alanı da boş bıraktı. Çelişki örneğinde pasaport numarası `null` döndü. [Korumalı yerel test](docs/RELEASE_PLAN.md#rehearse-on-windows) bu kontrolleri otomatik çalıştırır.

## API sözleşmesi

| Yol | Girdi ve yanıt |
|---|---|
| `POST /v1/passports/extract` | Ham JPEG veya PNG. Yedi alan, MRZ yazımı ve altı haneli tarihler. |
| `POST /extract` | `multipart/form-data` içinde `file`. Alan kanıtları, kontroller, model bilgisi ve süre. Dört haneli yıl doğrulanmazsa ilgili ISO tarih boş kalır. |
| `GET /health` ve `GET /ready` | Servis durumu ve başlangıçtaki okuyucu kontrolü. |
| `GET /models` | Yapılandırılmış modeller ve varsayılan okuyucu. |

Geçerli bir görselde veri bulunamazsa HTTP 200 ile boş alanlar dönebilir. Boyut sınırı aşıldığında 413, desteklenmeyen biçimde 415, bozuk görüntüde 422 ve servis hazır olmadığında veya kapasitesi dolduğunda 503 döner. Piksel sınırı 16 milyondur.

Korumalı modda iki POST yolu ve model listesi `Authorization: Bearer <anahtar>` ister. API anahtarını depoya eklemeyin. [Ayar örneği](.env.example) · [Render dağıtımı](docs/RENDER.md) · [Dockerfile](Dockerfile)

## Depo rehberi

| Aradığınız içerik | Bağlantılar |
|---|---|
| Okuma ve doğrulama | [API](passport_reader/api.py) · [FastMRZ](passport_reader/fast_td3.py) · [TD3 ayrıştırıcı](passport_reader/td3.py) · [Alan kararları](passport_reader/reliability.py) |
| Deneyler | [Ölçüm kodu](benchmarks/) · [Colab defterleri](notebooks/) · [Önceki Tesseract ve VLM deneyleri](docs/LOCAL_EXPERIMENTS.md) |
| Doğrulama | [Otomatik testler](tests/) · [Örnek veri](datasets/README.md) · [Sonuçlar](results/README.md) |
| Ölçümler | [Deneylerin sırası](results/README.md) · [Demo sonuçları](results/validation80/demo-phone.json) · [Yapay zekâ kullanım dökümü](docs/AI_USAGE.md) |
