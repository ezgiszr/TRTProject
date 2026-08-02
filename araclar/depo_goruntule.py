"""Chroma deposunu inceleme aracı.

Kullanım (repo kökünden):
    python araclar/depo_goruntule.py              -> özet: belge başına chunk sayısı
    python araclar/depo_goruntule.py --detay      -> her chunk'ın metnini de yazar
    python araclar/depo_goruntule.py "soru metni" -> o soru için retrieval sonucunu gösterir
"""

import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

# Depo app/ altinda; yol bu dosyaya gore kuruluyor -> araci hangi klasorden
# calistirirsan calistir ayni depoyu acar. CWD'ye gore kurulsaydi Chroma
# yanlis yerde bos bir depo yaratirdi.
_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROMA_DIR = os.path.join(_KOK, "app", "chroma_db")
COLLECTION = "my_documents_collection"
EMBED_MODEL = "bge-m3"


def ozet(detay=False):
    # Sadece okuma yapıyoruz; embedding modeline (dolayısıyla Ollama'ya) gerek yok.
    import chromadb

    client = chromadb.PersistentClient(path=CHROMA_DIR)
    col = client.get_collection(COLLECTION)
    kayitlar = col.get(include=["documents", "metadatas", "embeddings"])

    print(f"Koleksiyon : {COLLECTION}")
    print(f"Toplam chunk: {col.count()}")
    if len(kayitlar["embeddings"]):
        print(f"Vektör boyutu: {len(kayitlar['embeddings'][0])}")
    print()

    gruplar = {}
    for cid, metin, meta in zip(
        kayitlar["ids"], kayitlar["documents"], kayitlar["metadatas"]
    ):
        gruplar.setdefault(meta.get("source", "bilinmiyor"), []).append((cid, metin))

    for kaynak, parcalar in sorted(gruplar.items()):
        toplam = sum(len(m) for _, m in parcalar)
        print(f"[{kaynak}] {len(parcalar)} chunk, {toplam} karakter")
        for i, (cid, metin) in enumerate(parcalar):
            if detay:
                print(f"  --- chunk {i} (id={cid}) {len(metin)} karakter ---")
                print("  " + metin.replace("\n", "\n  "))
            else:
                print(f"  {i}: {' '.join(metin.split())[:100]}")
        print()


def sorgula(soru, k=4):
    # Arama yapmak için soruyu vektöre çevirmek gerekir -> Ollama çalışıyor olmalı.
    from langchain_ollama import OllamaEmbeddings
    from langchain_chroma import Chroma

    vs = Chroma(
        collection_name=COLLECTION,
        embedding_function=OllamaEmbeddings(model=EMBED_MODEL),
        persist_directory=CHROMA_DIR,
    )
    print(f"SORU: {soru}\n")
    for sira, (d, skor) in enumerate(vs.similarity_search_with_score(soru, k=k), 1):
        print(f"{sira}. skor={skor:.3f}  kaynak={d.metadata.get('source')}")
        print(f"   {' '.join(d.page_content.split())[:200]}\n")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    if arg is None:
        ozet()
    elif arg == "--detay":
        ozet(detay=True)
    else:
        sorgula(arg)
