from django.shortcuts import render, redirect
from .models import FireStation
from eunit.models import eunitDriver
from eunit.firestore_sync import sync_driver_assignment_to_firestore, sync_driver_location_to_firestore
from django.contrib import messages
from .forms import FireStationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.shortcuts import get_object_or_404
from firebase_admin import firestore
from SHUROKKHA.firebase_config import db
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
from datetime import datetime

from app_auth.models import AppUser



def fire_login_view(request):
    if request.method == "POST":
        station_id = request.POST.get("station_id")
        password = request.POST.get("password")

        try:
            station = FireStation.objects.get(station_id=station_id)
            if station.password == password:
                request.session["fire_station_id"] = station.station_id
                request.session["fire_station_name"] = station.name
                return redirect("fire:fire_dashboard")
            else:
                messages.error(request, "Incorrect password.")
        except FireStation.DoesNotExist:
            messages.error(request, "Station ID not found.")

    return render(request, "fire/login.html")

def firestation_dashboard(request):
    station_id = request.session.get("fire_station_id")
    if not station_id:
        return redirect("fire:fire_login")

    station = FireStation.objects.select_related("location").get(station_id=station_id)

    # Get reports assigned to this station
    reports = FireReport.objects.filter(assigned_station=station).select_related(
        "location", "submitted_by"
    )
    
    print(f"🏠 Dashboard loaded for station {station_id} ({station.name})")
    print(f"📊 Found {reports.count()} reports for this station")

    # Extract lat/lng if location exists
    fire_lat = station.location.latitude if station.location else 0.0
    fire_lng = station.location.longitude if station.location else 0.0

    return render(
        request,
        "fire/dashboard.html",
        {
            "fire_lat": fire_lat,
            "fire_lng": fire_lng,
            "station_id": station.station_id,
            "station_name": station.name,
            "station_id": station_id,
        },
    )


def view_user_info(request, user_id):
    user = get_object_or_404(AppUser, id=user_id)
    return render(request, "fire/user_info.html", {"user": user})


@login_required
def delete_fire_station(request, station_id):
    if request.user.role != "admin":
        return redirect("redirect_user")
    if request.method == "POST":
        station = get_object_or_404(FireStation, station_id=station_id)
        station.delete()
    return redirect("fire_station_list")
@csrf_exempt
def update_status(request):
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        new_status = request.POST.get('status')

        try:
            report = FireReport.objects.get(id=report_id)
        except FireReport.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Report not found'})


        # Update MySQL
        report.status = new_status
        report.save()

        # Update user rating
        if report.submitted_by:
            user = report.submitted_by
            if new_status == 'completed':
                user.rating += 1
            elif new_status == 'fraud':
                user.rating -= 1
            user.save()

        # Update Firebase
        try:
            from firebase_admin import firestore, credentials, initialize_app
            if not firestore.client:
                cred = credentials.Certificate(r"C:\Users\chowd\SHUROKKHA\SHUROKKHA\shurokkha-d4430-firebase-adminsdk-fbsvc-e310e76343.json")
                initialize_app(cred)

            db = firestore.client()
            doc_ref = db.collection('fire_reports').document(str(report.id))
            update_data = {
                'status': new_status,
                'updated_at': firestore.SERVER_TIMESTAMP
            }
            # If accepted, set assigned_station_id
            if new_status == 'accepted' and report.assigned_station:
                update_data['assigned_station_id'] = report.assigned_station.station_id
            doc_ref.set(update_data, merge=True)
            print(f"✅ Firestore updated for report {report.id}")
        except Exception as e:
            print(f"❌ Firestore update error: {e}")

        return JsonResponse({'success': True})


    return JsonResponse({'success': False, 'error': 'Invalid request method'})

