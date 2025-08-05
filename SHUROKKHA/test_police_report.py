#!/usr/bin/env python
"""
Test script for police report endpoint
"""
import requests
import json

# Test data for police report
test_data = {
    "description": "Test police report - suspicious activity near park",
    "location": "Test Park, Dhaka",
    "priority": "medium",
    "latitude": 23.7500,  # Close to our test police station
    "longitude": 90.3800,
    "is_anonymous": False,
    "submitted_by": 1,  # Assuming user ID 1 exists
    "emergency_contact": "+8801234567890"
}

# Test endpoint
url = "http://127.0.0.1:8000/api/users/emergency/submit-police-report/"

try:
    print("Testing police report submission...")
    print(f"URL: {url}")
    print(f"Data: {json.dumps(test_data, indent=2)}")
    
    response = requests.post(url, json=test_data)
    
    print(f"\nResponse Status: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    
    if response.status_code == 201:
        result = response.json()
        print(f"✅ SUCCESS! Police report created:")
        print(json.dumps(result, indent=2))
        
        # Check if station was assigned
        if 'assigned_station' in result:
            print(f"\n🏢 Assigned to station: {result['assigned_station']}")
        else:
            print("\n👮 Report assigned to operator for verification")
            
    else:
        print(f"❌ ERROR: {response.status_code}")
        try:
            error_data = response.json()
            print(json.dumps(error_data, indent=2))
        except:
            print(response.text)
            
except requests.ConnectionError:
    print("❌ Connection Error: Make sure Django server is running on http://127.0.0.1:8000")
except Exception as e:
    print(f"❌ Error: {str(e)}")
