from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth import get_user_model
from django.conf import settings
from app_auth.models import AppUser, AppUserToken
from emergencyReport.models import FireReport, MedicalReport, PoliceReport, Location
from firestation.models import FireStation
from police.models import PoliceStation

from geopy.distance import distance as geopy_distance
from firebase_admin import firestore
from SHUROKKHA.firebase_config import db
from .utils import classify_medical_case 
from eunit.firestore_sync import create_report_in_firestore



import traceback
import json



@csrf_exempt
def create_fire_report(request):
    if request.method != "POST":
        return JsonResponse({"error": "Only POST requests are allowed."}, status=405)

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Token "):
        return JsonResponse({"error": "Missing or invalid token format"}, status=401)

    token_key = auth_header.replace("Token ", "")

    try:
        user_token = AppUserToken.objects.get(key=token_key)
        user = user_token.user
    except AppUserToken.DoesNotExist:
        return JsonResponse({"error": "Invalid token"}, status=401)

    try:
        latitude = float(request.POST.get("latitude"))
        longitude = float(request.POST.get("longitude"))
        address = request.POST.get("address")
        description = request.POST.get("description")

        if not all([latitude, longitude, address, description]):
            return JsonResponse(
                {"error": "All fields (latitude, longitude, address, description) are required."},
                status=400
            )
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid coordinates or missing fields"}, status=400)

    try:
        location = Location.objects.create(
            address=address,
            latitude=latitude,
            longitude=longitude,
        )

        def find_nearest_fire_station(user_lat, user_lon):
            user_location = (user_lat, user_lon)
            min_distance = float("inf")
            closest_station = None

            for station in FireStation.objects.all():
                station_location = (
                    station.location.latitude,
                    station.location.longitude,
                )
                dist = geopy_distance(user_location, station_location).km
                if dist < min_distance:
                    min_distance = dist
                    closest_station = station

            return closest_station, round(min_distance, 2)



        # Decide if user is trusted enough for auto-assignment
        if user.rating >= 0: 

            assigned_station, distance_km = find_nearest_fire_station(latitude, longitude)
        else:
            assigned_station = None
            distance_km = None

        # Save to MySQL
        report = FireReport.objects.create(
            description=description,
            submitted_by=user,
            location=location,
            assigned_station=assigned_station,
            status="pending",
        )


        # Save to Firestore
        db.collection("fire_reports").document(str(report.id)).set({
            "description": description,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "status": "pending",
            "user_id": user.id,
             "assigned_station": assigned_station.name if assigned_station else None,
             "assigned_station_id": assigned_station.station_id if assigned_station else None,
            "rating": user.rating,
            })

        # Save to Firestore using sync function
        try:
            create_report_in_firestore(report, 'fire')
        except Exception as e:
            print(f"Firestore sync failed: {e}")

        response = {
            "message": "Report created successfully",
            "report_id": report.id,
            "status": "pending",
            "assigned_station": assigned_station.name if assigned_station else None,
            "distance_km": distance_km if assigned_station else None,
            "note": None if assigned_station else "Report sent to operator for verification"
        }

        return JsonResponse(response)

    except Exception as e:
        traceback.print_exc() 
        return JsonResponse({'error': str(e)}, status=500)


