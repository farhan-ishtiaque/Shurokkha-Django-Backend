import re
import json
import requests

def classify_medical_case(description, api_key):
    url = "https://openrouter.ai/api/v1/chat/completions" #API talks to the DeepSeek AI model via OpenRouter.
    headers = {
        "Authorization": f"Bearer {api_key}", #Uses  API key to prove having access
        "Content-Type": "application/json" 
    }

    data = {
        "model": "deepseek/deepseek-r1:free",
        "messages": [
            {
                "role": "system", #sets rules or instructions
"content": (
    "You are a medical triage assistant. Given a patient's description of their symptoms, classify the case strictly into one of the following categories:\n"
    "-'ordinary': A minor or mild issue. It does **not** require professional intervention. The patient can recover with basic self-care.\n"
    "-'moderate': The condition **may need medical attention**, but it is **not life-threatening**. It can **wait several hours or even a day** for evaluation. No immediate risk to life.\n"
    "-'serious': A **life-threatening emergency**. Requires **immediate medical attention** — **any delay, even minutes, may result in death or severe harm**\n"
    "If the case is 'ordinary', include a short one-line advice. Respond ONLY with **valid JSON**, e.g.:"
    "{\"category\": \"ordinary\", \"advice\": \"Take rest and drink plenty of fluids.\"}"
    "Do not include any explanation, description, or text outside the JSON."
)
            },
            {
                "role": "user", #sends input
                "content": description
            }
        ]
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        result = response.json() #converted from json to dictionary
        print("🔵 OpenRouter parsed JSON:\n", result)

        content = result['choices'][0]['message']['content'] #first reply chosen from list of possible replies from result dict
        print("🧠 DeepSeek model content:\n", content) #extract what AI replies with

        # 🔧 Extract only the JSON part from content using regular expression
        json_part = re.search(r'\{.*\}', content, re.DOTALL).group() #remocves extra lines,space keeps only valid json isnide{}
        return json.loads(json_part)

    except Exception as e:
        print("❌ DeepSeek parse error:", str(e)) #when result not valid json
        return {
            "category": "moderate",
            "advice": "Manual review required.",
            "error": str(e)
        }
