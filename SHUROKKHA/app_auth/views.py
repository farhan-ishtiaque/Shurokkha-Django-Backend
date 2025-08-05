from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .serializers import AppUserSerializer
from rest_framework.authtoken.models import Token
from .models import AppUser, AppUserToken
from django.contrib.auth.hashers import check_password
from django.core.exceptions import ObjectDoesNotExist
import nid_verify_test
from django.conf import settings
import os

from deepface import DeepFace
import tempfile
from PIL import Image
import os
import tempfile
from deepface import DeepFace
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .serializers import AppUserSerializer  # Update path as needed

def calculate_similarity_score(result):
    distance = result.get('distance', 1.0) #distance from deep face result by default 1
    threshold = result.get('threshold', 0.68) #maximum distance for face match

    distance = min(distance, 1.5) #avoids outiers greater than 1.5

    if distance <= threshold:
        score = 100 - (distance / threshold) * 50
    else:
        score = max(0, 50 - ((distance - threshold) / (1.5 - threshold)) * 50)# scale down 0-50 if doesnt match

    return round(score, 1)



@api_view(['POST'])
def register_user(request):
    print("=== RECEIVED DATA ===", request.data)
    print("=== RECEIVED FILES ===", request.FILES)

    # Extract and flatten data
    flat_data = {key: request.data.get(key) for key in request.data} #converting to dictionary
    flat_files = {key: request.FILES.get(key) for key in request.FILES}

    print("=== FLATTENED DATA ===", flat_data)
    print("=== FLATTENED FILES ===", flat_files)


    nid_image = flat_files.get('nid_front_image') #uploaded file by key name
    selfie_image = flat_files.get('selfie_image')

    if not nid_image or not selfie_image:
        return Response({'error': 'NID and selfie images are required'}, status=status.HTTP_400_BAD_REQUEST)


    # Save uploaded files to temp files on disk
    ext1 = os.path.splitext(nid_image.name)[1] or '.jpg' #default jpg otherwise take extension
    ext2 = os.path.splitext(selfie_image.name)[1] or '.jpg'

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext1) as nid_temp: #keep it after done so delete=false
        for chunk in nid_image.chunks():
            nid_temp.write(chunk) #write part by part to server's disk prevent server crash for large files
        nid_temp_path = nid_temp.name #saves file path

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext2) as selfie_temp:
        for chunk in selfie_image.chunks():
            selfie_temp.write(chunk)
        selfie_temp_path = selfie_temp.name

    try:
        result = DeepFace.verify(
            img1_path=nid_temp_path,
            img2_path=selfie_temp_path,
            enforce_detection=True
        )
        score = calculate_similarity_score(result)
        verified = result.get("verified", False)
        print(f"✅ DeepFace Result: {result}")
    except Exception as e:
        # Cleanup temp files
        os.remove(nid_temp_path)
        os.remove(selfie_temp_path)
        return Response({'error': f'Face verification failed: {str(e)}'}, status=400)

    # Cleanup temp files
    os.remove(nid_temp_path)
    os.remove(selfie_temp_path)

    if not verified:
        return Response({
            'error': 'Face mismatch detected.',
            'similarity_score': score,
            'details': result
        }, status=403)

    # Continue to save user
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


