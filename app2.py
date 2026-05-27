# =========================================
# INSTALL REQUIRED LIBRARIES
# =========================================

!pip install gradio groq easyocr pillow openai-whisper geopy requests deep-translator langdetect

# =========================================
# IMPORTS
# =========================================

import gradio as gr
from groq import Groq
import easyocr
import whisper
from geopy.geocoders import Nominatim
from deep_translator import GoogleTranslator
from langdetect import detect
import requests

# =========================================
# GROQ API KEY
# =========================================

GROQ_API_KEY = "YOUR_GROQ_API_KEY"

# =========================================
# GEOAPIFY API KEY
# =========================================

GEOAPIFY_API_KEY = "YOUR_GEOAPIFY_API_KEY"

# =========================================
# GROQ CLIENT
# =========================================

client = Groq(api_key=GROQ_API_KEY)

# =========================================
# LOAD OCR + WHISPER
# =========================================

reader = easyocr.Reader(['en'])

whisper_model = whisper.load_model("base")

# =========================================
# EMERGENCY KEYWORDS
# =========================================

emergency_keywords = [
    "chest pain",
    "difficulty breathing",
    "stroke",
    "heart attack",
    "unconscious",
    "severe bleeding",
    "blood vomiting",
    "seizure"
]

# =========================================
# MULTILINGUAL SUPPORT
# =========================================

def translate_response(user_text, ai_response):

    try:

        detected_lang = detect(user_text)

        if detected_lang == "en":
            return ai_response

        translated = GoogleTranslator(
            source='en',
            target=detected_lang
        ).translate(ai_response)

        return translated

    except:
        return ai_response

# =========================================
# HEALTH SCORE
# =========================================

def generate_health_score(text):

    text = text.lower()

    score = 100

    high_risk = {
        "heart attack": 50,
        "stroke": 50,
        "seizure": 45,
        "chest pain": 40,
        "difficulty breathing": 40,
        "blood vomiting": 45,
        "unconscious": 50,
        "severe bleeding": 45
    }

    moderate_risk = {
        "fever": 20,
        "vomiting": 20,
        "infection": 20,
        "weakness": 15,
        "stomach pain": 15,
        "body pain": 15,
        "high bp": 20,
        "diabetes": 20
    }

    low_risk = {
        "cold": 5,
        "headache": 5,
        "stress": 5,
        "allergy": 5,
        "cough": 5
    }

    for symptom, penalty in high_risk.items():

        if symptom in text:
            score -= penalty

    for symptom, penalty in moderate_risk.items():

        if symptom in text:
            score -= penalty

    for symptom, penalty in low_risk.items():

        if symptom in text:
            score -= penalty

    score = max(5, min(score, 100))

    return score

# =========================================
# RISK DETECTION
# =========================================

def detect_risk(score):

    if score >= 80:
        return "🟢 LOW RISK", "#16a34a"

    elif score >= 50:
        return "🟡 MODERATE RISK", "#eab308"

    else:
        return "🔴 HIGH RISK", "#dc2626"

# =========================================
# AI MEDICAL CHATBOT
# =========================================

def medical_assistant(message, history):

    if message.strip() == "":
        return history, "", "", ""

    health_score = generate_health_score(message)

    risk_level, risk_color = detect_risk(health_score)

    # =====================================
    # EMERGENCY DETECTION
    # =====================================

    for keyword in emergency_keywords:

        if keyword in message.lower():

            emergency_reply = f"""
🚨 EMERGENCY ALERT

Detected Symptom:
❗ {keyword}

Severity:
🔴 CRITICAL

✔ Visit nearest hospital
✔ Contact emergency services
✔ Seek immediate medical help
"""

            history.append((message, emergency_reply))

            emergency_html = """
<div class="emergency-card">
🚨 CRITICAL EMERGENCY DETECTED
</div>
"""

            score_html = f"""
<div class="score-card" style="border:3px solid {risk_color};">
<h2>Health Score</h2>
<h1>{health_score}/100</h1>
<p>{risk_level}</p>
</div>
"""

            return history, "", emergency_html, score_html

    # =====================================
    # AI RESPONSE
    # =====================================

    prompt = f"""
You are a safe AI medical assistant.

Rules:
- Educational guidance only
- No final diagnosis
- Use simple language
- Keep answers short
- Recommend doctor consultation

User Symptoms:
{message}
"""

    try:

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model="llama-3.1-8b-instant"
        )

        ai_reply = chat_completion.choices[0].message.content

        # =====================================
        # MULTILINGUAL RESPONSE
        # =====================================

        ai_reply = translate_response(message, ai_reply)

        final_reply = f"""
🩺 AI Medical Guidance:

{ai_reply}

-----------------------------------

📊 Risk Level:
{risk_level}

❤️ Health Score:
{health_score}/100

⚠ Educational guidance only.
Consult a doctor.
"""

    except Exception as e:

        final_reply = f"Error: {str(e)}"

    history.append((message, final_reply))

    risk_html = f"""
<div class="risk-card" style="border:3px solid {risk_color};">
<h2>{risk_level}</h2>
</div>
"""

    score_html = f"""
<div class="score-card" style="border:3px solid {risk_color};">
<h2>Health Score</h2>
<h1>{health_score}/100</h1>
<p>{risk_level}</p>
</div>
"""

    return history, "", risk_html, score_html