def fire_change_password(request):
    station_id = request.session.get("fire_station_id")
    if not station_id:
        return redirect("fire:fire_login")

    station = FireStation.objects.get(station_id=station_id)

    if request.method == "POST":
        current_password = request.POST.get("current_password")
        new_password = request.POST.get("new_password")
        confirm_password = request.POST.get("confirm_password")

        if station.password != current_password:
            messages.error(request, "Current password is incorrect.")
        elif new_password != confirm_password:
            messages.error(request, "New passwords do not match.")
        else:
            station.password = new_password
            station.save()
            messages.success(request, "Password updated successfully.")
            return redirect("fire:fire_dashboard")

    return render(request, "fire/change_password.html", {"station": station})


def fire_logout_view(request):
    request.session.flush()  # Clears all session data
    return redirect("fire:fire_login")


from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from emergencyReport.models import FireReport
import json

@csrf_exempt
def get_latest_reports_api(request):
    """API endpoint to get latest fire reports for real-time updates"""
    station_id = request.session.get("fire_station_id")
    
    print(f"🔍 API called - Station ID from session: {station_id}")
    print(f"🔍 Session data: {dict(request.session)}")
    
    if not station_id:
        print("❌ No station ID in session")
        return JsonResponse({"error": "Not authenticated", "session_data": dict(request.session)}, status=401)
    
    try:
        station = FireStation.objects.get(station_id=station_id)
        print(f"✅ Found station: {station.name}")
        
        all_reports = FireReport.objects.filter(assigned_station=station)
        print(f"📊 Total reports for station: {all_reports.count()}")
        
        reports = all_reports.exclude(
            status__in=['completed', 'fraud']
        ).select_related('location', 'submitted_by').order_by('-timestamp')
        
        print(f"📊 Active reports (excluding completed/fraud): {reports.count()}")
        
        reports_data = []
        for report in reports:
            print(f"  📄 Report {report.id}: {report.description[:50]}... Status: {report.status}")
            reports_data.append({
                'id': report.id,
                'description': report.description,
                'address': report.location.address if report.location else 'Unknown',
                'latitude': report.location.latitude if report.location else 0,
                'longitude': report.location.longitude if report.location else 0,
                'status': report.status,
                'submitted_by_id': report.submitted_by.id if report.submitted_by else None,
                'submitted_by_name': report.submitted_by.name if report.submitted_by else 'Unknown',
                'submitted_at': report.timestamp.isoformat() if report.timestamp else None,
                'source': 'django'
            })
        
        response_data = {
            'success': True,
            'reports': reports_data,
            'count': len(reports_data),
            'station_id': station_id,
            'station_name': station.name,
            'debug_info': {
                'total_reports_in_db': FireReport.objects.count(),
                'reports_for_station': FireReport.objects.filter(assigned_station=station).count(),
                'excluded_statuses': ['completed', 'fraud']
            }
        }
        
        print(f"📤 Returning response with {len(reports_data)} reports")
        return JsonResponse(response_data)
        
    except FireStation.DoesNotExist:
        return JsonResponse({
            "error": "Station not found", 
            "station_id": station_id,
            "available_stations": list(FireStation.objects.values_list('station_id', 'name'))
        }, status=404)
    except Exception as e:
        return JsonResponse({"error": str(e), "station_id": station_id}, status=500)


@csrf_exempt
def get_user_info_api(request, user_id):
    """API endpoint to get user information for fire station dashboard"""
    station_id = request.session.get("fire_station_id")
    
    if not station_id:
        return JsonResponse({"error": "Not authenticated"}, status=401)
    
    try:
        user = AppUser.objects.get(id=user_id)
        
        user_data = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
            'date_of_birth': user.date_of_birth.isoformat() if user.date_of_birth else None,
            'nid_number': user.nid_number,
            'address': user.address,
            'phone_number': user.phone_number,
            'emergency_contact1': user.emergency_contact1,
            'emergency_contact2': user.emergency_contact2,
            'emergency_contact3': user.emergency_contact3,
            'blood_group': user.blood_group,
            'health_conditions': user.health_conditions,
            'allergies': user.allergies,
            'rating': user.rating,
            'nid_front_image': user.nid_front_image.url if user.nid_front_image else None,
            'selfie_image': user.selfie_image.url if user.selfie_image else None,
        }
        
        return JsonResponse({
            'success': True,
            'user': user_data
        })
        
    except AppUser.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'User not found'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


