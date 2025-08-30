from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login as auth_login, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UserChangeForm, PasswordChangeForm, SetPasswordForm
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import User, Task,TaskSerializer
from .forms import CustomUserCreationForm, CustomUserChangeForm, UserIDLoginForm
from police.forms import PoliceStationForm
from police.models import PoliceStation
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from geopy.distance import geodesic as geopy_distance
from .serializers import TaskSerializer
from firestation.models import FireStation,Location
from firestation.forms import FireStationForm
from medical.models import Hospital,Location
from medical.forms import HospitalForm
from emergencyReport.models import FireReport, MedicalReport, PoliceReport
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
from eunit.models import eunitDriver
from firebase_admin import firestore
from geopy.distance import geodesic as geopy_distance
from SHUROKKHA.firebase_config import db
import json
import traceback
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
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from Login.utils import predict_image  # Fixed import path

@csrf_exempt
@require_POST
def verify_police_report_ml(request):
    """
    ML verification for police report: returns 'real' or 'fake'
    Expects JSON: { "report_id": <id> }
    """
    try:
        data = json.loads(request.body)
        report_id = data.get("report_id")
        if not report_id:
            return JsonResponse({"success": False, "error": "Missing report_id"}, status=400)

        # Get the police report and its image
        report = PoliceReport.objects.get(id=report_id)
        if not report.media_file:
            return JsonResponse({"success": False, "error": "No image attached to this report"}, status=400)

        image_path = report.media_file.path  # assumes FileField/ImageField
        predicted_class, confidence = predict_image(image_path)   # returns (class, confidence)
        
        # CORRECT MAPPING: 0=fake, 1=genuine
        prediction = "fake" if predicted_class == 0 else "genuine"
        
        print(f"🤖 Raw ML output: pred_class={predicted_class}, confidence={confidence}")
        print(f"🔍 Interpreted as: {prediction} ({confidence:.2%})")
        
        result = {
            "prediction": prediction,
            "confidence": confidence,
            "predicted_class": predicted_class
        }
        
        return JsonResponse({"success": True, "result": result})

    except PoliceReport.DoesNotExist:
        return JsonResponse({"success": False, "error": "Report not found"}, status=404)
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({"success": False, "error": str(e)}, status=500)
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
    # Now just render the template - data comes from Firestore in real-time
    return render(request, 'login/operator_dashboard.html')

