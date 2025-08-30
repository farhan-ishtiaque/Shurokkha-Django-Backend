"""
Firestore utility functions for real-time syncing of emergency dispatch data
"""
import os
import firebase_admin
from firebase_admin import credentials, firestore
from datetime import datetime
import logging

# Setup logger
logger = logging.getLogger(__name__)

# Initialize Firestore client with service account
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVICE_ACCOUNT_PATH = os.path.join(BASE_DIR, '..', 'serviceAccountKey.json')  # Adjust path if needed

try:
    if not firebase_admin._apps:  # Prevent reinitialization
        cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred)
    db = firestore.client()
except Exception as e:
    logger.warning(f"Firestore initialization failed: {e}")
    db = None

def sync_driver_location_to_firestore(driver, is_available=None, on_duty=False):
    """
    Sync driver location and status to Firestore
    """
    if not db:
        logger.warning("Firestore not available")
        return False

    try:
        unit_type = 'general'
        if hasattr(driver, 'hospital') and driver.hospital:
            unit_type = 'medical'
        elif hasattr(driver, 'fire') and driver.fire:
            unit_type = 'fire'

        status = 'on-duty' if on_duty else (
            'available' if (is_available if is_available is not None else driver.is_available) else 'unavailable'
        )

        location_data = {
            'latitude': float(driver.latitude) if driver.latitude else None,
            'longitude': float(driver.longitude) if driver.longitude else None,
            'status': status,
            'unit_type': unit_type,
            'unit_id': driver.unit_id,
            'driver_name': f"{driver.first_name} {driver.last_name}",
            'phone_number': driver.phone_number,
            'last_updated': firestore.SERVER_TIMESTAMP,
            'hospital_name': getattr(driver.hospital, 'name', None),
            'fire_station_name': getattr(driver.fire, 'name', None),
        }


        location_data = {k: v for k, v in location_data.items() if v is not None}

        # Only update medical_drivers collection for medical drivers
        if unit_type == 'medical':
            db.collection('medical_drivers').document(str(driver.id)).update(location_data)
            logger.info(f"Synced medical driver {driver.id} location to Firestore (medical_drivers)")
        else:
            logger.info(f"Driver {driver.id} is not a medical driver, location not updated in Firestore.")
        return True

    except Exception as e:
        logger.error(f"Failed to sync driver location to Firestore: {e}")
        return False

def sync_report_status_to_firestore(report, report_type):
    """
    Sync report status to Firestore
    """
    if not db:
        logger.warning("Firestore not available")
        return False

    try:
        collection_name = f"{report_type}_reports"
        status_data = {
            'status': report.status,
            'updated_at': firestore.SERVER_TIMESTAMP,
        }

        if report.assigned_driver:
            driver = report.assigned_driver
            status_data['assigned_driver'] = {
                'driver_id': driver.id,
                'name': f"{driver.first_name} {driver.last_name}",
                'unit_id': driver.unit_id,
                'latitude': float(driver.latitude) if driver.latitude else None,
                'longitude': float(driver.longitude) if driver.longitude else None,
                'status': 'on-duty',
                'phone_number': driver.phone_number,
            }
            sync_driver_location_to_firestore(driver, on_duty=True)

        # Update main reports collection
        db.collection(collection_name).document(str(report.id)).update(status_data)
        print(f"🔄 Updated {collection_name} document {report.id} with status: {report.status}")
        
        # ALSO UPDATE HOSPITAL_INBOX for medical reports so dashboard sees changes
        if report_type == 'medical' and hasattr(report, 'assigned_hospital') and report.assigned_hospital:
            try:
                hospital_id = report.assigned_hospital.hospital_id
                print(f"🏥 Updating hospital_inbox for hospital {hospital_id}, report {report.id} with status: {report.status}")
                db.collection('hospital_inbox').document(str(hospital_id)).collection('reports').document(str(report.id)).update(status_data)
                print(f"✅ Successfully updated hospital_inbox for hospital {hospital_id}")
                logger.info(f"Updated hospital_inbox for hospital {hospital_id} with medical report {report.id} status")
            except Exception as hospital_error:
                print(f"❌ Failed to update hospital_inbox: {hospital_error}")
                logger.warning(f"Failed to update hospital_inbox: {hospital_error}")
        else:
            print(f"ℹ️ Not updating hospital_inbox - report_type: {report_type}, has assigned_hospital: {hasattr(report, 'assigned_hospital') and report.assigned_hospital}")
        
        logger.info(f"Synced {report_type} report {report.id} status to Firestore")
        return True

    except Exception as e:
        logger.error(f"Failed to sync report status to Firestore: {e}")
        return False

