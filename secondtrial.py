# from pdf2image import convert_from_path
# from paddleocr import PaddleOCRVL



# def belge_sorgula(dosya, soru):
#     sayfalar = convert_from_path(dosya, poppler_path=r"C:\Users\Ezgi\Downloads\Release-26.02.0-0\poppler-26.02.0\Library\bin")


#     pipeline = PaddleOCRVL()

#     tum_metin = ""   # bütün sayfaların metnini biriktireceğin boş kutu

#     for i, sayfa in enumerate(sayfalar):
#       sayfa.save(f"sayfa_{i}.png")              # her sayfayı ayrı isimle kaydet
#       output = pipeline.predict(f"sayfa_{i}.png")   # PaddleOCR'a ver
#       for res in output:
#         parsing_list = res.json["res"]["parsing_res_list"]
#         for blok in parsing_list:
#             tum_metin = tum_metin + blok["block_content"] + "\n"
#         tum_metin = tum_metin + f"\n\n--- Sayfa {i+1} ---\n" 

#     while True:
#        print("Çıkmak için 'exit' yazın.")
#        question = input("Soru: ")
    
#        if question.lower() == "exit":
#           break

#         messages.append({"role": "user", "content": question}) 
#         content = f"İşte belge: {tum_metin} Soru: {question}"

    
#         answer = ollama.chat(
#         model="qwen3:4b",
#         messages = [
#         {"role": "system", "content": "Sen bir belge analiz asistanısın. Sadece aşağıdaki belgeye dayanarak Türkçe cevap ver, uydurma.\n\nBelge:\n" + tum_metin}
#     ]
#     )
    

       

from pdf2image import convert_from_path
from paddleocr import PaddleOCRVL
import ollama
import gradio as gr

pipeline = PaddleOCRVL()   # <-- fonksiyonun DIŞINDA, bir kez

def belge_sorgula(dosya, soru):
    # 1. Kullanıcının yüklediği dosyayı resme çevir
    sayfalar = convert_from_path(dosya, poppler_path=r"C:\Users\Ezgi\Downloads\Release-26.02.0-0\poppler-26.02.0\Library\bin")

    # 2. Her sayfayı oku, tum_metin'i topla
    tum_metin = ""
    for i, sayfa in enumerate(sayfalar):
        sayfa.save(f"sayfa_{i}.png")
        output = pipeline.predict(f"sayfa_{i}.png")
        for res in output:
            for blok in res.json["res"]["parsing_res_list"]:
                tum_metin += blok["block_content"] + "\n"

    # 3. Belge + soruyu Qwen'e ver
    answer = ollama.chat(
        model="qwen3:4b",
        messages=[
            {"role": "system", "content": "Sen bir belge analiz asistanısın. Sadece belgeye dayan, her zaman Türkçe cevap ver.\n\nBelge:\n" + tum_metin},
            {"role": "user", "content": soru}
        ]
    )

    # 4. Cevabı DÖNDÜR (Gradio ekranda gösterecek)
    return answer["message"]["content"]

demo = gr.Interface(
    fn=belge_sorgula,
    inputs=[gr.File(type="filepath", label="Belge"), gr.Textbox(label="Soru")],
    outputs=gr.Textbox(label="Cevap")
)
demo.launch()