from medical.models import Hospital
@csrf_exempt
def create_medical_report(request):
    if request.method != 'POST':
        print("❌ Not a POST request.")
        return JsonResponse({'error': 'Only POST requests are allowed.'}, status=405)

    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        print("❌ Missing or invalid token header.")
        return JsonResponse({'error': 'Missing or invalid token format'}, status=401)

    token_key = auth_header.replace('Token ', '').strip()

    try:
        user_token = AppUserToken.objects.get(key=token_key)
        user = user_token.user
    except AppUserToken.DoesNotExist:
        print("❌ Token not found in DB:", token_key)
        return JsonResponse({'error': 'Invalid token'}, status=401)

    try:
        data = json.loads(request.body)
        print("📩 Received Data:", data)

        description = data.get('description')
        latitude = data.get('latitude')
        longitude = data.get('longitude')
        address = data.get('address')

        print(f"🧭 Description: {description}, Lat: {latitude}, Lng: {longitude}, Address: {address}")

        latitude = float(latitude)
        longitude = float(longitude)

        location = Location.objects.create(address=address, latitude=latitude, longitude=longitude)

        classification = classify_medical_case(description, settings.OPENROUTER_API_KEY)
        print("🤖 Classification Result:", classification)

        category = classification.get("category", "moderate")
        advice = classification.get("advice", "")


        report = MedicalReport.objects.create(
            description=description,
            submitted_by=user,
            location=location,
            status='pending',
            operator_status='registered',
            category=category,
            ai_advice=advice
        )

        user_location = (latitude, longitude)
        radius_km = 5.0
        nearby_hospitals = []

        # Only send moderate cases to hospitals, serious go to operator (no hospital assignment)
        if category == "moderate":
            for hospital in Hospital.objects.select_related('location').all():
                if hospital.location:
                    hospital_location = (hospital.location.latitude, hospital.location.longitude)
                    dist = geopy_distance(user_location, hospital_location).km
                    if dist <= radius_km:
                        nearby_hospitals.append(hospital)
                        print(f"🏥 Nearby Hospital: {hospital.name} at {dist:.2f}km")
                        db.collection("hospital_inbox").document(hospital.hospital_id).collection("reports").document(str(report.id)).set({
                            "description": description,
                            "address": address,
                            "latitude": latitude,
                            "longitude": longitude,
                            "timestamp": firestore.SERVER_TIMESTAMP,
                            "status": report.status,
                            "user_id": user.id,
                            "category": report.category,
                            "ai_advice": report.ai_advice,
                            "operator_status": report.operator_status,
                            "report_id": report.id,
                            "hospital_id": hospital.hospital_id
                        })

        firebase_data = {
            "description": description,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "status": report.status,
            "user_id": user.id,
            "category": report.category,
            "ai_advice": report.ai_advice,
            "operator_status": report.operator_status,
            "report_id": report.id,
            "nearby_hospital_ids": [h.hospital_id for h in nearby_hospitals] if category == "moderate" else [],
            "hospital_id": None if category == "serious" else None  # explicit for operator dashboard
        }
        db.collection("medical_reports").document(str(report.id)).set(firebase_data)

        print(f"✅ Medical report {report.id} created and sent to {len(nearby_hospitals)} hospitals (category: {category})")

        return JsonResponse({

        # Save to Firestore using sync function
        try:
            create_report_in_firestore(report, 'medical')
        except Exception as e:
            print(f"Firestore sync failed: {e}")

        response = {

            'message': 'Medical report submitted successfully',
            'report_id': report.id,
            'category': category,
            'hospitals_notified': [h.name for h in nearby_hospitals]
        })

    except Exception as e:
        print("❌ Exception occurred in create_medical_report")
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def create_police_report(request):
    """Create a police report with optional media attachment"""
    if request.method != "POST":
        return JsonResponse({"error": "Only POST requests are allowed."}, status=405)

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Token "):
        return JsonResponse({"error": "Missing or invalid token format"}, status=401)

    token_key = auth_header.replace("Token ", "")

    try:
        user_token = AppUserToken.objects.get(key=token_key)
        user = user_token.user
    except AppUserToken.DoesNotExist:
        return JsonResponse({"error": "Invalid token"}, status=401)

    # Extract and validate input
    try:
        latitude = float(request.POST.get("latitude"))
        longitude = float(request.POST.get("longitude"))
        address = request.POST.get("address")
        description = request.POST.get("description")
        anonymous = request.POST.get("anonymous", "false").lower() == "true"
        
        # Optional media file
        media_file = request.FILES.get("media")

        if not all([latitude, longitude, address, description]):
            return JsonResponse(
                {"error": "All fields (latitude, longitude, address, description) are required."},
                status=400
            )

        # Create location
        location = Location.objects.create(
            latitude=latitude,
            longitude=longitude,
            address=address
        )

        # Function to find nearest police station
        def find_nearest_police_station(user_lat, user_lon):
            user_location = (user_lat, user_lon)
            min_distance = float("inf")
            closest_station = None

            for station in PoliceStation.objects.all():
                if station.latitude and station.longitude:
                    station_location = (station.latitude, station.longitude)
                    dist = geopy_distance(user_location, station_location).km
                    if dist < min_distance:
                        min_distance = dist
                        closest_station = station

            return closest_station, round(min_distance, 2) if closest_station else None

        # Assignment logic based on anonymity and user rating
        assigned_station = None
        distance_km = None
        note = None

        if anonymous:
            # Anonymous reports go to operator first for verification
            note = "Anonymous report sent to operator for verification"
        else:
            # Non-anonymous reports: check user rating for auto-assignment
            if user.rating >= 0:  # Trusted users get direct assignment
                assigned_station, distance_km = find_nearest_police_station(latitude, longitude)
                if not assigned_station:
                    note = "No nearby police station found. Report sent to operator for manual assignment."
            else:
                # Low-rated users go to operator for verification
                note = "Report sent to operator for verification due to low user rating"

        # Create police report
        police_report = PoliceReport.objects.create(
            description=description,
            location=location,
            submitted_by=None if anonymous else user,
            assigned_station=assigned_station,
            anonymous=anonymous,
            media_file=media_file,
            status="pending"
        )

        # Save to Firebase for real-time updates
        try:


            doc_ref = db.collection('police_reports').document(str(police_report.id))
            doc_ref.set({
                'report_id': police_report.id,
                'description': description,
                'latitude': latitude,
                'longitude': longitude,
                'address': address,
                'anonymous': anonymous,
                'user_id': None if anonymous else user.id,
                'assigned_station': assigned_station.name if assigned_station else None,
                'assigned_station_id': assigned_station.station_id,
                'status': 'pending',
                'timestamp': firestore.SERVER_TIMESTAMP,
                'media_attached': media_file is not None,
                'distance_km': distance_km,
                'user_rating': user.rating if not anonymous else None
            })
        except Exception as firebase_error:
            print(f"Firebase error: {firebase_error}")
            # Continue even if Firebase fails

        return JsonResponse({
            'success': True,
            'message': 'Police report submitted successfully',
            'report_id': police_report.id,
            'anonymous': anonymous,
            'media_attached': media_file is not None,
            'assigned_station': assigned_station.name if assigned_station else None,
            'distance_km': distance_km,
            'note': note
        })

    except ValueError as e:
        return JsonResponse({'error': 'Invalid data format'}, status=400)
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def update_operator_status(request):
    if request.method != "POST":
        return JsonResponse({"error": "Only POST requests are allowed."}, status=405)

    try:
        data = json.loads(request.body)
        report_id = data.get('report_id')
        report_type = data.get('report_type')
        operator_status = data.get('operator_status')
        assigned_operator_id = data.get('assigned_operator_id')  # Updated parameter name

        if not all([report_id, report_type, operator_status]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        # Get the appropriate report model
        if report_type == 'fire':
            model_class = FireReport
            collection_name = 'fire_reports'
        elif report_type == 'medical':
            model_class = MedicalReport
            collection_name = 'medical_reports'
        elif report_type == 'police':
            model_class = PoliceReport
            collection_name = 'police_reports'
        else:
            return JsonResponse({"error": "Invalid report type"}, status=400)

        # Update Django model
        try:
            report = model_class.objects.get(id=report_id)
            report.operator_status = operator_status
            
            if operator_status == 'assigned' and assigned_operator_id:
                report.assigned_operator_id = assigned_operator_id
            
            report.save()
        except model_class.DoesNotExist:
            return JsonResponse({"error": "Report not found"}, status=404)

        # Update Firebase document
        try:
            doc_ref = db.collection(collection_name).document(str(report_id))
            update_data = {
                'operator_status': operator_status
            }
            
            if operator_status == 'assigned' and assigned_operator_id:
                update_data['assigned_operator_id'] = assigned_operator_id
            
            doc_ref.update(update_data)
        except Exception as e:
            print(f"Firebase update error: {e}")
            # Continue even if Firebase update fails

        return JsonResponse({
            'success': True,
            'message': 'Operator status updated successfully'
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def create_police_report(request):
    """Create a police report with optional media attachment"""
    if request.method != "POST":
        return JsonResponse({"error": "Only POST requests are allowed."}, status=405)

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Token "):
        return JsonResponse({"error": "Missing or invalid token format"}, status=401)

    token_key = auth_header.replace("Token ", "")

    try:
        user_token = AppUserToken.objects.get(key=token_key)
        user = user_token.user
    except AppUserToken.DoesNotExist:
        return JsonResponse({"error": "Invalid token"}, status=401)

    # Extract and validate input
    try:
        latitude = float(request.POST.get("latitude"))
        longitude = float(request.POST.get("longitude"))
        address = request.POST.get("address")
        description = request.POST.get("description")
        anonymous = request.POST.get("anonymous", "false").lower() == "true"
        
        # Optional media file
        media_file = request.FILES.get("media")

        if not all([latitude, longitude, address, description]):
            return JsonResponse(
                {"error": "All fields (latitude, longitude, address, description) are required."},
                status=400
            )

        # Create location
        location = Location.objects.create(
            latitude=latitude,
            longitude=longitude,
            address=address
        )

        # Function to find nearest police station
        def find_nearest_police_station(user_lat, user_lon):
            user_location = (user_lat, user_lon)
            min_distance = float("inf")
            closest_station = None

            for station in PoliceStation.objects.all():
                if station.latitude and station.longitude:
                    station_location = (station.latitude, station.longitude)
                    dist = geopy_distance(user_location, station_location).km
                    if dist < min_distance:
                        min_distance = dist
                        closest_station = station

            return closest_station, round(min_distance, 2) if closest_station else None

        # Assignment logic based on anonymity and user rating
        assigned_station = None
        distance_km = None
        note = None

        if anonymous:
            # Anonymous reports go to operator first for verification
            note = "Anonymous report sent to operator for verification"
        else:
            # Non-anonymous reports: check user rating for auto-assignment
            if user.rating >= 0:  # Trusted users get direct assignment
                assigned_station, distance_km = find_nearest_police_station(latitude, longitude)
                if not assigned_station:
                    note = "No nearby police station found. Report sent to operator for manual assignment."
            else:
                # Low-rated users go to operator for verification
                note = "Report sent to operator for verification due to low user rating"

        # Create police report
        police_report = PoliceReport.objects.create(
            description=description,
            location=location,
            submitted_by=None if anonymous else user,
            assigned_station=assigned_station,
            anonymous=anonymous,
            media_file=media_file,
            status="pending"
        )

        # Save to Firestore using sync function
        try:
            create_report_in_firestore(police_report, 'police')
        except Exception as e:
            print(f"Firestore sync failed: {e}")

        return JsonResponse({
            'success': True,
            'message': 'Police report submitted successfully',
            'report_id': police_report.id,
            'anonymous': anonymous,
            'media_attached': media_file is not None,
            'assigned_station': assigned_station.name if assigned_station else None,
            'distance_km': distance_km,
            'note': note
        })

    except ValueError as e:
        return JsonResponse({'error': 'Invalid data format'}, status=400)
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)

