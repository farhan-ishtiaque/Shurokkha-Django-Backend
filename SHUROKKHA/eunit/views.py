from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.contrib.auth.hashers import check_password, make_password
from django.conf import settings
from datetime import datetime, timedelta
import jwt
from medical.models import Hospital
from firestation.models import FireStation
from eunit.models import eunitDriver
from app_auth.models import AppUser 
from Login.models import User 
from police.models import PoliceStation
from emergencyReport.models import Location, FireReport, MedicalReport, PoliceReport
from .authentication import EunitJWTAuthentication, EunitDriverWrapper
from .permissions import IsEunitDriver
from .firestore_sync import sync_driver_location_to_firestore, sync_report_status_to_firestore, remove_driver_from_duty


class EunitLoginView(APIView):
    """
    Login view for emergency unit drivers (eunitDriver)
    """
    authentication_classes = []  # No authentication required for login
    permission_classes = []      # No permissions required for login
    
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response({
                'error': 'Username and password are required'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Find the eunit driver
            driver = eunitDriver.objects.get(username=username)
            print(f"🔍 Found driver: {driver.username} (ID: {driver.id})")
            print(f"🔐 Stored password in DB: '{driver.password}'")
            print(f"📥 Input password from API: '{password}'")
            print(f"🔢 Input password length: {len(password)}")
            print(f"🔢 Stored password length: {len(driver.password)}")
        except eunitDriver.DoesNotExist:
            print(f"❌ Driver not found for username: {username}")
            return Response({
                'error': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)

        # Check password - need to hash it if it's plain text in database
        if driver.password.startswith('pbkdf2_'):
            # Password is already hashed
            print("🔒 Password in DB is hashed, using check_password()")
            print(f"🔐 Hashed password starts with: {driver.password[:50]}...")
            
            # Test if input password when hashed matches stored hash
            password_valid = check_password(password, driver.password)
            print(f"✅ check_password('{password}', stored_hash) = {password_valid}")
            
            # TEMPORARY DEBUG: Let's also see what the input looks like when hashed
            temp_hash = make_password(password)
            print(f"🧪 If we hash input '{password}', we get: {temp_hash[:50]}...")
            
            # TEMPORARY DEBUG: Check if the common passwords work
            if not password_valid:
                common_passwords = ['eunit123', 'password', '123456', 'admin']
                for test_pwd in common_passwords:
                    if check_password(test_pwd, driver.password):
                        print(f"🔍 FOUND: The correct password for {username} is '{test_pwd}'")
                        break
                else:
                    print(f"❌ None of the common passwords work for {username}")
                    
        else:
            # Password is plain text, check directly (for development)
            print("🔓 Password in DB is plain text, comparing directly")
            print(f"📝 Input password: '{password}'")
            print(f"📝 Stored password: '{driver.password}'")
            password_valid = (password == driver.password)
            if password_valid:
                print("✅ Plain text passwords match, hashing for future use")
                # Hash the password for future use
                driver.password = make_password(password)
                driver.save()
            else:
                print("❌ Plain text passwords don't match")

        print(f"🎯 Password validation result: {password_valid}")
        if not password_valid:
            return Response({
                'error': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)

        # Generate JWT tokens using a custom approach for eunitDriver
        from datetime import datetime, timedelta
        import jwt
        
        # Create custom JWT payload for eunit driver
        payload = {
            'token_type': 'access',
            'exp': datetime.utcnow() + timedelta(hours=24),  # 24 hour expiry
            'iat': datetime.utcnow(),
            'jti': str(driver.id) + str(datetime.utcnow().timestamp()),
            'user_id': driver.id,
            'username': driver.username,
            'user_type': 'eunit_driver',
            'unit_id': driver.unit_id,
            'is_available': driver.is_available
        }
        
        # Create refresh token payload
        refresh_payload = {
            'token_type': 'refresh',
            'exp': datetime.utcnow() + timedelta(days=7),  # 7 days expiry
            'iat': datetime.utcnow(),
            'jti': str(driver.id) + 'refresh' + str(datetime.utcnow().timestamp()),
            'user_id': driver.id,
            'username': driver.username,
            'user_type': 'eunit_driver'
        }
        
        # Encode tokens using Django's SECRET_KEY
        access_token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
        refresh_token = jwt.encode(refresh_payload, settings.SECRET_KEY, algorithm='HS256')

        return Response({
            'token': access_token,  # ✅ Changed from 'access_token' to 'token'
            'user': {
                'id': str(driver.id),  # ✅ Convert to string as Flutter expects
                'username': driver.username,
                'first_name': driver.first_name,
                'last_name': driver.last_name,
                'unit_id': driver.unit_id,
                'phone_number': driver.phone_number,
                'is_available': driver.is_available,
                'hospital_id': driver.hospital.hospital_id if driver.hospital else None,
                'hospital_name': driver.hospital.name if driver.hospital else None,
                'fire_station_id': driver.fire.station_id if driver.fire else None,
                'fire_station_name': driver.fire.name if driver.fire else None,
                'latitude': driver.latitude,
                'longitude': driver.longitude,
                'address': driver.address,
            },
            'refresh_token': refresh_token,
            'token_type': 'Bearer',
            'expires_in': 86400,  # 24 hours in seconds
            'message': 'Login successful'
        }, status=status.HTTP_200_OK)


class AssignedCasesView(APIView):
    """
    Get all cases assigned to the logged-in driver
    """
    authentication_classes = [EunitJWTAuthentication]
    permission_classes = [IsEunitDriver]

    def get(self, request):
        try:
            # Get driver info from the wrapper
            user_wrapper = request.user
            
            if not isinstance(user_wrapper, EunitDriverWrapper):
                return Response({
                    'error': 'Invalid user type'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            # Get the actual driver from database for queries
            driver = eunitDriver.objects.get(id=user_wrapper.id)
            
            # Get assigned cases for this driver
            assigned_cases = []
            
            # Fire reports
            fire_reports = FireReport.objects.filter(assigned_driver=driver)
            for report in fire_reports:
                assigned_cases.append({
                    'id': report.id,
                    'type': 'fire',
                    'description': report.description,
                    'status': report.status,
                    'timestamp': report.timestamp.isoformat(),
                    'location': {
                        'address': report.location.address if report.location else None,
                        'latitude': report.location.latitude if report.location else None,
                        'longitude': report.location.longitude if report.location else None,
                    },
                    'station_info': {
                        'name': report.assigned_station.name if report.assigned_station else None,
                        'station_id': report.assigned_station.station_id if report.assigned_station else None,
                        'postal_code': report.assigned_station.postal_code if report.assigned_station else None,
                    },
                    'submitted_by': {
                        'first_name': report.submitted_by.first_name if report.submitted_by else 'Anonymous',
                        'last_name': report.submitted_by.last_name if report.submitted_by else '',
                        'phone_number': report.submitted_by.phone_number if report.submitted_by else None,
                        'address': report.submitted_by.address if report.submitted_by else None,
                        'email': report.submitted_by.email if report.submitted_by else None,
                    },
                    'operator_info': {
                        'operator_name': f"{report.assigned_operator.first_name} {report.assigned_operator.last_name}" if report.assigned_operator else None,
                        'operator_status': report.operator_status,
                    }
                })

            # Medical reports
            medical_reports = MedicalReport.objects.filter(assigned_driver=driver)
            for report in medical_reports:
                assigned_cases.append({
                    'id': report.id,
                    'type': 'medical',
                    'description': report.description,
                    'status': report.status,
                    'timestamp': report.timestamp.isoformat(),
                    'category': report.category,
                    'ai_advice': report.ai_advice,
                    'location': {
                        'address': report.location.address if report.location else None,
                        'latitude': report.location.latitude if report.location else None,
                        'longitude': report.location.longitude if report.location else None,
                    },
                    'hospital_info': {
                        'name': report.assigned_hospital.name if report.assigned_hospital else None,
                        'hospital_id': report.assigned_hospital.hospital_id if report.assigned_hospital else None,
                        'postal_code': report.assigned_hospital.postal_code if report.assigned_hospital else None,
                    },
                    'submitted_by': {
                        'first_name': report.submitted_by.first_name if report.submitted_by else 'Anonymous',
                        'last_name': report.submitted_by.last_name if report.submitted_by else '',
                        'phone_number': report.submitted_by.phone_number if report.submitted_by else None,
                        'address': report.submitted_by.address if report.submitted_by else None,
                        'email': report.submitted_by.email if report.submitted_by else None,
                        'emergency_contact1': report.submitted_by.emergency_contact1 if hasattr(report.submitted_by, 'emergency_contact1') and report.submitted_by else None,
                        'emergency_contact2': report.submitted_by.emergency_contact2 if hasattr(report.submitted_by, 'emergency_contact2') and report.submitted_by else None,
                        'emergency_contact3': report.submitted_by.emergency_contact3 if hasattr(report.submitted_by, 'emergency_contact3') and report.submitted_by else None,
                        'blood_group': report.submitted_by.blood_group if hasattr(report.submitted_by, 'blood_group') and report.submitted_by else None,
                        'health_conditions': report.submitted_by.health_conditions if hasattr(report.submitted_by, 'health_conditions') and report.submitted_by else None,
                        'allergies': report.submitted_by.allergies if hasattr(report.submitted_by, 'allergies') and report.submitted_by else None,
                    },
                    'operator_info': {
                        'operator_name': f"{report.assigned_operator.first_name} {report.assigned_operator.last_name}" if report.assigned_operator else None,
                        'operator_status': report.operator_status,
                    }
                })

            # Police reports
            police_reports = PoliceReport.objects.filter(assigned_driver=driver)
            for report in police_reports:
                assigned_cases.append({
                    'id': report.id,
                    'type': 'police',
                    'description': report.description,
                    'status': report.status,
                    'timestamp': report.timestamp.isoformat(),
                    'category': report.category,
                    'anonymous': report.anonymous,
                    'media_file': report.media_file.url if report.media_file else None,
                    'location': {
                        'address': report.location.address if report.location else None,
                        'latitude': report.location.latitude if report.location else None,
                        'longitude': report.location.longitude if report.location else None,
                    },
                    'station_info': {
                        'name': report.assigned_station.name if report.assigned_station else None,
                        'station_id': report.assigned_station.station_id if report.assigned_station else None,
                        'postal_code': report.assigned_station.postal_code if report.assigned_station else None,
                    },
                    'submitted_by': {
                        'first_name': report.submitted_by.first_name if report.submitted_by and not report.anonymous else 'Anonymous',
                        'last_name': report.submitted_by.last_name if report.submitted_by and not report.anonymous else '',
                        'phone_number': report.submitted_by.phone_number if report.submitted_by and not report.anonymous else None,
                        'address': report.submitted_by.address if report.submitted_by and not report.anonymous else None,
                        'email': report.submitted_by.email if report.submitted_by and not report.anonymous else None,
                    },
                    'operator_info': {
                        'operator_name': f"{report.assigned_operator.first_name} {report.assigned_operator.last_name}" if report.assigned_operator else None,
                        'operator_status': report.operator_status,
                    }
                })

            # Sort by timestamp (newest first)
            assigned_cases.sort(key=lambda x: x['timestamp'], reverse=True)

            return Response({
                'cases': assigned_cases,
                'total_count': len(assigned_cases),
                'driver_info': {
                    'id': driver.id,
                    'name': f"{driver.first_name} {driver.last_name}",
                    'unit_id': driver.unit_id,
                    'is_available': driver.is_available,
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                'error': f'An error occurred: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UpdateReportStatusView(APIView):
    """
    Update the status of a specific report
    """
    authentication_classes = [EunitJWTAuthentication]
    permission_classes = [IsEunitDriver]

    def post(self, request):
        try:
            # Get driver info from the wrapper
            user_wrapper = request.user
            
            if not isinstance(user_wrapper, EunitDriverWrapper):
                return Response({
                    'error': 'Invalid user type'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            # Get the actual driver from database for queries
            driver = eunitDriver.objects.get(id=user_wrapper.id)
            
            report_id = request.data.get('report_id')
            report_type = request.data.get('report_type')  # 'fire', 'medical', 'police'
            new_status = request.data.get('status')  # 'accepted', 'pending', 'completed'

            if not all([report_id, report_type, new_status]):
                return Response({
                    'error': 'report_id, report_type, and status are required'
                }, status=status.HTTP_400_BAD_REQUEST)

            if new_status not in ['accepted', 'pending', 'completed', 'fraud']:
                return Response({
                    'error': 'Invalid status. Must be: accepted, pending, completed, or fraud'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Find and update the appropriate report
            report = None
            if report_type == 'fire':
                report = FireReport.objects.get(id=report_id, assigned_driver=driver)
            elif report_type == 'medical':
                report = MedicalReport.objects.get(id=report_id, assigned_driver=driver)
            elif report_type == 'police':
                report = PoliceReport.objects.get(id=report_id, assigned_driver=driver)
            else:
                return Response({
                    'error': 'Invalid report_type. Must be: fire, medical, or police'
                }, status=status.HTTP_400_BAD_REQUEST)

            if not report:
                return Response({
                    'error': 'Report not found or not assigned to you'
                }, status=status.HTTP_404_NOT_FOUND)

            # Update the status
            report.status = new_status
            report.save()

            # Release driver if case is completed or marked as fraud
            if new_status in ['completed', 'fraud']:
                from .utils import release_driver_from_assignment
                success, message = release_driver_from_assignment(driver.id, f"Case {new_status}")
                if not success:
                    print(f"Warning: Failed to release driver: {message}")

            # Sync to Firestore
            try:
                from .firestore_sync import sync_report_status_to_firestore, sync_driver_location_to_firestore
                sync_report_status_to_firestore(report, report_type)
                
                # Update driver location status if case is completed/fraud
                if new_status in ['completed', 'fraud']:
                    sync_driver_location_to_firestore(driver, is_available=True, on_duty=False)
                
            except Exception as e:
                # Log the error but don't fail the request
                print(f"Firestore sync failed: {e}")

            return Response({
                'message': 'Report status updated successfully',
                'report': {
                    'id': report.id,
                    'type': report_type,
                    'status': report.status,
                    'description': report.description,
                },
                'driver_released': new_status in ['completed', 'fraud'],
                'driver_available': driver.is_available
            }, status=status.HTTP_200_OK)

        except (FireReport.DoesNotExist, MedicalReport.DoesNotExist, PoliceReport.DoesNotExist):
            return Response({
                'error': 'Report not found or not assigned to you'
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                'error': f'An error occurred: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UpdateAvailabilityView(APIView):
    """
    Update the availability status of the driver
    """
    authentication_classes = [EunitJWTAuthentication]
    permission_classes = [IsEunitDriver]

    def post(self, request):
        try:
            # Get driver info from the wrapper
            user_wrapper = request.user
            
            if not isinstance(user_wrapper, EunitDriverWrapper):
                return Response({
                    'error': 'Invalid user type'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            # Get the actual driver from database for queries
            driver = eunitDriver.objects.get(id=user_wrapper.id)
            

            is_available = request.data.get('is_available')
            latitude = request.data.get('latitude')
            longitude = request.data.get('longitude')

            print(f"[DEBUG] Received is_available: {is_available} (type: {type(is_available)})")

            if is_available is None:
                return Response({
                    'error': 'is_available field is required'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Robust type handling for is_available
            if isinstance(is_available, str):
                is_available = is_available.lower() == 'true' or is_available == '1'
            elif isinstance(is_available, int):
                is_available = bool(is_available)

            print(f"[DEBUG] Parsed is_available: {is_available} (type: {type(is_available)})")

            # Update availability
            driver.is_available = is_available

            # Update location if provided
            if latitude is not None and longitude is not None:
                driver.latitude = float(latitude)
                driver.longitude = float(longitude)


            driver.save()

            # Sync to Firestore (medical_drivers)
            try:
                from SHUROKKHA.firebase_config import db
                db.collection('medical_drivers').document(str(driver.id)).update({
                    'is_available': is_available,
                    'latitude': driver.latitude,
                    'longitude': driver.longitude,
                    'status': 'available' if is_available else 'unavailable',
                    'updated_at': None  # Optionally set to server timestamp if needed
                })
            except Exception as e:
                print(f"Firestore medical_drivers update failed: {e}")

            return Response({
                'message': 'Availability updated successfully',
                'driver': {
                    'id': driver.id,
                    'name': f"{driver.first_name} {driver.last_name}",
                    'unit_id': driver.unit_id,
                    'is_available': driver.is_available,
                    'latitude': driver.latitude,
                    'longitude': driver.longitude,
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                'error': f'An error occurred: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TestAuthView(APIView):
    """
    Test endpoint to verify JWT authentication is working
    """
    authentication_classes = [EunitJWTAuthentication]
    permission_classes = [IsEunitDriver]

    def get(self, request):
        """Simple test endpoint to verify token authentication"""
        try:
            user_wrapper = request.user
            
            if not isinstance(user_wrapper, EunitDriverWrapper):
                return Response({
                    'error': 'Invalid user type'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            return Response({
                'message': 'Authentication successful!',
                'driver_info': {
                    'id': user_wrapper.id,
                    'username': user_wrapper.username,
                    'name': f"{user_wrapper.first_name} {user_wrapper.last_name}",
                    'unit_id': user_wrapper.unit_id,
                    'is_available': user_wrapper.is_available
                }
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'error': f'An error occurred: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)  