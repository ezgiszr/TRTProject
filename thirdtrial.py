from pdf2image import convert_from_path
from paddleocr import PaddleOCRVL
import ollama
import gradio as gr

pipeline = PaddleOCRVL()

# --- FONKSİYON 1: sadece belgeyi oku (bir kez çalışır) ---
def belgeyi_oku(dosya):
    if not dosya:
        raise gr.Error("Önce bir PDF dosyası seçip yükleyin, sonra 'Belgeyi İşle'ye basın.")
    sayfalar = convert_from_path(dosya, poppler_path=r"C:\Users\Ezgi\Downloads\Release-26.02.0-0\poppler-26.02.0\Library\bin")
    tum_metin = ""
    for i, sayfa in enumerate(sayfalar):
        sayfa.save(f"sayfa_{i}.png")
        output = pipeline.predict(f"sayfa_{i}.png")
        for res in output:
            for blok in res.json["res"]["parsing_res_list"]:
                tum_metin += blok["block_content"] + "\n"
    return tum_metin   # metni döndür, gr.State'e gidecek

# --- FONKSİYON 2: sadece soruyu cevapla (her soruda çalışır) ---
def soru_cevapla(soru, tum_metin):
    if not tum_metin:
        raise gr.Error("Önce bir belge yükleyip 'Belgeyi İşle'ye basın, sonra soru sorun.")
    if not soru:
        raise gr.Error("Lütfen bir soru yazın.")
    answer = ollama.chat(
        model="qwen3:4b",
        messages=[
            {"role": "system", "content": "Sen bir belge analiz asistanısın. Sadece belgeye dayan, her zaman Türkçe cevap ver.\n\nBelge:\n" + tum_metin},
            {"role": "user", "content": soru}
        ]
    )
    return answer["message"]["content"]


with gr.Blocks() as demo:
    metin_deposu = gr.State()   # tum_metin'i saklayacak kutu

    dosya = gr.File(type="filepath", label="Belge")
    isle_btn = gr.Button("Belgeyi İşle")

    soru = gr.Textbox(label="Soru")
    cevap = gr.Textbox(label="Cevap")
    sor_btn = gr.Button("Sor")

    # Belge yüklenip "İşle"ye basılınca: belgeyi_oku çalışır, sonuç metin_deposu'na gider
    isle_btn.click(fn=belgeyi_oku, inputs=dosya, outputs=metin_deposu)

    # "Sor"a basılınca: soru_cevapla çalışır, metni metin_deposu'ndan alır
    sor_btn.click(fn=soru_cevapla, inputs=[soru, metin_deposu], outputs=cevap)

demo.launch()