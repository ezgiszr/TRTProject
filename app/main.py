from fastapi import FastAPI, UploadFile, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI()  # sunucu bu


# @app.get("/merhaba")
# def selam():  # /merhaba adresine gelindiğinde selam fonksiyonu çalışacak
#     return "Merhaba Ezgi!"


from pydantic import BaseModel  # pydantic FastApi ile beraber geliyor
from rag_core import cevapla, belgeleri_indeksle, depoyu_yukle, POPPLER_PATH
from pdf2image import pdfinfo_from_path

import os
import shutil

# Yuklenen dosyalarin durdugu klasor. STATIC_DIR gibi main.py'ye gore kuruluyor:
# boylece sunucuyu hangi klasorden baslatirsan baslat ayni yer kullanilir ve
# "Incele" tusu dosyayi her zaman bulur.
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Belgenin ait oldugu bolum. Arayuzdeki acilir liste ve filtre cipleriyle ayni.
BIRIMLER = ("İK", "Finans", "Teknik", "Genel")

# Arayuz dosyalari (HTML/CSS/JS/gorseller) tarayiciya buradan sunuluyor.
# Yol, main.py'nin bulundugu klasore gore kuruluyor -> sunucuyu nereden
# baslatirsan baslat calisir.
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def anasayfa():
    # Kok adres -> kullanici (Asistan) ekrani
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


class Soru(BaseModel):  # basemodel verinin nasıl bir veri olduğunu anlıyor
    mesaj: str
    gecmis: list = []


@app.post("/sor")
def sor(soru: Soru):
    # cevapla artik {"cevap": ..., "kaynaklar": [...]} donduruyor -> oldugu gibi ilet
    return cevapla(soru.mesaj, soru.gecmis)


@app.post("/admin/yukle")
def yukle(
    dosyalar: list[UploadFile],
    birim: str = Form("Genel"),  # arayuzdeki acilir listeden geliyor
):  # birden fazla dosya yüklemek istediğimiz için liste halinde atmamzı gerekiyor
    if birim not in BIRIMLER:
        raise HTTPException(
            status_code=400,
            detail="Geçersiz birim: " + birim,
        )

    # Ayni adli belge daha once yuklendiyse islem yapilmaz.
    # Kontrol EN BASTA yapilir: diske hicbir sey yazilmaz, OCR hic calismaz.
    # ("source" metadata'si dosya adi -> tabloda gorunen ad ile ayni sey)
    depo = depoyu_yukle()
    mevcut_adlar = {m["source"] for m in depo._collection.get()["metadatas"]}

    # basename: dosya adiyla uploads/ disina yazilmasin (".." vb.)
    adlar = [os.path.basename(d.filename or "") for d in dosyalar]
    adlar = [ad for ad in adlar if ad]

    # Daha once yuklenmis olanlar + ayni istekte iki kez secilmis olanlar
    cakisan = sorted({ad for ad in adlar if ad in mevcut_adlar})
    tekrarli = sorted({ad for ad in adlar if adlar.count(ad) > 1})

    if cakisan:
        raise HTTPException(
            status_code=409,  # 409 Conflict: ayni adli kayit zaten var
            detail=(
                "Bu isimde bir belge daha önce yüklendi, işlem yapılamaz: "
                + ", ".join(cakisan)
            ),
        )
    if tekrarli:
        raise HTTPException(
            status_code=409,
            detail=(
                "Aynı isimli dosya birden fazla kez seçildi, işlem yapılamaz: "
                + ", ".join(tekrarli)
            ),
        )

    yollar = []
    for d in dosyalar:
        ad = os.path.basename(d.filename or "")
        if not ad:
            continue
        yol = os.path.join(
            UPLOAD_DIR, ad
        )  # poppler(pdf i görsele çeviren) diskten okuduğu için diske kaydetmemiz gerekiyor
        with open(yol, "wb") as f:
            shutil.copyfileobj(d.file, f)
        yollar.append(yol)

    belgeleri_indeksle(yollar, birim=birim)

    return {
        "indekslenen": [os.path.basename(y) for y in yollar]
    }  # return → FastAPI'ye gider → JSON'a çevrilir → isteği yapan tarafa (tarayıcı/curl) geri döner.


# pdfinfo her cagrida ayri bir poppler sureci baslatiyor. Liste her cizimde
# yeniden cekildigi icin sonucu bellekte tutuyoruz; anahtar (yol, mtime, boyut)
# oldugundan dosya degisirse otomatik yeniden okunur.
_sayfa_onbellek = {}


