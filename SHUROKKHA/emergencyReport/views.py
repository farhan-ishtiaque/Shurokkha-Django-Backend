from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from geopy.distance import distance as geopy_distance
from firestation.models import FireStation
from .models import FireReport, Location
from app_auth.models import AppUserToken
from django.core.exceptions import ObjectDoesNotExist
import traceback
from app_auth.models import AppUser
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.contrib.auth import get_user_model
from emergencyReport.models import FireReport, Location, FireStation
from app_auth.models import AppUserToken
from geopy.distance import distance as geopy_distance
from firestation.models import FireStation
from emergencyReport.models import FireReport, Location
from app_auth.models import AppUser, AppUserToken
import traceback

@csrf_exempt
def create_fire_report(request):
    # Only allow POST requests
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST requests are allowed.'}, status=405)


    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Token '):
        return JsonResponse({'error': 'Missing or invalid token format'}, status=401)

    token_key = auth_header.replace('Token ', '')

    try:
        user_token = AppUserToken.objects.get(key=token_key)
        user = user_token.user

    except AppUserToken.DoesNotExist:
        return JsonResponse({'error': 'Invalid token'}, status=401)

    # Extract and validate required fields
    try:
        latitude = float(request.POST.get('latitude'))
        longitude = float(request.POST.get('longitude'))
        address = request.POST.get('address')
        description = request.POST.get('description')

        if not all([latitude, longitude, address, description]):
            return JsonResponse({'error': 'All fields (latitude, longitude, address, description) are required.'}, status=400)

    except (TypeError, ValueError):
        return JsonResponse({'error': 'Invalid coordinates or missing fields'}, status=400)

    try:
        latitude = float(request.POST.get('latitude'))
        longitude = float(request.POST.get('longitude'))
        address = request.POST.get('address')
        description = request.POST.get('description')

        if not all([latitude, longitude, address, description]):
            return JsonResponse({'error': 'All fields (latitude, longitude, address, description) are required.'}, status=400)

    except (TypeError, ValueError):
        return JsonResponse({'error': 'Invalid coordinates or missing fields'}, status=400)

    try:
        location = Location.objects.create(
            address=address,
            latitude=latitude,
            longitude=longitude,
        )

        # Helper: Find nearest fire station
        def find_nearest_fire_station(user_lat, user_lon):
            user_location = (user_lat, user_lon)
            min_distance = float('inf')
            closest_station = None

            for station in FireStation.objects.all():

                station_location = (station.location.latitude, station.location.longitude)

                dist = geopy_distance(user_location, station_location).km
                if dist < min_distance:
                    min_distance = dist
                    closest_station = station

            return closest_station, round(min_distance, 2)


        # Decide if user is trusted enough for auto-assignment
        if user.rating >= 0:  # ✅ assuming 'rating' is the trust score field

            assigned_station, distance_km = find_nearest_fire_station(latitude, longitude)
        else:
            assigned_station = None
            distance_km = None

        report = FireReport.objects.create(
            description=description,
            submitted_by=user,
            location=location,
            assigned_station=assigned_station,
            status='pending'
        )

        # Build response data
        response = {
            'message': 'Report created successfully',
            'report_id': report.id,
            'status': 'pending'
        }

        if assigned_station:
            response.update({
                'assigned_station': assigned_station.name,
                'distance_km': distance_km
            })
        else:
            response.update({
                'assigned_station': None,
                'note': 'Report sent to operator for verification'
            })

        return JsonResponse(response)

    except Exception as e:
<<<<<<< HEAD
        traceback.print_exc() 
        return JsonResponse({'error': str(e)}, status=500)
=======
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)

>>>>>>> a6ec3fecb5c10898ab72afff30861ba294a01821
