from pdf2image import convert_from_path
from paddleocr import PaddleOCRVL
import ollama
import hashlib
import os

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

EMBED_MODEL = "bge-m3"

pipeline = PaddleOCRVL(device="gpu")

OCR_CACHE_DIR = "ocr_cache"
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
        poppler_path=r"C:\Users\Ezgi\Downloads\Release-26.02.0-0\poppler-26.02.0\Library\bin",
    )
    print(f"[OCR] convert_from_path {len(sayfalar)} sayfa döndürdü")
    tum_metin = ""
    for i, sayfa in enumerate(sayfalar):
        sayfa.save(f"sayfa_{i}.png")
        output = pipeline.predict(f"sayfa_{i}.png")
        for res in output:
            for blok in res.json["res"]["parsing_res_list"]:
                tum_metin += blok["block_content"] + "\n"
        print(f"[OCR] Sayfa {i+1} işlendi, tum_metin şu an {len(tum_metin)} karakter")

    with open(cache, "w", encoding="utf-8") as f:
        f.write(tum_metin)
    print(f"[OCR] Önbelleğe yazıldı: {cache}")
    return tum_metin


def belgeleri_indeksle(dosyalar):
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
            metadatas=[{"source": os.path.basename(dosya)}],
        )
        tum_docs.extend(docs)  # hepsini tek havuzda topla

    embeddings = OllamaEmbeddings(model=EMBED_MODEL)
    vector_store = Chroma.from_documents(
        documents=tum_docs,
        embedding=embeddings,
        collection_name="my_documents_collection",
        persist_directory="./chroma_db",
    )
    return vector_store


def depoyu_yukle():
    embeddings = OllamaEmbeddings(model=EMBED_MODEL)
    return Chroma(
        collection_name="my_documents_collection",
        embedding_function=embeddings,
        persist_directory="./chroma_db",
    )


def ilgili_parcalari_getir(vector_store, soru, k=8):
    sonuclar = vector_store.similarity_search(soru, k=k)
    return sonuclar


def cevapla(mesaj, gecmis):

    vector_store = depoyu_yukle()

    parcalar = ilgili_parcalari_getir(vector_store, mesaj, k=4)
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

    for eski in gecmis:
        messages.append(
            {
                "role": eski["role"],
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

    gecmis = gecmis + [
        {"role": "user", "content": mesaj},
        {"role": "assistant", "content": cevap},
    ]

    return cevap
