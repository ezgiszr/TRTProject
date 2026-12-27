# Belge Asistanı — Türkçe Belge Soru-Cevap Sistemi (RAG)

Taranmış PDF belgeleri OCR'dan geçirip vektör aramasıyla indeksleyen, sonra **yalnızca o
belgelere dayanarak** Türkçe soru-cevap yapan bir web uygulaması. Her cevabın altında,
cevabın hangi belgeden üretildiği gösterilir. Tamamı yerelde çalışır: hiçbir dış servise
istek gitmez, belgeler bilgisayardan çıkmaz.

> **English summary** — A Turkish document Q&A (RAG) web app. Scanned PDFs are OCR'd with
> PaddleOCR, split into overlapping chunks, embedded with `bge-m3` and stored in Chroma.
> Questions are answered by a local `qwen3:4b` model through Ollama, grounded strictly in
> the retrieved chunks, and every answer cites the documents it came from. Runs entirely
> offline — no external API calls, no data leaves the machine.

![Asistan ekranı](docs/ekran-asistan.png)

*Asistan — cevabın altında, cevabın hangi belgelerden üretildiği gösterilir. Buradaki
yanıt iki ayrı KAP bildiriminden derlendi ve ikisi de kaynak olarak listelendi.*

![Yönetim ekranı](docs/ekran-yonetim.png)

*Yönetim — belge yükleme (sürükle-bırak), birim etiketleme, arama, birim ve duruma göre
filtreleme, belge silme.*

---

## İçindekiler