@api_view(['POST'])
def login_user(request):
    username = request.data.get('username')
    password = request.data.get('password')

    if not username or not password:
        return Response({'error': 'Username and password required'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        user = AppUser.objects.get(username=username)
    except AppUser.DoesNotExist:
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

    if not check_password(password, user.password):
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

    #Get or create token
    token, _ = AppUserToken.objects.get_or_create(user=user)

    return Response({
        'message': 'Login successful',
        'token': token.key,
        'user': {
            'id': user.id,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'username': user.username,
            'email': user.email,
            'date_of_birth': user.date_of_birth,
            'nid_number': user.nid_number,
            'address': user.address,
            'phone_number': user.phone_number,
            'selfie_image': user.selfie_image.url if user.selfie_image else None,
            'emergency_contact1': user.emergency_contact if hasattr(user, 'emergency_contact') else None,
            'emergency_contact2': user.emergency_contact2 if hasattr(user, 'emergency_contact2') else None,
            'emergency_contact3': user.emergency_contact3 if hasattr(user, 'emergency_contact3') else None,
            'blood_group': user.blood_group if hasattr(user, 'blood_group') else None,
            'health_conditions': user.health_conditions if hasattr(user, 'health_conditions') else None,
            'allergies': user.allergies if hasattr(user, 'allergies') else None,
            'longitude': user.longitude if hasattr(user, 'longitude') else None,
            'latitude': user.latitude if hasattr(user, 'latitude') else None,
            'rating': user.rating if hasattr(user, 'rating') else None,


        }
    }, status=status.HTTP_200_OK)




@api_view(['GET'])
def user_profile(request):
    token_key = request.headers.get('Authorization')

    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=status.HTTP_401_UNAUTHORIZED)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except AppUserToken.DoesNotExist:
        return Response({'error': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)

    serializer = AppUserSerializer(user)
    return Response(serializer.data, status=status.HTTP_200_OK)




@api_view(['POST'])
def update_user_info(request):
    token_key = request.headers.get('Authorization')

    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=status.HTTP_401_UNAUTHORIZED)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except AppUserToken.DoesNotExist:
        return Response({'error': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)

    phone = request.data.get('phone_number')
    email = request.data.get('email')
    password = request.data.get('password')

    updated = False

    if phone and phone != user.phone_number:
        user.phone_number = phone
        updated = True

    if email and email != user.email:
        user.email = email
        updated = True

    if password:
        if len(password) < 6:
            return Response({'error': 'Password must be at least 6 characters'}, status=status.HTTP_400_BAD_REQUEST)
        from django.contrib.auth.hashers import make_password
        user.password = make_password(password)
        updated = True

    if updated:
        user.save()
        return Response({'message': 'Information updated successfully'}, status=status.HTTP_200_OK)
    else:
        return Response({'message': 'No changes made'}, status=status.HTTP_200_OK)


# Set and get home address
@api_view(['GET'])
def get_home_address(request):
    token_key = request.headers.get('Authorization')
    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=401)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except ObjectDoesNotExist:
        return Response({'error': 'Invalid token'}, status=401)

    return Response({
        'address': user.address or '',
        'latitude': user.latitude,
        'longitude': user.longitude,
    }, status=200)


@api_view(['POST'])
def set_home_address(request):
    token_key = request.headers.get('Authorization')
    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=401)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except ObjectDoesNotExist:
        return Response({'error': 'Invalid token'}, status=401)

    full_address = request.data.get('full_address')
    latitude = request.data.get('latitude')
    longitude = request.data.get('longitude')

    if not all([full_address, latitude, longitude]):
        return Response({'error': 'All fields are required'}, status=400)

    user.address = full_address
    user.latitude = latitude
    user.longitude = longitude
    user.save()

    return Response({'message': 'Home address updated successfully'}, status=200)



# Emergency Contact and Health Info APIs
@api_view(['GET'])
def get_emergency_info(request):
    token_key = request.headers.get('Authorization')
    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=401)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except AppUserToken.DoesNotExist:
        return Response({'error': 'Invalid token'}, status=401)

    return Response({
        'emergency_contact1': user.emergency_contact1,
        'emergency_contact2': user.emergency_contact2,
        'emergency_contact3': user.emergency_contact3,
        'blood_group': user.blood_group,
        'health_conditions': user.health_conditions,
        'allergies': user.allergies,
    }, status=200)


@api_view(['POST'])
def update_emergency_info(request):
    token_key = request.headers.get('Authorization')
    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=401)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except AppUserToken.DoesNotExist:
        return Response({'error': 'Invalid token'}, status=401)

    contact1 = request.data.get('emergency_contact1')
    contact2 = request.data.get('emergency_contact2')
    contact3 = request.data.get('emergency_contact3')
    blood_group = request.data.get('blood_group')
    health_conditions = request.data.get('health_conditions')
    allergies = request.data.get('allergies')

    if not contact1:
        return Response({'error': 'At least one emergency contact is required'}, status=400)

    user.emergency_contact1 = contact1
    user.emergency_contact2 = contact2 or None
    user.emergency_contact3 = contact3 or None
    user.blood_group = blood_group
    user.health_conditions = health_conditions
    user.allergies = allergies

    user.save()
    return Response({'message': 'Emergency information updated successfully'}, status=200)
