import os
import cv2
import pytesseract
import docx
from PIL import Image
from flask import Flask, request, jsonify
from flask_cors import CORS
from PyPDF2 import PdfReader
import google.generativeai as genai
from memory import Memory

# ----------------- Flask Setup -----------------
app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ----------------- Gemini Setup -----------------
genai.configure(api_key="AIzaSyABV1ud5-exnr66FoMXZWEzwhOXgh4xCxU")
model = genai.GenerativeModel("gemini-2.5-flash")

# ----------------- OCR Setup (Windows) -----------------
pytesseract.pytesseract.tesseract_cmd = r"C:/Program Files/Tesseract-OCR/tesseract.exe"

memory = Memory()
file_context = {}

# ----------------- OCR Function -----------------
def extract_text_from_image(file_path):
    img = cv2.imread(file_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)[1]
    text = pytesseract.image_to_string(gray, lang="eng")
    return text

# ----------------- File Text Extractor -----------------
def extract_text(file_path):
    if file_path.endswith(".pdf"):
        reader = PdfReader(file_path)
        return " ".join(page.extract_text() or "" for page in reader.pages)

    elif file_path.endswith(".docx"):
        doc = docx.Document(file_path)
        return " ".join(p.text for p in doc.paragraphs)

    elif file_path.endswith((".png", ".jpg", ".jpeg")):
        return extract_text_from_image(file_path)

    return ""

# ----------------- APIs -----------------

@app.route("/upload", methods=["POST"])
def upload_file():
    session_id = request.form.get("session_id")
    file = request.files.get("file")

    if not session_id or not file:
        return jsonify({"error": "session_id and file required"}), 400

    path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(path)

    content = extract_text(path)
    file_context[session_id] = content

    return jsonify({
        "message": "File uploaded & text extracted successfully",
        "extracted_text_preview": content[:300]
    })

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    session_id = data.get("session_id")
    user_msg = data.get("message")

    if not session_id or not user_msg:
        return jsonify({"error": "session_id and message required"}), 400

    memory.add(session_id, "user", user_msg)

    context = file_context.get(session_id, "")
    history = memory.get(session_id)

    prompt = f"""
    File Content:
    {context}

    Conversation History:
    {history}

    User Question:
    {user_msg}
    """

    response = model.generate_content(prompt)
    ai_reply = response.text

    memory.add(session_id, "assistant", ai_reply)

    return jsonify({"response": ai_reply})

@app.route("/clear", methods=["POST"])
def clear_memory():
    session_id = request.json.get("session_id")
    memory.clear(session_id)
    file_context.pop(session_id, None)
    return jsonify({"message": "Session cleared successfully"})

# ----------------- Run Server -----------------
if __name__ == "__main__":
    app.run(debug=True)