def sync_driver_assignment_to_firestore(report, report_type, driver):
    """
    Sync driver assignment to a report
    """
    if not db:
        logger.warning("Firestore not available")
        return False

    try:
        collection_name = f"{report_type}_reports"
        assignment_data = {
            'assigned_driver': {
                'driver_id': driver.id,
                'name': f"{driver.first_name} {driver.last_name}",
                'unit_id': driver.unit_id,
                'latitude': float(driver.latitude) if driver.latitude else None,
                'longitude': float(driver.longitude) if driver.longitude else None,
                'status': 'on-duty',
                'phone_number': driver.phone_number,
            },
            'status': 'assigned' if report.status == 'pending' else report.status,
            'updated_at': firestore.SERVER_TIMESTAMP,
        }

        db.collection(collection_name).document(str(report.id)).update(assignment_data)
        sync_driver_location_to_firestore(driver, on_duty=True)
        logger.info(f"Synced driver assignment for {report_type} report {report.id} to Firestore")
        return True

    except Exception as e:
        logger.error(f"Failed to sync driver assignment to Firestore: {e}")
        return False

def create_report_in_firestore(report, report_type):
    """
    Create a new report document in Firestore
    """
    if not db:
        logger.warning("Firestore not available")
        return False

    try:
        collection_name = f"{report_type}_reports"

        report_data = {
            'id': report.id,
            'description': report.description,
            'status': report.status,
            'timestamp': report.timestamp,
            'created_at': firestore.SERVER_TIMESTAMP,
            'updated_at': firestore.SERVER_TIMESTAMP,
        }

        if report.location:
            report_data['location'] = {
                'address': report.location.address,
                'latitude': float(report.location.latitude),
                'longitude': float(report.location.longitude),
            }

        if report.submitted_by:
            report_data['submitted_by'] = {
                'name': f"{report.submitted_by.first_name} {report.submitted_by.last_name}",
                'phone_number': report.submitted_by.phone_number,
                'address': report.submitted_by.address,
            }

        # Add assigned station information (critical for firestation dashboard)
        if hasattr(report, 'assigned_station') and report.assigned_station:
            report_data['assigned_station'] = report.assigned_station.name
            report_data['assigned_station_id'] = str(report.assigned_station.station_id)
        elif hasattr(report, 'assigned_hospital') and report.assigned_hospital:
            report_data['assigned_hospital'] = report.assigned_hospital.name
            report_data['assigned_hospital_id'] = str(report.assigned_hospital.hospital_id)

        # Add location fields at top level for easier querying
        if report.location:
            report_data['address'] = report.location.address
            report_data['latitude'] = float(report.location.latitude)
            report_data['longitude'] = float(report.location.longitude)

        # Add user ID for easier tracking
        if report.submitted_by:
            report_data['user_id'] = report.submitted_by.id

        if report_type == 'medical' and hasattr(report, 'category'):
            report_data['category'] = report.category
            if hasattr(report, 'ai_advice'):
                report_data['ai_advice'] = report.ai_advice
        elif report_type == 'police':
            if hasattr(report, 'anonymous'):
                report_data['anonymous'] = report.anonymous
            if hasattr(report, 'category'):
                report_data['category'] = report.category

        if report.assigned_driver:
            driver = report.assigned_driver
            report_data['assigned_driver'] = {
                'driver_id': driver.id,
                'name': f"{driver.first_name} {driver.last_name}",
                'unit_id': driver.unit_id,
                'latitude': float(driver.latitude) if driver.latitude else None,
                'longitude': float(driver.longitude) if driver.longitude else None,
                'status': 'on-duty',
                'phone_number': driver.phone_number,
            }

        db.collection(collection_name).document(str(report.id)).set(report_data)
        logger.info(f"Created {report_type} report {report.id} in Firestore")
        return True

    except Exception as e:
        logger.error(f"Failed to create report in Firestore: {e}")
        return False

def remove_driver_from_duty(driver_id):
    """
    Mark driver as available in Firestore
    """
    if not db:
        logger.warning("Firestore not available")
        return False

    try:
        # Try to update medical_drivers first
        db.collection('medical_drivers').document(str(driver_id)).update({
            'status': 'available',
            'last_updated': firestore.SERVER_TIMESTAMP,
        })
        logger.info(f"Updated medical driver {driver_id} status to available in Firestore (medical_drivers)")
        return True

    except Exception as e:
        logger.error(f"Failed to update medical driver status in Firestore: {e}")
        return False
