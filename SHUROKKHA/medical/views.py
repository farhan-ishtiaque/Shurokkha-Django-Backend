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
                return redirect('medical_dashboard')
            else:
                messages.error(request, "Incorrect password.")
        except Hospital.DoesNotExist:
            messages.error(request, "Hospital ID not found.")

    return render(request, 'medical/login.html')


def hospital_dashboard(request):
    hospital_id = request.session.get('hospital_id')

    # Redirect to login if not logged in
    if not hospital_id:
        return redirect('medical_login')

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
        'current_hospital':hospital,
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

@csrf_exempt
def update_status(request):
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        new_status = request.POST.get('status')

        try:
            report = MedicalReport.objects.get(id=report_id)
        except MedicalReport.DoesNotExist:
            return redirect('medical_dashboard')

        report.status = new_status
        report.save()


        return redirect('medical_dashboard')


def hospital_change_password(request):
    hospital_id = request.session.get('hospital_id')
    if not hospital_id:
        return redirect('medical_login')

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
            return redirect('medical_dashboard')

    return render(request, 'medical/change_password.html', {'hospital': hospital})
def hospital_logout_view(request):
    request.session.flush()  # Clears all session data
    return redirect('medical_login')
def get_next_unit_id():
    last_driver = eunitDriver.objects.order_by('-unit_id').first()
    return (last_driver.unit_id + 1) if last_driver else 1
def get_next_unit_id():
    last_driver = eunitDriver.objects.order_by('-unit_id').first()
    return last_driver.unit_id + 1 if last_driver else 1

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
            eunitDriver.objects.create(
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
            db.collection("ambulance_drivers").document(str(eunitDriver.unit_id)).set({
      "first_name": first_name,
    "last_name": last_name,
    "username": username,
    "address": address,
    "nid_number": nid,
    "phone_number": phone,
    "license_number": license_no,
    "license_validity": validity,
    "dob": dob,
    "unit_id": unit_id,
    "is_available": True,
})

            return redirect('medical_dashboard')  # Redirect properly

    # GET method – prefill next unit ID
    next_unit_id = get_next_unit_id()
    return render(request, 'medical/register_driver.html', {
        'default_unit_id': next_unit_id  # Use this in the form
    })
from django.contrib import messages 
def assign_medical_report(request, report_id):

    hospital_id = request.session.get('hospital_id')
    if not hospital_id:
        return redirect('medical_login')

    # Get hospital instance from session
    hospital = get_object_or_404(Hospital, hospital_id=hospital_id)

    # Check if report exists
    try:
        report = MedicalReport.objects.get(id=report_id)
    except MedicalReport.DoesNotExist:
        messages.error(request, "Report not found.")
        return redirect('medical_dashboard')

    # Check if already assigned
    if report.assigned_hospital is not None:
        messages.warning(request, "ℹ️ This report is already assigned.")
        return redirect('medical_dashboard')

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
        return redirect('medical_dashboard')

    # Assign hospital and driver
    report.assigned_hospital = hospital
    report.assigned_driver = closest_driver
    report.status = 'accepted'
    report.save()

    # Update Firestore document
    db.collection("medical_reports").document(str(report.id)).update({
    "assigned_hospital": hospital.name,
    "assigned_driver": f"{closest_driver.first_name} {closest_driver.last_name}",
    "status": report.status,
    "assignment_timestamp": firestore.SERVER_TIMESTAMP,
})

    # Mark driver as unavailable
    closest_driver.is_available = False
    closest_driver.save()

    messages.success(request, f"✅ Driver {closest_driver.first_name} assigned successfully.")
    return redirect('medical_dashboard')
def get_driver_locations(request):
    drivers_ref = db.collection('ambulance_drivers') #referance to drivers collection
    drivers = drivers_ref.stream() #fetches driver's document one by one as generator of doc

    driver_data = []
    for doc in drivers:
        data = doc.to_dict() #doc to dict easy due to fetch
        location = data.get('location') #automatically converted into geopoint
        if location:
            driver_data.append({
                'unit_id': doc.id,
                'lat': location.latitude, 
                'lng': location.longitude,
                'name': f"{data.get('first_name', '')} {data.get('last_name', '')}",
                'last_updated': str(data.get('last_updated')) #timestamp to string
            })

    return JsonResponse({'drivers': driver_data})
#<script>
#function fetchDriverLocations() {
  #fetch('/get_driver_locations/')
    #.then(response => response.json())
   # .then(data => {
    #  const drivers = data.drivers;
    #  updateMapMarkers(drivers); // Your map logic goes here
   # });
#}

#setInterval(fetchDriverLocations, 5000); // Refresh every 5 seconds
#</script>
#AJAX  from html to call Django, and Django uses Firebase to read the data.