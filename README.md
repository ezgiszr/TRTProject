# stajProje — Belge Soru-Cevap Sistemi (RAG)

PDF belgeleri yükleyip içeriğinden Türkçe soru-cevap yapan bir uygulama.
OCR (PaddleOCR) + embedding (bge-m3) + vektör arama (Chroma) + LLM (qwen3) kullanır.

## Yapı
Güncel sürüm `son_versiyon/` klasöründedir:
- `rag_core.py` — motor: OCR, indeksleme, retrieval, cevaplama
- `main.py` — FastAPI sunucusu (API uç noktaları)
- `static/` — arayüz sayfaları

## Gereksinimler
- Python 3.13, Ollama (bge-m3 ve qwen3:4b modelleri), Poppler

## Çalıştırma
    cd son_versiyon
    ..\venv\Scripts\python.exe -m uvicorn main:app --reload

Sonra tarayıcıda: http://127.0.0.1:8000/docs