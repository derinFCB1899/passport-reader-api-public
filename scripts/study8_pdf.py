"""Build the Turkish brief from the verified study tables. Run from the project root."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from scripts.study8_report import RESULTS, calculate, load, JOBS, MRZ_FIELDS, date_patterns

W,H = 595,842
L,R = 40,555
ink,soft,muted = "#142C42","#435D71","#647887"
teal,mint,blue,light = "#006C65","#E3F3F0","#3C608F","#F1F5F8"
rust,amber,rule = "#A04430","#FFF1E7","#D6E0E6"
fonts = Path("C:/Windows/Fonts")
for name, src in [("Reg","arial"), ("Bold","arialbd"),("Serif","georgia"),("Head","georgiab")]:
    pm.registerFont(TTFont(name, str(fonts/(src+".ttf"))))
data = calculate(load())
S = {(r["task"],r["model"],r["view"]):r for r in data["summary"]}
new = sorted(JOBS, key=lambda n:-S["mrz",n,"photo"]["pct"])
names = {"PP-OCRv6-small":"PP-OCRv6 Small", "PP-OCRv6-medium":"PP-OCRv6 Medium",
         "TrOCR":"TrOCR Base Printed", "Nuqta-0.8B":"Nuqta 0.8B", "Nuqta":"Nuqta 4B",
         "Nemotron-OCR-v2":"Nemotron OCR v2¹", "DeepSeek-OCR-2":"DeepSeek-OCR-2",
         "Xiaomi":"Xiaomi-OCR-0", "GLM":"GLM-OCR", "Qwen3-VL-2B":"Qwen3-VL 2B",
         "OcrDoc-run6":"OcrDoc run6", "FastMRZ-3.1.1":"FastMRZ 3.1.1"}
label=lambda n:names.get(n,n)
def num(x):
    return f"{x:.2f}".replace(".",",").replace("-","−")
def pct(x):
    return "%"+num(x)
def box(x,y,w,h,colour):
    c.setFillColor(HexColor(colour))
    c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def line(y,x=L,x2=R,col=rule):
    box(x,y,x2-x,.6,col)
def width(s,size,font):
    return pm.stringWidth(str(s),font,size)
def put(x,y,s,size=10,font="Reg",col=ink,align="left",limit=None):
    s=str(s)
    w=width(s,size,font)
    if limit and w>limit+.1:
        raise ValueError((s, w, limit))
    left=x-({"left":0,"center":.5,"right":1}[align])*w
    if left<16 or left+w>W-16: raise ValueError(s)
    c.setFont(font,size)
    c.setFillColor(HexColor(col))
    c.drawString(left,H-y,s)
def para(y,s,x=L,w=515,size=10.5,lead=15.2,font="Reg",col=soft,bottom=784):
    linewords = ""
    for word in s.split():
        candidate=(linewords+" "+word).strip()
        if width(candidate,size,font)>w:
            put(x,y,linewords,size,font,col)
            y+=lead
            linewords=word
        else:
            linewords=candidate
    put(x,y,linewords,size,font,col)
    if y>bottom: raise ValueError((s[:30],y,bottom))
    return y
def tag(y,s,x=L,col=teal):
    put(x,y,s,9,"Bold",col)
def page(i,section,title,subtitle):
    box(0,0,W,5,teal)
    put(L,37,"SBM     /     PASAPORT OKUMA ARAŞTIRMASI",8.4,"Bold",teal)
    put(R,37,section.upper(),8.4,"Bold",soft,"right")
    line(48)
    put(L,86,title,23.2,"Head",ink,limit=517)
    para(111,subtitle,size=11,lead=15.6,bottom=146)
    line(798)
    put(L,817,"MIDV-2020     /     Eşleştirilmiş pilot     •     14 Aralık 2026",8.4,"Reg",soft)
    put(R,817,f"{i:02d}    /    06",8.8,"Bold",teal,"right")
    c.bookmarkPage(f"p{i}")
    c.addOutlineEntry(title,f"p{i}")
def note(y,h,heading,body,bg=mint,accent=teal):
    box(L,y,515,h,bg)
    box(L,y,3,h,accent)
    put(L+14,y+20,heading,11,"Bold",accent)
    para(y+38,body,x=L+14,w=487,lead=14.6,size=10.2,col=ink,bottom=y+h-6)
def table(y,heads,rows,widths,h=24,size=9.2,highlight=(),header_size=8.4):
    if sum(widths)!=515: raise ValueError(widths)
    for i, row in enumerate([heads]+rows):
        selected = i-1 in highlight
        box(L,y,515,h,ink if not i else mint if selected else (light if i%2==0 else "#FFFFFF"))
        x=L
        for j,(v,w) in enumerate(zip(row,widths,strict=True)):
            col="#FFFFFF" if not i else teal if selected else ink
            font="Bold" if not i or selected or j==0 else "Reg"
            put(x+7 if j==0 else x+w-7,y+h/2+3.2,v,size if i else header_size,font,col,
                "left" if not j else "right",w-11)
            x+=w
        y+=h
    line(y)
    return y
def link(x,y,s,url):
    put(x,y,s,9,"Bold",blue)
    c.linkURL(url,(x,H-y-2,x+width(s,9,"Bold"),H-y+9),relative=0,thickness=0)
    line(y+2,x,x+width(s,9,"Bold"),blue)

RESULTS.mkdir(parents=True,exist_ok=True)
c=canvas.Canvas(str(RESULTS/"Pasaport-OCR-Pilot.pdf"),pagesize=(W,H),pageCompression=1)
c.setTitle("Pasaport okuma • Sekiz OCR modelinin eşleştirilmiş pilot değerlendirmesi")
c.setAuthor("SBM | Deney raporu")
c.setSubject("MIDV-2020 • MRZ tanıma, JSON çıktıları ve belirsizlik")
page(1,"01     /     Araştırma özeti","Pasaportu hangi model daha iyi okuyor?",
     "Sekiz yeni modeli aynı 20 kurgusal pasaportta karşılaştırdık. Her belge için temiz şablonu ve telefon fotoğrafını kullandık. Ana ölçüt, yedi alanın kaçını doğru döndürebildiğimizdi.")
winner=S["mrz",new[0],"photo"]
tag(166,"TELEFON FOTOĞRAFLARI    /    DOĞRU ALAN ORANI")
box(40,180,515,79,ink)
for x,v,s in [(55,pct(winner["pct"]),label(new[0])),(243,str(winner["correct"])+" / 140","Doğru alan"),(403,f'{winner["all7"]} / 20',"Yedi alanı da doğru belge")]:
    put(x,214,v,22,"Head","#FFFFFF")
    put(x,239,s,9.3,"Reg","#CAECE7")
put(40,289,"Aynı MRZ satırlarıyla sekiz yeni okuyucu",13.6,"Bold")
put(555,288,"Her grupta 140 alan",9,"Reg",soft,"right")
for x,t in [(40,"Model"),(220,"Telefon"),(467,"Telefon"),(548,"Temiz")]:
    put(x,314,t if x!=220 else "0",8.2,"Bold",soft,"left" if x<400 else "right")
put(306,314,"50",8.2,"Bold",soft,"center")
put(392,314,"100",8.2,"Bold",soft,"right")
line(322)
for i,n in enumerate(new):
    y=342+32*i
    a,b = [S["mrz",n,v] for v in ("template","photo")]
    put(40,y,label(n),10.1,"Bold",teal if not i else ink)
    box(220,y-8,172,7,"#E3EBF0")
    box(220,y-8,1.72*b["pct"],7,teal if not i else blue)
    put(467,y,pct(b["pct"]),10.2,"Bold",teal if not i else ink,"right")
    put(548,y,pct(a["pct"]),10.2,"Reg",soft,"right")
line(585)
para(605,"MRZ, pasaportun altındaki makinece okunabilir iki satırdır. Tüm okuyucular aynı ayrıştırıcıyla puanlandı. Boş alanlar paydaya dahildir. ¹ Nemotron v2 için İngilizce ağırlıklarla özel bir satır uyarlaması kullanıldı.",size=9.2,lead=13,bottom=644)
note(650,91,"Model seçimi için başlangıç noktası",
     "Önceki turdaki PP-OCRv6 Medium, telefonda 122 doğru, 18 boş ve sıfır yanlış alan verdi. Hatalı değer döndürme riskini önceliklendiriyorsak bağımsız doğrulamaya bu modelle başlamak mantıklı. Pilot sonuçları üretimde aynı oranları garanti etmez.")
para(762,"Kapsam     •     MRZ konumları hazır verildi. Tam sayfadan JSON üretimi ayrı bir deneyde ölçüldü (s. 5).",size=9.2,bottom=784)
c.showPage()
page(2,"02     /     Tanıma deneyleri","Doğru, yanlış ve boş alan dengesi",
     "Önceki yedi okuyucuyu aynı ölçütlerle yeniden puanladık. Tabloda 15 modeli telefondaki doğru alan oranına göre sıraladık. Yeşil satırlar bu turda çalıştırılan sekiz modeli gösterir.")
order=sorted([n for t,n,v in S if t=="mrz" and v=="photo"],key=lambda n:-S["mrz",n,"photo"]["pct"])
rows=[]
for n in order:
    s=S["mrz",n,"photo"]
    rows.append([label(n),pct(s["pct"]),f'{num(s["lo"])} – {num(s["hi"])}',s["correct"],s["wrong"],s["empty"],s["all7"],num(s["cer"])])
table(159,["Okuyucu","Doğru %","%95 aralık","Doğru","Yanlış","Boş","7/7","CER %"],rows,
      [133,62,93,50,47,37,37,56],h=23,size=9.0,highlight=[i for i,n in enumerate(order) if n in new])
para(547,"7/7, yedi alanı doğru olan belge sayısıdır (en çok 20). CER, toplam karakter düzenleme mesafesinin 1.760 referans karakterine oranıdır. Düşük CER daha iyidir. Tüm gözlemler sıfırsa bootstrap aralığı da sıfırda kalır. Bu durum yeni belgelerde başarı ihtimalinin sıfır olduğunu göstermez.",size=9.4,lead=14,bottom=584)
tag(609,"FARKLARI NASIL YORUMLAMALI?")
para(632,"Small ve Medium aynı belgelerde karşılaştırıldığında Small, 1 belgede daha fazla ve 9 belgede daha az alan okudu. Kalan 10 belgede doğru alan sayıları eşitti. Ortalama fark −15,00 yüzde puan, eşleştirilmiş %95 bootstrap aralığı −22,14 ile −7,86 puan arasında kaldı.",bottom=680)
para(690,"FastMRZ ile Medium arasındaki fark +1,43 puan (%95 aralık −12,86 ile +14,29). İkisi arasındaki tercih hatanın maliyetine bağlı. Bir boş alanın maliyeti 1 ise Medium’un kaybı 18, FastMRZ’nin kaybı 14 artı iki yanlışın maliyetidir. Yanlış başına maliyet 2’de eşitlenir, 2’yi aşarsa Medium daha az kayıp verir.",bottom=753)
para(770,"¹ Nemotron satır uyarlamasının sınırları ve aralıkların hesap yöntemi s. 6’da açıklanıyor.",size=9.1,bottom=785)
c.showPage()

page(3,"03     /     Hata analizi","Hangi bilgiler kayboluyor?",
     "Alan bazındaki sonuçlar, aynı karakter hata oranının neden farklı sayıda kullanışlı değer üretebildiğini açıklıyor. Aşağıdaki her hücre, 20 telefon fotoğrafındaki doğru sayısını gösterir.")
tag(159,"DOĞRU ALAN SAYISI    /    20 BELGE")
fmap={(r["model"],r["field"]):r["correct"] for r in data["fields"] if r["view"]=="photo" and r["task"]=="mrz"}
fields=["Ad","Soyad","No.","Uyruk","Doğum","Cinsiyet","Bitiş"]
for j,name in enumerate(fields):
    put(201+j*54,184,name,8.6,"Bold",soft,"center")
line(192)
for i,n in enumerate(["PP-OCRv6-medium","FastMRZ-3.1.1"]+new):
    y=197+23*i
    put(L,y+14,label(n),9.3,"Bold" if i<2 else "Reg",ink)
    for j,field in enumerate(MRZ_FIELDS):
        v=fmap[n,field]
        fill=["#F0F3F6","#D2EAE6","#A4D6CC","#499E92","#006C65"][0 if not v else 1 if v<6 else 2 if v<11 else 3 if v<16 else 4]
        box(175+j*54,y,52,21,fill)
        put(201+j*54,y+14,v,9.3,"Bold",ink if v<=15 else "#FFFFFF","center")
    if i==1: line(y+22)
tag(456,"SATIR UZUNLUĞU VE KONTROL BASAMAKLARI")
para(476,"Nuqta 0.8B’de CER %6,25 iken 20 fotoğrafın hepsinde en az bir satır 44 karakterden saptı. Alt satırın uzunluğu hatalıysa ayrıştırıcı tüm alanları boş bırakır. Üst satırdaki hata özellikle ad ve soyadı etkiler. TeleOCR, 17 fotoğrafta üst satır sonuna 100’den fazla «<» karakteri yazdı. Eklemeler de hata sayıldığı için CER %100’ü aşarak %758,24’e ulaştı.",size=10.3,lead=14.3,bottom=542)
tag(561,"ÇEKİM KOŞULUNA GÖRE PP-OCRv6 SMALL")
cs={r["condition"]:r for r in data["conditions"] if r["task"]=="mrz" and r["model"]=="PP-OCRv6-small"}
for i,(k,t) in enumerate([("glare","Parlama"),("low_light","Düşük ışık"),("outdoors","Dış mekân"),("perspective","Perspektif"),("table","Masa")]):
    x=40+i*104
    box(x,576,99,55,light if i else amber)
    put(x+9,593,t,9,"Bold",ink)
    put(x+9,619,str(cs[k]["correct"])+" / 28",15,"Head",teal if i else rust)
note(653,98,"Parlama grubu yeni bir deney gerektiriyor",
     "Small’ın boş bıraktığı 39 alanın 19’u parlama grubundaki dört belgeden geldi. Her koşulda farklı belgeler var. Dolayısıyla bu farkı tek başına parlamaya bağlayamayız. Etkiyi ölçmek için aynı belgeyi kontrollü ışık altında tekrar çekmek gerekir.",amber,rust)
para(774,"Koşul başına her ülkeden bir belge bulunuyor. Gruplar betimleyici amaçla gösterildi.",size=9.1)
c.showPage()
page(4,"04     /     Karar politikası","İki okuyucu anlaşamazsa ne olur?",
     "FastMRZ ve PP-OCRv6 Medium aynı alanlarda farklı hatalar yapıyor. İki okuyucunun kayıtlı çıktılarıyla iki karar kuralı denedik. Bu bölüm sonuçları gördükten sonra yapılmış keşifsel bir analizdir.")
tag(159,"BİR BELGEDEKİ İKİ HATA")
para(182,"FastMRZ’nin telefon grubundaki iki yanlışı aynı belgenin soyadı ve pasaport numarasındaydı. Çıktı bütün MRZ kontrollerini geçti. Medium soyadını boş bıraktı ve pasaport numarasını doğru verdi. Numaradaki çelişki belgeyi incelemeye yönlendirecek bir işaret sağladı.",bottom=240)
box(40,249,250,107,light)
box(305,249,250,107,mint)
for x,t,b in [(52,"A   /   Yalnızca ortak değerler","Bir alanı ancak iki model de aynı değeri verdiyse kabul et. Biri boş bıraktıysa veya değerler çelişiyorsa alanı boş bırak."),
              (317,"B   /   Çelişkide inceleme","İki dolu değer çelişirse belgeyi incelemeye ayır ve tüm alanları boş say. Çelişki yoksa bir okuyucunun boşlarını diğerinden tamamla.")]:
    put(x,271,t,10.6,"Bold",teal)
    para(292,b,x=x,w=226,size=10,lead=14,bottom=349)
tag(388,"TELEFON GRUBU    /    AYNI 20 BELGE")
rows=[]
for n in ["PP-OCRv6-medium","FastMRZ-3.1.1"]:
    r=S["mrz",n,"photo"]
    rows.append([label(n),r["correct"],r["wrong"],r["empty"],r["all7"],pct(r["pct"])])
for r in data["exploratory"]:
    if r["view"]=="photo":
        rows.append(["A  •  Ortak değerler" if r["policy"]=="agree" else "B  •  Çelişkide inceleme",r["correct"],r["wrong"],r["empty"],r["all7"],pct(r["pct"])])
table(402,["Yöntem","Doğru","Yanlış","Boş","7/7","Oran"],rows,[187,66,66,59,55,82],h=25,highlight=[3])
para(551,"B kuralıyla 128/140 doğru alan elde ettik (%91,43). Medium’a göre 6 ek doğru alan ve 2 ek tam belge kazandık. A kuralı 28 alanı, B kuralı 12 alanı boş bıraktı. Her iki kuralda da yanlış dönen değer gözlemedik.",bottom=611)
note(626,100,"Bu kurala hangi durumda güvenemeyiz?",
     "İki model aynı yanlışı yapabilir. Biri boş bıraktığında diğerinin tek başına verdiği yanlış değer de kabul edilebilir. Gözlenen sıfır hata bu riskleri ortadan kaldırmıyor. Kuralın 20 belge üzerinde seçilmiş olması iyimser sonuç üretmiş olabilir.",amber,rust)
para(752,"Bu iki karar kuralı yalnızca kayıtlar üzerinde simüle edildi. Çalışan API’nin davranışı değişmedi. Uyuşmazlık, belge sahteciliğini kanıtlamaz.",size=9.4,lead=14,bottom=782)
c.showPage()

page(5,"05     /     Tam sayfa deneyi","Tam sayfadan JSON üretmek",
     "İkinci deneyde modele pasaportun tamamını verdik. Konum bilgisi veya doğru değerleri paylaşmadık. İki yeni modeli, aynı sayfalardaki üç önceki ölçümle karşılaştırdık.")
tag(159,"TELEFON FOTOĞRAFLARI    /    ŞEMA VE ALAN HATALARI")
order=sorted([n for t,n,v in S if t=="page" and v=="photo"],key=lambda n:-S["page",n,"photo"]["pct"])
rows=[]
for n in order:
    s=S["page",n,"photo"]
    rows.append([label(n),pct(S["page",n,"template"]["pct"]),pct(s["pct"]),s["correct"],s["wrong"],s["empty"],s["invalid"]//7,s["all7"]])
table(176,["Model","Temiz %","Telefon %","Doğru","Yanlış","Boş","Ret / 20","7/7"],rows,
      [112,68,72,55,52,43,68,45],h=27,highlight=[i for i,n in enumerate(order) if n in JOBS])
para(360,"Yeşil satırlar yeni ölçümlerdir. İlk iki oran iki farklı görüntü grubunu gösterir. Sağdaki sayımlar yalnız telefona aittir. Ret, şemaya uymayan yanıt sayısıdır. Her ret yedi alan kaybı olarak toplam paydaya girer.",size=9.5,lead=14,bottom=404)
tag(433,"OKUMA İLE ÇIKTI BİÇİMİNİ AYIRMAK")
para(456,"Nuqta 0.8B, 40 tam sayfanın tamamında şema dışında yanıt verdi. Bazı yanıtlarda gözle okunabilir metin vardı. Aynı model, satır kırpımları verildiğinde telefonda 27 ve temiz görüntülerde 35 alanı doğru döndürdü. JSON ölçümündeki sıfır, istenen biçimin sağlanamadığını gösteriyor.",bottom=518)
q=S["page","Qianfan-OCR","photo"]
dates=next(d for d in date_patterns() if d["model"]=="Qianfan-OCR" and d["view"]=="photo")
para(536,f'Qianfan-OCR telefonda her alanı doldurdu. {q["wrong"]} uyuşmazlığın {dates["wrong_dates"]} tanesi tarihti. Sonradan yapılan biçim kontrolünde, {dates["dmy"]} değerin gün-ay-yıl ve {dates["ymd"]} değerin yıl-ay-gün düzeniyle aynı altı MRZ rakamını verdiğini gördük. Yüzyılı doğrulayamıyoruz. Bu {dates["dmy"]+dates["ymd"]} değeri ana skora eklemedik.',bottom=604)
note(620,100,"Aynı pasaport, farklı bilgi",
     "Satır deneyinde modelin MRZ’yi araması gerekmiyor. Tam sayfa deneyinde yer bulma, yazıyı tanıma, doğru alanla ilişkilendirme ve JSON üretme birlikte ölçülüyor. İki tablodaki yüzdeleri tek bir başarı sıralamasında birleştirmek yanıltıcı olur.")
para(748,"Tam sayfa girişinde uzun kenar en çok 1.440 piksel, yanıt sınırı 180 belirteçti. Uzun çıktılar bu sınırda kesilebilir. Çıktı onarımı uygulanmadı.",size=9.4,lead=14,bottom=780)
c.showPage()

page(6,"06     /     Yöntem ve kaynaklar","Deney nasıl tekrar edilir?",
     "Analiz birimi pasaporttur. Aynı kimliğin iki görünümünü eşleştirdik. Her görevde model girdilerinin piksel özetlerini, iki görev arasında ise belge kimliklerini ve yedi referans alanını kontrol ettik.")
tag(163,"01    /    ÖRNEKLEM VE GİRDİLER")
para(184,"MIDV-2020’den Azerbaycan, Yunanistan, Letonya ve Sırbistan için beşer kurgusal pasaport seçildi. Her ülkede 00, 40, 55, 65 ve 80 numaralı belgelerin şablonları ile birer telefon fotoğrafı kullanıldı. Telefon görüntülerinde köşelerle perspektif düzeltildi. MRZ satırları etiketli konumlardan kırpıldı. Tam sayfa deneyinde bu düzeltmeler yapılmadı.",size=10.1,lead=14.4,bottom=253)
tag(276,"02    /    ÖLÇÜTLER VE BELİRSİZLİK")
para(296,"Birincil ölçüt her görünümde 140 alandan doğru dönenlerin oranıdır. Boş ve reddedilen alanlar da paydada kalır. Kesinlik, yalnız dolu alanlar içinde doğru olanların payıdır. Dolu alan yoksa kesinlik tanımsızdır. Tarihler YYMMDD, adlar MRZ yazımıyla değerlendirilir. İki basamaklı yıl, yüzyıl doğruluğunu ölçmez.",size=10.1,lead=14.4,bottom=353)
para(370,"Her ülkeden beş pasaportu yerine koyarak 10.000 kez örnekledik. Bir pasaportun tüm alanları, modelleri ve iki görünümü aynı çekilişte kaldı. %95 aralıklar, örneklerin 2,5 ve 97,5 yüzdelikleridir. Tohum 20261214. Amaçlı küçük örneklemde bu aralıklar yalnız pilot içi değişkenliği gösterir. Çoklu karşılaştırma düzeltmesi uygulanmadı.",size=10.1,lead=14.4,bottom=435)
tag(457,"03    /    UYGULAMA VE SINIRLILIKLAR")
para(477,"Yerel Windows ortamında ONNX, PyTorch ve llama.cpp kullanıldı. TrOCR ve PP-OCRv6 CPU’da, diğer yeni modeller GPU’da çalıştı. Ağırlık biçimleri ve istemler farklıdır. Nemotron v2 İngilizce tanıyıcısı 32 konumla sınırlı olduğundan her satır dört eşit bölgeyle işlendi. Sonuç bu uyarlamaya aittir. Çalışma süreleri eşzamanlı yük nedeniyle karşılaştırma ölçütü yapılmadı.",size=10.1,lead=14.4,bottom=548)
tag(572,"04    /    BAĞIMSIZ DOĞRULAMA")
para(592,"Sonraki aşamada 80 ayrı belgede hata ve boş bırakma sınırları seçilmeli. Karar kuralı sabitlenip 298 belge son test için ayrılmalı. Otomatik MRZ bulma, görsel alandaki (VIZ) bilgilerle çelişkiler ve kapatılmış alanlarda tahmin riski ayrıca sınanmalı.",size=10.1,lead=14.4,bottom=642)
line(661)
tag(682,"KAYNAKLAR VE YAPAY ZEKÂ KATKISI")
link(40,703,"Bulatov ve ark. • MIDV-2020", "https://arxiv.org/abs/2107.00396")
link(207,703,"Zenodo • Veri ve lisans", "https://zenodo.org/records/18786808")
link(362,703,"Generated Photos • Yüzler", "https://generated.photos/")
para(726,"Veri lisansı CC BY-SA 2.5. Model kaynakları, sürümler ve çalıştırma adımları docs/STUDY8.md dosyasında. Kullanıcı karşılaştırma hedefini ve inceleme ilkesini belirledi. Codex deney kodunu, yerel çalıştırmayı, hesaplamaları ve rapor taslağını üstlendi. Bağımsız insan denetimi yapılmadı.",size=9.3,lead=13.3,bottom=784)
c.showPage()
c.save()