# =========================================
# VOICE ASSISTANT
# =========================================

def process_voice(audio):

    if audio is None:
        return "No voice input detected."

    try:

        result = whisper_model.transcribe(audio)

        user_text = result["text"]

        health_score = generate_health_score(user_text)

        risk_level, _ = detect_risk(health_score)

        prompt = f"""
You are a safe AI medical assistant.

User said:
{user_text}

Provide:
- short medical guidance
- simple explanation
- precautions
"""

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model="llama-3.1-8b-instant"
        )

        ai_reply = chat_completion.choices[0].message.content

        # MULTILINGUAL SUPPORT
        ai_reply = translate_response(user_text, ai_reply)

        return f"""
🎤 Detected Speech:

{user_text}

====================================

🩺 AI Response:

{ai_reply}

====================================

📊 Risk Level:
{risk_level}

❤️ Health Score:
{health_score}/100
"""

    except Exception as e:

        return f"Voice Processing Error: {str(e)}"

# =========================================
# REPORT ANALYZER
# =========================================

def analyze_report(image):

    if image is None:
        return "Please upload a medical report."

    try:

        result = reader.readtext(image, detail=0)

        extracted_text = " ".join(result)

        if extracted_text.strip() == "":
            return "Could not detect text."

        prompt = f"""
You are a medical report explanation assistant.

Explain this report in simple language.

Medical Report:
{extracted_text}
"""

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model="llama-3.1-8b-instant"
        )

        ai_analysis = chat_completion.choices[0].message.content

        return f"""
📄 EXTRACTED REPORT TEXT:

{extracted_text}

====================================

🩺 AI ANALYSIS:

{ai_analysis}

====================================

⚠ Educational analysis only.
Consult a doctor.
"""

    except Exception as e:

        return f"Error analyzing report: {str(e)}"

# =========================================
# PRESCRIPTION READER
# =========================================

def read_prescription(image):

    if image is None:
        return "Please upload a prescription image."

    try:

        result = reader.readtext(image, detail=0)

        extracted_text = " ".join(result)

        if extracted_text.strip() == "":
            return "Could not detect prescription text."

        prompt = f"""
You are an AI prescription assistant.

Extract and explain:
- medicine names
- dosage
- timing
- precautions

Prescription:
{extracted_text}
"""

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model="llama-3.1-8b-instant"
        )

        prescription_analysis = chat_completion.choices[0].message.content

        return f"""
💊 PRESCRIPTION TEXT:

{extracted_text}

====================================

🩺 PRESCRIPTION ANALYSIS:

{prescription_analysis}

====================================

⚠ Consult doctor/pharmacist before taking medicines.
"""

    except Exception as e:

        return f"Prescription Error: {str(e)}"

# =========================================
# HOSPITAL FINDER
# =========================================

def find_hospitals(location):

    try:

        geolocator = Nominatim(user_agent="medilens_ai")

        loc = geolocator.geocode(location)

        if loc is None:
            return "❌ Location not found."

        lat = loc.latitude
        lon = loc.longitude

        url = (
            f"https://api.geoapify.com/v2/places?"
            f"categories=healthcare.hospital"
            f"&filter=circle:{lon},{lat},5000"
            f"&limit=10"
            f"&apiKey={GEOAPIFY_API_KEY}"
        )

        response = requests.get(url)

        if response.status_code != 200:
            return f"❌ API Error: {response.status_code}"

        data = response.json()

        hospitals = data.get("features", [])

        if len(hospitals) == 0:
            return "❌ No hospitals found nearby."

        result = "🏥 Nearby Hospitals:\n\n"

        for hospital in hospitals:

            props = hospital.get("properties", {})

            name = props.get("name", "Unknown Hospital")

            address = props.get("formatted", "Address not available")

            result += f"""
🏥 {name}

📍 {address}

-----------------------------------
"""

        return result

    except Exception as e:

        return f"❌ Error: {str(e)}"

# =========================================
# CLEAR CHAT
# =========================================

def clear_chat():
    return [], "", ""

# =========================================
# CUSTOM CSS
# =========================================

