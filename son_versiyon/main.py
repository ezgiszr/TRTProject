from fastapi import FastAPI, UploadFile

app = FastAPI()  # sunucu bu


# @app.get("/merhaba")
# def selam():  # /merhaba adresine gelindiğinde selam fonksiyonu çalışacak
#     return "Merhaba Ezgi!"


from pydantic import BaseModel  # pydantic FastApi ile beraber geliyor
from rag_core import cevapla, belgeleri_indeksle

import os
import shutil

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


class Soru(BaseModel):  # basemodel verinin nasıl bir veri olduğunu anlıyor
    mesaj: str
    gecmis: list = []


@app.post("/sor")
def sor(soru: Soru):
    return {"cevap": cevapla(soru.mesaj, soru.gecmis)}


@app.post("/admin/yukle")
def yukle(
    dosyalar: list[UploadFile],
):  # birden fazla dosya yüklemek istediğimiz için liste halinde atmamzı gerekiyor
    yollar = []
    for d in dosyalar:
        yol = os.path.join(
            UPLOAD_DIR, d.filename
        )  # poppler(pdf i görsele çeviren) diskten okuduğu için diske kaydetmemiz gerekiyor
        with open(yol, "wb") as f:
            shutil.copyfileobj(d.file, f)
        yollar.append(yol)
    belgeleri_indeksle(yollar)

    return {
        "indekslenen": [os.path.basename(y) for y in yollar]
    }  # return → FastAPI'ye gider → JSON'a çevrilir → isteği yapan tarafa (tarayıcı/curl) geri döner.