def _sayfa_sayisi(yol):
    """PDF'in sayfa sayisi. OCR calistirmaz, poppler yalnizca basligi okur."""
    try:
        durum = os.stat(yol)
    except OSError:
        return None

    anahtar = (yol, durum.st_mtime, durum.st_size)
    if anahtar in _sayfa_onbellek:
        return _sayfa_onbellek[anahtar]

    try:
        sayfa = pdfinfo_from_path(yol, poppler_path=POPPLER_PATH).get("Pages")
    except Exception:
        sayfa = None  # PDF degil ya da bozuk -> arayuzde "—" gorunur

    _sayfa_onbellek[anahtar] = sayfa
    return sayfa


@app.get("/admin/belgeler")
def belgeler():  # endpoint
    depo = depoyu_yukle()
    kayitlar = depo._collection.get()
    adlar = sorted({k["source"] for k in kayitlar["metadatas"]})

    # ad -> birim. Bir belgenin tum parcalarinda ayni deger yazili, ilki yeterli.
    # Birim eklenmeden once indekslenen belgelerde bu alan yok -> "—"
    birimler = {}
    for k in kayitlar["metadatas"]:
        birimler.setdefault(k["source"], k.get("birim") or "—")

    # "var": dosyanin kendisi hala uploads/ icinde mi? Arayuz "Incele" tusunu
    # buna bakarak aciyor -> indekste kayitli ama dosyasi silinmis belgelerde
    # tusa basilinca 404 gormek yerine tus bastan pasif kaliyor.
    kayitlar_listesi = []
    for ad in adlar:
        yol = os.path.join(UPLOAD_DIR, os.path.basename(ad))
        dosya_var = os.path.isfile(yol)
        kayitlar_listesi.append(
            {
                "ad": ad,
                "var": dosya_var,
                "birim": birimler.get(ad, "—"),
                # sayfa/guncelleme yalnizca dosya diskte duruyorsa bilinebilir;
                # yoksa None -> arayuz "—" gosterir
                "sayfa": _sayfa_sayisi(yol) if dosya_var else None,
                "guncelleme": os.path.getmtime(yol) if dosya_var else None,
            }
        )

    return {
        "belgeler": kayitlar_listesi,
        # Dizindeki toplam metin parcasi (chunk). Sayfa sayisi tutulmuyor:
        # OCR tum sayfalari tek metne birlestiriyor, sonra 1000 karakterlik
        # parcalara boluyoruz -> olculebilen gercek birim bu.
        "parca": len(kayitlar["ids"]),
    }


@app.get("/admin/belge/{ad}")
def belge_ac(ad: str):
    # Belgeyi tarayiciya sunar -> "Incele" artik sadece yukleme oturumunda degil,
    # sayfa yenilense de baska bilgisayardan girilse de calisir.
    # os.path.basename: ".." veya klasor iceren adlarla uploads/ disina cikilmasin.
    guvenli_ad = os.path.basename(ad)
    yol = os.path.join(UPLOAD_DIR, guvenli_ad)
    if not os.path.isfile(yol):
        raise HTTPException(status_code=404, detail="Belge sunucuda bulunamadı")
    # inline: PDF'i indirmek yerine sekmede acar
    return FileResponse(yol, filename=guvenli_ad, content_disposition_type="inline")


@app.delete("/admin/belge/{ad}")
def belge_sil(ad: str):
    # Belgeyi TAMAMEN kaldirir: hem arama dizininden (chroma_db) hem diskten.
    # Dizinden silinmesi sart -> yoksa dosya gitse bile sorulara kaynak olmaya
    # devam eder. GERI ALINAMAZ.
    guvenli_ad = os.path.basename(ad)  # uploads/ disina cikilmasin
    yol = os.path.join(UPLOAD_DIR, guvenli_ad)

    depo = depoyu_yukle()
    dizinde_var = guvenli_ad in {
        m["source"] for m in depo._collection.get()["metadatas"]
    }
    dosya_var = os.path.isfile(yol)

    if not dizinde_var and not dosya_var:
        raise HTTPException(status_code=404, detail="Belge bulunamadı")

    # 1) Arama dizinindeki parcalar
    silinen_parca = 0
    if dizinde_var:
        eslesen = depo._collection.get(where={"source": guvenli_ad})
        silinen_parca = len(eslesen["ids"])
        depo._collection.delete(where={"source": guvenli_ad})

    # 2) Diskteki dosya
    if dosya_var:
        os.remove(yol)

    # OCR onbellegi (ocr_cache/) bilerek korunuyor: ayni belge tekrar
    # yuklenirse OCR bastan calismasin, saniyeler icinde indekslensin.
    return {
        "silinen": guvenli_ad,
        "parca": silinen_parca,
        "dosya_silindi": dosya_var,
    }
