"""Chroma deposundaki vektörleri CSV'ye aktarır.

Kullanım (repo kökünden):
    python araclar/vektor_disari_aktar.py

Çıktı: vektorler.csv  (Excel / DBeaver / LibreOffice ile açılabilir)
  - Her satır bir chunk
  - Sütunlar: chunk_id, kaynak, v0, v1, ... v1023 (vektör değerleri)
"""

import chromadb
import csv
import os

# Depo app/ altinda; yol bu dosyaya gore kuruluyor (bkz. depo_goruntule.py).
# Cikti (vektorler.csv) bilerek calisilan klasore yaziliyor.
_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROMA_DIR = os.path.join(_KOK, "app", "chroma_db")
COLLECTION = "my_documents_collection"

client = chromadb.PersistentClient(path=CHROMA_DIR)
col = client.get_collection(COLLECTION)
r = col.get(include=["embeddings", "metadatas"])

if not len(r["embeddings"]):
    print("Depoda hiç vektör yok.")
    raise SystemExit

boyut = len(r["embeddings"][0])
with open("vektorler.csv", "w", newline="", encoding="utf-8") as f:
    yazici = csv.writer(f)
    yazici.writerow(["chunk_id", "kaynak"] + [f"v{i}" for i in range(boyut)])
    for cid, meta, vek in zip(r["ids"], r["metadatas"], r["embeddings"]):
        yazici.writerow([cid, meta.get("source", "")] + list(vek))

print(f"vektorler.csv olusturuldu: {len(r['embeddings'])} satir, {boyut} vektor sutunu")
