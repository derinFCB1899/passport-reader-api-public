"""Generate a two-page Turkish validation brief from the published CSVs."""
import csv
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from scripts.validation80_report import RESULTS, FAST, MEDIUM, COMBINED, MODELS

for name, filename in [("R","arial"),("B","arialbd"),("H","georgiab")]:
    pm.registerFont(TTFont(name,str(Path("C:/Windows/Fonts")/(filename+".ttf"))))


def read(name):
    with (RESULTS / (name+".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def number(x):
    return f"{float(x):.2f}".replace(".",",").replace("-","−")


def pct(x):
    return "%"+number(x)


def interval(r):
    return number(r["lo"])+" – "+number(r["hi"])


def box(x,y,w,h,color):
    pdf.setFillColor(HexColor(color))
    pdf.rect(x,842-y-h,w,h,stroke=0,fill=1)


def text(x,y,s,size=10,font="R",color="#183449",right=False,limit=515):
    s=str(s)
    width=pm.stringWidth(s,font,size)
    if width>limit or (x if right else x+width)>562 or (x-width if right else x)<30:
        raise ValueError((s,width,limit))
    pdf.setFillColor(HexColor(color))
    pdf.setFont(font,size)
    pdf.drawString(x-width if right else x,842-y,s)


def para(y,s,end,x=40,w=515,sz=10.5):
    current=""
    for word in s.split():
        candidate=(current+" "+word).strip()
        if pm.stringWidth(candidate,"R",sz)>w:
            text(x,y,current,sz,"R",soft)
            y+=15
            current=word
        else:
            current=candidate
    if y>end:
        raise ValueError((s[:26],y,end))
    text(x,y,current,sz,"R",soft)


def heading(y,s):
    text(40,y,s,11.7,"B",teal)


def table(y,headers,rows,widths,highlight=-1,h=27):
    if sum(widths)!=515:
        raise ValueError(widths)
    for i,row in enumerate([headers]+rows):
        x=40
        special=i-1==highlight and i>0
        box(x,y,515,h,navy if i==0 else mint if special else "#F0F4F7" if i%2==0 else "#FFFFFF")
        for j,(a,w) in enumerate(zip(row,widths,strict=True)):
            text(x+7 if j==0 else x+w-7,y+h/2+3,a,8.6 if i==0 else 9.6,
                 "B" if j==0 or i==0 or special else "R",
                 "#FFFFFF" if i==0 else teal if special else navy,j>0,w-10)
            x+=w
        y+=h
    box(40,y,515,.6,line)


def page(n,title,desc):
    box(0,0,595,5,teal)
    text(40,36,"SBM     /     PASAPORT OKUMA ARAŞTIRMASI",8.6,"B",teal)
    text(555,36,"DOĞRULAMA     •     80 BELGE",8.6,"B",soft,True)
    box(40,48,515,.6,line)
    text(40,86,title,23,"H")
    para(111,desc,147,sz=10.7)
    box(40,798,515,.6,line)
    text(40,817,"MIDV-2020     /     14 Aralık 2026     /     Eşleştirilmiş doğrulama",8.5,"R",soft)
    text(555,817,f"0{n}    /    02",8.6,"B",teal,True)


def panel(y,h,title,body):
    box(40,y,515,h,mint)
    box(40,y,3,h,teal)
    text(54,y+20,title,11,"B",teal)
    para(y+39,body,y+h-7,54,487,10.2)


def outcomes(view,y):
    rows=[]
    for n in MODELS:
        s=summary[view,n]
        rows.append([labels[n],pct(s["pct"]),s["correct"],s["wrong"],s["empty"],
                     s["complete"]+"/80",s["docs_wrong"]])
    table(y,["Yöntem","Oran","Doğru","Yanlış","Boş","7/7","Hatalı belge"],rows,
          [134,70,59,58,51,58,85],2)


navy,teal,soft,mint,line="#142C42","#006C65","#425B70","#E3F3F0","#D5E1E6"
labels={FAST:"FastMRZ",MEDIUM:"PP-OCRv6 Medium",COMBINED:"Birleşik yöntem"}
summary={(r["view"],r["model"]):r for r in read("summary")}
merged=summary["photo",COMBINED]
audit={r["source"]:r for r in read("fusion_audit") if r["view"]=="photo"}
pdf=canvas.Canvas(str(RESULTS/"Pasaport-Dogrulama-80.pdf"),pagesize=(595,842))
pdf.setTitle("80 pasaportta MRZ tanıma ve inceleme kararı")
pdf.setAuthor("SBM | Deney raporu")
page(1,"İki okuyucuyu birlikte kullanmak",
     "FastMRZ ve PP-OCRv6 Medium’u pilotta kullanılmamış 80 pasaportta sınadık. Her belgenin temiz şablonunda ve bir telefon fotoğrafında aynı yedi alanı değerlendirdik.")
heading(166,"01    /    Telefon fotoğrafları")
outcomes("photo",180)
para(310,"Doğru alan oranı 560 beklenen alan üzerinden hesaplandı. 7/7, yedi alanı doğru belge sayısıdır. Hatalı belge sütunu, en az bir yanlış değer döndürülen belgeleri sayar. Boş alanlar doğru alan oranını düşürür.",349,sz=9.7)
heading(376,"02    /    Temiz şablonlar")
outcomes("template",389)
heading(528,"03    /    Birleşik yöntem telefonda ne kadar fark yarattı?")
rows=[]
for r in read("contrasts"):
    if r["left"]==COMBINED and r["view"]=="photo":
        rows.append([labels[r["right"]],number(r["pct"]),interval(r),r["better"],r["equal"],r["worse"]])
table(542,["Karşılaştırma","Fark (puan)","%95 aralık","Daha iyi","Eşit","Daha kötü"],
      rows,[134,82,108,67,51,73])
para(646,"Her pasaportta birleşik yöntemin doğru sayısından karşılaştırılan okuyucunun doğru sayısını çıkardık. Son üç sütun belge sayısıdır. Aralık sıfırı içeriyorsa farkın yönü belirsizdir.",684,sz=9.7)
panel(696,84,"Telefon fotoğraflarında birleşik karar",
      f'Birleşik yöntem telefonda {merged["correct"]} doğru alan döndürdü (%95 aralık {interval(merged)}). '
      f'İki okuyucunun aynı doğru değeri verdiği alan sayısı {audit["agreement"]["correct"]}. '
      f'Çelişki nedeniyle incelemeye ayrılan belge sayısı {merged["review"]}.')
pdf.showPage()

page(2,"Ek bilgi nereden geliyor?",
     "Pilot çalışmadaki kuralı koruduk. İki dolu değer çelişirse belgenin yedi alanını boş sayıp incelemeye ayırdık. Çelişki yoksa bir modelin boş bıraktığı alanı diğerinin değeriyle tamamladık.")
heading(164,"04    /    Telefon fotoğraflarında kararın kaynağı")
src={"agreement":"İki okuyucu aynı değeri verdi","fast_only":"Yalnız FastMRZ değer verdi",
     "medium_only":"Yalnız Medium değer verdi","both_empty":"İki okuyucu da boş bıraktı",
     "review":"Belge incelemeye ayrıldı"}
rows=[[title]+[audit[k][f] for f in ("correct","wrong","empty")] for k,title in src.items()]
table(179,["Kaynak","Doğru","Yanlış","Boş"],rows,[247,93,86,89],2,24)
glare = next(r for r in read("conditions") if r["view"] == "photo"
             and r["model"] == COMBINED and r["condition"] == "glare")
para(345, f'Parlama grubundaki {glare["n"]} belgede {7*int(glare["n"])} alandan {glare["empty"]} tanesi boş kaldı. '
     f'Tüm telefon fotoğraflarında toplam {merged["empty"]} alan boş kaldı. '
     'Çekim koşulları farklı belgelerde gözlendiği için sonuç nedensel bir etki göstermiyor.',381,sz=9.8)
heading(398,"05    /    Alan başına doğru sayısı (80 telefon fotoğrafı)")
fields={(r["model"],r["field"]):r for r in read("fields") if r["view"]=="photo"}
names={"given_names":"Ad","surname":"Soyadı","passport_number":"Pasaport numarası",
       "nationality":"Uyruk","birth_date":"Doğum tarihi","sex":"Cinsiyet","expiry_date":"Son geçerlilik tarihi"}
rows=[[title]+[fields[m,k]["correct"] for m in MODELS]+[fields[COMBINED,k]["wrong"]] for k,title in names.items()]
table(413,["Alan","FastMRZ","Medium","Birleşik","Birleşik yanlış"],rows,[155,85,85,85,105],h=21)
heading(608,"06    /    Kapsam ve yorum")
para(629,"Dört ülkeden 20’şer kurgusal pasaport seçildi. Belge köşeleri ve makinece okunabilir bölgenin (MRZ) satır konumları veri setinden alındı. Ölçüm, hazır satırların tanınmasını ve alan doğrulamasını kapsar. Tam sayfadan otomatik konum bulma ve kapalı alanlardan tahmin üretme ayrıca sınanmalıdır.",687,sz=10)
para(694,"Ülke içinde belge bazında 10.000 eşleştirilmiş bootstrap örneklemi alındı. Aralıklar 2,5 ve 97,5 yüzdelikleridir. Pilottaki 20 belge ve nihai testteki 298 belge bu analize girmedi. Gözlenen sıfır hata, gelecekteki belgelerde hata olmayacağını garanti etmez.",738,sz=10)
text(40,760,"MIDV-2020   /   Bulatov ve ark.   •   Zenodo 18786808   •   CC BY-SA 2.5   •   Generated Photos",9,"B",teal)
pdf.linkURL("https://zenodo.org/records/18786808",(40,78,460,95),relative=0,thickness=0)
text(40,779,"Kullanıcı karşılaştırmayı ve inceleme ilkesini önerdi. Codex kodu, ölçümleri ve raporu hazırladı.",9,"R",soft)
pdf.showPage()
pdf.save()
