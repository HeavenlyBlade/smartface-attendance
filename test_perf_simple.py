"""
Simple performance test for face recognition API
"""
import base64
import json
import time
import requests
from pathlib import Path

def test_performance():
    base_url = "http://127.0.0.1:5000"
    
    # Login
    session = requests.Session()
    login_response = session.post(
        f"{base_url}/login",
        data={"username": "admin", "password": "admin"},
        allow_redirects=False
    )
    
    if login_response.status_code not in (200, 302):
        print(f"Login failed: {login_response.status_code}")
        return
    
    print("Login successful")
    
    # Find test image
    test_images = ["test_frame_1faces.jpg", "test_frame_2faces.jpg", "test_frame_3faces.jpg"]
    test_image = None
    for img in test_images:
        if Path(img).exists():
            test_image = img
            break
    
    if not test_image:
        print("No test images found")
        return
    
    print(f"Using test image: {test_image}")
    
    # Load image
    with open(test_image, "rb") as f:
        image_bytes = f.read()
    
    image_b64 = base64.b64encode(image_bytes).decode('utf-8')
    
    # Test recognition - 3 runs
    print("\nRunning 3 test requests:")
    times = []
    
    for i in range(3):
        payload = {
            "image": image_b64,
            "scanner_id": "Performance Test"
        }
        
        t_start = time.monotonic()
        response = session.post(
            f"{base_url}/api/recognize",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        t_end = time.monotonic()
        
        total_time_ms = (t_end - t_start) * 1000
        times.append(total_time_ms)
        
        if response.status_code == 200:
            result = response.json()
            faces = result.get("faces", [])
            print(f"  Run {i+1}: {total_time_ms:.1f} ms ({len(faces)} faces detected)")
        else:
            print(f"  Run {i+1}: FAILED ({response.status_code})")
    
    # Calculate stats
    if times:
        avg_time = sum(times) / len(times)
        first_time = times[0]
        subsequent_avg = sum(times[1:]) / len(times[1:]) if len(times) > 1 else 0
        
        print(f"\nResults:")
        print(f"  First request:  {first_time:.1f} ms")
        if len(times) > 1:
            print(f"  Subsequent avg: {subsequent_avg:.1f} ms")
        print(f"  Overall avg:    {avg_time:.1f} ms")
        
        # Performance assessment
        target = 500
        if subsequent_avg < target:
            print(f"\n*** PASS: Subsequent requests < {target}ms (cached model)")
        else:
            print(f"\n*** NEEDS OPTIMIZATION: Subsequent requests > {target}ms")

if __name__ == "__main__":
    test_performance()
