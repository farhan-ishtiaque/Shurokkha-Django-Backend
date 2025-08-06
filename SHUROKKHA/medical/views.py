from .models import Hospital
from django.contrib import messages
from .forms import HospitalForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import get_user_model
from emergencyReport.models import MedicalReport
from app_auth.models import AppUser  
from eunit.models import eunitDriver
from geopy.distance import distance as geopy_distance
from django.http import HttpResponse
from firebase_admin import firestore
from SHUROKKHA.firebase_config import db
from django.http import JsonResponse


def hospital_login_view(request):
    if request.method == 'POST':
        hospital_id = request.POST.get('hospital_id')
        password = request.POST.get('password')

        try:
            hospital = Hospital.objects.get(hospital_id=hospital_id)
            if hospital.password == password:
                request.session['hospital_id'] = hospital.hospital_id
                request.session['hospital_name'] = hospital.name
                return redirect('medical:medical_dashboard')
            else:
                messages.error(request, "Incorrect password.")
        except Hospital.DoesNotExist:
            messages.error(request, "Hospital ID not found.")

    return render(request, 'medical/login.html')


def hospital_dashboard(request):
    hospital_id = request.session.get('hospital_id')
    print("🏥 Hospital ID:", hospital_id)

    # Redirect to login if not logged in
    if not hospital_id:
        return redirect('medical:medical_login')

    # Retrieve station with its location
    hospital = Hospital.objects.select_related('location').get(hospital_id=hospital_id)
    

    # Get reports assigned to this station
   # Only show unassigned reports or those assigned to this hospital
    reports = MedicalReport.objects.filter(
    category='moderate',
    ).filter(
    assigned_hospital=None
    ) | MedicalReport.objects.filter(assigned_hospital=hospital)


    reports = reports.order_by('-timestamp')
    drivers = eunitDriver.objects.filter(hospital=hospital)
    return render(request, 'medical/dashboard.html', {
        'reports': reports,
        'hospital_name': hospital.name,
        'hospital':hospital,
        'drivers': drivers,
    })

def view_user_info(request, user_id):
    user = get_object_or_404(AppUser, id=user_id)
    return render(request, 'medical/user_info.html', {'user': user})

@login_required
def delete_hospital(request, hospital_id):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    if request.method == 'POST':
        hospital = get_object_or_404(Hospital, hospital_id=hospital_id)
        hospital.delete()
    return redirect('hospital_list')
from firebase_admin import credentials, initialize_app, firestore
from SHUROKKHA.firebase_config import db  # if you already initialized Firebase elsewhere
from emergencyReport.models import MedicalReport
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from app_auth.models import AppUser
@csrf_exempt
def update_status(request):
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        new_status = request.POST.get('status')

        try:
            report = MedicalReport.objects.get(id=report_id)
        except MedicalReport.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Medical report not found'})

        hospital_id = request.session.get('hospital_id')
        if not hospital_id:
            return JsonResponse({'success': False, 'error': 'Not authenticated'})

        hospital = Hospital.objects.get(hospital_id=hospital_id)

        # ✅ First hospital to accept the report
        if new_status == 'accepted' and report.assigned_hospital is None:
            report.assigned_hospital = hospital

        report.status = new_status
        report.save()

        try:
            # ✅ Update `medical_reports`
            db.collection('medical_reports').document(str(report.id)).update({
                'status': new_status,
                'assigned_hospital_id': hospital.hospital_id if new_status == 'accepted' else firestore.DELETE_FIELD,
                'updated_at': firestore.SERVER_TIMESTAMP
            })

            # ✅ Update `hospital_inbox/{hospital_id}/reports/{report_id}`
            db.collection('hospital_inbox').document(hospital_id).collection('reports').document(str(report.id)).update({
                'status': new_status,
                'updated_at': firestore.SERVER_TIMESTAMP
            })

            # ✅ Remove from other hospital inboxes if accepted
            if new_status == 'accepted':
                inbox_docs = db.collection('hospital_inbox').list_documents()
                for doc in inbox_docs:
                    hid = doc.id
                    if hid != hospital_id:
                        doc_ref = db.collection('hospital_inbox').document(hid).collection('reports').document(str(report.id))
                        doc_ref.delete()

        except Exception as e:
            print(f"❌ Firestore update error: {e}")

        return JsonResponse({'success': True, 'message': f'Medical report {report.id} updated to {new_status}'})

    return JsonResponse({'success': False, 'error': 'Invalid request method'})


