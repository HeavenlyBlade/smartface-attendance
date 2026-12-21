import base64
import json
import requests
import time
from pathlib import Path

# Create session
session = requests.Session()

# Login first
print("Logging in...")
login_resp = session.post('http://127.0.0.1:5000/login', 
                          data={'email': 'admin@sacli.edu.ph', 'password': 'admin'},
                          allow_redirects=False)
print(f'Login status: {login_resp.status_code}')

if login_resp.status_code not in (200, 302):
    print(f'Login failed: {login_resp.text[:200]}')
    exit(1)

# Load test image
with open('test_frame_1faces.jpg', 'rb') as f:
    image_b64 = base64.b64encode(f.read()).decode('utf-8')

print("\n" + "="*70)
print("Sending recognition request...")
print("="*70)
t_start = time.monotonic()

resp = session.post('http://127.0.0.1:5000/api/recognize', 
                    json={'image': image_b64, 'scanner_id': 'Test'},
                    timeout=30)

t_end = time.monotonic()
total_ms = (t_end - t_start) * 1000

print(f'\nStatus: {resp.status_code}')
print(f'Total CLIENT-SIDE time: {total_ms:.1f} ms')

if resp.status_code == 200:
    result = resp.json()
    faces = result.get("faces", [])
    print(f'Faces detected: {len(faces)}')
    for face in faces:
        print(f'  - {face.get("full_name")} (confidence: {face.get("confidence")})')
    
    print("\n" + "="*70)
    print("CHECK FLASK SERVER LOGS ABOVE FOR DETAILED TIMING:")
    print("Look for lines with '⏱️  TIMING'")
    print("="*70)
else:
    print(f'Response: {resp.text[:500]}')
