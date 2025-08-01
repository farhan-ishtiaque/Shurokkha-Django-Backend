from deepface import DeepFace
def calculate_similarity_score(result):
    distance = result.get('distance', 1.0)
    threshold = result.get('threshold', 0.68)

    # Cap distance to avoid negative score
    distance = min(distance, 1.5)

    # 0 distance = perfect match => score 100
    # threshold distance = score 50
    # 1.5 distance = worst match => score 0
    if distance <= threshold:
        score = 100 - (distance / threshold) * 50  # Map [0, threshold] to [100, 50]
    else:
        score = max(0, 50 - ((distance - threshold) / (1.5 - threshold)) * 50)  # Map [threshold, 1.5] to [50, 0]

    return round(score, 1)



# Paths to your test images
img1_path = "test1.jpg"
img2_path = "test2.png"

try:
    result = DeepFace.verify(img1_path=img1_path, img2_path=img2_path)
    print("✅ Verification result:")
    print(result)

    if result["verified"]:
        print("✅ Face matched!")
    else:
        print("❌ Face did not match.")

except Exception as e:
    print(f"❌ Error: {str(e)}")

result = DeepFace.verify(img1_path="test1.jpg", img2_path="test2.png")
print("🔍 Result:", result)

score = calculate_similarity_score(result)
print(f"🧠 Similarity Score: {score} / 100")
