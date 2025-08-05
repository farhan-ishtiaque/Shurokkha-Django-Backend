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
                return redirect("fire:fire_dashboard")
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
        return redirect("fire:fire_login")

    # Retrieve station with its location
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
            "reports": reports,
            "fire_lat": fire_lat,
            "fire_lng": fire_lng,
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
            return redirect('fire:fire_dashboard')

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

        return redirect('fire:fire_dashboard')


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
