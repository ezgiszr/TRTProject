**English** | [Türkçe](README.tr.md)
 
# Document Assistant: Turkish Document Q&A System (RAG)
 
A web app that runs scanned PDF documents through OCR, indexes them for vector search, and
answers questions in Turkish **based only on those documents**. Under each answer, it shows
which documents the answer came from. Everything runs locally: no requests go to external
services, and documents never leave the computer.
 
Built as an internship project. The interface is in Turkish because the app was made for
Turkish-speaking users.
 
![Assistant screen](docs/ekran-asistan.png)
 
*Assistant: the source documents are listed under each answer. The answer shown here was
compiled from two separate disclosures on KAP, Türkiye's Public Disclosure Platform, and both
are listed as sources.*
 
![Admin screen](docs/ekran-yonetim.png)
 
*Admin: document upload (drag and drop), department labels, search, filtering by department
and status, and document deletion.*
 
---
 
## Contents
 
- [How it works](#how-it-works)
- [Screens](#screens)
- [Requirements](#requirements)
- [Installation](#installation)
- [Running the app](#running-the-app)
- [Using the app](#using-the-app)
- [Performance](#performance)
- [Environment variables](#environment-variables)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [API endpoints](#api-endpoints)
- [Tools](#tools)
- [Known limitations](#known-limitations)
- [License](#license)
 
---
 
## How it works
 
```
Uploading a document:
  PDF ─> poppler (page images) ─> PaddleOCR ─> text
      ─> 1000-character chunks (200-character overlap)
      ─> bge-m3 embeddings (1024 dimensions) ─> Chroma vector store
 
Asking a question:
  Question ─> embedding ─> similarity search (4 nearest chunks)
           ─> qwen3:4b (chunks + last 3 turns of chat history)
           ─> answer + source documents
```
 
Three decisions shaped the project:
 
- **No answer without a source.** If no document chunk matches, the model is never called;
  the app simply says it could not find a source on the topic. This keeps the model from
  filling the gap with made-up information.
- **OCR results are cached.** The app takes the MD5 hash of each PDF and saves the OCR output
  in `ocr_cache/`. If the same document is uploaded again, OCR does not run a second time and
  indexing takes seconds.
- **Chat history is not stored on the server.** It stays in the browser (`localStorage`). Only
  the last turns of the open chat are sent to the model, limited by both message count and a
  character budget.
 
## Screens
 
| Screen | Address | Purpose |
|---|---|---|
| Assistant | `/` | Q&A, chat history, source documents under each answer |
| Admin | `/static/admin.html` | Document upload (drag and drop), department labels, search and filtering, document deletion |
 
---
 
## Requirements
 
| Requirement | Version | Why it is needed |
|---|---|---|
| Python | 3.13 (developed with 3.13.4) | Runs the app |
| [Ollama](https://ollama.com) | Tested with 0.32.5 | Runs the embedding and answer models locally |
| `bge-m3` model | — | Turns text into vectors (multilingual: Turkish question ↔ English document) |
| `qwen3:4b` model | — | Writes the answer |
| [Poppler](https://poppler.freedesktop.org/) | 23+ | Converts PDF pages to images (the input for OCR) |
| NVIDIA GPU | Optional | Speeds up OCR; without one, the app falls back to the CPU |
 
The models take up a few GB and are downloaded the first time you run `ollama pull`.
 
---
 
## Installation
 
### 1. Ollama
 
**Install:** Download the installer for your operating system from
[ollama.com/download](https://ollama.com/download). On Windows, Ollama starts running in the
background once installed, and an icon appears in the system tray (next to the clock).
 
**Check that it is running:**
 
```bash
ollama list
```
 
If this command returns a list (even an empty one), Ollama is running. If it says
`Warning: could not connect to a running Ollama instance`, see
[Troubleshooting](#ollama-is-not-running).
 
**Download the models:**
 
```bash
ollama pull bge-m3
```
 
```bash
ollama pull qwen3:4b
```
 
> `bge-m3` is a multilingual embedding model, chosen so that a Turkish question can match an
> English document. **Indexing and querying must use the same model.** If you change it, you
> need to delete the `app/chroma_db` folder and upload your documents again.
 
### 2. Poppler
 
Poppler converts PDF pages to images, which OCR then reads.
 
**Windows:** Download the latest release from
[poppler-windows](https://github.com/oschwartz10612/poppler-windows/releases), extract it to a
permanent location (e.g. `C:\poppler`), then register the `bin` folder once:
 
```bash
setx POPPLER_PATH "C:\poppler\Library\bin"
```
 
`setx` saves the value permanently but **does not affect terminals that are already open**.
Close and reopen your terminal (and VS Code) after running it.
 
**Linux:**
 
```bash
sudo apt install poppler-utils
```
 
**macOS:**
 
```bash
brew install poppler
```
 
On Linux and macOS, the package manager already adds Poppler to `PATH`, so you do not need to
set `POPPLER_PATH`.
 
### 3. Python packages
 
Clone the repository and create a virtual environment:
 
```bash
git clone https://github.com/ezgiszr/TRTProject.git
```
 
```bash
cd TRTProject
```
 
```bash
python -m venv venv
```
 
Activate the virtual environment on **Windows:**
 
```bash
venv\Scripts\activate
```
 
On **Linux / macOS:**
 
```bash
source venv/bin/activate
```
 
Install the packages:
 
```bash
pip install -r requirements.txt
```
 
This installs the **CPU** version of PaddlePaddle, which works on any machine but makes OCR
slow. If you have an NVIDIA GPU, switch to the GPU version (it is not on PyPI, only in Paddle's
own repository):
 
```bash
pip uninstall paddlepaddle
```
 
```bash
pip install paddlepaddle-gpu==3.3.1 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
```
 
Replace `cu126` with `cu118` or `cu129` to match your CUDA version.
 
---
 
## Running the app
 
The app needs **two servers running at the same time**: Ollama, which runs the models, and the
app's own server. This usually means **two terminals**.
 
**1. Ollama.** On Windows, it runs in the background after installation (its icon appears next
to the clock), so there is nothing more to do. If it is not running, start it in a terminal:
 
```bash
ollama serve
```
 
> **This command does not open anything.** `ollama serve` is a background service with no
> window, interface or web page. It occupies its terminal and keeps printing logs. It is not
> stuck; that means it is working. **Leave that terminal open** and **open a new one** for the
> app.
 
**2. App server.** In the second terminal, with the virtual environment active, run it **from
inside the `app` folder**:
 
```bash
cd app
```
 
```bash
python -m uvicorn main:app --reload
```
 
> The server must be started from inside `app/`. If you start it from another folder, you will
> get `ModuleNotFoundError: No module named 'main'`.
 
To run it without activating the virtual environment (Windows):
 
```bash
..\venv\Scripts\python.exe -m uvicorn main:app --reload
```
 
**3. Open the browser yourself.** The server is ready when you see
`Uvicorn running on http://127.0.0.1:8000` in the terminal, but **the browser does not open
automatically**. Go to <http://127.0.0.1:8000>.
 
Admin screen: <http://127.0.0.1:8000/static/admin.html> ·
API documentation: <http://127.0.0.1:8000/docs>
 
To stop the app, press `Ctrl+C` in its terminal.
 
---
 
## Using the app
 
When you first clone the repository, the vector store is **empty** and contains no documents.
Follow these steps:
 
1. Open the **Admin** screen (`/static/admin.html`).
2. Choose a department (**Birim**) at the top right: İK (HR), Finans (Finance), Teknik
   (Technical) or Genel (General). This label is saved with the document and used to filter the
   table.
3. Upload a PDF by dragging and dropping it, or with **Dosya seç** (Choose file).
4. **Wait.** OCR runs on the first upload and can take **a few minutes** per document. The
   screen shows "Yükleniyor ve dizinleniyor…" (Uploading and indexing…) and the buttons are
   locked. This is normal. If you upload the same document again later, the OCR result comes
   from the cache and it takes seconds.
5. When the document appears as "Hazır" (Ready) in the table, go to the **Assistant** screen
   and ask a question.
6. The first answer can take **20–60 seconds** (local model). The documents it came from are
   listed under the answer.
 
---
 
## Performance
 
These times were measured on a machine with an NVIDIA GPU (both models on the GPU):
 
| Operation | Time |
|---|---|
| Server startup | ~7 s |
| Page load | 0.1 s |
| Document list (first call) | ~2 s, then 0.3 s |
| **First question** | **~28 s** |
| **Following questions** | **~11 s** |
| Document upload + OCR (first time) | Minutes per document |
| Uploading the same document again | Seconds (OCR from cache) |
 
**The first question is slow because the models have to load.** Ollama does not load models into
memory until the first request arrives; `qwen3:4b` (~3.9 GB) and `bge-m3` (~0.7 GB) are loaded
at that moment. This takes about 17 seconds, and the rest is the actual answer generation.
 
**Ollama unloads a model after 5 minutes without use.** The first question after a break takes
~28 seconds again. If you are giving a demo, ask a "warm-up" question just before it; the
following questions drop to ~11 seconds.
 
Without a GPU, these times are noticeably longer.
 
## Environment variables
 
| Variable | Default | Description |
|---|---|---|
| `POPPLER_PATH` | (empty) | Poppler's `bin` folder. If empty, the app looks in `PATH`. Usually needed on Windows. |
| `OCR_DEVICE` | `gpu` | Set to `cpu` to run OCR directly on the CPU. If the GPU attempt fails, the app falls back to the CPU automatically. |
 
To set it for a single session (PowerShell):
 
```bash
$env:OCR_DEVICE = "cpu"
```
 
---
 
## Troubleshooting
 
### I ran `ollama serve` but nothing opened
 
This is expected, not an error. Ollama has no interface: the command occupies the terminal,
prints logs and waits there. To see the app, start the app server in a **second terminal** (see
[Running the app](#running-the-app)) and open <http://127.0.0.1:8000> in your browser
**yourself**.
 
### Ollama is not running
 
**Symptom:** Asking a question shows `Bağlantı hatası` (Connection error) on the screen, or this
appears in the terminal:
 
```
ConnectionError: Failed to connect to Ollama. Please check that Ollama is
downloaded, running and accessible. https://ollama.com/download
```
 
**Solution:** Start Ollama.
 
```bash
ollama serve
```
 
If Ollama is installed on Windows, you can also open it from the Start menu; it runs in the
background and its icon appears in the system tray. To check that it is running:
 
```bash
curl http://127.0.0.1:11434/api/version
```
 
### A model is not downloaded
 
**Symptom:** Ollama is running but the request returns 404, and the error message says the model
was not found and needs to be pulled.
 
**Solution:** List the installed models and download the missing one.
 
```bash
ollama list
```
 
You should see `bge-m3` and `qwen3:4b` in the list. If not:
 
```bash
ollama pull bge-m3 && ollama pull qwen3:4b
```
 
### Poppler is not found
 
**Symptom:** Uploading a document ends with "Hata" (Error), and the terminal shows:
 
```
Unable to get page count. Is poppler installed and in PATH?
```
 
The **Sayfa** (Page) column in the admin table also shows `—`.
 
**Solution:** Set `POPPLER_PATH` and reopen the terminal:
 
```bash
setx POPPLER_PATH "C:\poppler\Library\bin"
```
 
To make sure it points to the right folder, check that the folder contains `pdfinfo.exe` and
`pdftoppm.exe`.
 
### `ModuleNotFoundError: No module named 'main'`
 
You started the server from the wrong folder. Go into the `app` folder and try again:
 
```bash
cd app && python -m uvicorn main:app --reload
```
 
### The admin screen is empty and every question returns "no source found"
 
There are two possibilities:
 
1. **No documents have been uploaded yet.** This is normal; upload one from the Admin screen.
2. **The server was started from the wrong folder.** If Chroma cannot find the store, it
   silently opens an *empty* one without giving an error. Make sure you start the server from
   inside `app/`. You can check how many chunks are really in the store with this tool:
 
```bash
python araclar/depo_goruntule.py
```
 
### `paddlepaddle-gpu` does not install
 
`pip install paddlepaddle-gpu==3.3.1` does not work on its own because **this version is not on
PyPI** (the latest version there is 2.6.2). You need to point to Paddle's own repository:
 
```bash
pip install paddlepaddle-gpu==3.3.1 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
```
 
If you do not have a GPU, skip this: `requirements.txt` already installs the CPU version.
 
### I have a GPU, but OCR crashes or gives a CUDA error
 
If the GPU fails, the app falls back to the CPU on its own and prints this in the terminal
("GPU could not be used, falling back to CPU"):
 
```
[OCR] gpu kullanilamadi (...) -> CPU'ya dusuluyor
```
 
To skip the GPU attempt completely:
 
```bash
$env:OCR_DEVICE = "cpu"
```
 
### Port 8000 is in use
 
**Symptom:** The server does not start and the terminal shows an error about not being able to
bind to the address (`[Errno 10048]` on Windows, `[Errno 98] Address already in use` on
Linux/macOS).
 
Use another port:
 
```bash
python -m uvicorn main:app --reload --port 8001
```
 
### "Bu isimde bir belge daha önce yüklendi" (A document with this name was already uploaded)
 
The server does not accept a second document with the same file name (HTTP 409), and **no file is
uploaded**. Rename the file or delete the old document from the Admin screen.
 
### The "İncele" (View) button is disabled
 
The document is in the search index, but the file itself is missing from `app/uploads/` (it may
have been deleted by hand). Upload the document again.
 
### The first upload is very slow
 
This is normal. The first OCR run can take minutes per document; the result is saved in
`app/ocr_cache/` and the same document is not processed by OCR again. The GPU version is
noticeably faster.
 
### Answers are very slow
 
The model runs locally, and an answer from `qwen3:4b` can take 20–60 seconds. Answers are not
streamed, so you only see a loading indicator during this time (see
[Known limitations](#known-limitations)).
 
### I changed the embedding model and the results got worse
 
Indexing and search must use the same model. If `EMBED_MODEL` has changed, the old vectors are
meaningless: delete the `app/chroma_db` folder and upload the documents again.
 
---
 
## Project structure
 
```
app/
  main.py           FastAPI server and endpoints
  rag_core.py       Engine: OCR, chunking, indexing, retrieval, answering
  static/
    index.html      Assistant screen
    admin.html      Admin screen
    stajyer.png     Mascot
  chroma_db/        Vector store        ) created at runtime,
  ocr_cache/        OCR cache           ) not kept in the repo
  uploads/          Uploaded documents  )
araclar/            Tools
  depo_goruntule.py       Inspects the stored chunks and retrieval results
  vektor_disari_aktar.py  Exports the vectors to CSV
requirements.txt
```
 
## API endpoints
 
| Method | Address | Purpose |
|---|---|---|
| `GET` | `/` | Assistant screen |
| `POST` | `/sor` | Question + chat history → answer + sources |
| `POST` | `/admin/yukle` | Upload and index a document (409 if the name already exists) |
| `GET` | `/admin/belgeler` | Indexed documents, department, page count, total chunks |
| `GET` | `/admin/belge/{ad}` | Open a document in the browser |
| `DELETE` | `/admin/belge/{ad}` | Permanently delete a document from disk **and** the search index |
 
To try them interactively: <http://127.0.0.1:8000/docs>
 
## Tools
 
To see what is in the vector store (run from the repo root):
 
```bash
python araclar/depo_goruntule.py
```
 
This prints the number of chunks per document and their first lines. Other uses:
 
```bash
python araclar/depo_goruntule.py --detay
```
 
```bash
python araclar/depo_goruntule.py "yıllık izin kaç gün"
```
 
The last one ("how many days of annual leave") shows which chunks were returned for that
question and their similarity scores, which answers "why did it give this answer?" (Ollama must
be running because the question has to be turned into a vector; it is not needed for the summary
or `--detay`.)
 
To export the vectors as CSV:
 
```bash
python araclar/vektor_disari_aktar.py
```
 
---
 
## Known limitations
 
This is an internship project. The following were deliberately left out of scope:
 
- **No authentication.** The admin screen and the delete endpoint are open to anyone. The app is
  designed for local use only and should not be exposed to the internet as it is.
- **PDF only.** The engine reads PDFs; DOCX and XLSX files are not processed.
- **No page numbers in sources.** OCR merges all pages into a single text, so sources are shown
  at document level.
- **Answers are not streamed.** With the local model, an answer can take 20–60 seconds, and only
  a loading indicator is shown during this time.
- **Feedback buttons stay local** and are not saved to the server.
- **Upload size is not validated on the server.**
- **The chat history panel is hidden on mobile.**
 
## License
 
MIT, see [LICENSE](LICENSE).
 
