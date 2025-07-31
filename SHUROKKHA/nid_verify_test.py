import cv2
import numpy as np
from PIL import Image
import pytesseract
from fuzzywuzzy import fuzz

def verify_nid_fields(user_name, user_nid, nid_image_file):
    try:
        
        file_bytes = np.asarray(bytearray(nid_image_file.read()), dtype=np.uint8)

        image_cv = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)

        gray = cv2.cvtColor(image_cv, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
        resized_image = cv2.resize(thresh, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

       
        image_pil = Image.fromarray(resized_image)

       
        text = pytesseract.image_to_string(image_pil, lang='eng+ben')

       
        name_score = fuzz.partial_ratio(user_name.lower(), text.lower())
        if name_score < 80:
            return {'status': 'error', 'message': 'Name does not match'}

       
        nid_score = fuzz.partial_ratio(str(user_nid), text)
        if nid_score < 80:
            return {'status': 'error', 'message': 'NID does not match'}
        

        score = (name_score+nid_score)/2

        return score
    except Exception as e:
        return {'status': 'error', 'message': str(e)}
