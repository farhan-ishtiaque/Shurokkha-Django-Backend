import os
import firebase_admin
from firebase_admin import credentials, firestore

# Get the absolute path to the JSON file
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Go up one level
FIREBASE_KEY_PATH = os.path.join(BASE_DIR, 'serviceAccountKey.json')

# Initialize Firebase Admin SDK
try:
    if not firebase_admin._apps:
        if os.path.exists(FIREBASE_KEY_PATH):
            cred = credentials.Certificate(FIREBASE_KEY_PATH)
            firebase_admin.initialize_app(cred)
            print(f"✅ Firebase initialized successfully with key: {FIREBASE_KEY_PATH}")
        else:
            print(f"❌ Firebase service account key not found at: {FIREBASE_KEY_PATH}")
            print("🔍 Please ensure serviceAccountKey.json exists in the project root")
            # Initialize with default credentials or skip Firebase features
            db = None
    else:
        print("✅ Firebase already initialized")
except Exception as e:
    print(f"❌ Firebase initialization error: {e}")
    db = None

# Firestore client
if 'db' not in locals():
    try:
        db = firestore.client()
        print("✅ Firestore client created successfully")
    except Exception as e:
        print(f"❌ Failed to create Firestore client: {e}")
        db = None
