import re
import json
import requests

def classify_medical_case(description, api_key):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    data = {
        "model": "deepseek/deepseek-r1:free",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You're a medical triage assistant. Given a case description, classify it strictly as one of:\n"
                    "- 'ordinary'\n"
                    "- 'moderate'\n"
                    "- 'serious'\n\n"
                    "If it's 'ordinary', include short advice. Respond ONLY with JSON like:\n"
                    "{\"category\": \"ordinary\", \"advice\": \"Take rest and drink fluids.\"}\n"
                    "No explanation. No text outside JSON."
                )
            },
            {
                "role": "user",
                "content": description
            }
        ]
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        result = response.json()
        print("🔵 OpenRouter parsed JSON:\n", result)

        content = result['choices'][0]['message']['content']
        print("🧠 DeepSeek model content:\n", content)

        # 🔧 Extract only the JSON part from content using regex
        json_part = re.search(r'\{.*\}', content, re.DOTALL).group()
        return json.loads(json_part)

    except Exception as e:
        print("❌ DeepSeek parse error:", str(e))
        return {
            "category": "moderate",
            "advice": "Manual review required.",
            "error": str(e)
        }
