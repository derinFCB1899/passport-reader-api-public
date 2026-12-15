# 298 belgede hata analizi

Ana değerlendirme `POST /v1/passports/extract` yolundaki 2.086 alanı kapsar. [Orijinal sonuç](README.md) tüm referansları veri setinde verildiği biçimde kullanır. Bu inceleme sonradan yapıldı. Okuyucu, eşikler ve puanlar değiştirilmedi.

## En büyük kayıp yansıma ve perspektifte

296 boş alanın 294'ü tamamen boş kalan 42 belgeden geliyor.

| Çekim koşulu | Belge | Tümü boş | Tam doğru | Doğru alan oranı |
|---|---:|---:|---:|---:|
| Yansıma | 28 | 19 | 9 | %32,14 |
| Perspektif | 60 | 16 | 42 | %72,86 |
| Diğer koşullar | 210 | 7 | 199 | %95,85 |

Yansıma ve perspektif, tamamen boş kalan belgelerin 35/42'sini oluşturuyor. Bunlar veri setindeki çekim kategorilerine dayalı ilişkiler. Boş bir yanıt tek başına alanların okunamaz olduğunu veya hatanın kesin nedenini göstermez. Tamamen boş belgeyi yeniden çektirmek ve ikinci çekimin başarıya etkisini yeni bir örneklemde ölçmek uygun bir sonraki deney olur.

## Yanlış dönen 12 alan

Dört belgede en az bir alan referanstan farklı çıktı. Yunanistan ve Sırbistan örneklerinde birer soyad farklıydı. Bu iki belgenin etiketli satırlarında yapılan kontrol okuması kayıtlı 88 karakterin tamamıyla eşleşti. Otomatik bölge seçimiyle elde edilen hataları ayrıca araştırmak gerekir.

Kalan 10 fark iki Letonya fotoğrafındaki ad, soyad, pasaport numarası ve iki tarih alanındaydı. Her iki fotoğrafın MRZ satırlarını veri setindeki köşelerle düzeltip ayrı olarak okuduk. Fotoğraf 70'in metni şablon 72 ile, fotoğraf 72'nin metni şablon 70 ile 88 karakterin tamamında eşleşti.

| Fotoğraf | Kendi referansına düzenleme mesafesi | Diğer referansa mesafe | Kendi şablonuyla görsel benzerlik | Diğer şablonla görsel benzerlik |
|---|---:|---:|---:|---:|
| Letonya 70 | 39 | 0 | 0,290–0,445 | 0,781–0,835 |
| Letonya 72 | 39 | 0 | 0,292–0,442 | 0,746–0,872 |

Görsel karşılaştırma, ad, soyad ve numara bölgelerinde ±50 piksel arayla ölçülen en yüksek normalize korelasyonları kullanır. Aralıklar üç bölgenin en düşük ve en yüksek skorudur. Bu işlem yazı tanıma kullanmaz. İki kontrol de fotoğraf ve referans eşleşmelerinin ters olabileceğini gösteriyor. Veri sağlayıcısından teyit alınmadı.

**Duyarlılık kontrolü.** İki şüpheli kayıt çıkarılsaydı 1.774/2.072 alan doğru olurdu (%85,62). On farkın tamamı doğru kabul edilseydi bile oran %85,71 olurdu. Dolayısıyla %90 hedefi hakkında karar değişmiyor. Resmî değerlendirmede iki kayıt da tutuldu ve sonuç %85,23 kaldı.

[Karşılaştırma değerleri](reference-audit.json) · [Kontrol kodu](../../scripts/holdout_audit.py)
