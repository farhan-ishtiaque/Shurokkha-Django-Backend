from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from .models import PoliceStation
from .models import PoliceOfficer  # Ensure this model exists
from emergencyReport.models import PoliceReport
from django.forms.models import model_to_dict
from eunit.models import eunitDriver
@csrf_exempt
@require_http_methods(["POST"])
def register_officer(request):
    """API endpoint to register a new police officer for this station"""
    station_id = request.session.get('station_id')
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Unauthorized. Please log in again.'}, status=401)
    try:
        station = PoliceStation.objects.get(station_id=station_id)
        data = request.POST

        # Validate required fields
        required_fields = ['unit_id', 'first_name', 'last_name', 'username', 'password', 
                         'phone_number', 'nid_number', 'dob', 'license_number', 
                         'license_validity', 'address']
        for field in required_fields:
            if not data.get(field):
                return JsonResponse({
                    'success': False, 
                    'error': f'Missing required field: {field}'
                }, status=400)

        # Create the officer in a transaction
        try:
            from django.db import transaction
            with transaction.atomic():
                # Create police officer
                officer = PoliceOfficer.objects.create(
                    station=station,
                    unit_id=data.get('unit_id'),
                    first_name=data.get('first_name'),
                    last_name=data.get('last_name'),
                    username=data.get('username'),
                    password=data.get('password'),
                    phone_number=data.get('phone_number'),
                    nid_number=data.get('nid_number'),
                    dob=data.get('dob'),
                    license_number=data.get('license_number'),
                    license_validity=data.get('license_validity'),
                    address=data.get('address'),
                    is_available=True
                )

                # Create eunit driver
                eunit_driver = eunitDriver.objects.create(
                    first_name=officer.first_name,
                    last_name=officer.last_name,
                    username=officer.username,
                    password=officer.password,
                    unit_id=officer.unit_id,
                    address=officer.address,
                    latitude=station.latitude,
                    longitude=station.longitude,
                    is_available=True,
                    nid_number=officer.nid_number,
                    phone_number=officer.phone_number,
                    license_number=officer.license_number,
                    license_validity=officer.license_validity,
                    dob=officer.dob,
                    police=station
                )

                print(f"✅ Created officer {officer.first_name} {officer.last_name} with ID {officer.id}")
                print(f"✅ Created eunit driver with ID {eunit_driver.id}")

                return JsonResponse({
                    'success': True, 
                    'officer': model_to_dict(officer),
                    'message': 'Officer registered successfully!'
                })

        except Exception as e:
            print(f"❌ Error in transaction: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'Database error: {str(e)}'
            }, status=500)
            
    except PoliceStation.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Police station not found'
        }, status=404)
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)
     
@csrf_exempt
@require_http_methods(["GET"])
def get_available_officers(request):
    station_id = request.session.get('station_id')
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Unauthorized. Please log in again.'}, status=401)

    try:
        station = PoliceStation.objects.get(station_id=station_id)
        officers = PoliceOfficer.objects.filter(station=station, is_available=True)

        data = []
        for o in officers:
            data.append({
                'id': o.id,
                'unit_id': o.unit_id,
                'first_name': o.first_name,
                'last_name': o.last_name,
                'username': o.username,
                'phone_number': o.phone_number,
                'nid_number': o.nid_number,
                'dob': str(o.dob),
                'license_number': o.license_number,
                'license_validity': str(o.license_validity) if o.license_validity else '',
                'address': o.address,
                'is_available': o.is_available,
            })

        return JsonResponse({'success': True, 'officers': data})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
from emergencyReport.models import PoliceReport
from police.models import PoliceOfficer, PoliceStation
from firebase_admin import firestore

@csrf_exempt
@require_http_methods(["POST"])
def assign_officer(request):
    station_id = request.session.get('station_id')
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Unauthorized. Please log in again.'}, status=401)

    try:
        report_id = request.POST.get('report_id')
        officer_id = request.POST.get('officer_id')

        if not report_id or not officer_id:
            return JsonResponse({'success': False, 'error': 'Missing report or officer ID'}, status=400)

        report = PoliceReport.objects.get(id=report_id)
        officer = PoliceOfficer.objects.get(id=officer_id, station__station_id=station_id)

        # Get corresponding eunitDriver
        linked_driver = eunitDriver.objects.get(username=officer.username)

        # ✅ Assign officer's corresponding eunitDriver
        report.assigned_driver = linked_driver
        report.status = 'accepted'
        report.save()

        # Mark officer as unavailable
        officer.is_available = False
        officer.save()

        # Firestore update
        try:
            db = firestore.client()
            doc_ref = db.collection('police_reports').document(str(report.id))
            doc_ref.update({
                'assigned_officer_id': officer.id,
                'assigned_officer_name': f"{officer.first_name} {officer.last_name}",
                'status': 'accepted',
                'updated_at': firestore.SERVER_TIMESTAMP
            })
        except Exception as fe:
            print("❌ Firestore update failed:", fe)

        return JsonResponse({'success': True, 'officer_name': f"{officer.first_name} {officer.last_name}"})

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

from django.shortcuts import render, redirect
from .models import PoliceStation
from django.contrib import messages
from police.forms import PoliceStationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password

