# from google import genai

# client = genai.Client()

# response = client.models.generate_content_stream(
#     model="gemini-2.5-flash",
#     contents="Explain how AI works in a few words",
# )

# for chunk in response:
#     print(chunk.text, end="",flush=True)
# 

# uploaded_file = client.files.upload(file=r"C:\Users\Ezgi\OneDrive\Masaüstü\vintage-camera.jpg")

# response = client.models.generate_content(
#     model="gemini-2.5-flash",
#     contents=[uploaded_file, "Bu resmi açıkla."]
# )
# print(response.text)
# 
# from pdf2image import convert_from_path

# pages = convert_from_path(
#     r"C:\Users\Ezgi\OneDrive\Masaüstü\belge.pdf",
#     poppler_path=r"C:\Users\Ezgi\Downloads\Release-26.02.0-0\poppler-26.02.0\Library\bin"
# )

# print(f"{len(pages)} sayfa resme çevrildi")
# pages[0].save("ilk_sayfa.png")

# response = client.models.generate_content(
#     model="gemini-2.5-flash",
#     contents=[*pages, "Explain how many camera lenses are in this image."]
# ) 
# print(response.text)

# from paddleocr import PaddleOCRVL

# pipeline = PaddleOCRVL()
# output = pipeline.predict("https://paddle-model-ecology.bj.bcebos.com/paddlex/imgs/demo_image/paddleocr_vl_demo.png")

# for res in output:
#     res.print()
#     res.save_to_json(save_path="output")
#     res.save_to_markdown(save_path="output")

# import paddle
# print(paddle.device.is_compiled_with_cuda())
# print(paddle.device.get_device())

from paddleocr import PaddleOCRVL
import ollama

pipeline = PaddleOCRVL()
output = pipeline.predict(r"C:\Users\Ezgi\OneDrive\Masaüstü\tablo.png")

for res in output:
    tablo_metni = res.json["res"]["parsing_res_list"][0]["block_content"]
    print(tablo_metni)

question = "Ankara'nın nüfusu kaç?"
content = f"İşte tablo: {tablo_metni} Soru: {question}"

answer = ollama.chat(
    model="qwen3:4b",
    messages=[
        {"role": "system", "content": "Sen bir tablo analiz asistanısın. Sadece verilen tablodaki verilere dayan, her zaman türkçe cevap ver."},
        {"role": "user", "content": content}
    ]
)

print(answer["message"]["content"])

#     res.save_to_json(save_path="output")
#     res.save_to_markdown(save_path="output")

# import ollama

# answer=ollama.chat(
#     model="qwen3:4b",
#     # messages=[{"role": "user", "content": "ana renk tonları nelerdir?"}]
#     messages=[
#     {"role": "system", "content": "Sen bir tablo analiz asistanısın. Sadece verilen tablodaki verilere dayan, her zaman türkçe cevap ver."},
#     {"role": "user", "content": "İşte tablo: ... Soru: Ankara'nın nüfusu kaç?"}
# ]

# )
# print(answer["message"]["content"])