def hospital_change_password(request):
    hospital_id = request.session.get('hospital_id')
    if not hospital_id:
        return redirect('medical:medical_login')

    hospital = Hospital.objects.get(hospital_id=hospital_id)

    if request.method == 'POST':
        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if hospital.password != current_password:
            messages.error(request, "Current password is incorrect.")
        elif new_password != confirm_password:
            messages.error(request, "New passwords do not match.")
        else:
            hospital.password = new_password
            hospital.save()
            messages.success(request, "Password updated successfully.")
            return redirect('medical:medical_dashboard')

    return render(request, 'medical/change_password.html', {'hospital': hospital})
def hospital_logout_view(request):
    request.session.flush()  # Clears all session data
    return redirect('medical:medical_login')
def get_next_unit_id():
    last_driver = eunitDriver.objects.order_by('-unit_id').first()
    return (last_driver.unit_id + 1) if last_driver else 1

def register_driver(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        username = request.POST.get('username')
        address = request.POST.get('address')
        nid = request.POST.get('nid_number')
        phone = request.POST.get('phone_number')
        license_no = request.POST.get('license_number')
        validity = request.POST.get('license_validity')
        dob = request.POST.get('dob')

        # Validation checks
        if eunitDriver.objects.filter(username=username).exists():
            messages.error(request, "🚫 Username already exists.")
        elif eunitDriver.objects.filter(nid_number=nid).exists():
            messages.error(request, "🚫 NID already exists.")
        elif eunitDriver.objects.filter(phone_number=phone).exists():
            messages.error(request, "🚫 Phone number already exists.")
        else:
            unit_id = get_next_unit_id()

            # Create in MySQL
            driver = eunitDriver.objects.create(
                unit_id=unit_id,
                first_name=first_name,
                last_name=last_name,
                username=username,
                password='eunit123',
                address=address,
                nid_number=nid,
                phone_number=phone,
                license_number=license_no,
                license_validity=validity,
                dob=dob
            )

            # Create in Firebase
            try:
                db.collection('medical_drivers').document(str(driver.id)).set({
                    'first_name': driver.first_name,
                    'last_name': driver.last_name,
                    'username': driver.username,
                    'unit_id': driver.unit_id,
                    'phone_number': driver.phone_number,
                    'address': driver.address,
                    'nid_number': driver.nid_number,
                    'license_number': driver.license_number,
                    'license_validity': str(driver.license_validity),
                    'dob': str(driver.dob),
                    'is_available': driver.is_available,
                    'location': firestore.GeoPoint(driver.latitude or 0.0, driver.longitude or 0.0),
                    'created_at': firestore.SERVER_TIMESTAMP,
                })
                print(f"✅ Driver added to Firestore (ID: {driver.id})")
            except Exception as e:
                print(f"❌ Firestore write failed: {e}")

            return redirect('medical:medical_dashboard')

    # GET method – prefill next unit ID
    next_unit_id = get_next_unit_id()
    return render(request, 'medical/register_driver.html', {
        'default_unit_id': next_unit_id
    })

from django.http import JsonResponse
from app_auth.models import AppUser
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404
def medical_user_info_api(request, user_id):
    hospital_id = request.session.get("hospital_id")
    if not hospital_id:
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=401)

    try:
        user = AppUser.objects.get(id=user_id)
        user_data = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
            'phone_number': user.phone_number,
            'blood_group': user.blood_group,
            'rating': user.rating,
            'address': user.address,
            'date_of_birth': user.date_of_birth.isoformat() if user.date_of_birth else None,
            'nid_number': user.nid_number,
            'emergency_contact1': user.emergency_contact1,
            'emergency_contact2': user.emergency_contact2,
            'emergency_contact3': user.emergency_contact3,
            'health_conditions': user.health_conditions,
            'allergies': user.allergies,
        }
        return JsonResponse({'success': True, 'user': user_data})
    except AppUser.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'User not found'}, status=404)
    