- [Nasıl çalışıyor](#nasıl-çalışıyor)
- [Ekranlar](#ekranlar)
- [Gereksinimler](#gereksinimler)
- [Kurulum](#kurulum)
- [Çalıştırma](#çalıştırma)
- [Uygulamayı kullanma](#uygulamayı-kullanma)
- [Ne kadar sürer](#ne-kadar-sürer)
- [Ortam değişkenleri](#ortam-değişkenleri)
- [Sorun giderme](#sorun-giderme)
- [Proje yapısı](#proje-yapısı)
- [API uç noktaları](#api-uç-noktaları)
- [Araçlar](#araçlar)
- [Bilinen sınırlar](#bilinen-sınırlar)
- [Lisans](#lisans)

---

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
- **OCR önbelleklenir.** Her PDF'in md5 özeti alınıp OCR çıktısı `ocr_cache/` içine yazılır.
  Aynı belge ikinci kez yüklenirse OCR baştan çalışmaz, indeksleme saniyeler sürer.
- **Sohbet geçmişi sunucuda tutulmaz.** Geçmiş tarayıcıda (`localStorage`) durur; modele
  yalnızca açık olan sohbetin son turları, hem mesaj sayısı hem karakter bütçesiyle
  sınırlanarak gönderilir.

## Ekranlar

| Ekran | Adres | Ne yapar |
|---|---|---|
| Asistan | `/` | Soru-cevap, sohbet geçmişi, her cevabın altında kaynak belgeler |
| Yönetim | `/static/admin.html` | Belge yükleme (sürükle-bırak), birim etiketleme, arama/filtreleme, belge silme |

---

## Gereksinimler

| Gereksinim | Sürüm | Neden gerekli |
|---|---|---|
| Python | 3.13 (3.13.4 ile geliştirildi) | Uygulamanın kendisi |
| [Ollama](https://ollama.com) | 0.32.5 ile test edildi | Embedding ve cevap üreten modelleri yerelde çalıştırır |
| `bge-m3` modeli | — | Metni vektöre çevirir (çok dilli: Türkçe soru ↔ İngilizce belge) |
| `qwen3:4b` modeli | — | Cevabı yazar |
| [Poppler](https://poppler.freedesktop.org/) | 23+ | PDF sayfalarını görsele çevirir (OCR'ın girdisi) |
| NVIDIA GPU | opsiyonel | OCR'ı hızlandırır; yoksa CPU'ya düşülür |

Modeller birkaç GB yer kaplar ve ilk `ollama pull` sırasında indirilir.

---

## Kurulum

### 1. Ollama

**Kur:** [ollama.com/download](https://ollama.com/download) adresinden işletim sistemine
uygun kurulumu indir. Windows'ta kurulum bitince Ollama arka planda çalışmaya başlar ve
sistem tepsisinde (saatin yanında) bir simge görürsün.

**Çalıştığını doğrula:**

```bash
ollama list
```

Bu komut bir liste (boş bile olsa) döndürüyorsa Ollama ayakta demektir.
`Warning: could not connect to a running Ollama instance` diyorsa
[Sorun giderme](#ollama-kapalı) bölümüne bak.

**Modelleri indir:**

```bash
ollama pull bge-m3
```

```bash
ollama pull qwen3:4b
```

> `bge-m3` çok dilli bir embedding modelidir; Türkçe soruyla İngilizce belgenin
> eşleşebilmesi için seçildi. **İndeksleme ve sorgulama aynı modeli kullanmak
> zorundadır** — bu modeli değiştirirsen `app/chroma_db` klasörünü silip belgeleri
> yeniden yüklemen gerekir.

### 2. Poppler

PDF sayfalarını görsele çevirir. OCR bu görseller üzerinde çalışır.

**Windows:** [poppler-windows sürümleri](https://github.com/oschwartz10612/poppler-windows/releases)
sayfasından son sürümü indir, kalıcı bir yere çıkar (örn. `C:\poppler`), sonra `bin`
klasörünü bir kez tanıt:

```bash
setx POPPLER_PATH "C:\poppler\Library\bin"
```

`setx` kalıcı yazar ama **açık olan terminalleri etkilemez** — komuttan sonra terminali
(ve VS Code'u) kapatıp yeniden aç.

**Linux:**

```bash
sudo apt install poppler-utils
```

**macOS:**

```bash
brew install poppler
```

Linux ve macOS'ta paket yöneticisi poppler'ı zaten `PATH`'e koyar; `POPPLER_PATH`
tanımlamana gerek yoktur.

### 3. Python paketleri

Depoyu klonla ve sanal ortam kur:

```bash
git clone https://github.com/ezgiszr/stajProje.git
```

```bash
cd stajProje
```

```bash
python -m venv venv
```

Sanal ortamı etkinleştir — **Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

Paketleri kur:

```bash
pip install -r requirements.txt
```

Bu, PaddlePaddle'ın **CPU** sürümünü kurar; her makinede çalışır, OCR yavaştır.
NVIDIA GPU'n varsa GPU sürümüne geç (PyPI'da bulunmaz, Paddle'ın kendi deposundadır):

```bash
pip uninstall paddlepaddle
```

```bash
pip install paddlepaddle-gpu==3.3.1 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
```

`cu126` yerine CUDA sürümüne göre `cu118` veya `cu129` kullan.

---

## Çalıştırma

Uygulama **iki ayrı sunucunun aynı anda çalışmasını** ister: modelleri çalıştıran Ollama ve
uygulamanın kendi sunucusu. Bu yüzden genelde **iki terminal** kullanılır.

**1. Ollama.** Windows'ta kurulumdan sonra arka planda kendiliğinden çalışır (saatin
yanında simgesi görünür); bu durumda ekstra bir şey yapmana gerek yok. Çalışmıyorsa bir
terminalde:

```bash
ollama serve
```

> **Bu komut hiçbir şey açmaz.** `ollama serve` bir arka plan servisidir; penceresi,
> arayüzü ya da web sayfası yoktur. Çalıştığı terminali meşgul eder ve log basmaya devam
> eder — takılmış değildir, çalışıyor demektir. O terminali **açık bırak** ve uygulama için
> **yeni bir terminal aç**.

**2. Uygulama sunucusu.** İkinci terminalde, sanal ortam etkinken, **`app` klasörünün
içinden**:

```bash
cd app
```

```bash
python -m uvicorn main:app --reload
```

> Sunucu `app/` içinden başlatılmalıdır. Başka bir klasörden başlatırsan
> `ModuleNotFoundError: No module named 'main'` alırsın.

Sanal ortamı etkinleştirmeden çalıştırmak istersen (Windows):

```bash
..\venv\Scripts\python.exe -m uvicorn main:app --reload
```

**3. Tarayıcıyı sen aç.** Terminalde `Uvicorn running on http://127.0.0.1:8000` satırını
gördüğünde sunucu hazırdır, ama **tarayıcı kendiliğinden açılmaz** — adresi elle yazman
gerekir: <http://127.0.0.1:8000>

Yönetim ekranı: <http://127.0.0.1:8000/static/admin.html> ·
API dokümantasyonu: <http://127.0.0.1:8000/docs>

Durdurmak için uygulamanın çalıştığı terminalde `Ctrl+C`.

---

## Uygulamayı kullanma

Depo ilk klonlandığında vektör deposu **boştur**; hiçbir belge yoktur. Sırasıyla:

1. **Yönetim** ekranını aç (`/static/admin.html`).
2. Sağ üstten **Birim** seç (İK / Finans / Teknik / Genel). Bu etiket belgeye yazılır ve
   tabloda filtrelemek için kullanılır.
3. PDF'i sürükle-bırak ya da **Dosya seç** ile yükle.
4. **Bekle.** İlk yüklemede OCR çalışır ve belge başına **birkaç dakika** sürebilir; ekranda
   "Yükleniyor ve dizinleniyor…" yazar ve düğmeler kilitlenir. Bu normaldir. Aynı belgeyi
   ileride tekrar yüklersen OCR önbellekten gelir, saniyeler sürer.
5. Belge tabloda "Hazır" göründüğünde **Asistan** ekranına geç ve soru sor.
6. İlk cevap **20-60 saniye** sürebilir (yerel model). Cevabın altında hangi belgeden
   üretildiği yazar.

---

## Ne kadar sürer

Aşağıdaki süreler NVIDIA GPU'lu bir makinede ölçüldü (her iki model de GPU'da):

| İşlem | Süre |
|---|---|
| Sunucunun açılması | ~7 sn |
| Sayfanın yüklenmesi | 0,1 sn |
| Belge listesi (ilk çağrı) | ~2 sn, sonrakiler 0,3 sn |
| **İlk soru** | **~28 sn** |
| **Sonraki sorular** | **~11 sn** |
| Belge yükleme + OCR (ilk kez) | belge başına dakikalar |
| Aynı belgeyi yeniden yükleme | saniyeler (OCR önbellekten) |

**İlk sorunun uzun sürmesinin sebebi model yüklemedir.** Ollama, modelleri ilk istek gelene
kadar belleğe almaz; `qwen3:4b` (~3,9 GB) ve `bge-m3` (~0,7 GB) o anda yüklenir. Bu yaklaşık
17 saniye tutar, kalanı gerçek cevap üretimidir.

**Ollama, 5 dakika kullanılmayan modeli bellekten atar.** Aradan zaman geçtikten sonraki ilk
soru yine ~28 saniye sürer. Sunum yapacaksan hemen öncesinde bir "ısıtma" sorusu sor —
sonraki sorular ~11 saniyeye iner.

GPU yoksa bu süreler belirgin şekilde artar.

## Ortam değişkenleri

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `POPPLER_PATH` | (boş) | Poppler `bin` klasörü. Boşsa `PATH` içinde aranır. Windows'ta genelde gerekir. |
| `OCR_DEVICE` | `gpu` | `cpu` yazılırsa OCR doğrudan CPU'da çalışır. GPU denemesi başarısız olursa zaten otomatik CPU'ya düşülür. |

Tek seferlik denemek için (PowerShell):

```bash
$env:OCR_DEVICE = "cpu"
```

---

## Sorun giderme

### `ollama serve` çalıştırdım ama hiçbir şey açılmadı

Doğru davranış bu, hata değil. Ollama'nın arayüzü yoktur: komut terminali meşgul eder,
log basar ve orada bekler. Uygulamayı görmek için **ikinci bir terminalde** uygulama
sunucusunu da başlatman (bkz. [Çalıştırma](#çalıştırma)) ve tarayıcıda
<http://127.0.0.1:8000> adresini **elle** açman gerekir.

### Ollama kapalı

**Belirti:** Soru sorunca ekranda `Bağlantı hatası` çıkıyor, ya da terminalde:

```
ConnectionError: Failed to connect to Ollama. Please check that Ollama is
downloaded, running and accessible. https://ollama.com/download
```

**Çözüm:** Ollama'yı başlat.

```bash
ollama serve
```

Windows'ta Ollama kurulu ise Başlat menüsünden de açabilirsin; arka planda çalışır ve
sistem tepsisinde simgesi görünür. Ayakta olduğunu şöyle doğrula:

```bash
curl http://127.0.0.1:11434/api/version
```

### Model indirilmemiş

**Belirti:** Ollama çalışıyor ama istek 404 dönüyor; hata mesajında modelin bulunamadığı
ve `pull` edilmesi gerektiği yazar.

**Çözüm:** Yüklü modelleri gör, eksik olanı indir.

```bash
ollama list
```

Listede `bge-m3` ve `qwen3:4b` görünmelidir. Yoksa:

```bash
ollama pull bge-m3 && ollama pull qwen3:4b
```

### Poppler bulunamıyor

**Belirti:** Belge yüklerken yükleme "Hata" ile bitiyor, terminalde:

```
Unable to get page count. Is poppler installed and in PATH?
```

Ayrıca yönetim tablosunda **Sayfa** sütunu `—` gösterir.

**Çözüm:** `POPPLER_PATH`'i tanımla ve terminali yeniden aç:

```bash
setx POPPLER_PATH "C:\poppler\Library\bin"
```

Doğru klasörü gösterdiğinden emin olmak için: o klasörün içinde `pdfinfo.exe` ve
`pdftoppm.exe` bulunmalıdır.

### `ModuleNotFoundError: No module named 'main'`

Sunucuyu yanlış klasörden başlattın. `app` klasörüne girip tekrar dene:

```bash
cd app && python -m uvicorn main:app --reload
```

### Yönetim ekranı boş, her soruya "kaynak bulamadım" geliyor

İki olasılık var:

1. **Henüz belge yüklenmemiş.** Normal durum — Yönetim ekranından belge yükle.
2. **Sunucu yanlış klasörden başlatılmış.** Chroma, bulamadığı yerde sessizce *boş* bir
   depo açar; hata vermez. Sunucuyu `app/` içinden başlattığından emin ol. Depoda gerçekten
   kaç parça olduğunu şu araçla görebilirsin:

```bash
python araclar/depo_goruntule.py
```

### `paddlepaddle-gpu` kurulmuyor

`pip install paddlepaddle-gpu==3.3.1` doğrudan çalışmaz — **bu paket PyPI'da yoktur**
(PyPI'daki en son sürüm 2.6.2'dir). Paddle'ın kendi deposunu göstermen gerekir:

```bash
pip install paddlepaddle-gpu==3.3.1 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
```

GPU yoksa hiç uğraşma: `requirements.txt` zaten CPU sürümünü kurar.

### GPU var ama OCR patlıyor / CUDA hatası veriyor

Uygulama GPU başarısız olursa kendiliğinden CPU'ya düşer ve terminale şunu yazar:

```
[OCR] gpu kullanilamadi (...) -> CPU'ya dusuluyor
```

Denemeyi tamamen atlamak için:

```bash
$env:OCR_DEVICE = "cpu"
```

### Port 8000 kullanımda

**Belirti:** Sunucu açılmıyor, terminalde adrese bağlanılamadığına dair bir hata çıkıyor
(Windows'ta `[Errno 10048]`, Linux/macOS'ta `[Errno 98] Address already in use`).

Başka bir port ver:

```bash
python -m uvicorn main:app --reload --port 8001
```

### "Bu isimde bir belge daha önce yüklendi"

Sunucu aynı dosya adıyla ikinci bir belge kabul etmez (HTTP 409) ve **hiçbir dosya
yüklenmez**. Dosyayı yeniden adlandır ya da eski belgeyi Yönetim ekranından sil.

### "İncele" düğmesi pasif

Belge arama dizininde kayıtlı ama dosyanın kendisi `app/uploads/` içinde yok (elle
silinmiş olabilir). Belgeyi yeniden yükle.

### İlk yükleme çok yavaş

Normal. İlk OCR belge başına dakikalarca sürebilir; sonuç `app/ocr_cache/` içine yazılır ve
aynı belge bir daha OCR edilmez. GPU sürümü belirgin şekilde hızlandırır.

### Cevaplar çok yavaş geliyor

Model yerelde çalışıyor; `qwen3:4b` ile bir cevap 20-60 saniye sürebilir. Cevap akış
hâlinde gelmediği için bu sürede yalnızca bekleme göstergesi görünür
(bkz. [Bilinen sınırlar](#bilinen-sınırlar)).

### Embedding modelini değiştirdim, sonuçlar bozuldu

İndeksleme ve arama aynı modelle yapılmalıdır. `EMBED_MODEL` değiştiyse eski vektörler
anlamsızdır: `app/chroma_db` klasörünü sil ve belgeleri yeniden yükle.

---

## Proje yapısı

```
app/
  main.py           FastAPI sunucusu ve uç noktalar
  rag_core.py       Motor: OCR, parçalama, indeksleme, retrieval, cevaplama
  static/
    index.html      Asistan ekranı
    admin.html      Yönetim ekranı
    stajyer.png     Maskot
  chroma_db/        Vektör deposu     ) çalışırken oluşur,
  ocr_cache/        OCR önbelleği     ) repoda tutulmaz
  uploads/          Yüklenen belgeler )
araclar/
  depo_goruntule.py       Depodaki chunk'ları ve retrieval sonucunu inceler
  vektor_disari_aktar.py  Vektörleri CSV'ye aktarır
requirements.txt
```

## API uç noktaları

| Yöntem | Adres | İş |
|---|---|---|
| `GET` | `/` | Asistan ekranı |
| `POST` | `/sor` | Soru + sohbet geçmişi → cevap + kaynaklar |
| `POST` | `/admin/yukle` | Belge yükle ve indeksle (aynı adlı belge varsa 409) |
| `GET` | `/admin/belgeler` | İndekslenmiş belgeler, birim, sayfa sayısı, toplam parça |
| `GET` | `/admin/belge/{ad}` | Belgeyi tarayıcıda aç |
| `DELETE` | `/admin/belge/{ad}` | Belgeyi diskten **ve** arama dizininden kalıcı sil |

Etkileşimli deneme için: <http://127.0.0.1:8000/docs>

## Araçlar

Vektör deposunda ne olduğunu görmek için (repo kökünden çalıştırılır):

```bash
python araclar/depo_goruntule.py
```

Belge başına chunk sayısını ve ilk satırlarını yazar. Diğer kullanımlar:

```bash
python araclar/depo_goruntule.py --detay
```

```bash
python araclar/depo_goruntule.py "yıllık izin kaç gün"
```

Sonuncusu, o soru için hangi parçaların hangi benzerlik skoruyla döndüğünü gösterir —
"neden bu cevabı verdi" sorusunun cevabı burada. (Soruyu vektöre çevirmesi gerektiği için
Ollama çalışıyor olmalı; özet ve `--detay` için gerekmez.)

Vektörleri CSV olarak dışa aktarmak için:

```bash
python araclar/vektor_disari_aktar.py
```

---

## Bilinen sınırlar

Bu bir staj projesidir; aşağıdakiler bilinçli olarak kapsam dışında bırakıldı:

- **Kimlik doğrulama yok.** Yönetim ekranı ve silme ucu herkese açık. Yalnızca yerel
  kullanım için tasarlandı, olduğu gibi internete açılmamalıdır.
- **Yalnızca PDF.** Motor PDF okur; DOCX/XLSX işlenmez.
- **Kaynaklarda sayfa numarası yok.** OCR tüm sayfaları tek metne birleştirdiği için kaynak
  gösterimi belge adı düzeyinde kalıyor.
- **Cevaplar akış (streaming) hâlinde gelmiyor;** yerel modelde bir cevap 20-60 saniye
  sürebiliyor ve bu sürede yalnızca bekleme göstergesi görünüyor.
- **Geri bildirim düğmeleri yerelde kalır,** sunucuya kaydedilmez.
- **Yükleme boyutu sunucuda doğrulanmaz.**
- **Mobil görünümde sohbet geçmişi paneli gizlenir.**

## Lisans

MIT — bkz. [LICENSE](LICENSE).
