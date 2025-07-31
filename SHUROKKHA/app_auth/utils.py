import face_recognition

def compare_faces(nid_image_path, selfie_image_path):
    try:
        nid_img = face_recognition.load_image_file(nid_image_path)
        selfie_img = face_recognition.load_image_file(selfie_image_path)

        nid_encodings = face_recognition.face_encodings(nid_img)
        selfie_encodings = face_recognition.face_encodings(selfie_img)

        if not nid_encodings or not selfie_encodings:
            return False, "No face detected in one or both images."

        result = face_recognition.compare_faces([nid_encodings[0]], selfie_encodings[0])
        return result[0], "Face matched" if result[0] else "Face did not match"

    except Exception as e:
        return False, str(e)