def police_change_password(request):
    station_id = request.session.get('station_id')
    if not station_id:
        return redirect('police:police_login')

    station = PoliceStation.objects.get(station_id=station_id)

    if request.method == 'POST':
        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if station.password != current_password:
            messages.error(request, "Current password is incorrect.")
        elif new_password != confirm_password:
            messages.error(request, "New passwords do not match.")
        else:
            station.password = new_password
            station.save()
            messages.success(request, "Password updated successfully.")
            return redirect('police:police_dashboard')

    return render(request, 'police/change_password.html', {'station': station})
def police_login_view(request):
    if request.method == 'POST':
        station_id = request.POST.get('station_id')
        password = request.POST.get('password')

        try:
            station = PoliceStation.objects.get(station_id=station_id)
            if station.password == password:
                request.session['station_id'] = station.station_id
                request.session['station_name'] = station.name
                return redirect('police:police_dashboard')
            else:
                messages.error(request, "Incorrect password.")
        except PoliceStation.DoesNotExist:
            messages.error(request, "Station ID not found.")

    return render(request, 'police/login.html')

from django.shortcuts import render, redirect
from police.models import PoliceStation
from firebase_admin import firestore
from SHUROKKHA.firebase_config import db  # Make sure this is your Firestore DB instance
from django.shortcuts import render, redirect, get_object_or_404
from police.models import PoliceStation, PoliceOfficer
from emergencyReport.models import PoliceReport
from app_auth.models import AppUser  # assuming it's used for submitted_by
from django.contrib import messages

from django.shortcuts import render, redirect, get_object_or_404
from .models import PoliceStation
from emergencyReport.models import PoliceReport  # make sure PoliceReport is imported

def police_dashboard(request):
    station_id = request.session.get("station_id")
    if not station_id:
        return redirect("police:police_login")

    try:
        station = PoliceStation.objects.get(station_id=station_id)
    except PoliceStation.DoesNotExist:
        return redirect("police:police_login")

    # Get reports assigned to this station (assuming you have a PoliceReport model)
    reports = PoliceReport.objects.filter(assigned_station=station).select_related("location", "submitted_by")

    print(f"🚨 Dashboard loaded for police station {station_id} ({station.name})")
    print(f"📦 Found {reports.count()} reports")

    return render(
        request,
        "police/dashboard.html",
        {
            "station": station,
            "station_id": station.station_id,
            "station_name": station.name,
            "police_lat": station.latitude or 0.0,
            "police_lng": station.longitude or 0.0,
        },
    )


from django.shortcuts import render, get_object_or_404
from app_auth.models import AppUser

def police_view_user_info(request, user_id):
    user = get_object_or_404(AppUser, id=user_id)
    return render(request, "police/user_info.html", {"user": user})
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from emergencyReport.models import PoliceReport
from firebase_admin import firestore
import traceback
@csrf_exempt
def update_police_status(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})

    report_id = request.POST.get('report_id')
    new_status = request.POST.get('status')

    try:
        report = PoliceReport.objects.get(id=report_id)
    except PoliceReport.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Report not found'})

    # Update status in MySQL
    report.status = new_status
    report.save()

    # Update rating (only for non-anonymous reports)
    if report.submitted_by:
        user = report.submitted_by
        if new_status == 'completed':
            user.rating += 1
        elif new_status == 'fraud':
            user.rating -= 1
        user.save()

    # If status is completed, set assigned driver as available in both MySQL and Firestore
    if new_status == 'completed' and report.assigned_driver:
        # MySQL: Set driver available
        driver = report.assigned_driver
        driver.is_available = True
        driver.save()

        # Firestore: Set driver available
        try:
            db = firestore.client()
            driver_doc_ref = db.collection('eunit_drivers').document(str(driver.id))
            driver_doc_ref.update({'is_available': True})
            print(f" Firestore: Driver {driver.id} marked as available")
        except Exception as fe:
            print(f" Firestore driver update error: {fe}")

    # Update Firestore police_reports
    try:
        db = firestore.client()
        doc_ref = db.collection('police_reports').document(str(report.id))
        user_rating = None
        if report.submitted_by:
            user_rating = report.submitted_by.rating
        doc_ref.update({
            'status': new_status,
            'updated_at': firestore.SERVER_TIMESTAMP,
            'anonymous': report.anonymous,
            'user_rating': user_rating,
            'assigned_station_id': str(report.assigned_station.station_id) if report.assigned_station else None
        })
        print(f" Firestore updated for police report {report.id}")
    except Exception as e:
        import traceback
        print(f"Firestore update error:", traceback.format_exc())

    return JsonResponse({'success': True})
from django.shortcuts import render, get_object_or_404
from app_auth.models import AppUser
from django.http import JsonResponse

def police_user_info_api(request, user_id):
    try:
        user = get_object_or_404(AppUser, id=user_id)
        user_data = {
            "success": True,
            "user": {
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username,
                "email": user.email,
                "phone_number": user.phone_number,
                "date_of_birth": user.date_of_birth,
                "nid_number": user.nid_number,
                "address": user.address,
                "emergency_contact1": user.emergency_contact1,
                "emergency_contact2": user.emergency_contact2,
                "emergency_contact3": user.emergency_contact3,
                "blood_group": user.blood_group,
                "health_conditions": user.health_conditions,
                "allergies": user.allergies,
                "rating": user.rating,
            }
        }
        return JsonResponse(user_data)
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)