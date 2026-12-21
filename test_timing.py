"""
Test script to measure face recognition performance and capture timing breakdown.
"""
import base64
import json
import sys
import time
import requests
from pathlib import Path

def test_recognition_timing(image_path: str, username: str = "admin", password: str = "admin"):
    """
    Test face recognition API and capture timing breakdown.
    
    Args:
        image_path: Path to test image (JPEG)
        username: Admin username for authentication
        password: Admin password
    """
    base_url = "http://127.0.0.1:5000"
    
    # Step 1: Login to get session cookie
    print("=" * 70)
    print("STEP 1: Authenticating...")
    print("=" * 70)
    
    session = requests.Session()
    login_response = session.post(
        f"{base_url}/login",
        data={"username": username, "password": password},
        allow_redirects=False
    )
    
    if login_response.status_code not in (200, 302):
        print(f"❌ Login failed: {login_response.status_code}")
        return
    
    print(f"✓ Authentication successful")
    
    # Step 2: Load test image
    print("\n" + "=" * 70)
    print("STEP 2: Loading test image...")
    print("=" * 70)
    
    image_file = Path(image_path)
    if not image_file.exists():
        print(f"❌ Image not found: {image_path}")
        return
    
    with open(image_file, "rb") as f:
        image_bytes = f.read()
    
    image_b64 = base64.b64encode(image_bytes).decode('utf-8')
    image_size_kb = len(image_bytes) / 1024
    
    print(f"✓ Image loaded: {image_file.name}")
    print(f"  Size: {image_size_kb:.1f} KB")
    print(f"  Base64 length: {len(image_b64)} chars")
    
    # Step 3: Call recognition API and measure time
    print("\n" + "=" * 70)
    print("STEP 3: Calling recognition API...")
    print("=" * 70)
    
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
    
    print(f"✓ API Response: {response.status_code}")
    print(f"  Total request time: {total_time_ms:.1f} ms")
    
    if response.status_code != 200:
        print(f"❌ API call failed: {response.text}")
        return
    
    # Step 4: Parse response
    result = response.json()
    faces = result.get("faces", [])
    
    print(f"\n  Faces detected: {len(faces)}")
    for idx, face in enumerate(faces, 1):
        user_id = face.get("user_id")
        full_name = face.get("full_name", "Unknown")
        confidence = face.get("confidence")
        
        if user_id:
            print(f"    Face {idx}: {full_name} (ID: {user_id}, confidence: {confidence}%)")
        else:
            print(f"    Face {idx}: {full_name} (no match)")
    
    # Step 5: Check server logs for timing breakdown
    print("\n" + "=" * 70)
    print("STEP 4: Performance Analysis")
    print("=" * 70)
    print(f"\n📊 CLIENT-SIDE TOTAL TIME: {total_time_ms:.1f} ms")
    print(f"\n⚠️  Check Flask server logs above for detailed timing breakdown:")
    print(f"    - Look for lines starting with '⏱️  TIMING'")
    print(f"    - Breakdown shows: model_load, decode, detection, matching times")
    
    # Performance assessment
    if total_time_ms < 500:
        print(f"\n✅ PERFORMANCE: GOOD (<500ms target)")
    elif total_time_ms < 1000:
        print(f"\n⚠️  PERFORMANCE: ACCEPTABLE (500-1000ms)")
    else:
        print(f"\n❌ PERFORMANCE: SLOW (>{total_time_ms:.0f}ms - needs optimization)")
    
    return total_time_ms, faces


if __name__ == "__main__":
    # Check for test images
    test_images = [
        "test_frame_1faces.jpg",
        "test_frame_2faces.jpg",
        "test_frame_3faces.jpg"
    ]
    
    # Find first available test image
    test_image = None
    for img in test_images:
        if Path(img).exists():
            test_image = img
            break
    
    if not test_image:
        print("❌ No test images found. Please provide a test JPEG image.")
        print("   Expected files: test_frame_1faces.jpg, test_frame_2faces.jpg, etc.")
        sys.exit(1)
    
    print(f"\n🧪 Testing with: {test_image}")
    print("=" * 70)
    
    test_recognition_timing(test_image)
    
    print("\n" + "=" * 70)
    print("Test complete. Review Flask logs for detailed timing breakdown.")
    print("=" * 70)
