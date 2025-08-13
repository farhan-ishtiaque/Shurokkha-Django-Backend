"""
Utility functions for driver assignment validation and management
"""
from eunit.models import eunitDriver
from emergencyReport.models import FireReport, MedicalReport, PoliceReport


def is_driver_available_for_assignment(driver_id):
    """
    Check if a driver is available for new assignment
    Returns (is_available: bool, message: str, current_assignment: dict or None)
    """
    try:
        driver = eunitDriver.objects.get(id=driver_id)
        
        # Check driver's availability flag first
        if not driver.is_available:
            return False, "Driver is currently marked as unavailable", None
        
        # Check for active assignments across all report types
        current_assignment = get_driver_current_assignment(driver_id)
        
        if current_assignment['has_assignment']:
            assignment_info = f"{current_assignment['report_type'].title()} Report #{current_assignment['report_id']} ({current_assignment['status']})"
            return False, f"Driver is already assigned to: {assignment_info}", current_assignment
        
        return True, "Driver is available for assignment", None
        
    except eunitDriver.DoesNotExist:
        return False, "Driver not found", None


def get_driver_current_assignment(driver_id):
    """
    Get current active assignment for a driver
    Returns dict with assignment details or {'has_assignment': False}
    """
    try:
        driver = eunitDriver.objects.get(id=driver_id)
        
        # Check each report type for active assignments (pending or accepted status)
        report_models = [
            (FireReport, 'fire'),
            (MedicalReport, 'medical'), 
            (PoliceReport, 'police')
        ]
        
        for model_class, report_type in report_models:
            active_report = model_class.objects.filter(
                assigned_driver=driver,
                status__in=['pending', 'accepted']
            ).first()
            
            if active_report:
                return {
                    'has_assignment': True,
                    'report_id': active_report.id,
                    'report_type': report_type,
                    'status': active_report.status,
                    'description': active_report.description[:100] + "..." if len(active_report.description) > 100 else active_report.description
                }
        
        return {'has_assignment': False}
        
    except eunitDriver.DoesNotExist:
        return {'has_assignment': False, 'error': 'Driver not found'}


def get_all_active_assignments():
    """
    Get all active assignments across all report types
    Useful for dashboard views
    """
    active_assignments = []
    
    # Fire reports
    fire_reports = FireReport.objects.filter(
        status__in=['pending', 'accepted'],
        assigned_driver__isnull=False
    ).select_related('assigned_driver')
    
    for report in fire_reports:
        active_assignments.append({
            'report_id': report.id,
            'report_type': 'fire',
            'status': report.status,
            'driver_id': report.assigned_driver.id,
            'driver_name': f"{report.assigned_driver.first_name} {report.assigned_driver.last_name}",
            'description': report.description[:50] + "..." if len(report.description) > 50 else report.description
        })
    
    # Medical reports
    medical_reports = MedicalReport.objects.filter(
        status__in=['pending', 'accepted'],
        assigned_driver__isnull=False
    ).select_related('assigned_driver')
    
    for report in medical_reports:
        active_assignments.append({
            'report_id': report.id,
            'report_type': 'medical',
            'status': report.status,
            'driver_id': report.assigned_driver.id,
            'driver_name': f"{report.assigned_driver.first_name} {report.assigned_driver.last_name}",
            'description': report.description[:50] + "..." if len(report.description) > 50 else report.description
        })
    
    # Police reports
    police_reports = PoliceReport.objects.filter(
        status__in=['pending', 'accepted'],
        assigned_driver__isnull=False
    ).select_related('assigned_driver')
    
    for report in police_reports:
        active_assignments.append({
            'report_id': report.id,
            'report_type': 'police',
            'status': report.status,
            'driver_id': report.assigned_driver.id,
            'driver_name': f"{report.assigned_driver.first_name} {report.assigned_driver.last_name}",
            'description': report.description[:50] + "..." if len(report.description) > 50 else report.description
        })
    
    return active_assignments


def release_driver_from_assignment(driver_id, reason="Assignment completed"):
    """
    Release a driver from their current assignment and mark as available
    """
    try:
        driver = eunitDriver.objects.get(id=driver_id)
        driver.is_available = True
        driver.save()
        
        # Update driver location status in Firestore
        from eunit.firestore_sync import sync_driver_location_to_firestore
        sync_driver_location_to_firestore(driver, is_available=True, on_duty=False)
        
        return True, f"Driver released: {reason}"
        
    except eunitDriver.DoesNotExist:
        return False, "Driver not found"
    except Exception as e:
        return False, f"Error releasing driver: {str(e)}"
