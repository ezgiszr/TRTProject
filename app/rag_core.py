from pdf2image import convert_from_path
from paddleocr import PaddleOCRVL
import ollama
import hashlib
import os
import tempfile

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

EMBED_MODEL = "bge-m3"

# PDF'i goruntuye ceviren poppler araclarinin yeri.
# main.py de sayfa sayisini okurken ayni yolu kullaniyor -> tek yerde dursun.
POPPLER_PATH = os.getenv("POPPLER_PATH") or None

OCR_DEVICE = os.getenv("OCR_DEVICE", "gpu")
_pipeline = None


def _ocr_pipeline():
    global _pipeline
    if _pipeline is None:
        try:
            _pipeline = PaddleOCRVL(device=OCR_DEVICE)
        except Exception as hata:
            if OCR_DEVICE == "cpu":
                raise
            print(f"[OCR] {OCR_DEVICE} kullanilamadi ({hata}) -> CPU'ya dusuluyor")
            _pipeline = PaddleOCRVL(device="cpu")
    return _pipeline

# Uretilen veriler (OCR onbellegi + vektor deposu) bu dosyanin yaninda durur.
# main.py'deki UPLOAD_DIR / STATIC_DIR ile ayni kural: yol CWD'ye gore kurulursa
# sunucuyu baska bir klasorden baslatmak Chroma'nin orada BOS bir depo acmasina
# yol acar. Hata verilmez -> yonetim sayfasi sifir belge gosterir, her soru
# "kaynak bulamadim" doner, ama PDF'ler uploads/ icinde durmaya devam eder.
_BURA = os.path.dirname(__file__)
OCR_CACHE_DIR = os.path.join(_BURA, "ocr_cache")
CHROMA_DIR = os.path.join(_BURA, "chroma_db")

os.makedirs(OCR_CACHE_DIR, exist_ok=True)  # aynı PDF ikinci kez OCR edilmesin


def _cache_yolu(dosya):
    with open(dosya, "rb") as f:
        ozet = hashlib.md5(f.read()).hexdigest()
    return os.path.join(OCR_CACHE_DIR, ozet + ".md")


def belgeyi_oku(dosya):
    cache = _cache_yolu(dosya)
    if os.path.exists(cache):
        print(f"[OCR] Önbellekten okundu: {cache}")
        with open(cache, "r", encoding="utf-8") as f:
            return f.read()

    sayfalar = convert_from_path(
        dosya,
        dpi=150,
        poppler_path=POPPLER_PATH,
    )
    print(f"[OCR] convert_from_path {len(sayfalar)} sayfa döndürdü")
    tum_metin = ""
    # Sayfa gorselleri sadece pipeline.predict'e girdi olmak icin var; sonuc
    # metne cevrilince isleri biter. Gecici klasorde tutuluyorlar -> ne
    # baslatildigin klasore sayfa_0.png birikir ne de eski bir dosya yeni
    # belgenin sayfasiyla karisir.
    # ignore_cleanup_errors: Windows'ta OCR dosyayi hala acik tutuyorsa
    # temizlik hatasi basariyla biten islemi cokertmesin.
    pipeline = _ocr_pipeline()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        for i, sayfa in enumerate(sayfalar):
            gorsel = os.path.join(gecici, f"sayfa_{i}.png")
            sayfa.save(gorsel)
            output = pipeline.predict(gorsel)
            for res in output:
                for blok in res.json["res"]["parsing_res_list"]:
                    tum_metin += blok["block_content"] + "\n"
            print(
                f"[OCR] Sayfa {i+1} işlendi, tum_metin şu an {len(tum_metin)} karakter"
            )

    with open(cache, "w", encoding="utf-8") as f:
        f.write(tum_metin)
    print(f"[OCR] Önbelleğe yazıldı: {cache}")
    return tum_metin


def belgeleri_indeksle(dosyalar, birim="Genel"):
    # birim: yukleme sirasinda secilen bolum (IK / Finans / Teknik / Genel).
    # Tum parcalara yaziliyor -> yonetim tablosu ve filtreler bunu okuyor.
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len,
    )
    tum_docs = []
    for dosya in dosyalar:
        metin = belgeyi_oku(dosya)
        docs = text_splitter.create_documents(
            texts=[metin],
            metadatas=[{"source": os.path.basename(dosya), "birim": birim}],
        )
        tum_docs.extend(docs)  # hepsini tek havuzda topla

    embeddings = OllamaEmbeddings(model=EMBED_MODEL)
    vector_store = Chroma.from_documents(
        documents=tum_docs,
        embedding=embeddings,
        collection_name="my_documents_collection",
        persist_directory=CHROMA_DIR,
    )
    return vector_store


