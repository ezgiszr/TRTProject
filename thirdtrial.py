from pdf2image import convert_from_path
from paddleocr import PaddleOCRVL
import ollama
import gradio as gr

pipeline = PaddleOCRVL()

# --- FONKSİYON 1: sadece belgeyi oku (değişmedi) ---
def belgeyi_oku(dosya):
    sayfalar = convert_from_path(dosya, poppler_path=r"C:\Users\Ezgi\Downloads\Release-26.02.0-0\poppler-26.02.0\Library\bin")
    print(f"[OCR] convert_from_path {len(sayfalar)} sayfa döndürdü")   # <-- 1. kontrol
    tum_metin = ""
    for i, sayfa in enumerate(sayfalar):
        sayfa.save(f"sayfa_{i}.png")
        output = pipeline.predict(f"sayfa_{i}.png")
        for res in output:
            for blok in res.json["res"]["parsing_res_list"]:
                tum_metin += blok["block_content"] + "\n"
        print(f"[OCR] Sayfa {i+1} işlendi, tum_metin şu an {len(tum_metin)} karakter")   # <-- 2. kontrol
    return tum_metin

# --- FONKSİYON 2: sadece soruyu cevapla (değişmedi) ---
def soru_cevapla(soru, tum_metin):
    # ADIM 1: Şimdilik sabit yüksek bağlam penceresi (formülle uğraşma).
    num_ctx = 32768
    answer = ollama.chat(
        model="qwen3:4b",
        messages=[
            {"role": "system", "content": "Sen bir belge analiz asistanısın. Sadece belgeye dayan, her zaman Türkçe cevap ver.\n\nBelge:\n" + tum_metin},
            {"role": "user", "content": soru}
        ],
        options={"num_ctx": num_ctx}
    )
    # ADIM 2: Belgenin GERÇEK token sayısını ölç (num_ctx'i buna göre ayarlamak için).
    print(f"[LLM] Ayarlanan num_ctx: {num_ctx}")
    print(f"[LLM] Gerçek istem token sayısı: {answer.get('prompt_eval_count')}")
    return answer["message"]["content"]

# --- ANA FONKSİYON: ilk soruda otomatik işleme kararını veren katman ---
def belge_sorgula(dosya, soru, saklanan_metin):
    if not dosya:
        raise gr.Error("Önce bir PDF dosyası yükleyin.")
    if not soru:
        raise gr.Error("Lütfen bir soru yazın.")

    # Belge henüz işlenmediyse (ilk soru) BİR KEZ oku ve sakla
    if not saklanan_metin:
        saklanan_metin = belgeyi_oku(dosya)

    # Soruyu, saklanan metin üzerinden cevapla (belge tekrar okunmaz)
    cevap = soru_cevapla(soru, saklanan_metin)

    # Cevabı VE metni döndür — metin State'e geri gider,
    # böylece bir sonraki soruda "işlenmiş" olarak hazır bekler
    return cevap, saklanan_metin


with gr.Blocks() as demo:
    metin_deposu = gr.State("")   # başta boş — "henüz işlenmedi" demek

    dosya = gr.File(type="filepath", label="Belge")
    soru = gr.Textbox(label="Soru")
    cevap = gr.Textbox(label="Cevap")
    sor_btn = gr.Button("Sor")

    # State hem GİRDİ (mevcut metni fonksiyona ver)
    # hem ÇIKTI (fonksiyondan dönen metni sakla)
    sor_btn.click(
        fn=belge_sorgula,
        inputs=[dosya, soru, metin_deposu],
        outputs=[cevap, metin_deposu]
    )

demo.launch()