#!/usr/bin/env python3
"""
Multi-Face Recognition Performance Benchmark
Tests processing speed for 1, 2, 3, and 5 faces in a single frame.

Usage:
    python scripts/test_multiface_speed.py [--webcam] [--synthetic]
    
Options:
    --webcam    Use webcam to capture test faces (interactive)
    --synthetic Use synthetic test frames (default, no images needed)
"""

import argparse
import base64
import sys
import time
from pathlib import Path

import cv2
import numpy as np

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.face_service import recognize_frame


def create_synthetic_face(size=200):
    """
    Create a synthetic face-like pattern for testing.
    Uses ellipses and circles to simulate face features.
    """
    img = np.ones((size, size, 3), dtype=np.uint8) * 220
    
    # Face oval
    cv2.ellipse(img, (size//2, size//2), (size//3, size//2), 0, 0, 360, (180, 150, 120), -1)
    
    # Eyes
    eye_y = size // 3
    eye_spacing = size // 4
    cv2.circle(img, (size//2 - eye_spacing, eye_y), size//15, (50, 50, 50), -1)
    cv2.circle(img, (size//2 + eye_spacing, eye_y), size//15, (50, 50, 50), -1)
    
    # Nose
    nose_pts = np.array([
        [size//2, eye_y + size//6],
        [size//2 - size//20, eye_y + size//4],
        [size//2 + size//20, eye_y + size//4]
    ], np.int32)
    cv2.fillPoly(img, [nose_pts], (150, 120, 100))
    
    # Mouth
    cv2.ellipse(img, (size//2, size//2 + size//4), (size//6, size//12), 0, 0, 180, (100, 60, 60), 2)
    
    # Add some random variation for uniqueness
    noise = np.random.randint(-20, 20, img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    
    return img


def create_test_frame_synthetic(num_faces=1, face_size=200, spacing=20):
    """
    Create a synthetic test frame with N faces arranged horizontally.
    
    Args:
        num_faces: Number of faces to include (1-5)
        face_size: Size of each face in pixels
        spacing: Spacing between faces in pixels
    
    Returns:
        numpy.ndarray: Test frame with synthetic faces
    """
    if num_faces < 1:
        raise ValueError("num_faces must be >= 1")
    
    # Calculate frame dimensions
    frame_width = (face_size * num_faces) + (spacing * (num_faces + 1))
    frame_height = face_size + (spacing * 2)
    
    # Create blank frame
    frame = np.ones((frame_height, frame_width, 3), dtype=np.uint8) * 240
    
    # Place faces
    for i in range(num_faces):
        face = create_synthetic_face(face_size)
        x_offset = spacing + (i * (face_size + spacing))
        y_offset = spacing
        frame[y_offset:y_offset+face_size, x_offset:x_offset+face_size] = face
    
    return frame


def capture_webcam_faces(num_faces=1):
    """
    Capture faces from webcam for testing (interactive mode).
    
    Args:
        num_faces: Number of different faces to capture
    
    Returns:
        list: List of face images captured from webcam
    """
    print(f"\nCapturing {num_faces} face(s) from webcam...")
    print("Press SPACE to capture, ESC to cancel")
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: Could not open webcam")
        return None
    
    faces_captured = []
    
    while len(faces_captured) < num_faces:
        ret, frame = cap.read()
        if not ret:
            break
        
        # Display instructions
        display = frame.copy()
        text = f"Capture {len(faces_captured)+1}/{num_faces} - Press SPACE"
        cv2.putText(display, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                    0.7, (0, 255, 0), 2)
        cv2.imshow('Capture Faces', display)
        
        key = cv2.waitKey(1) & 0xFF
        if key == 27:  # ESC
            print("Capture cancelled")
            cap.release()
            cv2.destroyAllWindows()
            return None
        elif key == 32:  # SPACE
            faces_captured.append(frame.copy())
            print(f"  Captured face {len(faces_captured)}/{num_faces}")
    
    cap.release()
    cv2.destroyAllWindows()
    
    return faces_captured


def create_test_frame_webcam(num_faces=1):
    """
    Create a test frame by combining captured webcam faces.
    
    Args:
        num_faces: Number of faces to combine in the frame
    
    Returns:
        numpy.ndarray: Test frame with real faces
    """
    faces = capture_webcam_faces(num_faces)
    if faces is None:
        return None
    
    # Resize faces to consistent size
    face_size = 300
    resized_faces = []
    for face in faces:
        resized = cv2.resize(face, (face_size, face_size))
        resized_faces.append(resized)
    
    # Arrange faces horizontally
    spacing = 20
    frame_width = (face_size * num_faces) + (spacing * (num_faces + 1))
    frame_height = face_size + (spacing * 2)
    
    frame = np.ones((frame_height, frame_width, 3), dtype=np.uint8) * 240
    
    for i, face in enumerate(resized_faces):
        x_offset = spacing + (i * (face_size + spacing))
        y_offset = spacing
        frame[y_offset:y_offset+face_size, x_offset:x_offset+face_size] = face
    
    return frame


def benchmark_recognition(num_faces, use_webcam=False):
    """
    Measure processing time to recognize N faces in one frame.
    
    Args:
        num_faces: Number of faces in the test frame
        use_webcam: Use webcam capture instead of synthetic faces
    
    Returns:
        dict: Benchmark results with timing and detection info
    """
    print(f"\n{'='*60}")
    print(f"Benchmarking {num_faces} face(s)...")
    print(f"{'='*60}")
    
    # Create test frame
    if use_webcam:
        frame = create_test_frame_webcam(num_faces)
        if frame is None:
            return None
    else:
        frame = create_test_frame_synthetic(num_faces)
    
    # Save frame for verification (optional)
    output_path = Path(__file__).parent.parent / f"test_frame_{num_faces}faces.jpg"
    cv2.imwrite(str(output_path), frame)
    print(f"Test frame saved: {output_path.name}")
    
    # Encode to base64
    encode_start = time.perf_counter()
    _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 72])
    image_b64 = base64.b64encode(buffer).decode('utf-8')
    encode_time = (time.perf_counter() - encode_start) * 1000
    
    print(f"Image encoding time: {encode_time:.1f}ms")
    print(f"Frame size: {frame.shape[1]}x{frame.shape[0]}")
    print(f"Base64 size: {len(image_b64)} chars")
    
    # Measure recognition time
    print("Running recognition...")
    start = time.perf_counter()
    results = recognize_frame(image_b64)
    elapsed = time.perf_counter() - start
    processing_time_ms = elapsed * 1000
    
    # Calculate metrics
    faces_detected = len(results) if results else 0
    avg_time_per_face = processing_time_ms / faces_detected if faces_detected > 0 else 0
    
    result = {
        'num_faces': num_faces,
        'processing_time_ms': processing_time_ms,
        'encode_time_ms': encode_time,
        'total_time_ms': processing_time_ms + encode_time,
        'faces_detected': faces_detected,
        'avg_time_per_face_ms': avg_time_per_face,
        'frame_shape': frame.shape
    }
    
    # Print immediate results
    print(f"\n✓ Processing time: {processing_time_ms:.1f}ms")
    print(f"✓ Total time (encode + process): {result['total_time_ms']:.1f}ms")
    print(f"✓ Faces detected: {faces_detected}")
    if faces_detected > 0:
        print(f"✓ Avg per face: {avg_time_per_face:.1f}ms")
        
        # Print recognized user info (if any)
        recognized_count = sum(1 for r in results if r.get('user_id') is not None)
        if recognized_count > 0:
            print(f"✓ Recognized: {recognized_count}/{faces_detected}")
    
    return result


def print_summary_table(results):
    """
    Print formatted summary table of all benchmark results.
    
    Args:
        results: List of benchmark result dictionaries
    """
    print("\n" + "="*80)
    print("BENCHMARK SUMMARY")
    print("="*80)
    
    # Table header
    print(f"\n{'Faces':<8} {'Process (ms)':<15} {'Total (ms)':<15} {'Detected':<12} {'Avg/Face (ms)':<15}")
    print("-" * 80)
    
    # Table rows
    for r in results:
        faces = r['num_faces']
        process_time = r['processing_time_ms']
        total_time = r['total_time_ms']
        detected = r['faces_detected']
        avg_time = r['avg_time_per_face_ms']
        
        print(f"{faces:<8} {process_time:<15.1f} {total_time:<15.1f} {detected:<12} {avg_time:<15.1f}")
    
    print("-" * 80)
    
    # Success criteria check
    print("\nSUCCESS CRITERIA:")
    three_face_result = next((r for r in results if r['num_faces'] == 3), None)
    if three_face_result:
        time_3faces = three_face_result['processing_time_ms']
        target = 500
        status = "✓ PASS" if time_3faces < target else "✗ FAIL"
        print(f"  3 faces < 500ms: {time_3faces:.1f}ms [{status}]")
        
        if time_3faces < target:
            margin = target - time_3faces
            print(f"  Performance margin: {margin:.1f}ms below target")
        else:
            excess = time_3faces - target
            print(f"  Performance deficit: {excess:.1f}ms over target")
    
    # Additional analysis
    print("\nPERFORMANCE ANALYSIS:")
    if len(results) > 1:
        # Calculate scaling factor
        single_face = next((r for r in results if r['num_faces'] == 1), None)
        if single_face and single_face['processing_time_ms'] > 0:
            print(f"  Single face baseline: {single_face['processing_time_ms']:.1f}ms")
            
            for r in results:
                if r['num_faces'] > 1:
                    expected_linear = single_face['processing_time_ms'] * r['num_faces']
                    actual = r['processing_time_ms']
                    efficiency = (expected_linear / actual) * 100 if actual > 0 else 0
                    print(f"  {r['num_faces']} faces: {efficiency:.0f}% efficient vs linear scaling")
    
    print("\n" + "="*80)


def main():
    """Main benchmark execution."""
    parser = argparse.ArgumentParser(
        description='Multi-face recognition performance benchmark'
    )
    parser.add_argument(
        '--webcam',
        action='store_true',
        help='Use webcam to capture real faces (interactive)'
    )
    parser.add_argument(
        '--synthetic',
        action='store_true',
        help='Use synthetic test frames (default, no manual capture needed)'
    )
    parser.add_argument(
        '--faces',
        type=int,
        nargs='+',
        default=[1, 2, 3, 5],
        help='Number of faces to test (default: 1 2 3 5)'
    )
    
    args = parser.parse_args()
    
    # Default to synthetic if no mode specified
    use_webcam = args.webcam and not args.synthetic
    
    print("="*80)
    print("MULTI-FACE RECOGNITION PERFORMANCE BENCHMARK")
    print("="*80)
    print(f"\nMode: {'Webcam Capture' if use_webcam else 'Synthetic Test Frames'}")
    print(f"Testing: {args.faces} face(s)")
    
    if use_webcam:
        print("\nNOTE: You will be prompted to capture faces using your webcam.")
        input("Press ENTER to continue or Ctrl+C to cancel...")
    else:
        print("\nNOTE: Using synthetic face patterns (no camera needed).")
        print("Real performance may vary with actual face images.")
    
    # Run benchmarks
    results = []
    for num_faces in args.faces:
        result = benchmark_recognition(num_faces, use_webcam)
        if result is None:
            print(f"\nSkipping {num_faces} face(s) benchmark (cancelled)")
            continue
        results.append(result)
        
        # Brief pause between tests
        if num_faces != args.faces[-1]:
            time.sleep(1)
    
    # Print summary
    if results:
        print_summary_table(results)
        
        # Save results to file
        output_file = Path(__file__).parent.parent / "benchmark_results.txt"
        with open(output_file, 'w') as f:
            f.write("Multi-Face Recognition Benchmark Results\n")
            f.write("="*80 + "\n\n")
            f.write(f"Test Date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Mode: {'Webcam' if use_webcam else 'Synthetic'}\n\n")
            
            for r in results:
                f.write(f"{r['num_faces']} faces: {r['processing_time_ms']:.1f}ms "
                       f"(detected: {r['faces_detected']}, avg: {r['avg_time_per_face_ms']:.1f}ms/face)\n")
        
        print(f"\nResults saved to: {output_file.name}")
    else:
        print("\nNo benchmark results collected.")
    
    print("\nBenchmark complete!")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nBenchmark interrupted by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\n\nERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
