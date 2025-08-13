from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login as auth_login, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UserChangeForm, PasswordChangeForm, SetPasswordForm
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import User, Task,TaskSerializer
from .forms import CustomUserCreationForm, CustomUserChangeForm, UserIDLoginForm
from police.forms import PoliceStationForm
from police.models import  PoliceStation
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from .serializers import TaskSerializer
from firestation.models import FireStation,Location
from firestation.forms import FireStationForm
from medical.models import Hospital,Location
from medical.forms import HospitalForm
from emergencyReport.models import FireReport,MedicalReport
from django.views.decorators.csrf import csrf_exempt
@login_required
def register_hospital(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')

    if request.method == 'POST':
        form = HospitalForm(request.POST)
        if form.is_valid():
            hospital = form.save(commit=False)
            hospital.password = "hospital123"  # or any default

            latitude = request.POST.get("latitude")
            longitude = request.POST.get("longitude")

            if latitude and longitude:
                location = Location.objects.create(
                    latitude=latitude,
                    longitude=longitude
                )
                hospital.location = location  # ✅ assign the saved instance

            hospital.save()
            return redirect('admin_dashboard')  # or any desired page
    else:
        form = HospitalForm()

    return render(request, 'login/register_hospital.html', {'form': form})
@login_required
def hospital_list(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')

    hospitals = Hospital.objects.all()
    return render(request, 'login/hospital_list.html', {'hospitals': hospitals})

@login_required
def add_fire_station(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    if request.method == 'POST':
        form = FireStationForm(request.POST)
        if form.is_valid():
            station = form.save(commit=False)
            station.password = "fire123"
            latitude = request.POST.get("latitude")
            longitude = request.POST.get("longitude")
            if  latitude and longitude:
                location = Location.objects.create(
                    latitude=latitude,
                    longitude=longitude
                )
                station.location = location

            station.save()
            return redirect('fire_station_list')
    else:
        form = FireStationForm()
    return render(request, 'login/add_fire_station.html', {'form': form})


@login_required
def fire_station_list(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    stations = FireStation.objects.all()
    return render(request, 'login/fire_station_list.html', {'stations': stations})
@login_required
# Admin operator functions
def verify_fire_report(request):
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        try:
            report = FireReport.objects.get(id=report_id)
            report.operator_status = 'assigned'
            report.assigned_operator=request.user
            report.save()
        except FireReport.DoesNotExist:
            pass
    return redirect('operator_dashboard')
from django.db.models import Q
@login_required
def operator_dashboard(request):
    user = request.user

    # 🔥 Fire Reports
    all_reports = FireReport.objects.select_related('location', 'submitted_by', 'assigned_station')\
        .filter(operator_status='registered') | FireReport.objects.filter(assigned_operator=user)

    unverified_reports = FireReport.objects.select_related('location', 'submitted_by', 'assigned_station').filter(
    Q(operator_status='registered', assigned_operator__isnull=True, submitted_by__rating__lt=0) |
    Q(assigned_operator=user, submitted_by__rating__lt=0)
)


    # 🚑 Medical Reports
    medical_serious = MedicalReport.objects.filter(
        category='serious', operator_status='registered'
    ) | MedicalReport.objects.filter(assigned_operator=user)

    medical_all = MedicalReport.objects.filter(operator_status='registered') | MedicalReport.objects.filter(assigned_operator=user)

    return render(request, 'login/operator_dashboard.html', {
        'all_reports': all_reports.distinct(),
        'unverified_reports': unverified_reports.distinct(),
        'medical_serious': medical_serious.distinct(),
        'medical_all': medical_all.distinct(),
    })

from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import redirect, get_object_or_404
from emergencyReport.models import MedicalReport

@login_required
@csrf_exempt
def mark_report_assigned2(request):
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        report = get_object_or_404(MedicalReport, id=report_id)

        if report.operator_status != 'assigned':
            report.operator_status = 'assigned'
            report.assigned_operator = request.user
            report.save()

    return redirect('operator_dashboard')

@csrf_exempt
@login_required
def mark_report_assigned(request):
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        try:
            report = FireReport.objects.get(id=report_id)
            if report.operator_status != 'assigned':
             report.operator_status = 'assigned'
             report.assigned_operator = request.user
             report.save()
        except FireReport.DoesNotExist:
            pass
    return redirect(request.META.get('HTTP_REFERER', '/'))

@login_required
def admin_dashboard(request):
    return render(request, 'login/admin_dashboard.html')

@login_required
def redirect_user(request):
    user = request.user
    if hasattr(user, 'role'):
        if user.role == 'operator':
            return redirect('operator_dashboard')
        elif user.role == 'admin':
            return redirect('admin_dashboard')
    return redirect('login')

@login_required
def add_operator(request):
    last_user = User.objects.order_by('-id').first()
    next_user_id = last_user.id + 1 if last_user else 1000

    if request.user.role != 'admin':
        return redirect('redirect_user')

    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            operator = form.save(commit=False)
            operator.user_id = next_user_id
            operator.role = 'operator'
            operator.set_password("operator123")  # Default password
            operator.save()
            return redirect('operator_list')
    else:
        form = CustomUserCreationForm()

    return render(request, 'login/add_operator.html', {'form': form, 'next_user_id': next_user_id})

@login_required
def operator_list(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    operators = User.objects.filter(role='operator')
    return render(request, 'login/operator_list.html', {'operators': operators})

@login_required
def edit_operator(request, user_id):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    operator = get_object_or_404(User, pk=user_id, role='operator')
    if request.method == 'POST':
        form = CustomUserChangeForm(request.POST, instance=operator)
        if form.is_valid():
            form.save()
            return redirect('operator_list')
    else:
        form = CustomUserChangeForm(instance=operator)
    return render(request, 'login/edit_operator.html', {'form': form, 'operator': operator})

@login_required
def delete_operator(request, user_id):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    operator = get_object_or_404(User, pk=user_id, role='operator')
    operator.is_active = not operator.is_active
    operator.save()
    return redirect('operator_list')

@login_required
def set_password(request, user_id):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    operator = get_object_or_404(User, pk=user_id, role='operator')
    if request.method == 'POST':
        form = SetPasswordForm(operator, request.POST)
        if form.is_valid():
            form.save()
            return redirect('operator_list')
    else:
        form = SetPasswordForm(operator)
    return render(request, 'login/set_password.html', {'form': form, 'operator': operator})

@login_required
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, '✅ Your password was successfully updated!')
            return redirect('operator_dashboard')
        else:
            messages.error(request, '⚠ Please correct the error below.')
    else:
        form = PasswordChangeForm(user=request.user)
    return render(request, 'login/change_password.html', {'form': form})

# Login view
def custom_login(request):
    if request.method == 'POST':
        form = UserIDLoginForm(request.POST)
        if form.is_valid():
            user_id = form.cleaned_data['user_id']
            password = form.cleaned_data['password']
            user = authenticate(request, username=str(user_id), password=password)
            if user and user.is_active:
                auth_login(request, user)
                return redirect('redirect_user')
            else:
                form.add_error(None, 'Invalid user ID or password')
    else:
        form = UserIDLoginForm()
    return render(request, 'login/login.html', {'form': form})

@login_required
def search_list(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    division_query = request.GET.get('division')
    if division_query:
        operators = User.objects.filter(role='operator', division__iexact=division_query)
    else:
        operators = User.objects.filter(role='operator')
    return render(request, 'login/search_list.html', {
        'operators': operators,
        'selected_division': division_query or ''
    })


# Police Station Management
@login_required
def add_police_station(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    if request.method == 'POST':
        form = PoliceStationForm(request.POST)
        if form.is_valid():
            station = form.save(commit=False)
            station.password = "police123"
            station.save()
            return redirect('police_station_list')
    else:
        form = PoliceStationForm()
    return render(request, 'login/add_station.html', {'form': form})

@login_required
def police_station_list(request):
    if request.user.role != 'admin':
        return redirect('redirect_user')
    stations = PoliceStation.objects.all()
    return render(request, 'login/station_list.html', {'stations': stations})

# REST API
class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]


def live_map_view(request):
    return render(request, 'login/live_map.html')
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from emergencyReport.models import MedicalReport
from eunit.models import eunitDriver
from eunit.firestore_sync import sync_driver_assignment_to_firestore
from geopy.distance import geodesic as geopy_distance
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def assign_medical_report(request, report_id):
    if request.method != 'POST':
        return redirect('operator_dashboard')

    # Fetch the medical report
    report = get_object_or_404(MedicalReport, id=report_id)

    if report.assigned_driver:
        messages.warning(request, "ℹ️ This report is already assigned.")
        return redirect('operator_dashboard')

    report_location = (report.location.latitude, report.location.longitude)

    # 🔍 Find all available ambulance drivers
    drivers = eunitDriver.objects.filter(
        hospital__isnull=False,  # Must be linked to a hospital
        is_available=True,
        latitude__isnull=False,
        longitude__isnull=False
    )
    print(f"🔍 Found {drivers.count()} available drivers")

    if not drivers.exists():
        messages.error(request, "❌ No available ambulance drivers found.")
        return redirect('operator_dashboard')

    # Find the closest driver using geopy
    closest_driver = min(
        drivers,
        key=lambda d: geopy_distance(report_location, (d.latitude, d.longitude)).km
    )
    distance_km = geopy_distance(report_location, (closest_driver.latitude, closest_driver.longitude)).km
    print(f"✅ Closest driver: {closest_driver.username} at {distance_km:.2f} km")

    # Check if driver is available for assignment
    from eunit.utils import is_driver_available_for_assignment
    is_available, message, current_assignment = is_driver_available_for_assignment(closest_driver.id)
    
    if not is_available:
        messages.error(request, f"❌ Driver assignment failed: {message}")
        return redirect('operator_dashboard')

    # Assign driver to report
    report.assigned_driver = closest_driver
    report.assigned_operator = request.user
    report.status = 'accepted'
    report.operator_status = 'assigned'
    report.save()

    # Mark driver as unavailable
    closest_driver.is_available = False
    closest_driver.save()

    # Sync to Firestore
    try:
        from eunit.firestore_sync import sync_driver_assignment_to_firestore, sync_driver_location_to_firestore
        sync_driver_assignment_to_firestore(report, 'medical', closest_driver)
        # Update driver location to show as on-duty
        sync_driver_location_to_firestore(closest_driver, is_available=False, on_duty=True)
    except Exception as e:
        print(f"Firestore sync failed: {e}")

    messages.success(
        request,
        f"✅ Assigned driver {closest_driver.username} (distance: {geopy_distance(report_location, (closest_driver.latitude, closest_driver.longitude)).km:.2f} km)"
    )

    return redirect('operator_dashboard')
from emergencyReport.models import FireReport
from eunit.models import eunitDriver
from eunit.firestore_sync import sync_driver_assignment_to_firestore
from geopy.distance import geodesic as geopy_distance
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required

@csrf_exempt
@login_required
def assign_fire_report(request, report_id):
    if request.method != 'POST':
        return redirect('operator_dashboard')

    # Fetch the fire report
    report = get_object_or_404(FireReport, id=report_id)

    # Check if already assigned
    if report.assigned_driver:
        messages.warning(request, "ℹ️ This fire report is already assigned.")
        return redirect('operator_dashboard')

    report_location = (report.location.latitude, report.location.longitude)

    # 🔍 Find all available fire drivers
    drivers = eunitDriver.objects.filter(
        fire__isnull=False,         # Linked to a fire station
        is_available=True,
        latitude__isnull=False,
        longitude__isnull=False
    )
    print(f"🔥 Found {drivers.count()} available fire drivers")

    if not drivers.exists():
        messages.error(request, "❌ No available fire unit drivers found.")
        return redirect('operator_dashboard')

    # Find the closest driver using geopy
    closest_driver = min(
        drivers,
        key=lambda d: geopy_distance(report_location, (d.latitude, d.longitude)).km
    )
    distance_km = geopy_distance(report_location, (closest_driver.latitude, closest_driver.longitude)).km
    print(f"✅ Closest fire driver: {closest_driver.username} at {distance_km:.2f} km")

    # Check if driver is available for assignment
    from eunit.utils import is_driver_available_for_assignment
    is_available, message, current_assignment = is_driver_available_for_assignment(closest_driver.id)
    
    if not is_available:
        messages.error(request, f"❌ Fire driver assignment failed: {message}")
        return redirect('operator_dashboard')

    # Assign driver to report
    report.assigned_driver = closest_driver
    report.assigned_operator = request.user
    report.status = 'accepted'
    report.operator_status = 'assigned'
    report.save()

    # Mark driver as unavailable
    closest_driver.is_available = False
    closest_driver.save()

    # Sync to Firestore
    try:
        from eunit.firestore_sync import sync_driver_assignment_to_firestore, sync_driver_location_to_firestore
        sync_driver_assignment_to_firestore(report, 'fire', closest_driver)
        # Update driver location to show as on-duty
        sync_driver_location_to_firestore(closest_driver, is_available=False, on_duty=True)
    except Exception as e:
        print(f"Firestore sync failed: {e}")

    messages.success(
        request,
        f"🔥 Assigned fire driver {closest_driver.username} (distance: {distance_km:.2f} km)"
    )

    return redirect('operator_dashboard')