def manage_firemen(request):
    """View for managing firemen - list, add, edit, delete"""
    station_id = request.session.get("fire_station_id")
    
    # Redirect to login if not logged in
    if not station_id:
        return redirect("fire:fire_login")
    
    try:
        fire_station = FireStation.objects.get(station_id=station_id)
        # Get all eunitDrivers assigned to this fire station
        firemen = eunitDriver.objects.filter(fire=fire_station).order_by('first_name', 'last_name')
        
        # Define rank choices for firemen
        RANK_CHOICES = [
            ('FIREFIGHTER', 'Firefighter'),
            ('DRIVER', 'Driver'), 
            ('LIEUTENANT', 'Lieutenant'),
            ('CAPTAIN', 'Captain'),
            ('CHIEF', 'Chief'),
        ]
        
        context = {
            'fire_station': fire_station,
            'firemen': firemen,
            'ranks': RANK_CHOICES,
        }
        return render(request, 'fire/manage_firemen.html', context)
        
    except FireStation.DoesNotExist:
        messages.error(request, "Fire station not found.")
        return redirect("fire:fire_login")


@csrf_exempt
@require_http_methods(["POST"])
def add_fireman(request):
    """API endpoint to add a new fireman"""
    station_id = request.session.get("fire_station_id")
    
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Not authenticated'}, status=401)
    
    try:
        fire_station = FireStation.objects.get(station_id=station_id)
        data = json.loads(request.body)
        
        # Generate unique unit_id for the fireman
        unit_id = int(f"{station_id}{eunitDriver.objects.filter(fire=fire_station).count() + 1:03d}")
        
        # Create eunitDriver for fireman
        fireman = eunitDriver.objects.create(
            first_name=data['first_name'],
            last_name=data['last_name'],
            username=data.get('username', f"{data['first_name'].lower()}.{data['last_name'].lower()}"),
            password=data.get('password', 'fire123'),  # Default password
            fire=fire_station,
            unit_id=unit_id,
            address=data.get('address', ''),
            nid_number=data['nid_number'],
            phone_number=data['phone_number'],
            license_number=data.get('license_number', ''),
            license_validity=datetime.strptime(data.get('license_validity', '2025-12-31'), '%Y-%m-%d').date(),
            dob=datetime.strptime(data['date_of_birth'], '%Y-%m-%d').date(),
        )
        
        return JsonResponse({
            'success': True,
            'fireman': {
                'id': fireman.id,
                'unit_id': fireman.unit_id,
                'first_name': fireman.first_name,
                'last_name': fireman.last_name,
                'username': fireman.username,
                'phone_number': fireman.phone_number,
                'nid_number': fireman.nid_number,
                'address': fireman.address,
                'is_available': fireman.is_available,
                'dob': fireman.dob.isoformat()
            }
        })
        
    except FireStation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Fire station not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
