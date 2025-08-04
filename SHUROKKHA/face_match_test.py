import face_recognition
import os

def compare_faces(nid_image_path, selfie_image_path):
    try:
        # Load images
        nid_image = face_recognition.load_image_file(nid_image_path)
        selfie_image = face_recognition.load_image_file(selfie_image_path)

        # Get face encodings
        nid_encoding = face_recognition.face_encodings(nid_image)
        selfie_encoding = face_recognition.face_encodings(selfie_image)

        # Check if face was detected in both
        if not nid_encoding:
            return False, "No face found in NID image.", 0.0
        if not selfie_encoding:
            return False, "No face found in Selfie image.", 0.0

        # Compute face distance and score
        face_distance = face_recognition.face_distance([nid_encoding[0]], selfie_encoding[0])[0]
        score = (1 - face_distance) * 100
        score = round(score, 2)

        # Check threshold (you can adjust this)
        match = face_distance < 0.6
        message = "Match successful" if match else "Faces do not match"

        return match, message, score

    except Exception as e:
        return False, f"Error occurred: {str(e)}", 0.0

# === TEST AREA ===
if __name__ == "__main__":
    nid_image_path = r"F:\shurokkha_web\Shurokkha-Website\1.jpg"          # ← Replace with your NID image path
    selfie_image_path = r"F:\shurokkha_web\Shurokkha-Website\selfie.jpg"  # ← Replace with your Selfie image path

    if not os.path.exists(nid_image_path) or not os.path.exists(selfie_image_path):
        print("❌ One or both image paths are invalid.")
    else:
        match, message, score = compare_faces(nid_image_path, selfie_image_path)

        print("\n=== FACE VERIFICATION RESULT ===")
        print(f"Match Status : {'✅ Match' if match else '❌ No Match'}")
        print(f"Message      : {message}")
        print(f"Score        : {score}%")
