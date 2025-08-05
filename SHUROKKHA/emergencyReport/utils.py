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
                     "You are a medical triage assistant. Given a patient's description of their symptoms, classify the case strictly as one of:\n"
    "- 'ordinary': minor issue, no intervention needed\n"
    "- 'moderate': may need professional check-up but not urgent\n"
    "- 'serious': requires urgent medical attention\n\n"
                    "If it's 'ordinary', include short advice. Respond ONLY with JSON like:\n"
                    "{\"category\": \"ordinary\", \"advice\": \"Take rest and drink fluids.\"}\n"
                    "No explanation. No text outside JSON."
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
