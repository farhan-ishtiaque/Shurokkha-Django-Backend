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
from .serializers import AppUserSerializer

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

    # Validate required fields
    required_fields = ['first_name', 'last_name', 'username', 'email', 'date_of_birth', 
                      'nid_number', 'address', 'phone_number', 'password']
    
    missing_fields = [field for field in required_fields if not flat_data.get(field)]
    if missing_fields:
        return Response({
            'error': f'Missing required fields: {", ".join(missing_fields)}'
        }, status=status.HTTP_400_BAD_REQUEST)

    nid_image = flat_files.get('nid_front_image')
    selfie_image = flat_files.get('selfie_image')

    # Provide specific error messages for missing images
    if not nid_image:
        return Response({
            'error': 'NID front image is required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if not selfie_image:
        return Response({
            'error': 'Selfie image is required for face verification'
        }, status=status.HTTP_400_BAD_REQUEST)


    # Validate image files
    try:
        # Check file sizes (max 10MB each)
        max_size = 10 * 1024 * 1024  # 10MB
        if nid_image.size > max_size:
            return Response({
                'error': f'NID image too large. Maximum size is 10MB, got {nid_image.size / (1024*1024):.1f}MB'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if selfie_image.size > max_size:
            return Response({
                'error': f'Selfie image too large. Maximum size is 10MB, got {selfie_image.size / (1024*1024):.1f}MB'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Save uploaded files to temp files
        ext1 = os.path.splitext(nid_image.name)[1].lower() or '.jpg'
        ext2 = os.path.splitext(selfie_image.name)[1].lower() or '.jpg'
        
        # Validate file extensions
        allowed_extensions = ['.jpg', '.jpeg', '.png', '.bmp']
        if ext1 not in allowed_extensions:
            return Response({
                'error': f'Invalid NID image format. Allowed: {", ".join(allowed_extensions)}'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if ext2 not in allowed_extensions:
            return Response({
                'error': f'Invalid selfie image format. Allowed: {", ".join(allowed_extensions)}'
            }, status=status.HTTP_400_BAD_REQUEST)

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext1) as nid_temp:
            for chunk in nid_image.chunks():
                nid_temp.write(chunk)
            nid_temp_path = nid_temp.name

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext2) as selfie_temp:
            for chunk in selfie_image.chunks():
                selfie_temp.write(chunk)
            selfie_temp_path = selfie_temp.name
            
    except Exception as e:
        return Response({
            'error': f'Failed to process uploaded images: {str(e)}'
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Face verification with better error handling
        print(f"🔍 Starting face verification...")
        print(f"📷 NID image: {nid_image.name} ({nid_image.size} bytes)")
        print(f"🤳 Selfie image: {selfie_image.name} ({selfie_image.size} bytes)")
        
        result = DeepFace.verify(
            img1_path=nid_temp_path,
            img2_path=selfie_temp_path,
            enforce_detection=True
        )
        score = calculate_similarity_score(result)
        verified = result.get("verified", False)
        print(f"✅ DeepFace Result: {result}")
        print(f"📊 Similarity Score: {score}%")
        
    except Exception as e:
        # Cleanup temp files
        try:
            os.remove(nid_temp_path)
        except:
            pass
        try:
            os.remove(selfie_temp_path)
        except:
            pass
        
        error_msg = str(e)
        print(f"❌ Face verification failed: {error_msg}")
        
        # Provide more specific error messages
        if "No face" in error_msg.lower():
            return Response({
                'error': 'No face detected in one or both images. Please ensure both images clearly show a face.'
            }, status=status.HTTP_400_BAD_REQUEST)
        elif "multiple faces" in error_msg.lower():
            return Response({
                'error': 'Multiple faces detected. Please use images with only one face.'
            }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'error': f'Face verification failed: {error_msg}'
            }, status=status.HTTP_400_BAD_REQUEST)

    # Cleanup temp files
    try:
        os.remove(nid_temp_path)
    except:
        pass
    try:
        os.remove(selfie_temp_path)
    except:
        pass

    if not verified:
        print(f"❌ Face verification failed - faces don't match (Score: {score}%)")
        return Response({
            'error': 'Face verification failed - the faces do not match.',
            'similarity_score': score,
            'verified': False,
            'details': 'The person in the NID photo does not match the selfie photo.'
        }, status=status.HTTP_403_FORBIDDEN)

    print(f"✅ Face verification successful (Score: {score}%)")
    
    # Check for existing users before saving
    username = flat_data.get('username')
    email = flat_data.get('email') 
    nid_number = flat_data.get('nid_number')
    phone_number = flat_data.get('phone_number')
    
    if AppUser.objects.filter(username=username).exists():
        return Response({
            'error': f'Username "{username}" is already taken'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if AppUser.objects.filter(email=email).exists():
        return Response({
            'error': f'Email "{email}" is already registered'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if AppUser.objects.filter(nid_number=nid_number).exists():
        return Response({
            'error': f'NID number "{nid_number}" is already registered'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if AppUser.objects.filter(phone_number=phone_number).exists():
        return Response({
            'error': f'Phone number "{phone_number}" is already registered'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Password will be hashed by the serializer's create method
    # Continue to save user
    serializer = AppUserSerializer(data={**flat_data, **flat_files})
    if serializer.is_valid():
        user = serializer.save()
        print(f"✅ User registered successfully: {user.username}")
        return Response({
            'message': 'User registered successfully with face verification',
            'similarity_score': score,
            'face_verified': True,
            'user_id': user.id,
            'username': user.username
        }, status=status.HTTP_201_CREATED)

    print("❌ Serializer validation failed:", serializer.errors)
    return Response({
        'error': 'Registration failed - please check your input data',
        'details': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def login_user(request):
    # Accept both 'username' and 'phone_number' for backwards compatibility
    username = request.data.get('username') or request.data.get('phone_number')
    password = request.data.get('password')

    print(f"🔐 Login attempt - Username/Phone: {username}, Password provided: {'Yes' if password else 'No'}")
    print(f"🔍 Request data received: {request.data}")

    if not username or not password:
        print("❌ Missing username/phone or password")
        return Response({'error': 'Username/phone number and password required'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Try to find user by username first, then by phone_number
        try:
            user = AppUser.objects.get(username=username)
            print(f"✅ User found by username: {user.username}")
        except AppUser.DoesNotExist:
            # If not found by username, try phone_number
            user = AppUser.objects.get(phone_number=username)
            print(f"✅ User found by phone_number: {user.phone_number}")
    except AppUser.DoesNotExist:
        print(f"❌ No user found with username/phone: {username}")
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

    # Check password
    if not check_password(password, user.password):
        print(f"❌ Password check failed for user: {user.username}")
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
    
    #Get or create token
    token, created = AppUserToken.objects.get_or_create(user=user)
    print(f"🔑 Token {'created' if created else 'retrieved'} for user: {user.username}")

    response_data = {
        'success': True,  # Add explicit success flag for mobile compatibility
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
    }
    
    print(f"✅ Sending successful login response for user: {user.username}")
    print(f"📤 Response data: success={response_data['success']}, message='{response_data['message']}', token_length={len(response_data['token'])}")
    
    return Response(response_data, status=status.HTTP_200_OK)




@api_view(['GET'])
def user_profile(request):
    auth_header = request.headers.get('Authorization')

    if not auth_header or not auth_header.startswith('Token '):
        return Response({'error': 'Missing or invalid token format'}, status=status.HTTP_401_UNAUTHORIZED)

    token_key = auth_header.replace('Token ', '').strip()

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except AppUserToken.DoesNotExist:
        return Response({'error': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)

    serializer = AppUserSerializer(user)
    return Response(serializer.data, status=status.HTTP_200_OK)




@api_view(['POST'])
def update_user_info(request):
    auth_header = request.headers.get('Authorization')

    if not auth_header or not auth_header.startswith('Token '):
        return Response({'error': 'Missing or invalid token format'}, status=status.HTTP_401_UNAUTHORIZED)

    token_key = auth_header.replace('Token ', '').strip()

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
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        return Response({'error': 'Missing or invalid token format'}, status=401)

    token_key = auth_header.replace('Token ', '').strip()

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
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        return Response({'error': 'Missing or invalid token format'}, status=401)

    token_key = auth_header.replace('Token ', '').strip()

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
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        return Response({'error': 'Missing or invalid token format'}, status=401)

    token_key = auth_header.replace('Token ', '').strip()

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
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        return Response({'error': 'Missing or invalid token format'}, status=401)

    token_key = auth_header.replace('Token ', '').strip()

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


@api_view(['POST'])
def test_registration_data(request):
    """Test endpoint to debug registration data without processing"""
    print("=== TEST REGISTRATION DEBUG ===")
    print("Method:", request.method)
    print("Content-Type:", request.content_type)
    print("Data keys:", list(request.data.keys()) if hasattr(request, 'data') else 'No data')
    print("Files keys:", list(request.FILES.keys()) if hasattr(request, 'FILES') else 'No files')
    
    response_data = {
        'method': request.method,
        'content_type': getattr(request, 'content_type', 'Unknown'),
        'data_keys': list(request.data.keys()) if hasattr(request, 'data') else [],
        'files_keys': list(request.FILES.keys()) if hasattr(request, 'FILES') else [],
        'data_sample': {k: v for k, v in list(request.data.items())[:5]} if hasattr(request, 'data') else {},
        'files_info': {
            k: {'name': v.name, 'size': v.size, 'content_type': v.content_type} 
            for k, v in request.FILES.items()
        } if hasattr(request, 'FILES') else {}
    }
    
    return Response(response_data, status=status.HTTP_200_OK)