custom_css = """

body {
    background: linear-gradient(to right, #0f172a, #1e293b);
}

.gradio-container {
    background: transparent !important;
}

h1, h2, h3 {
    color: white !important;
}

.risk-card {
    background: rgba(255,255,255,0.08);
    padding: 20px;
    border-radius: 20px;
    text-align: center;
    font-size: 24px;
    color: white;
    box-shadow: 0px 0px 15px cyan;
}

.score-card {
    background: rgba(255,255,255,0.08);
    padding: 20px;
    border-radius: 20px;
    text-align: center;
    color: white;
    box-shadow: 0px 0px 15px lime;
}

.emergency-card {
    background: red;
    color: white;
    padding: 25px;
    border-radius: 20px;
    text-align: center;
    font-size: 28px;
    font-weight: bold;
    animation: blink 1s infinite;
}

@keyframes blink {
    50% {
        opacity: 0.4;
    }
}
"""

# =========================================
# UI
# =========================================

with gr.Blocks(css=custom_css, theme=gr.themes.Soft()) as demo:

    gr.HTML("""
<div style="
padding:25px;
border-radius:20px;
background:rgba(255,255,255,0.08);
backdrop-filter:blur(10px);
text-align:center;
margin-bottom:20px;
box-shadow:0px 0px 20px cyan;
">

<h1>🩺 MediLens AI</h1>
<h3>AI Medical Assistant + OCR + Voice Assistant</h3>

</div>
""")

    with gr.Row():

        risk_output = gr.HTML("""
<div class="risk-card">
<h2>🟢 LOW RISK</h2>
</div>
""")

        score_output = gr.HTML("""
<div class="score-card">
<h2>Health Score</h2>
<h1>100/100</h1>
</div>
""")

    with gr.Tabs():

        # =================================
        # CHAT TAB
        # =================================

        with gr.Tab("💬 AI Medical Chat"):

            chatbot = gr.Chatbot(height=450)

            msg = gr.Textbox(
                placeholder="Describe symptoms here...",
                label="Medical Query"
            )

            with gr.Row():

                send_btn = gr.Button("Send")
                clear_btn = gr.Button("Clear Chat")

            send_btn.click(
                medical_assistant,
                [msg, chatbot],
                [chatbot, msg, risk_output, score_output]
            )

            msg.submit(
                medical_assistant,
                [msg, chatbot],
                [chatbot, msg, risk_output, score_output]
            )

            clear_btn.click(
                clear_chat,
                outputs=[chatbot, risk_output, score_output]
            )

        # =================================
        # VOICE ASSISTANT TAB
        # =================================

        with gr.Tab("🎤 Voice Assistant"):

            audio_input = gr.Audio(
                sources=["microphone"],
                type="filepath",
                label="🎤 Record Voice"
            )

            voice_btn = gr.Button("Analyze Voice")

            voice_output = gr.Textbox(
                lines=15,
                label="Voice Assistant Response"
            )

            voice_btn.click(
                process_voice,
                inputs=audio_input,
                outputs=voice_output
            )

        # =================================
        # REPORT ANALYZER TAB
        # =================================

        with gr.Tab("📄 Report Analyzer"):

            report_image = gr.Image(
                type="filepath",
                label="Upload Medical Report"
            )

            analyze_btn = gr.Button("Analyze Report")

            report_output = gr.Textbox(
                lines=20,
                label="AI Report Analysis"
            )

            analyze_btn.click(
                analyze_report,
                inputs=report_image,
                outputs=report_output
            )

        # =================================
        # PRESCRIPTION READER TAB
        # =================================

        with gr.Tab("💊 Prescription Reader"):

            prescription_image = gr.Image(
                type="filepath",
                label="Upload Prescription"
            )

            prescription_btn = gr.Button("Read Prescription")

            prescription_output = gr.Textbox(
                lines=20,
                label="Prescription Analysis"
            )

            prescription_btn.click(
                read_prescription,
                inputs=prescription_image,
                outputs=prescription_output
            )

        # =================================
        # HOSPITAL FINDER TAB
        # =================================

        with gr.Tab("🏥 Hospital Finder"):

            location_input = gr.Textbox(
                placeholder="Enter city or area",
                label="Location"
            )

            hospital_btn = gr.Button("Find Hospitals")

            hospital_output = gr.Textbox(
                lines=15,
                label="Nearby Hospitals"
            )

            hospital_btn.click(
                find_hospitals,
                inputs=location_input,
                outputs=hospital_output
            )

    gr.HTML("""
<div style="
margin-top:20px;
padding:15px;
text-align:center;
color:white;
">

⚠ Educational AI Project — Not a replacement for professional medical advice.

</div>
""")

# =========================================
# RUN APP
# =========================================

demo.launch(share=True)