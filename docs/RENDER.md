# Render üzerinde pasaport demosu ve korumalı API

[Görüşme demosunda](https://passport-reader-demo.onrender.com/) tarayıcı, örnek görseli sunucudaki [demo uygulamasına](../demo/__init__.py) gönderir. `POST /demo/read` yolu API anahtarı istemez. Sunucudaki her uygulama süreci, tüm ziyaretçiler için 60 saniyede toplam 12 demo isteği kabul eder. Korumalı API yollarına erişim için ise anahtar gerekir.

[Bağımsız test](../results/external500/README.md) yerel ortamda yapıldı. Render performansı ve telefon tarayıcısında dosya dönüşümü bu ölçümün kapsamı dışındadır.

## Yayın öncesi

- Yalnız sentetik ya da yayımlanmış örnek belgeleri kullanın. Adres herkese açık olur. Anahtarı bilen herkes işlem yapabilir. İstekleri IP veya kişi bazında sınırlayan bir ağ geçidi yok.
- [Ücretsiz plan](https://render.com/docs/free) 15 dakika boşta kalınca uyur. İlk isteğin gecikmesini bekleyin. [Kaynaklar](https://render.com/docs/blueprint-spec) 0,1 CPU ve 512 MB bellekle sınırlı. Aynı anda bir belge işlenir. Yoğunken API 503 döndürür.
- Çalışma alanının ücretsiz kotasını, ücretli eklentileri ve ödeme yöntemi durumunu kontrol edin. Kart kayıtlıysa kota aşımı ücret doğurabilir. Ücretsiz kalmak için kart veya ödeme istenirse işlemi durdurun.

## Yeni bir servis kurmak için

1. [Render panelinde](https://dashboard.render.com/) **New → Blueprint** seçin. GitHub’da yalnızca dağıtım için kullandığınız depoya erişim verin.
2. [render.yaml](../render.yaml) dosyasındaki `branch` değerinin dağıtacağınız dal ile eşleştiğini kontrol edin. Aynı dalı ve **`render.yaml`** dosyasını seçin. [Blueprint kılavuzu](https://render.com/docs/infrastructure-as-code) otomatik eşitlemeyi açıklar. Değişiklikleri elle onaylamak istiyorsanız Blueprint eşitlemesini de kapatın.
3. Önizlemede yalnızca bir **Free** Docker web servisi, Frankfurt bölgesi ve `/ready` kontrol yolu olduğunu doğrulayın. Ek kaynak varsa durun. [Yapılandırma](../render.yaml) servis düzeyinde otomatik dağıtımı kapatır. `PASSPORT_API_KEY` değerini Render üretir.
4. İlk derlemeden sonra `/health` ve `/ready` için HTTP 200 bekleyin. İkinci kontrol başlangıçtaki model yüklemesini sınar. Doğruluk için aşağıdaki örneklerin de geçmesi gerekir.

## Yayın sonrası kontrol

Tam GitHub deposunun kökünde yeni bir PowerShell penceresi açın. `httpx` yüklü Python kullanın (`python -m pip install httpx==0.28.1`). Adresi **kendi servisinizin** panelinden kopyalayın. Aynı servisin Environment bölümündeki anahtarı sadece gizli giriş istemine yapıştırın. Anahtarı koda, ekran görüntüsüne veya sohbete eklemeyin.

```powershell
$env:PASSPORT_DEMO_URL = Read-Host "Kendi https://...onrender.com adresiniz"
$secret = Read-Host "Render PASSPORT_API_KEY" -AsSecureString
try {
    $env:PASSPORT_API_KEY = [Net.NetworkCredential]::new("", $secret).Password
    python -m scripts.check_staging
    if ($LASTEXITCODE -ne 0) { throw "Demo kontrolü geçemedi" }
} finally {
    Remove-Item Env:PASSPORT_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:PASSPORT_DEMO_URL -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

[Kontrol betiği](../scripts/check_staging.py) önce anahtarsız erişimi, hatalı anahtarı ve kapalı API dokümantasyonunu denetler. Sonra Finlandiya örneği, isimleri maskeli sentetik belge, bozuk JPEG ve çelişkili numara örneğini gönderir. Yalnızca kontrol sonucu ve dolu alan sayısı yazdırılır. Başarılı koşu `Staging checks passed` ile biter.

## Servis davranışı

- `POST /v1/passports/extract` ham JPEG veya PNG alır. `POST /extract` için `multipart/form-data` içinde `file` kullanılır. İki yol ve `GET /models` için `Authorization: Bearer <anahtar>` gerekir.
- [Dockerfile](../Dockerfile) FastMRZ 3.1.1'i ve görsel kontrol için İngilizce Tesseract'ı kullanır. Sınırlar 10 MiB ve 16 milyon pikseldir. Yerel varsayılan kurulum Tesseract ve 8 MiB ile devam eder.
- Uygulama yanıtlarına `Cache-Control: no-store` ekler. Başlatıcı Uvicorn erişim günlüğünü kapatır. Bulut sağlayıcısının kendi kayıtları ayrıca değerlendirilmelidir.
- Kontroller başarısızsa servisi durdurun. Anahtar açığa çıktıysa değiştirin. Gerekirse önceki doğrulanmış sürüme dönün ve kontrolleri tekrarlayın. Demo bittiğinde servisi kaldırın ve Blueprint'in yeniden oluşturmadığını doğrulayın.

[Buluta yüklemeden yerel test](RELEASE_PLAN.md#rehearse-on-windows) · [Yapay zekâ kullanımı](AI_USAGE.md)