@csrf_exempt
@login_required
def get_available_drivers(request):
    """API endpoint to get available drivers for a specific service type"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid method'})
    
    try:
        import json
        data = json.loads(request.body)
        service_type = data.get('type')  # 'fire', 'medical', 'police'
        report_lat = data.get('latitude')
        report_lng = data.get('longitude')
        
        if not service_type or not report_lat or not report_lng:
            return JsonResponse({'success': False, 'error': 'Missing required data'})
        
        # Get drivers based on service type
        drivers_data = []
        
        if service_type == 'fire':
            # Get fire station drivers
            fire_drivers = eunitDriver.objects.filter(
                fire__isnull=False, 
                is_available=True
            ).select_related('fire')
            
            for driver in fire_drivers:
                if driver.latitude and driver.longitude:
                    distance = geopy_distance(
                        (report_lat, report_lng), 
                        (driver.latitude, driver.longitude)
                    ).kilometers
                    
                    drivers_data.append({
                        'id': driver.id,
                        'first_name': driver.first_name,
                        'last_name': driver.last_name,
                        'phone_number': driver.phone_number,
                        'unit_id': driver.unit_id,
                        'address': driver.address,
                        'distance': f"{distance:.2f}",
                        'fire_station_name': driver.fire.name if driver.fire else None,
                        'service_type': 'fire'
                    })
        
        elif service_type == 'medical':
            # Get hospital drivers
            medical_drivers = eunitDriver.objects.filter(
                hospital__isnull=False, 
                is_available=True
            ).select_related('hospital')
            
            for driver in medical_drivers:
                if driver.latitude and driver.longitude:
                    distance = geopy_distance(
                        (report_lat, report_lng), 
                        (driver.latitude, driver.longitude)
                    ).kilometers
                    
                    drivers_data.append({
                        'id': driver.id,
                        'first_name': driver.first_name,
                        'last_name': driver.last_name,
                        'phone_number': driver.phone_number,
                        'unit_id': driver.unit_id,
                        'address': driver.address,
                        'distance': f"{distance:.2f}",
                        'hospital_name': driver.hospital.name if driver.hospital else None,
                        'service_type': 'medical'
                    })
        
        elif service_type == 'police':
            # Get police drivers
            police_drivers = eunitDriver.objects.filter(
                police__isnull=False, 
                is_available=True
            ).select_related('police')
            
            for driver in police_drivers:
                if driver.latitude and driver.longitude:
                    distance = geopy_distance(
                        (report_lat, report_lng), 
                        (driver.latitude, driver.longitude)
                    ).kilometers
                    
                    drivers_data.append({
                        'id': driver.id,
                        'first_name': driver.first_name,
                        'last_name': driver.last_name,
                        'phone_number': driver.phone_number,
                        'unit_id': driver.unit_id,
                        'address': driver.address,
                        'distance': f"{distance:.2f}",
                        'police_station_name': driver.police.name if driver.police else None,
                        'service_type': 'police'
                    })
        
        # Sort by distance
        drivers_data.sort(key=lambda x: float(x['distance']))
        
        return JsonResponse({
            'success': True,
            'drivers': drivers_data,
            'count': len(drivers_data)
        })
        
    except Exception as e:
        print(f"❌ Error getting drivers: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})

@csrf_exempt
@login_required
def assign_driver_to_report(request):
    """API endpoint to assign a specific driver to a report"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid method'})
    
    try:
        import json
        data = json.loads(request.body)
        service_type = data.get('type')
        report_id = data.get('report_id')
        driver_id = data.get('driver_id')
        
        if not service_type or not report_id or not driver_id:
            return JsonResponse({'success': False, 'error': 'Missing required data'})
        
        # Get the driver
        try:
            driver = eunitDriver.objects.get(id=driver_id, is_available=True)
        except eunitDriver.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Driver not found or not available'})
        
        # Validate driver type matches service type
        if service_type == 'fire' and not driver.fire:
            return JsonResponse({'success': False, 'error': 'Driver is not assigned to a fire station'})
        elif service_type == 'medical' and not driver.hospital:
            return JsonResponse({'success': False, 'error': 'Driver is not assigned to a hospital'})
        elif service_type == 'police' and not driver.police:
            return JsonResponse({'success': False, 'error': 'Driver is not assigned to a police station'})
        
        # Get current user (operator)
        current_operator = request.user
        
        # Update Firestore
        db = firestore.client()
        collection_name = f"{service_type}_reports"
        doc_ref = db.collection(collection_name).document(str(report_id))
        
        update_data = {
            'assigned_driver_id': driver.id,
            'assigned_driver_name': f"{driver.first_name} {driver.last_name}",
            'assigned_operator_id': current_operator.id,
            'assigned_operator_name': f"{current_operator.first_name} {current_operator.last_name}",
            'operator_status': 'assigned',
            'assigned_at': firestore.SERVER_TIMESTAMP,
            'updated_at': firestore.SERVER_TIMESTAMP
        }
        
        # Add service-specific assignment info
        if service_type == 'fire':
            update_data['assigned_station_id'] = driver.fire.station_id
            update_data['assigned_station_name'] = driver.fire.name
        elif service_type == 'medical':
            update_data['assigned_hospital_id'] = driver.hospital.hospital_id
            update_data['assigned_hospital_name'] = driver.hospital.name
        elif service_type == 'police':
            update_data['assigned_station_id'] = driver.police.station_id
            update_data['assigned_station_name'] = driver.police.name
        
        doc_ref.update(update_data)
        
        # Update MySQL
        try:
            if service_type == 'fire':
                report = FireReport.objects.get(id=report_id)
                report.assigned_driver = driver
                report.assigned_station = driver.fire
                report.assigned_operator = current_operator
                report.operator_status = 'assigned'
                report.save()
            elif service_type == 'medical':
                report = MedicalReport.objects.get(id=report_id)
                report.assigned_driver = driver
                report.assigned_hospital = driver.hospital
                report.assigned_operator = current_operator
                report.operator_status = 'assigned'
                report.save()
            elif service_type == 'police':
                report = PoliceReport.objects.get(id=report_id)
                report.assigned_driver = driver
                report.assigned_station = driver.police
                report.assigned_operator = current_operator
                report.operator_status = 'assigned'
                report.save()
        except Exception as mysql_error:
            print(f"⚠️ MySQL update failed: {mysql_error}")
        
        # Mark driver as unavailable in Django
        driver.is_available = False
        driver.save()
        
        # Also mark driver as unavailable in Firebase
        try:
            driver_ref = db.collection('drivers').document(str(driver.id))
            driver_ref.set({
                'id': driver.id,
                'first_name': driver.first_name,
                'last_name': driver.last_name,
                'phone_number': driver.phone_number,
                'unit_id': driver.unit_id,
                'is_available': False,
                'service_type': service_type,
                'latitude': driver.latitude,
                'longitude': driver.longitude,
                'updated_at': firestore.SERVER_TIMESTAMP
            }, merge=True)
            
            # Add service-specific info
            if service_type == 'fire' and driver.fire:
                driver_ref.update({
                    'fire_station_id': driver.fire.station_id,
                    'fire_station_name': driver.fire.name
                })
            elif service_type == 'medical' and driver.hospital:
                driver_ref.update({
                    'hospital_id': driver.hospital.hospital_id,
                    'hospital_name': driver.hospital.name
                })
            elif service_type == 'police' and driver.police:
                driver_ref.update({
                    'police_station_id': driver.police.station_id,
                    'police_station_name': driver.police.name
                })
                
            print(f"✅ Driver {driver.first_name} {driver.last_name} marked as unavailable in Firebase")
            
        except Exception as firebase_driver_error:
            print(f"⚠️ Failed to update driver availability in Firebase: {firebase_driver_error}")
            # Don't fail the entire operation if Firebase driver update fails
        
        print(f"✅ Assigned {service_type} report {report_id} to driver {driver.first_name} {driver.last_name}")
        print(f"✅ Operator {current_operator.first_name} {current_operator.last_name} assigned to report")
        print(f"✅ Driver {driver.first_name} {driver.last_name} marked as unavailable in Django")
        
        return JsonResponse({
            'success': True,
            'driver_name': f"{driver.first_name} {driver.last_name}",
            'service_name': getattr(driver, service_type).name if hasattr(driver, service_type) else 'Unknown',
            'operator_status': 'assigned'
        })
        
    except Exception as e:
        print(f"❌ Assignment error: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})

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
    """API endpoint for operators to take cases"""
    if request.method == 'POST':
        try:
            # Check if it's JSON data (from operator dashboard)
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                report_id = data.get('report_id')
                report_type = data.get('report_type')
                operator_id = data.get('assigned_operator_id')
            else:
                # Fallback to form data
                report_id = request.POST.get('report_id')
                report_type = request.POST.get('report_type', 'fire')  # default to fire if not specified
                operator_id = request.user.id
            
            if not report_id:
                return JsonResponse({'success': False, 'error': 'Report ID is required'})
            
            # Update Firebase first
            try:
                collection_name = f"{report_type}_reports"
                fire_reports_ref = db.collection(collection_name).document(str(report_id))
                
                update_data = {
                    'operator_status': 'assigned',
                    'assigned_operator_id': str(operator_id),
                    'assigned_operator_name': f"{request.user.first_name} {request.user.last_name}",
                    'assignment_timestamp': firestore.SERVER_TIMESTAMP
                }
                
                fire_reports_ref.update(update_data)
                print(f"✅ Firebase updated for {report_type} report {report_id}")
                
            except Exception as firebase_error:
                print(f"❌ Firebase error: {firebase_error}")
                return JsonResponse({'success': False, 'error': f'Firebase update failed: {str(firebase_error)}'})
            
            # Also try to update Django model if it exists
            try:
                if report_type == 'fire':
                    report = FireReport.objects.get(id=report_id)
                elif report_type == 'medical':
                    report = MedicalReport.objects.get(id=report_id)
                elif report_type == 'police':
                    report = PoliceReport.objects.get(id=report_id)
                else:
                    # If report type not recognized, just return success for Firebase update
                    return JsonResponse({'success': True, 'message': 'Case assigned successfully'})
                
                if report.operator_status != 'assigned':
                    report.operator_status = 'assigned'
                    report.assigned_operator = request.user
                    report.save()
                    print(f"✅ Django model updated for {report_type} report {report_id}")
                    
            except Exception as django_error:
                print(f"⚠️ Django model update failed (continuing anyway): {django_error}")
                # Don't fail the entire operation if Django model update fails
            
            if request.content_type == 'application/json':
                return JsonResponse({'success': True, 'message': 'Case assigned successfully'})
            else:
                return redirect(request.META.get('HTTP_REFERER', '/'))
                
        except Exception as e:
            print(f"❌ Assignment error: {str(e)}")
            if request.content_type == 'application/json':
                return JsonResponse({'success': False, 'error': str(e)})
            else:
                return redirect(request.META.get('HTTP_REFERER', '/'))
    
    return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

@csrf_exempt
@require_http_methods(["POST"])
def mark_station_assigned(request):
    """API endpoint to assign station to a report in Django database"""
    try:
        data = json.loads(request.body)
        report_id = data.get('report_id')
        report_type = data.get('report_type', 'fire')  # default to fire
        station_id = data.get('station_id')
        station_name = data.get('station_name')
        
        if not all([report_id, station_id]):
            return JsonResponse({'success': False, 'error': 'Report ID and Station ID are required'}, status=400)
        
        print(f"🏢 Updating Django database: {report_type} report {report_id} -> station {station_id}")
        
        # Update Django model based on report type
        try:
            if report_type == 'fire':
                from emergencyReport.models import FireReport
                from firestation.models import FireStation
                
                # Find the Django report and station
                try:
                    # Try to find by ID first
                    report = FireReport.objects.get(id=report_id)
                except FireReport.DoesNotExist:
                    # If not found by ID, this might be a Firebase-only report
                    print(f"⚠️ FireReport with ID {report_id} not found in Django database")
                    return JsonResponse({'success': True, 'message': 'Firebase updated, Django report not found'})
                
                try:
                    station = FireStation.objects.get(station_id=station_id)
                except FireStation.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Fire station {station_id} not found'}, status=404)
                
                # Update the report with assigned station
                report.assigned_station = station
                report.save()
                
                print(f"✅ Django FireReport {report_id} assigned to station {station_name}")
                
            elif report_type == 'medical':
                # For medical reports, you might need to add station assignment logic
                print(f"⚠️ Medical report station assignment not yet implemented")
                return JsonResponse({'success': True, 'message': 'Medical station assignment not implemented'})
                
            elif report_type == 'police':
                # For police reports, you might need to add station assignment logic  
                print(f"⚠️ Police report station assignment not yet implemented")
                return JsonResponse({'success': True, 'message': 'Police station assignment not implemented'})
            
            else:
                return JsonResponse({'success': False, 'error': f'Unknown report type: {report_type}'}, status=400)
                
        except Exception as model_error:
            print(f"❌ Django model update error: {model_error}")
            return JsonResponse({'success': False, 'error': f'Database update failed: {str(model_error)}'}, status=500)
        
        return JsonResponse({
            'success': True, 
            'message': f'Station {station_name} assigned successfully to {report_type} report'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        print(f"❌ Station assignment error: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def assign_nearest_medical_driver(request):
    """API endpoint to find and assign the nearest available medical driver to a report"""
    try:
        data = json.loads(request.body)
        report_id = data.get('report_id')
        latitude = float(data.get('latitude'))
        longitude = float(data.get('longitude'))
        
        if not all([report_id, latitude, longitude]):
            return JsonResponse({'success': False, 'error': 'Missing required parameters'}, status=400)
        
        # Get all available medical drivers (those with hospital assignments)
        medical_drivers = eunitDriver.objects.filter(
            hospital__isnull=False,  # Must be registered under a hospital
            is_available=True        # Must be available
        ).select_related('hospital')
        
        if not medical_drivers.exists():
            return JsonResponse({'success': False, 'error': 'No available medical drivers found'}, status=404)
        
        # Calculate distances and find nearest
        nearest_driver = None
        min_distance = float('inf')
        
        for driver in medical_drivers:
            if driver.latitude and driver.longitude:
                # Calculate distance using geopy
                distance = geopy_distance(
                    (latitude, longitude), 
                    (driver.latitude, driver.longitude)
                ).kilometers
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_driver = driver
        
        if not nearest_driver:
            return JsonResponse({'success': False, 'error': 'No nearby medical drivers with valid coordinates'}, status=404)
        
        # Get current operator
        current_operator = request.user
        
        # Update Firebase with the assigned driver
        try:
            medical_reports_ref = db.collection('medical_reports').document(report_id)
            update_data = {
                'assigned_driver_id': nearest_driver.id,
                'assigned_driver_name': f"{nearest_driver.first_name} {nearest_driver.last_name}",
                'assigned_hospital_id': nearest_driver.hospital.hospital_id,
                'assigned_hospital_name': nearest_driver.hospital.name,
                'assigned_operator_id': current_operator.id,
                'assigned_operator_name': f"{current_operator.first_name} {current_operator.last_name}",
                'distance_km': round(min_distance, 2),
                'operator_status': 'assigned',
                'driver_assigned_at': firestore.SERVER_TIMESTAMP,
                'updated_at': firestore.SERVER_TIMESTAMP
            }
            
            medical_reports_ref.update(update_data)
            print(f"🏥 Assigned nearest medical driver {nearest_driver.first_name} {nearest_driver.last_name} ({min_distance:.2f} km) to report {report_id}")
            
        except Exception as firebase_error:
            print(f"❌ Firebase update error: {firebase_error}")
            return JsonResponse({'success': False, 'error': 'Failed to update assignment'}, status=500)
        
        # Update Django database
        try:
            medical_report = MedicalReport.objects.get(id=report_id)
            medical_report.assigned_driver = nearest_driver
            medical_report.assigned_hospital = nearest_driver.hospital
            medical_report.assigned_operator = current_operator
            medical_report.operator_status = 'assigned'
            medical_report.save()
            print(f"✅ Django MedicalReport {report_id} updated with driver assignment")
            
        except MedicalReport.DoesNotExist:
            print(f"⚠️ MedicalReport with ID {report_id} not found in Django database")
        except Exception as django_error:
            print(f"❌ Django model update error: {django_error}")
        
        # Mark driver as unavailable in Django
        nearest_driver.is_available = False
        nearest_driver.save()
        print(f"✅ Driver {nearest_driver.first_name} {nearest_driver.last_name} marked as unavailable in Django")
        
        # Also mark driver as unavailable in Firebase
        try:
            driver_ref = db.collection('drivers').document(str(nearest_driver.id))
            driver_ref.set({
                'id': nearest_driver.id,
                'first_name': nearest_driver.first_name,
                'last_name': nearest_driver.last_name,
                'phone_number': nearest_driver.phone_number,
                'unit_id': nearest_driver.unit_id,
                'is_available': False,
                'hospital_id': nearest_driver.hospital.hospital_id if nearest_driver.hospital else None,
                'hospital_name': nearest_driver.hospital.name if nearest_driver.hospital else None,
                'service_type': 'medical',
                'latitude': nearest_driver.latitude,
                'longitude': nearest_driver.longitude,
                'updated_at': firestore.SERVER_TIMESTAMP
            }, merge=True)
            print(f"✅ Driver {nearest_driver.first_name} {nearest_driver.last_name} marked as unavailable in Firebase")
            
        except Exception as firebase_driver_error:
            print(f"⚠️ Failed to update driver availability in Firebase: {firebase_driver_error}")
            # Don't fail the entire operation if Firebase driver update fails
        
        return JsonResponse({
            'success': True,
            'driver_id': nearest_driver.id,
            'driver_name': f"{nearest_driver.first_name} {nearest_driver.last_name}",
            'hospital_name': nearest_driver.hospital.name,
            'distance_km': round(min_distance, 2),
            'phone_number': nearest_driver.phone_number,
            'unit_id': nearest_driver.unit_id,
            'message': f'Successfully assigned {nearest_driver.first_name} {nearest_driver.last_name} from {nearest_driver.hospital.name}'
        })
        
    except ValueError as e:
        return JsonResponse({'success': False, 'error': 'Invalid latitude or longitude'}, status=400)
    except Exception as e:
        print(f"❌ Error in assign_nearest_medical_driver: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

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
            messages.success(request, 'Your password was successfully updated!')
            return redirect('operator_dashboard')
        else:
            messages.error(request, ' Please correct the error below.')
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
            # ✅ Extract lat/lng/address from POST manually
            station.latitude = request.POST.get('latitude')
            station.longitude = request.POST.get('longitude')
            station.address = request.POST.get('address')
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
@login_required
def assign_medical_report(request, report_id):
    if request.method != 'POST':
        return redirect('operator_dashboard')

    # Fetch the medical report
    report = get_object_or_404(MedicalReport, id=report_id)

    if report.assigned_driver:
        messages.warning(request, "This report is already assigned.")
        return redirect('operator_dashboard')

    report_location = (report.location.latitude, report.location.longitude)

    # 🔍 Find all available ambulance drivers
    drivers = eunitDriver.objects.filter(
        hospital__isnull=False,
        is_available=True,
        latitude__isnull=False,
        longitude__isnull=False
    )
    print(f"🔍 Found {drivers.count()} available drivers")

    if not drivers.exists():
        messages.error(request, " No available ambulance drivers found.")
        return redirect('operator_dashboard')

    # Find the closest driver using geopy
    closest_driver = min(
        drivers,
        key=lambda d: geopy_distance(report_location, (d.latitude, d.longitude)).km #lamba .d driver object is short inline function to store object rather than value of distance
    )
    distance_km = geopy_distance(report_location, (closest_driver.latitude, closest_driver.longitude)).km
    print(f" Closest driver: {closest_driver.username} at {distance_km:.2f} km")

    # Check if driver is available for assignment
    from eunit.utils import is_driver_available_for_assignment
    is_available, message, current_assignment = is_driver_available_for_assignment(closest_driver.id)
    
    if not is_available:
        messages.error(request, f"❌ Driver assignment failed: {message}")
        return redirect('operator_dashboard')

    # Assign driver to report
    report.assigned_driver = closest_driver
    report.assigned_operator = request.user
    report.operator_status = 'assigned'
    report.save()

    # Mark driver as unavailable in Django
    closest_driver.is_available = False
    closest_driver.save()
    
    # Also mark driver as unavailable in Firebase
    try:
        driver_ref = db.collection('drivers').document(str(closest_driver.id))
        driver_ref.set({
            'id': closest_driver.id,
            'first_name': closest_driver.first_name,
            'last_name': closest_driver.last_name,
            'phone_number': closest_driver.phone_number,
            'unit_id': closest_driver.unit_id,
            'is_available': False,
            'hospital_id': closest_driver.hospital.hospital_id if closest_driver.hospital else None,
            'hospital_name': closest_driver.hospital.name if closest_driver.hospital else None,
            'service_type': 'medical',
            'latitude': closest_driver.latitude,
            'longitude': closest_driver.longitude,
            'updated_at': firestore.SERVER_TIMESTAMP
        }, merge=True)
        print(f"✅ Driver {closest_driver.first_name} {closest_driver.last_name} marked as unavailable in Firebase")
        
    except Exception as firebase_driver_error:
        print(f"⚠️ Failed to update driver availability in Firebase: {firebase_driver_error}")
        # Don't fail the entire operation if Firebase driver update fails

    # ✅ Update Firestore
    db = firestore.client()
    db.collection("medical_reports").document(str(report.id)).update({
        "assigned_driver": closest_driver.username,
        "driver_latitude": closest_driver.latitude,
        "driver_longitude": closest_driver.longitude,
        "status": report.status,
        "operator": request.user.username,
        "operator_status": report.operator_status,
        "assignment_timestamp": firestore.SERVER_TIMESTAMP,
    })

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
        f"Assigned driver {closest_driver.username} (distance: {distance_km:.2f} km)"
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


from SHUROKKHA.firebase_config import db
@csrf_exempt
@login_required

def assign_fire_report(request, report_id):
    if request.method != 'POST':
        return redirect('operator_dashboard')

    # Fetch the fire report
    report = get_object_or_404(FireReport, id=report_id)

    # Check if already assigned
    if report.assigned_station:
        messages.warning(request, "This fire report is already assigned to a station.")
        return redirect('operator_dashboard')

    user_lat = report.location.latitude
    user_lon = report.location.longitude

    # Find the nearest fire station
    def find_nearest_fire_station(user_lat, user_lon):
        user_location = (user_lat, user_lon)
        min_distance = float("inf")
        closest_station = None

        for station in FireStation.objects.all():
            station_location = (station.location.latitude, station.location.longitude)
            dist = geopy_distance(user_location, station_location).km
            if dist < min_distance:
                min_distance = dist
                closest_station = station

        return closest_station, round(min_distance, 2)


    user = report.submitted_by

    assigned_station, distance_km = find_nearest_fire_station(user_lat, user_lon)
    report.assigned_station = assigned_station
    report.status = 'pending'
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
    report.assigned_operator = request.user
    report.save()

        # ✅ Firestore update
    db = firestore.client()
    db.collection("fire_reports").document(str(report.id)).update({
            "assigned_station": assigned_station.name if assigned_station else None,
            "station_latitude": assigned_station.location.latitude,
            "station_longitude": assigned_station.location.longitude,
            "status": report.status,
            "operator_status": report.operator_status,
            "operator": request.user.username,
            "assignment_timestamp": firestore.SERVER_TIMESTAMP,
        })

    messages.success(request, f"Assigned to {assigned_station.name} ({distance_km} km away)")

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


@csrf_exempt
def operator_user_info_api(request, user_id):
    """API endpoint to get user information for operator dashboard"""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Not authenticated"}, status=401)
    
    try:
        from app_auth.models import AppUser
        user = AppUser.objects.get(id=user_id)
        
        user_data = {
            'first_name': user.first_name or '',
            'last_name': user.last_name or '',
            'email': user.email or '',
            'phone_number': user.phone_number or '',
            'date_of_birth': user.date_of_birth.isoformat() if user.date_of_birth else None,
            'nid_number': user.nid_number or '',
            'address': user.address or '',
            'emergency_contact_1': user.emergency_contact1 or '',
            'emergency_contact_2': user.emergency_contact2 or '',
            'emergency_contact_3': user.emergency_contact3 or '',
            'blood_group': user.blood_group or '',
            'health_conditions': user.health_conditions or '',
            'allergies': user.allergies or '',
            'rating': user.rating if user.rating is not None else 0,
            'nid_front_image': user.nid_front_image.url if user.nid_front_image else None,
            'selfie_image': user.selfie_image.url if user.selfie_image else None,
        }
        
        return JsonResponse({
            'success': True,
            'user': user_data
        })
        
    except AppUser.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'User not found'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
