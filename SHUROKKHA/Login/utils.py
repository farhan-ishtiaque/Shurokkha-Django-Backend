import torch
from transformers import AutoImageProcessor, AutoModelForImageClassification
from PIL import Image
import os

# Set the path to your model directory
MODEL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'ml_model'))


# Load model and processor once (at module load)
processor = AutoImageProcessor.from_pretrained(MODEL_DIR)
model = AutoModelForImageClassification.from_pretrained(MODEL_DIR)

def predict_image(image_path):
    img = Image.open(image_path).convert("RGB")
    inputs = processor(img, return_tensors="pt")
    with torch.no_grad():
        outputs = model(**inputs)
        
        # 🔍 DEBUG: Print actual raw logits from your model
        print(f"🤖 Raw logits: {outputs.logits}")
        print(f"🤖 Raw logits shape: {outputs.logits.shape}")
        print(f"🤖 Logits values: [fake={outputs.logits[0][0].item():.3f}, genuine={outputs.logits[0][1].item():.3f}]")
        
        probs = outputs.logits.softmax(dim=1)
        print(f"🤖 Probabilities after softmax: {probs}")
        print(f"🤖 Prob values: [fake={probs[0][0].item():.6f}, genuine={probs[0][1].item():.6f}]")
        
        pred_class = probs.argmax().item()
        confidence = probs.max().item()
        
        print(f"🤖 Final prediction: class={pred_class}, confidence={confidence:.6f}")
        
    return pred_class, confidence
