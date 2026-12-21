"""
Direct performance test - bypasses Flask authentication for diagnosis.
"""
import base64
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

# Import face service directly
from services import face_service
from models.db import get_connection

# Initialize database connection
conn = get_connection()

# Load known faces into cache
print("Loading enrolled faces into cache...")
face_service.load_known_faces()
print(f"[OK] Loaded {len(face_service.known_encodings)} enrolled faces\n")

# Load test image
test_image = "test_frame_1faces.jpg"
if not Path(test_image).exists():
    print(f"[ERROR] Test image not found: {test_image}")
    sys.exit(1)

with open(test_image, "rb") as f:
    image_bytes = f.read()

image_b64 = base64.b64encode(image_bytes).decode('utf-8')
image_size_kb = len(image_bytes) / 1024

print(f"Test image: {test_image}")
print(f"Image size: {image_size_kb:.1f} KB")
print(f"Base64 length: {len(image_b64)} chars")
print(f"Enrolled faces to match against: {len(face_service.known_encodings)}")
print("\n" + "="*70)
print("Running recognition...")
print("="*70 + "\n")

# Run recognition (this will log detailed timing)
t_start = time.monotonic()
try:
    print("[DEBUG] Calling face_service.recognize_frame()...")
    print(f"[DEBUG] USE_INSIGHTFACE config: {face_service.config.USE_INSIGHTFACE}")
    print(f"[DEBUG] INSIGHTFACE_AVAILABLE: {face_service.INSIGHTFACE_AVAILABLE}")
    print(f"[DEBUG] FACE_RECOGNITION_AVAILABLE: {face_service.FACE_RECOGNITION_AVAILABLE}")
    
    faces = face_service.recognize_frame(image_b64)
    t_end = time.monotonic()
    total_ms = (t_end - t_start) * 1000
    
    print(f"\n" + "="*70)
    print(f"RESULTS")
    print("="*70)
    print(f"Total processing time: {total_ms:.1f} ms")
    print(f"Faces detected: {len(faces)}")
    
    for idx, face in enumerate(faces, 1):
        user_id = face.get("user_id")
        full_name = face.get("full_name", "Unknown")
        confidence = face.get("confidence")
        bbox = face.get("bounding_box", {})
        
        if user_id:
            print(f"  Face {idx}: {full_name} (ID: {user_id}, confidence: {confidence}%)")
        else:
            print(f"  Face {idx}: {full_name} (no match)")
        print(f"           BBox: top={bbox.get('top')}, right={bbox.get('right')}, bottom={bbox.get('bottom')}, left={bbox.get('left')}")
    
    # Performance assessment
    print("\n" + "="*70)
    print("PERFORMANCE ASSESSMENT")
    print("="*70)
    
    if total_ms < 500:
        print(f"[EXCELLENT] {total_ms:.1f} ms (target: <500ms)")
    elif total_ms < 1000:
        print(f"[ACCEPTABLE] {total_ms:.1f} ms (acceptable: 500-1000ms)")
    else:
        print(f"[SLOW] {total_ms:.1f} ms (needs optimization)")
    
    print("\nDetailed timing breakdown should appear in logs above.")
    print("Look for lines containing 'TIMING'")
    
except Exception as e:
    print(f"[ERROR] Error during recognition: {e}")
    import traceback
    traceback.print_exc()

# Run a SECOND test to verify caching
print("\n" + "="*70)
print("RUNNING SECOND RECOGNITION (should be much faster with cached model)")
print("="*70 + "\n")

t_start2 = time.monotonic()
try:
    faces2 = face_service.recognize_frame(image_b64)
    t_end2 = time.monotonic()
    total_ms2 = (t_end2 - t_start2) * 1000
    
    print(f"\n" + "="*70)
    print(f"SECOND CALL RESULTS")
    print("="*70)
    print(f"Total processing time: {total_ms2:.1f} ms")
    print(f"Speedup vs first call: {total_ms / total_ms2:.1f}x faster")
    
    if total_ms2 < 500:
        print(f"[EXCELLENT] Second call is within target (<500ms)")
    elif total_ms2 < 1000:
        print(f"[ACCEPTABLE] Second call is acceptable (500-1000ms)")
    else:
        print(f"[PROBLEM] Second call is still too slow (>{total_ms2:.0f}ms)")
        
except Exception as e2:
    print(f"[ERROR] Second call failed: {e2}")