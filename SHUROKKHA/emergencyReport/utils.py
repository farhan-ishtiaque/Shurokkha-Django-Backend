import requests
import json
import requests
import json

def classify_medical_case(description, api_key):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    data = {
        "model": "deepseek-chat:free",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You're a medical triage assistant. Classify the case into either "
                    "'ordinary', 'moderate', or 'serious'. If it's ordinary, suggest next steps. "
                    "Return only a valid JSON string like: "
                    "{\"category\": \"ordinary\", \"advice\": \"Take paracetamol.\"}"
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
        content = result['choices'][0]['message']['content']
        print("🧠 DeepSeek raw content:", content)  # ADD THIS LINE
        return json.loads(content)
    except Exception as e:
        print("❌ DeepSeek parse error:", str(e))  # ADD THIS
        return {"category": "moderate", "advice": "Manual review required."}
