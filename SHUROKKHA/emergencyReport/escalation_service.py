"""
Medical Emergency Escalation Service

This service handles the automatic escalation of medical reports based on category:
- Ordinary: Auto-complete immediately with AI advice
- Moderate: Send to hospitals, escalate to operator after 10 minutes if no acceptance
- Serious: Send to both hospitals and operator immediately
"""

from django.utils import timezone
from datetime import timedelta
from .models import MedicalReport
from firebase_admin import firestore
from SHUROKKHA.firebase_config import db
import logging

logger = logging.getLogger(__name__)

def handle_medical_report_by_category(report):
    """
    Handle medical report based on its category classification
    """
    try:
        if report.category == 'ordinary':
            # Auto-complete ordinary cases immediately
            report.status = 'completed'
            report.save()
            
            # Update Firestore
            db.collection('medical_reports').document(str(report.id)).update({
                'status': 'completed',
                'completed_at': firestore.SERVER_TIMESTAMP,
                'auto_completed': True,
                'completion_reason': 'Ordinary case - self-care sufficient'
            })
            
            logger.info(f"Medical report {report.id} auto-completed (ordinary case)")
            return {
                'action': 'auto_completed',
                'message': 'Case classified as ordinary and auto-completed',
                'ai_advice': report.ai_advice
            }
            
        elif report.category == 'serious':
            # Send serious cases to both operator and hospitals immediately
            send_to_operator_dashboard(report)
            send_to_all_hospitals(report)
            
            # Update Firestore with serious flag
            db.collection('medical_reports').document(str(report.id)).update({
                'sent_to_operator': True,
                'sent_to_hospitals': True,
                'escalation_level': 'immediate',
                'serious_case': True
            })
            
            logger.info(f"Medical report {report.id} sent to operator and hospitals (serious case)")
            return {
                'action': 'escalated_immediate',
                'message': 'Serious case - sent to operator and hospitals',
                'escalation_level': 'immediate'
            }
            
        elif report.category == 'moderate':
            # Moderate cases: Send to hospitals first, schedule escalation
            schedule_escalation_check(report)
            
            logger.info(f"Medical report {report.id} sent to hospitals (moderate case)")
            return {
                'action': 'sent_to_hospitals',
                'message': 'Moderate case - sent to nearby hospitals',
                'escalation_scheduled': True
            }
            
    except Exception as e:
        logger.error(f"Error handling medical report {report.id}: {str(e)}")
        return {
            'action': 'error',
            'message': f'Error processing report: {str(e)}'
        }

def send_to_operator_dashboard(report):
    """
    Send medical report to operator dashboard in Firestore
    """
    try:
        # Add to operator dashboard collection
        db.collection('operator_dashboard').collection('medical_reports').document(str(report.id)).set({
            'description': report.description,
            'address': report.location.address if report.location else '',
            'latitude': report.location.latitude if report.location else None,
            'longitude': report.location.longitude if report.location else None,
            'timestamp': firestore.SERVER_TIMESTAMP,
            'status': report.status,
            'user_id': report.submitted_by.id,
            'category': report.category,
            'ai_advice': report.ai_advice,
            'operator_status': 'registered',
            'report_id': report.id,
            'escalated_at': firestore.SERVER_TIMESTAMP,
            'escalation_reason': 'serious_case' if report.category == 'serious' else 'no_hospital_acceptance'
        })
        
        # Update main report document
        db.collection('medical_reports').document(str(report.id)).update({
            'sent_to_operator': True,
            'operator_escalation_time': firestore.SERVER_TIMESTAMP
        })
        
        logger.info(f"Medical report {report.id} sent to operator dashboard")
        
    except Exception as e:
        logger.error(f"Error sending report {report.id} to operator: {str(e)}")

def send_to_all_hospitals(report):
    """
    Send medical report to all hospitals (for serious cases)
    """
    try:
        from medical.models import Hospital
        from geopy.distance import distance as geopy_distance
        
        user_location = (report.location.latitude, report.location.longitude)
        
        for hospital in Hospital.objects.select_related('location').all():
            if hospital.location:
                hospital_location = (hospital.location.latitude, hospital.location.longitude)
                dist = geopy_distance(user_location, hospital_location).km
                
                # Send to hospital inbox
                db.collection("hospital_inbox").document(hospital.hospital_id).collection("reports").document(str(report.id)).set({
                    "description": report.description,
                    "address": report.location.address,
                    "latitude": report.location.latitude,
                    "longitude": report.location.longitude,
                    "timestamp": firestore.SERVER_TIMESTAMP,
                    "status": report.status,
                    "user_id": report.submitted_by.id,
                    "category": report.category,
                    "ai_advice": report.ai_advice,
                    "operator_status": report.operator_status,
                    "report_id": report.id,
                    "hospital_id": hospital.hospital_id,
                    "distance_km": round(dist, 2),
                    "serious_case": True
                })
                
        logger.info(f"Medical report {report.id} sent to all hospitals")
        
    except Exception as e:
        logger.error(f"Error sending report {report.id} to hospitals: {str(e)}")

