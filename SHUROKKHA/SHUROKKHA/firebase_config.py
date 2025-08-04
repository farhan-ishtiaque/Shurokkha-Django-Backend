import firebase_admin
from firebase_admin import credentials, firestore

# Path to the downloaded JSON key
cred = credentials.Certificate("shurokkha-d4430-firebase-adminsdk-fbsvc-e310e76343.json")

# Initialize Firebase app once
firebase_admin.initialize_app(cred)

# Firestore client
db = firestore.client()