def update_fireman(request, fireman_id):
    """API endpoint to update a fireman"""
    station_id = request.session.get("fire_station_id")
    
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Not authenticated'}, status=401)
    
    try:
        fire_station = FireStation.objects.get(station_id=station_id)
        fireman = eunitDriver.objects.get(id=fireman_id, fire=fire_station)
        data = json.loads(request.body)
        
        # Update fireman fields
        fireman.first_name = data.get('first_name', fireman.first_name)
        fireman.last_name = data.get('last_name', fireman.last_name)
        fireman.username = data.get('username', fireman.username)
        fireman.phone_number = data.get('phone_number', fireman.phone_number)
        fireman.nid_number = data.get('nid_number', fireman.nid_number)
        fireman.address = data.get('address', fireman.address)
        fireman.is_available = data.get('is_available', fireman.is_available)
        fireman.license_number = data.get('license_number', fireman.license_number)
        
        if 'date_of_birth' in data:
            fireman.dob = datetime.strptime(data['date_of_birth'], '%Y-%m-%d').date()
        if 'license_validity' in data:
            fireman.license_validity = datetime.strptime(data['license_validity'], '%Y-%m-%d').date()
        
        fireman.save()
        
        return JsonResponse({
            'success': True,
            'fireman': {
                'id': fireman.id,
                'unit_id': fireman.unit_id,
                'first_name': fireman.first_name,
                'last_name': fireman.last_name,
                'username': fireman.username,
                'phone_number': fireman.phone_number,
                'nid_number': fireman.nid_number,
                'address': fireman.address,
                'is_available': fireman.is_available,
                'dob': fireman.dob.isoformat()
            }
        })
        
    except (FireStation.DoesNotExist, eunitDriver.DoesNotExist):
        return JsonResponse({'success': False, 'error': 'Fireman or station not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
def delete_fireman(request, fireman_id):
    """API endpoint to delete a fireman"""
    station_id = request.session.get("fire_station_id")
    
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Not authenticated'}, status=401)
    
    try:
        fire_station = FireStation.objects.get(station_id=station_id)
        fireman = eunitDriver.objects.get(id=fireman_id, fire=fire_station)
        fireman.delete()
        
        return JsonResponse({'success': True, 'message': 'Fireman deleted successfully'})
        
    except (FireStation.DoesNotExist, eunitDriver.DoesNotExist):
        return JsonResponse({'success': False, 'error': 'Fireman or station not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["GET"])
def get_available_firemen_api(request):
    """API endpoint to get available firemen for assignment"""
    station_id = request.session.get("fire_station_id")
    
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Not authenticated'}, status=401)
    
    try:
        fire_station = FireStation.objects.get(station_id=station_id)
        # Get all available firemen assigned to this fire station
        available_firemen = eunitDriver.objects.filter(
            fire=fire_station, 
            is_available=True
        ).order_by('first_name', 'last_name')
        
        firemen_data = []
        for fireman in available_firemen:
            firemen_data.append({
                'id': fireman.id,
                'unit_id': fireman.unit_id,
                'first_name': fireman.first_name,
                'last_name': fireman.last_name,
                'phone_number': fireman.phone_number,
                'is_available': fireman.is_available
            })
        
        return JsonResponse({
            'success': True,
            'firemen': firemen_data,
            'count': len(firemen_data)
        })
        
    except FireStation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Fire station not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
def assign_fireman_to_report(request):
    """API endpoint to assign a fireman to a specific report"""
    station_id = request.session.get("fire_station_id")
    
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Not authenticated'}, status=401)
    
    try:
        data = json.loads(request.body)
        report_id = data.get('report_id')
        fireman_id = data.get('fireman_id')
        
        if not report_id or not fireman_id:
            return JsonResponse({'success': False, 'error': 'Missing report_id or fireman_id'}, status=400)
        
        fire_station = FireStation.objects.get(station_id=station_id)
        
        # Get the fireman and verify they belong to this station
        fireman = eunitDriver.objects.get(id=fireman_id, fire=fire_station)
        

        # Check if driver is available for assignment using utility function
        from eunit.utils import is_driver_available_for_assignment
        is_available, message, current_assignment = is_driver_available_for_assignment(fireman_id)
        
        if not is_available:
            return JsonResponse({'success': False, 'error': message}, status=400)

        
        # Update the fire report in Django database
        from emergencyReport.models import FireReport
        try:
            fire_report = FireReport.objects.get(id=report_id)
            fire_report.assigned_driver = fireman
            fire_report.save()
            
            # Mark fireman as busy
            fireman.is_available = False
            fireman.save()
            

            # Sync to Firestore using the correct function names
            try:
                from eunit.firestore_sync import sync_driver_assignment_to_firestore, sync_driver_location_to_firestore
                sync_driver_assignment_to_firestore(fire_report, 'fire', fireman)
                # Update driver location to show as on-duty
                sync_driver_location_to_firestore(fireman, is_available=False, on_duty=True)
            except Exception as e:
                print(f"Firestore sync failed: {e}")

        except FireReport.DoesNotExist:
            # If not found in Django, that's okay as we're mainly using Firebase
            pass
        
        return JsonResponse({
            'success': True,
            'message': 'Fireman assigned successfully',
            'fireman_name': f"{fireman.first_name} {fireman.last_name}",
            'fireman_unit_id': fireman.unit_id
        })
        
    except (FireStation.DoesNotExist, eunitDriver.DoesNotExist):
        return JsonResponse({'success': False, 'error': 'Fireman or station not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)



@csrf_exempt
@require_http_methods(["POST"])
def assign_nearest_station(request):
    """API endpoint to find and assign the nearest fire station to a report"""
    try:
        data = json.loads(request.body)
        report_id = data.get('report_id')
        latitude = float(data.get('latitude'))
        longitude = float(data.get('longitude'))
        
        if not all([report_id, latitude, longitude]):
            return JsonResponse({'success': False, 'error': 'Missing required parameters'}, status=400)
        
        # Get all fire stations
        stations = FireStation.objects.select_related('location').all()
        
        if not stations.exists():
            return JsonResponse({'success': False, 'error': 'No fire stations found'}, status=404)
        
        # Calculate distances and find nearest
        nearest_station = None
        min_distance = float('inf')
        
        for station in stations:
            if station.location and station.location.latitude and station.location.longitude:
                # Simple distance calculation (you can use a more accurate formula if needed)
                lat_diff = abs(float(station.location.latitude) - latitude)
                lng_diff = abs(float(station.location.longitude) - longitude)
                distance = (lat_diff ** 2 + lng_diff ** 2) ** 0.5  # Euclidean distance approximation
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_station = station
        
        if not nearest_station:
            return JsonResponse({'success': False, 'error': 'No nearby stations with valid coordinates'}, status=404)
        
        # Convert distance to approximate kilometers (rough estimation)
        distance_km = round(min_distance * 111.32, 2)  # 1 degree ≈ 111.32 km
        
        # Update Django database first
        try:
            from emergencyReport.models import FireReport
            # Try to find the Django FireReport by timestamp and description
            # Since we only have Firebase ID, we need to search by other fields
            fire_report = None
            try:
                # This is a fallback - ideally we'd store Django ID in Firebase
                print(f"🔍 Searching for Django FireReport for Firebase ID: {report_id}")
            except Exception as django_error:
                print(f"⚠️ Could not update Django database: {django_error}")
                # Continue with Firebase update anyway
                
        except ImportError as e:
            print(f"⚠️ Could not import FireReport model: {e}")
        
        # Update Firebase with the assigned station
        try:
            fire_reports_ref = db.collection('fire_reports').document(report_id)
            fire_reports_ref.update({
                'assigned_station_id': nearest_station.station_id,
                'assigned_station_name': nearest_station.name,
                'distance_km': distance_km,
                'operator_status': 'station_assigned',
                'station_assigned_at': firestore.SERVER_TIMESTAMP,
                'updated_at': firestore.SERVER_TIMESTAMP
            })
            
            print(f"🏢 Assigned nearest station {nearest_station.name} ({distance_km} km) to report {report_id}")
            
        except Exception as firebase_error:
            print(f"❌ Firebase update error: {firebase_error}")
            return JsonResponse({'success': False, 'error': 'Failed to update assignment'}, status=500)
        
        return JsonResponse({
            'success': True,
            'station_id': nearest_station.station_id,
            'station_name': nearest_station.name,
            'distance_km': distance_km,
            'message': f'Successfully assigned {nearest_station.name} station'
        })
        
    except ValueError as e:
        return JsonResponse({'success': False, 'error': 'Invalid latitude or longitude'}, status=400)
    except Exception as e:
        print(f"❌ Error in assign_nearest_station: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