def schedule_escalation_check(report):
    """
    Schedule escalation check for moderate cases (10 minutes)
    This would typically be handled by a background task (Celery)
    For now, we'll store the escalation time in Firestore
    """
    try:
        escalation_time = timezone.now() + timedelta(minutes=10)
        
        # Store escalation schedule in Firestore
        db.collection('escalation_schedule').document(str(report.id)).set({
            'report_id': report.id,
            'escalation_time': escalation_time,
            'category': report.category,
            'status': 'scheduled',
            'created_at': firestore.SERVER_TIMESTAMP
        })
        
        # Update main report with escalation info
        db.collection('medical_reports').document(str(report.id)).update({
            'escalation_scheduled': True,
            'escalation_time': escalation_time
        })
        
        logger.info(f"Escalation scheduled for report {report.id} at {escalation_time}")
        
    except Exception as e:
        logger.error(f"Error scheduling escalation for report {report.id}: {str(e)}")

def check_and_escalate_moderate_cases(dry_run=False):
    """
    Check for moderate cases that haven't been accepted by hospitals after 10 minutes
    This should be run as a periodic task (every minute)
    
    Args:
        dry_run (bool): If True, only return what would be escalated without actually escalating
        
    Returns:
        List of results for each escalation action
    """
    results = []
    
    try:
        current_time = timezone.now()
        
        # Get scheduled escalations that are due
        escalations = db.collection('escalation_schedule').where('status', '==', 'scheduled').stream()
        
        for escalation_doc in escalations:
            escalation_data = escalation_doc.to_dict()
            escalation_time = escalation_data.get('escalation_time')
            
            if escalation_time and escalation_time <= current_time:
                report_id = escalation_data.get('report_id')
                
                try:
                    report = MedicalReport.objects.get(id=report_id)
                    
                    # Check if report is still pending (not accepted by any hospital)
                    if report.status == 'pending' and not report.assigned_hospital:
                        result = {
                            'report_id': report_id,
                            'action': 'escalated_to_operator',
                            'category': report.category,
                            'age_minutes': int((current_time - report.created_at).total_seconds() / 60)
                        }
                        
                        if not dry_run:
                            # Escalate to operator
                            send_to_operator_dashboard(report)
                            
                            # Mark escalation as completed
                            db.collection('escalation_schedule').document(str(report_id)).update({
                                'status': 'escalated',
                                'escalated_at': firestore.SERVER_TIMESTAMP
                            })
                            
                            logger.info(f"Escalated moderate case {report_id} to operator after 10 minutes")
                        
                        results.append(result)
                        
                    else:
                        result = {
                            'report_id': report_id,
                            'action': 'escalation_cancelled_case_accepted',
                            'category': report.category,
                            'assigned_hospital': report.assigned_hospital.name if report.assigned_hospital else None
                        }
                        
                        if not dry_run:
                            # Case was accepted, mark escalation as cancelled
                            db.collection('escalation_schedule').document(str(report_id)).update({
                                'status': 'cancelled',
                                'cancelled_at': firestore.SERVER_TIMESTAMP,
                                'reason': 'case_accepted_by_hospital'
                            })
                            
                            logger.info(f"Escalation cancelled for report {report_id} - case accepted by hospital")
                        
                        results.append(result)
                        
                except MedicalReport.DoesNotExist:
                    logger.error(f"Report {report_id} not found for escalation")
                    results.append({
                        'report_id': report_id,
                        'action': 'error_report_not_found'
                    })
                    
    except Exception as e:
        logger.error(f"Error checking escalations: {str(e)}")
        
    return results

def get_escalation_status(report_id):
    """
    Get escalation status for a specific report
    """
    try:
        escalation_doc = db.collection('escalation_schedule').document(str(report_id)).get()
        
        if escalation_doc.exists:
            return escalation_doc.to_dict()
        else:
            return None
            
    except Exception as e:
        logger.error(f"Error getting escalation status for report {report_id}: {str(e)}")
        return None