from geopy.distance import distance as geopy_distance
from eunit.models import eunitDriver
from .models import Hospital
from emergencyReport.models import MedicalReport
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required

def get_available_drivers(request):
    hospital_id = request.session.get('hospital_id')
    drivers = eunitDriver.objects.filter(hospital__hospital_id=hospital_id, is_available=True)
    driver_list = [{
        'id': d.id,
        'first_name': d.first_name,
        'last_name': d.last_name,
        'phone_number': d.phone_number,
        'unit_id': d.unit_id,
    } for d in drivers]

    return JsonResponse({'success': True, 'drivers': driver_list})
import json
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from eunit.models import eunitDriver

@csrf_exempt
def assign_driver(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            report_id = data.get("report_id")
            driver_id = data.get("driver_id")

            report = MedicalReport.objects.get(id=report_id)
            driver = eunitDriver.objects.get(id=driver_id)

            report.assigned_driver = driver
            report.status = "accepted"
            report.save()

            driver.is_available = False  # mark driver as busy
            driver.save()

            return JsonResponse({"success": True, "driver_name": f"{driver.first_name} {driver.last_name}"})
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)})

    return JsonResponse({"success": False, "error": "Invalid request method"})


from django.shortcuts import render, get_object_or_404
from app_auth.models import AppUser

def view_user_info(request, user_id):
    user = get_object_or_404(AppUser, id=user_id)
    return render(request, 'medical/user_info.html', {'user': user})

def assign_medical_report(request, report_id):

    hospital_id = request.session.get('hospital_id')
    if not hospital_id:
        return redirect('medical:medical_login')

    # Get hospital instance from session
    hospital = get_object_or_404(Hospital, hospital_id=hospital_id)

    # Check if report exists
    try:
        report = MedicalReport.objects.get(id=report_id)
    except MedicalReport.DoesNotExist:
        messages.error(request, "Report not found.")
        return redirect('medical:medical_dashboard')

    # Check if already assigned
    if report.assigned_hospital is not None:
        messages.warning(request, "ℹ️ This report is already assigned.")
        return redirect('medical:medical_dashboard')

    # Calculate distance and find nearest driver
    user_loc = (report.location.latitude, report.location.longitude)

    closest_driver = None
    min_distance = float('inf')

    for driver in eunitDriver.objects.filter(hospital=hospital, is_available=True):
        if driver.latitude is not None and driver.longitude is not None:
            driver_loc = (driver.latitude, driver.longitude)
            dist = geopy_distance(user_loc, driver_loc).km
            if dist < min_distance:
                min_distance = dist
                closest_driver = driver

    if not closest_driver:
        messages.error(request, "❌ No available drivers found for this report.")
        return redirect('medical:medical_dashboard')

    # Assign hospital and driver
    report.assigned_hospital = hospital
    report.assigned_driver = closest_driver
    report.status = 'accepted'
    report.save()

    # Update Firestore document
    db.collection("medical_reports").document(str(report.id)).update({
    "assigned_hospital": hospital.hospital_id,
    "assigned_driver": f"{closest_driver.first_name} {closest_driver.last_name}",
    "status": report.status,
    "assignment_timestamp": firestore.SERVER_TIMESTAMP,
})

    # Mark driver as unavailable
    closest_driver.is_available = False
    closest_driver.save()

    messages.success(request, f"✅ Driver {closest_driver.first_name} assigned successfully.")
    return redirect('medical:medical_dashboard')
