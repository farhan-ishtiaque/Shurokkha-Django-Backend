from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .serializers import AppUserSerializer
from rest_framework.authtoken.models import Token
from .models import AppUser,AppUserToken
from django.contrib.auth.hashers import check_password
from django.core.exceptions import ObjectDoesNotExist
import nid_verify_test
from django.conf import settings


@api_view(['POST'])
def register_user(request):
    print("=== RECEIVED DATA ===", request.data)
    print("=== RECEIVED FILES ===", request.FILES)

    # Extract and flatten data
    flat_data = {key: request.data.get(key) for key in request.data}
    flat_files = {key: request.FILES.get(key) for key in request.FILES}

    nid_image = flat_files.get('nid_front_image')
    selfie_image = flat_files.get('selfie_image')

    if not nid_image or not selfie_image:
        return Response({'error': 'NID and selfie images are required'}, status=status.HTTP_400_BAD_REQUEST)

    user_firstname = flat_data.get('first_name', '')
    user_lastname = flat_data.get('last_name', '')
    user_name = f"{user_firstname} {user_lastname}".strip().lower()
    user_nid = flat_data.get('nid_number')

    # NID text verification
    score = nid_verify_test.verify_nid_fields(user_name, user_nid, nid_image)

    if isinstance(score, dict) and score.get('status') == 'error':
        return Response({'error': score['message']}, status=status.HTTP_400_BAD_REQUEST)

    if score < 80:
        return Response({'error': 'NID verification failed', 'match_score': score}, status=status.HTTP_400_BAD_REQUEST)

    # Save images temporarily for face verification
    import os
    from django.conf import settings
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)

    temp_nid_path = os.path.join(settings.MEDIA_ROOT, f"temp_nid_{nid_image.name}")
    temp_selfie_path = os.path.join(settings.MEDIA_ROOT, f"temp_selfie_{selfie_image.name}")

    with open(temp_nid_path, 'wb+') as f:
        for chunk in nid_image.chunks():
            f.write(chunk)
    with open(temp_selfie_path, 'wb+') as f:
        for chunk in selfie_image.chunks():
            f.write(chunk)

    # Face match
    from .utils import compare_faces
    match, message = compare_faces(temp_nid_path, temp_selfie_path)

    # Clean up
    if os.path.exists(temp_nid_path): os.remove(temp_nid_path)
    if os.path.exists(temp_selfie_path): os.remove(temp_selfie_path)

    if not match:
        return Response({'error': 'Face mismatch: ' + message}, status=status.HTTP_400_BAD_REQUEST)

    # Proceed with user creation
    serializer = AppUserSerializer(data={**flat_data, **flat_files})
    if serializer.is_valid():
        serializer.save()
        return Response({'message': 'User registered successfully'}, status=status.HTTP_201_CREATED)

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