def depoyu_yukle():
    embeddings = OllamaEmbeddings(model=EMBED_MODEL)
    return Chroma(
        collection_name="my_documents_collection",
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )


def ilgili_parcalari_getir(vector_store, soru, k=8):
    sonuclar = vector_store.similarity_search(soru, k=k)
    return sonuclar


# Prompt'a giren sohbet gecmisinin ust siniri.
# Istemci bunu zaten sadece acik olan sohbetle sinirliyor, ama tarayici bir
# guven siniri degil: elle atilan bir istek yuzlerce mesaj gonderebilir.
# Sinir burada, num_ctx'in yaninda duruyor -> baglam penceresi sessizce tasmasin.
GECMIS_MESAJ_SINIRI = 6  # son 3 soru-cevap turu
GECMIS_KARAKTER_SINIRI = 4000


def _gecmisi_kirp(gecmis):
    """Gecmisi yeniden eskiye dogru, karakter butcesi dolana kadar toplar.

    Iki olcut birlikte kullaniliyor: tek basina mesaj sayisi yetmez (bir cevap
    200 karakter de olabilir 4000 de), tek basina karakter butcesi ise cok eski
    turlari geri getirebilir.
    """
    secilen = []
    toplam = 0
    for eski in reversed(gecmis[-GECMIS_MESAJ_SINIRI:]):
        metin = eski.get("content", "")
        if toplam + len(metin) > GECMIS_KARAKTER_SINIRI:
            break
        secilen.append(eski)
        toplam += len(metin)
    secilen.reverse()  # kronolojik sıraya geri dön
    return secilen


def cevapla(mesaj, gecmis):

    vector_store = depoyu_yukle()

    parcalar = ilgili_parcalari_getir(vector_store, mesaj, k=4)

    # Hicbir belge parcasi eslesmediyse modeli hic cagirma: kaynaksiz cevap uydurmasin.
    if not parcalar:
        return {
            "cevap": "Bu konuda kaynak bulamadım. Yüklenmiş belgelerde bu soruya "
            "karşılık gelen bir bölüm yok.",
            "kaynaklar": [],
        }

    baglam = "\n\n".join(
        f"[Kaynak: {d.metadata.get('source', 'bilinmiyor')}]\n{d.page_content}"
        for d in parcalar
    )
    tum_kaynaklar = sorted(
        {
            m.get("source", "bilinmiyor")
            for m in vector_store._collection.get()["metadatas"]
        }
    )

    messages = [
        {
            "role": "system",
            "content": (
                "Sen bir belge analiz asistanısın. Sadece aşağıdaki belge "
                "parçalarına dayan, her zaman Türkçe cevap ver.\n\n"
                f"Yüklü belgeler ({len(tum_kaynaklar)} adet): "
                f"{', '.join(tum_kaynaklar)}\n\n"
                "Belge parçaları:\n" + baglam
            ),
        }
    ]

    for eski in _gecmisi_kirp(gecmis):
        messages.append(
            {
                "role": eski.get("role", "user"),
                "content": eski.get("content", ""),
            }
        )

    messages.append({"role": "user", "content": mesaj})

    answer = ollama.chat(
        model="qwen3:4b",
        messages=messages,
        options={"num_ctx": 8192},
    )
    cevap = answer["message"]["content"]

    # Cevabin dayandigi belgeler (tekrarsiz) -> arayuzdeki kaynak cipleri.
    # Sayfa numarasi tutulmuyor: OCR tum sayfalari tek metne birlestiriyor.
    kaynaklar = []
    gorulen = set()
    for d in parcalar:
        ad = d.metadata.get("source", "bilinmiyor")
        if ad in gorulen:
            continue
        gorulen.add(ad)
        tur = os.path.splitext(ad)[1].lstrip(".").upper() or "DOSYA"
        kaynaklar.append({"ad": ad, "tur": tur})

    return {"cevap": cevap, "kaynaklar": kaynaklar}
