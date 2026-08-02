# Belge Asistanı — Türkçe Belge Soru-Cevap Sistemi (RAG)

Taranmış PDF belgeleri OCR'dan geçirip vektör aramasıyla indeksleyen, sonra **yalnızca o
belgelere dayanarak** Türkçe soru-cevap yapan bir web uygulaması. Her cevabın altında,
cevabın hangi belgeden üretildiği gösterilir. Tamamı yerelde çalışır; hiçbir dış servise
veri gönderilmez.

> **English summary** — A Turkish document Q&A (RAG) web app. Scanned PDFs are OCR'd with
> PaddleOCR, split into overlapping chunks, embedded with `bge-m3` and stored in Chroma.
> Questions are answered by a local `qwen3:4b` model through Ollama, grounded strictly in
> the retrieved chunks, and every answer cites the documents it came from. Runs entirely
> offline — no external API calls, no data leaves the machine.

<!-- EKRAN GÖRÜNTÜSÜ: docs/ klasörü açıp iki png koyduktan sonra şu iki satırı aç:
![Asistan ekranı](docs/ekran-asistan.png)
![Yönetim ekranı](docs/ekran-yonetim.png)
-->

## Nasıl çalışıyor

```
Belge yükleme:
  PDF ─> poppler (sayfa görselleri) ─> PaddleOCR ─> metin
      ─> 1000 karakterlik parçalar (200 karakter örtüşmeli)
      ─> bge-m3 embedding (1024 boyut) ─> Chroma vektör deposu

Soru sorma:
  Soru ─> embedding ─> benzerlik araması (en yakın 4 parça)
       ─> qwen3:4b (parçalar + son 3 tur sohbet geçmişi)
       ─> cevap + kaynak belgeler
```

Projenin belirleyici üç kararı:

- **Kaynaksız cevap üretilmez.** Hiçbir belge parçası eşleşmezse model hiç çağrılmaz;
  uygulama doğrudan "bu konuda kaynak bulamadım" der. Modelin boşluğu doldurup uydurması
  bu şekilde engellenir.
- **OCR önbelleklenir.** Her PDF'in md5 özeti alınıp OCR çıktısı diske yazılır. Aynı belge
  ikinci kez yüklenirse OCR baştan çalışmaz, indeksleme saniyeler sürer.
- **Sohbet geçmişi sunucuda tutulmaz.** Geçmiş tarayıcıda (`localStorage`) durur; modele
  yalnızca açık olan sohbetin son turları, karakter bütçesiyle sınırlanarak gönderilir.

## Ekranlar

| Ekran | Adres | Ne yapar |
|---|---|---|
| Asistan | `/` | Soru-cevap, sohbet geçmişi, her cevabın altında kaynak belgeler |
| Yönetim | `/static/admin.html` | Belge yükleme (sürükle-bırak), birim etiketleme, arama/filtreleme, belge silme |

## Kurulum

### 1. Ollama ve modeller

[Ollama](https://ollama.com) kurulduktan sonra iki model gerekir:

```bash
ollama pull bge-m3
ollama pull qwen3:4b
```

`bge-m3` çok dilli bir embedding modeli — Türkçe soruyla İngilizce belge eşleşmesi için
seçildi. İndeksleme ve sorgulama aynı modeli kullanmak zorundadır; model değişirse
`app/chroma_db` silinip belgeler yeniden indekslenmelidir.

### 2. Poppler

PDF sayfalarını görsele çevirir. Linux'ta `apt install poppler-utils`, macOS'ta
`brew install poppler` PATH'e kurar ve ek ayar gerekmez.

Windows'ta [poppler-windows](https://github.com/oschwartz10612/poppler-windows/releases)
indirilip `bin` klasörü bir kez gösterilir:

```bash
setx POPPLER_PATH "C:\poppler\Library\bin"
```

### 3. Python paketleri

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

GPU yoksa `requirements.txt` içindeki `paddlepaddle-gpu` yerine `paddlepaddle` kurun;
uygulama GPU bulamazsa zaten kendiliğinden CPU'ya düşer (yavaş ama çalışır).

### 4. Çalıştırma

```bash
cd app
python -m uvicorn main:app --reload
```

Tarayıcıda `http://127.0.0.1:8000` — API dokümantasyonu için `/docs`.

İlk kullanımda depo boştur: önce **Yönetim** ekranından belge yükleyin. İlk OCR belge
başına birkaç dakika sürebilir; sonraki yüklemeler önbellekten gelir.

## Ortam değişkenleri

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `POPPLER_PATH` | (boş) | Poppler `bin` klasörü. Boşsa PATH'ten aranır. |
| `OCR_DEVICE` | `gpu` | `cpu` yazılırsa OCR doğrudan CPU'da çalışır. GPU başarısız olursa zaten CPU'ya düşülür. |

## Proje yapısı

```
app/
  main.py           FastAPI sunucusu ve uç noktalar
  rag_core.py       Motor: OCR, parçalama, indeksleme, retrieval, cevaplama
  static/           Arayüz (index.html = asistan, admin.html = yönetim)
  chroma_db/        Vektör deposu     ) çalışırken oluşur,
  ocr_cache/        OCR önbelleği     ) repoda tutulmaz
  uploads/          Yüklenen belgeler )
araclar/
  depo_goruntule.py       Depodaki chunk'ları ve retrieval sonucunu inceler
  vektor_disari_aktar.py  Vektörleri CSV'ye aktarır
```

## API uç noktaları

| Yöntem | Adres | İş |
|---|---|---|
| `POST` | `/sor` | Soru + sohbet geçmişi → cevap + kaynaklar |
| `POST` | `/admin/yukle` | Belge yükle ve indeksle (aynı adlı belge varsa 409) |
| `GET` | `/admin/belgeler` | İndekslenmiş belgeler, birim, sayfa sayısı, toplam parça |
| `GET` | `/admin/belge/{ad}` | Belgeyi tarayıcıda aç |
| `DELETE` | `/admin/belge/{ad}` | Belgeyi diskten **ve** arama dizininden kalıcı sil |

## Bilinen sınırlar

Bu bir staj projesidir; aşağıdakiler bilinçli olarak kapsam dışında bırakıldı:

- **Kimlik doğrulama yok.** Yönetim ekranı ve silme ucu herkese açık. Yalnızca yerel
  kullanım için tasarlandı, olduğu gibi internete açılmamalıdır.
- **Yalnızca PDF.** Motor PDF okur; dosya seçici başka türleri kabul ediyor gibi görünse de
  DOCX/XLSX işlenmez.
- **Kaynaklarda sayfa numarası yok.** OCR tüm sayfaları tek metne birleştirdiği için kaynak
  gösterimi belge adı düzeyinde kalıyor.
- **Cevaplar akış (streaming) hâlinde gelmiyor;** yerel modelde bir cevap 20-60 saniye
  sürebiliyor ve bu sürede yalnızca bekleme göstergesi görünüyor.
- **Geri bildirim düğmeleri yerelde kalır,** sunucuya kaydedilmez.
- **Yükleme boyutu sunucuda doğrulanmaz.**

## Lisans

MIT — bkz. [LICENSE](LICENSE).
