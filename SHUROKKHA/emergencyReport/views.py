from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from app_auth.models import AppUserToken
from emergencyReport.models import FireReport, Location
from firestation.models import FireStation
from geopy.distance import distance as geopy_distance
from SHUROKKHA.firebase_config import db
from firebase_admin import firestore
import traceback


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

    # Extract and validate input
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

        # Auto assign based on user rating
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
            "rating": user.rating,
        })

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
        return JsonResponse({"error": str(e)}, status=500)
