from django.shortcuts import render, redirect
from .models import FireStation
from django.contrib import messages
from .forms import FireStationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.shortcuts import get_object_or_404
from firebase_admin import firestore
from SHUROKKHA.firebase_config import db



def fire_login_view(request):
    if request.method == "POST":
        station_id = request.POST.get("station_id")
        password = request.POST.get("password")

        try:
            station = FireStation.objects.get(station_id=station_id)
            if station.password == password:
                request.session["fire_station_id"] = station.station_id
                request.session["fire_station_name"] = station.name
                return redirect("fire_dashboard")
            else:
                messages.error(request, "Incorrect password.")
        except FireStation.DoesNotExist:
            messages.error(request, "Station ID not found.")

    return render(request, "fire/login.html")


from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import get_user_model
from .models import FireStation
from emergencyReport.models import FireReport
from app_auth.models import AppUser

from django.shortcuts import render, redirect
from .models import FireStation
from emergencyReport.models import FireReport


def firestation_dashboard(request):
    station_id = request.session.get("fire_station_id")

    # Redirect to login if not logged in
    if not station_id:
        return redirect("fire_login")

    # Retrieve station with its location
    station = FireStation.objects.select_related("location").get(station_id=station_id)

    # Get reports assigned to this station
    reports = FireReport.objects.filter(assigned_station=station).select_related(
        "location", "submitted_by"
    )

    # Extract lat/lng if location exists
    fire_lat = station.location.latitude if station.location else 0.0
    fire_lng = station.location.longitude if station.location else 0.0

    return render(
        request,
        "fire/dashboard.html",
        {
            "reports": reports,
            "fire_lat": fire_lat,
            "fire_lng": fire_lng,
            "station_name": station.name,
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
            return redirect('fire_dashboard')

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

        # 🔥 Update Firestore (if the report was pushed there)
        try:
            # Firestore document ID = report.id (if you used custom ID during creation)
            doc_ref = db.collection('fire_reports').document(str(report.id))
            doc_ref.update({
                'status': new_status,
                'updated_at': firestore.SERVER_TIMESTAMP
            })
            print(f"✅ Firestore updated for report {report.id}")
        except Exception as e:
            print(f"❌ Failed to update Firestore: {e}")

        return redirect('fire_dashboard')


def fire_change_password(request):
    station_id = request.session.get("fire_station_id")
    if not station_id:
        return redirect("fire_login")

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
            return redirect("fire_dashboard")

    return render(request, "fire/change_password.html", {"station": station})


def fire_logout_view(request):
    request.session.flush()  # Clears all session data
    return redirect("fire_login")
