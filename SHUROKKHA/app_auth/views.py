from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .serializers import AppUserSerializer
from rest_framework.authtoken.models import Token
from .models import AppUser, AppUserToken
from django.contrib.auth.hashers import check_password
from django.core.exceptions import ObjectDoesNotExist
from django.conf import settings

from deepface import DeepFace
import tempfile
from PIL import Image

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


@api_view(['POST'])
def register_user(request):
    print("=== RECEIVED DATA ===", request.data)
    print("=== RECEIVED FILES ===", request.FILES)

    flat_data = {key: request.data.get(key) for key in request.data}
    flat_files = {key: request.FILES.get(key) for key in request.FILES}

    print("=== FLATTENED DATA ===", flat_data)
    print("=== FLATTENED FILES ===", flat_files)

    nid_image = flat_files.get('nid_front_image')
    selfie_image = flat_files.get('selfie_image')

    if not nid_image or not selfie_image:
        return Response({'error': 'NID and selfie images are required'}, status=status.HTTP_400_BAD_REQUEST)

    # Save to temporary files for face verification
    ext1 = os.path.splitext(nid_image.name)[1] or '.jpg'
    ext2 = os.path.splitext(selfie_image.name)[1] or '.jpg'
    with tempfile.NamedTemporaryFile(suffix=ext1) as nid_temp, tempfile.NamedTemporaryFile(suffix=ext2) as selfie_temp:
        for chunk in nid_image.chunks():
            nid_temp.write(chunk)
        nid_temp.flush()

        for chunk in selfie_image.chunks():
            selfie_temp.write(chunk)
        selfie_temp.flush()

        try:
            # 🔍 DeepFace Verification
            result = DeepFace.verify(
                img1_path=nid_temp.name,
                img2_path=selfie_temp.name,
                enforce_detection=True
            )
            score = calculate_similarity_score(result)
            verified = result["verified"]
            print(f"✅ DeepFace Result: {result}")
        except Exception as e:
            return Response({'error': f'Face verification failed: {str(e)}'}, status=400)

    if not verified:
        return Response({
            'error': 'Face mismatch detected.',
            'similarity_score': score,
            'details': result
        }, status=403)

    serializer = AppUserSerializer(data={**flat_data, **flat_files})
    if serializer.is_valid():
        serializer.save()
        return Response({
            'message': 'User registered successfully',
            'similarity_score': score,
            'face_verified': True
        }, status=status.HTTP_201_CREATED)

    print("=== SERIALIZER ERRORS ===", serializer.errors)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
