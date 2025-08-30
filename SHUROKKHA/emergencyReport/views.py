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
from .escalation_service import handle_medical_report_by_category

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

        # Create the medical report
        report = MedicalReport.objects.create(
            description=description,
            submitted_by=user,
            location=location,
            status='pending',  # Will be updated by escalation service if ordinary
            operator_status='registered',
            category=category,
            ai_advice=advice
        )

        # Handle report based on category using escalation service FIRST
        escalation_result = handle_medical_report_by_category(report)
        
        # Refresh report from database to get updated status
        report.refresh_from_db()

        # Create base Firestore document with correct status
        firebase_data = {
            "description": description,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "status": report.status,  # Now has correct status from escalation service
            "user_id": user.id,
            "category": report.category,
            "ai_advice": report.ai_advice,
            "operator_status": report.operator_status,
            "report_id": report.id,
            "assigned_hospital_id": None,  # Consistent field naming
            "assigned_hospital_name": None,
            "assigned_driver_id": None,   # Consistent field naming
            "assigned_driver_name": None,
            "assigned_driver_unit_id": None,
            "nearby_hospital_ids": [],
            "auto_completed": category == "ordinary",
            "sent_to_operator": False,
            "escalation_scheduled": False,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        db.collection("medical_reports").document(str(report.id)).set(firebase_data)
        
        # Prepare response based on category
        user_location = (latitude, longitude)
        radius_km = 5.0
        nearby_hospitals = []
        nearby_hospital_ids = []

        # Handle hospital notifications based on category
        if category == "moderate":
            # Find nearby hospitals for moderate cases
            for hospital in Hospital.objects.select_related('location').all():
                if hospital.location:
                    hospital_location = (hospital.location.latitude, hospital.location.longitude)
                    dist = geopy_distance(user_location, hospital_location).km
                    if dist <= radius_km:
                        nearby_hospitals.append(hospital)
                        nearby_hospital_ids.append(hospital.hospital_id)
                        print(f"🏥 Nearby Hospital: {hospital.name} at {dist:.2f}km")
                        # Send to hospital inbox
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

        elif category == "serious":
            # For serious cases, send to ALL hospitals (not just nearby)
            for hospital in Hospital.objects.select_related('location').all():
                nearby_hospitals.append(hospital)
                nearby_hospital_ids.append(hospital.hospital_id)
                print(f"🏥 Serious case - notifying hospital: {hospital.name}")
                # Send to hospital inbox with urgent flag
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
                    "hospital_id": hospital.hospital_id,
                    "urgent": True,  # Flag for serious cases
                    "assigned_hospital_id": None,
                    "assigned_hospital_name": None,
                    "assigned_driver_id": None,
                    "assigned_driver_name": None,
                    "updated_at": firestore.SERVER_TIMESTAMP
                })

        # Update Firestore document with hospital IDs and escalation flags
        firestore_updates = {}
        if nearby_hospital_ids:
            firestore_updates["nearby_hospital_ids"] = nearby_hospital_ids
        
        if category == "serious":
            firestore_updates["sent_to_operator"] = True
            firestore_updates["urgent"] = True
        elif category == "moderate":
            firestore_updates["escalation_scheduled"] = True
        
        if firestore_updates:
            db.collection("medical_reports").document(str(report.id)).update(firestore_updates)

        # Remove duplicate sync call - we already created the document above

        # Prepare response based on category
        response_data = {
            'message': 'Medical report submitted successfully',
            'report_id': report.id,
            'category': category,
            'ai_advice': advice,
            'status': report.status,
            'escalation_info': escalation_result
        }

        if category == 'ordinary':
            response_data.update({
                'auto_completed': True,
                'final_status': 'completed',
                'action_required': False,
                'advice_message': 'Self-care sufficient. No further action needed.'
            })
        elif category == 'moderate':
            response_data.update({
                'hospitals_notified': [h.name for h in nearby_hospitals],
                'hospitals_count': len(nearby_hospitals),
                'escalation_scheduled': True,
                'escalation_time_minutes': 10,
                'action_required': True,
                'advice_message': 'Medical attention recommended. Hospitals have been notified.'
            })
        elif category == 'serious':
            response_data.update({
                'hospitals_notified': [h.name for h in nearby_hospitals],
                'hospitals_count': len(nearby_hospitals),
                'operator_notified': True,
                'escalation_level': 'immediate',
                'action_required': True,
                'advice_message': 'URGENT: Seek immediate medical attention. Emergency services activated.'
            })

        print(f"✅ Medical report {report.id} processed (category: {category}, action: {escalation_result.get('action')})")
        return JsonResponse(response_data)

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
                'report_id': str(police_report.id),
                'description': description,
                'latitude': float(latitude),
                'longitude': float(longitude),
                'address': address,
                'anonymous': bool(anonymous),
                'user_id': None if anonymous else user.id,
                'assigned_station': assigned_station.name if assigned_station else None,
                'assigned_station_id': assigned_station.station_id if assigned_station else None,
                'operator_status': 'registered',
                'status': 'pending',
                'timestamp': firestore.SERVER_TIMESTAMP,
                'media_attached': bool(media_file is not None),
                'distance_km': float(distance_km) if distance_km is not None else None,
                'user_rating': float(user.rating) if not anonymous else None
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
def get_report_status(request, report_id):
    """Get status of a specific medical report"""
    if request.method != 'GET':
        return JsonResponse({'error': 'Only GET requests are allowed.'}, status=405)
    
    try:
        report = MedicalReport.objects.get(id=report_id)
        return JsonResponse({
            'report_id': report.id,
            'status': report.status,
            'category': report.category,
            'ai_advice': report.ai_advice,
            'assigned_driver_id': report.assigned_driver.id if report.assigned_driver else None,
            'assigned_hospital': report.assigned_hospital.name if report.assigned_hospital else None,
            'operator_status': report.operator_status,
            'timestamp': report.timestamp.isoformat(),
            'description': report.description,
            'address': report.location.address if report.location else '',
            'latitude': report.location.latitude if report.location else None,
            'longitude': report.location.longitude if report.location else None,
        })
    except MedicalReport.DoesNotExist:
        return JsonResponse({'error': 'Medical report not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt  
def get_user_reports(request):
    """Get all medical reports for the authenticated user"""
    if request.method != 'GET':
        return JsonResponse({'error': 'Only GET requests are allowed.'}, status=405)
    
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        return JsonResponse({'error': 'Missing or invalid token format'}, status=401)
    
    token_key = auth_header.replace('Token ', '').strip()
    
    try:
        user_token = AppUserToken.objects.get(key=token_key)
        user = user_token.user
        
        reports = MedicalReport.objects.filter(submitted_by=user).order_by('-timestamp')
        
        report_list = []
        for report in reports:
            report_list.append({
                'report_id': report.id,
                'description': report.description,
                'status': report.status,
                'category': report.category,
                'ai_advice': report.ai_advice,
                'timestamp': report.timestamp.isoformat(),
                'address': report.location.address if report.location else '',
                'latitude': report.location.latitude if report.location else None,
                'longitude': report.location.longitude if report.location else None,
                'assigned_driver_id': report.assigned_driver.id if report.assigned_driver else None,
                'assigned_hospital': report.assigned_hospital.name if report.assigned_hospital else None,
                'operator_status': report.operator_status,
            })
        
        return JsonResponse({'reports': report_list})
    except AppUserToken.DoesNotExist:
        return JsonResponse({'error': 'Invalid token'}, status=401)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def update_report_status(request, report_id):
    """Update status of a specific medical report"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST requests are allowed.'}, status=405)
    
    try:
        data = json.loads(request.body)
        new_status = data.get('status')
        
        if not new_status:
            return JsonResponse({'error': 'Status field is required'}, status=400)
        
        if new_status not in ['pending', 'accepted', 'completed']:
            return JsonResponse({'error': 'Invalid status value'}, status=400)
        
        report = MedicalReport.objects.get(id=report_id)
        report.status = new_status
        report.save()
        
        # Update Firestore
        try:
            db.collection('medical_reports').document(str(report_id)).update({
                'status': new_status,
                'updated_at': firestore.SERVER_TIMESTAMP
            })
        except Exception as e:
            print(f"Firestore update failed: {e}")
        
        return JsonResponse({
            'success': True, 
            'message': f'Report status updated to {new_status}',
            'report_id': report.id,
            'new_status': new_status
        })
    except MedicalReport.DoesNotExist:
        return JsonResponse({'error': 'Medical report not found'}, status=404)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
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
                update_data['assigned_at'] = firestore.SERVER_TIMESTAMP
            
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
def backfill_hospital_names(request):
    """
    Backfill missing hospital names in Firestore documents
    This endpoint updates all medical_reports and hospital_inbox documents 
    that have hospital_id but missing hospital_name
    """
    if request.method != "POST":
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    try:
        from medical.models import Hospital
        updated_reports = 0
        updated_inbox = 0
        errors = []

        # Get all hospitals for lookup
        hospitals = {h.hospital_id: h.name for h in Hospital.objects.all()}
        
        # Update medical_reports collection
        try:
            reports = db.collection('medical_reports').where('assigned_hospital_id', '!=', None).stream()
            
            for doc in reports:
                data = doc.to_dict()
                hospital_id = data.get('assigned_hospital_id')
                hospital_name = data.get('assigned_hospital_name')
                
                if hospital_id and not hospital_name and hospital_id in hospitals:
                    db.collection('medical_reports').document(doc.id).update({
                        'assigned_hospital_name': hospitals[hospital_id]
                    })
                    updated_reports += 1
                    
        except Exception as e:
            errors.append(f"Error updating medical_reports: {str(e)}")

        # Update hospital_inbox collection
        try:
            inbox_docs = db.collection('hospital_inbox').where('hospital_id', '!=', None).stream()
            
            for doc in inbox_docs:
                data = doc.to_dict()
                hospital_id = data.get('hospital_id')
                hospital_name = data.get('hospital_name')
                
                if hospital_id and not hospital_name and hospital_id in hospitals:
                    db.collection('hospital_inbox').document(doc.id).update({
                        'hospital_name': hospitals[hospital_id]
                    })
                    updated_inbox += 1
                    
        except Exception as e:
            errors.append(f"Error updating hospital_inbox: {str(e)}")

        result = {
            'success': True,
            'updated_reports': updated_reports,
            'updated_inbox': updated_inbox,
            'total_hospitals': len(hospitals),
            'errors': errors
        }
        
        print(f"✅ Backfill completed: {updated_reports} reports, {updated_inbox} inbox docs updated")
        return JsonResponse(result)

    except Exception as e:
        print(f"❌ Backfill failed: {str(e)}")
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)

