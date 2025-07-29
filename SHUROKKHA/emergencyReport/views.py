from rest_framework.authtoken.models import Token
from django.http import JsonResponse
from .models import FireReport, Location
from firestation.models import FireStation
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import get_user_model
from geopy.distance import distance as geopy_distance
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from app_auth.models import AppUserToken
from .models import FireReport, Location
from django.core.exceptions import ObjectDoesNotExist

@csrf_exempt
def create_fire_report(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST requests are allowed.'}, status=405)

    token = request.headers.get('Authorization')
    if not token:
        return JsonResponse({'error': 'Missing token'}, status=401)

    try:
        token_key = token.replace('Token ', '')
        user_model = get_user_model()
        user = user_model.objects.get(auth_token__key=token_key)
    except user_model.DoesNotExist:
        return JsonResponse({'error': 'Invalid token'}, status=401)

    try:
        latitude = float(request.POST['latitude'])
        longitude = float(request.POST['longitude'])
        location = Location.objects.create(
            address=request.POST['address'],
            latitude=latitude,
            longitude=longitude,
        )

        def find_nearest_fire_station(user_lat, user_lon):
            user_location = (user_lat, user_lon) #get where user is
            min_distance = float('inf') #setting large distance initially
            closest_station = None

            for station in FireStation.objects.all():
                station_location = (station.latitude, station.longitude) #get where station is by tuple
                dist = geopy_distance(user_location, station_location).km
                if dist < min_distance: 
                    min_distance = dist
                    closest_station = station

            return closest_station, round(min_distance, 2)

        # Decide whether to assign or leave for operator
        if user.fire_report_score > 0:
            assigned_station, distance_km = find_nearest_fire_station(latitude, longitude)
        else:
            assigned_station = None
            distance_km = None

        status = 'pending'

        report = FireReport.objects.create(
            description=request.POST['description'],
            submitted_by=user,
            location=location,
            assigned_station=assigned_station,
            status=status
        )

        response = {
            'message': 'Report created successfully',
            'report_id': report.id,
            'status': status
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
        return JsonResponse({'error': str(e)}, status=400)





@api_view(['POST'])
def submit_fire_report(request):
    token_key = request.headers.get('Authorization')
    if not token_key:
        return Response({'error': 'Authorization token missing'}, status=status.HTTP_401_UNAUTHORIZED)

    try:
        token = AppUserToken.objects.get(key=token_key)
        user = token.user
    except ObjectDoesNotExist:
        return Response({'error': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)

    description = request.data.get('description')
    address = request.data.get('address')
    latitude = request.data.get('latitude')
    longitude = request.data.get('longitude')

    if not all([description, address, latitude, longitude]):
        return Response({'error': 'All fields are required'}, status=status.HTTP_400_BAD_REQUEST)

    # Create Location instance
    location = Location.objects.create(
        address=address,
        latitude=latitude,
        longitude=longitude,
    )

    # Create FireReport
    report = FireReport.objects.create(
        description=description,
        location=location,
        submitted_by=user,
        status="pending",
        operator_status="registered",
    )

    return Response({'message': 'Fire report submitted successfully', 'report_id': report.id}, status=status.HTTP_201_CREATED)