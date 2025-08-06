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

def police_dashboard(request):
    station_id = request.session.get('station_id')
    if not station_id:
        return redirect('police:police_login')

    try:
        # Get station from MySQL
        station = PoliceStation.objects.get(station_id=station_id)
    except PoliceStation.DoesNotExist:
        return redirect('police:police_login')

    # You will now send station info to template; Firebase reports will be fetched via JS
    context = {
        'station': station,
        'station_id': station.station_id,
        'station_name': station.name,
        'station_lat': station.latitude,
        'station_lng': station.longitude
    }

    return render(request, 'police/dashboard.html', context)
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

    # Update Firestore
    try:
        db = firestore.client()
        doc_ref = db.collection('police_reports').document(str(report.id))
        doc_ref.update({
            'status': new_status,
            'updated_at': firestore.SERVER_TIMESTAMP
        })
        print(f"✅ Firestore updated for police report {report.id}")
    except Exception as e:
        print(f"❌ Firestore update error:", traceback.format_exc())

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

from django.shortcuts import render, get_object_or_404
from .models import PoliceStation  # adjust if your models are different

def manage_officers(request):
    station_id = request.session.get('station_id')
    if not station_id:
        return redirect('police:police_login')

    police_station = get_object_or_404(PoliceStation, station_id=station_id)
    officers = PoliceOfficer.objects.filter(station=police_station)
    return render(request, 'police/manage_officers.html', {
        'police_station': police_station,
        'officers': officers,
    })
from django.http import JsonResponse
from .models import  PoliceStation
from django.shortcuts import get_object_or_404

def manage_officers_api(request):
    station_id = request.session.get('station_id')
    if not station_id:
        return JsonResponse({'success': False, 'error': 'Unauthorized. Please log in again.'}, status=401)

    try:
        station = get_object_or_404(PoliceStation, station_id=station_id)
        officers = PoliceOfficer.objects.filter(station=station)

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
