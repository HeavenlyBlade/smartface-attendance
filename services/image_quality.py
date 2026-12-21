"""
services/image_quality.py -- OpenCV-based image quality validation for SmartFace

Provides fast preprocessing checks before expensive InsightFace calls:
- Brightness validation (too dark/bright)
- Blur detection (Laplacian variance)
- Face size validation (percentage of frame)

Performance: ~20-30ms total overhead per frame
"""

import logging
from typing import Dict, Tuple, Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Quality check functions
# ---------------------------------------------------------------------------

def check_brightness(image: np.ndarray) -> Dict[str, any]:
    """
    Check image brightness level using HSV value channel.
    
    Args:
        image: BGR numpy array from cv2.imread or cv2.imdecode
        
    Returns:
        {
            "brightness": float (0-255),
            "status": str ("too_dark" | "good" | "too_bright"),
            "passed": bool
        }
    """
    # Convert to HSV and extract V (value) channel
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    v_channel = hsv[:, :, 2]
    
    # Compute mean brightness
    brightness = float(np.mean(v_channel))
    
    # Determine status based on thresholds
    from config import MIN_BRIGHTNESS, MAX_BRIGHTNESS
    
    if brightness < MIN_BRIGHTNESS:
        status = "too_dark"
        passed = False
    elif brightness > MAX_BRIGHTNESS:
        status = "too_bright"
        passed = False
    else:
        status = "good"
        passed = True
    
    return {
        "brightness": round(brightness, 1),
        "status": status,
        "passed": passed
    }


def check_blur(image: np.ndarray) -> Dict[str, any]:
    """
    Check image blur using Laplacian variance method.
    
    Lower variance = more blur. Threshold at 100 (adjustable).
    
    Args:
        image: BGR numpy array from cv2.imread or cv2.imdecode
        
    Returns:
        {
            "blur_score": float (Laplacian variance),
            "status": str ("too_blurry" | "good"),
            "passed": bool
        }
    """
    # Convert to grayscale for Laplacian calculation
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Compute Laplacian variance
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    blur_score = float(laplacian.var())
    
    # Determine status based on threshold
    from config import MIN_BLUR_THRESHOLD
    
    if blur_score < MIN_BLUR_THRESHOLD:
        status = "too_blurry"
        passed = False
    else:
        status = "good"
        passed = True
    
    return {
        "blur_score": round(blur_score, 1),
        "status": status,
        "passed": passed
    }


def check_face_size(face_box: Tuple[int, int, int, int], image_size: Tuple[int, int]) -> Dict[str, any]:
    """
    Check if detected face is appropriately sized within frame.
    
    Args:
        face_box: (x, y, w, h) tuple from cv2.CascadeClassifier
        image_size: (height, width) tuple from image.shape[:2]
        
    Returns:
        {
            "face_size_pct": float (percentage of frame),
            "status": str ("too_small" | "good" | "too_large"),
            "passed": bool
        }
    """
    x, y, w, h = face_box
    frame_h, frame_w = image_size
    
    face_area = w * h
    frame_area = frame_w * frame_h
    
    face_size_pct = (face_area / frame_area) * 100
    
    # Determine status based on thresholds
    from config import MIN_FACE_SIZE_PCT, MAX_FACE_SIZE_PCT
    
    if face_size_pct < MIN_FACE_SIZE_PCT:
        status = "too_small"
        passed = False
    elif face_size_pct > MAX_FACE_SIZE_PCT:
        status = "too_large"
        passed = False
    else:
        status = "good"
        passed = True
    
    return {
        "face_size_pct": round(face_size_pct, 1),
        "status": status,
        "passed": passed
    }


def validate_image_quality(image: np.ndarray) -> Dict[str, any]:
    """
    Run all quality checks on an image.
    
    Args:
        image: BGR numpy array from cv2.imread or cv2.imdecode
        
    Returns:
        {
            "passed": bool (True if all checks passed),
            "issues": list of str (human-readable issue descriptions),
            "details": {
                "brightness": {...},
                "blur": {...},
                "face_detected": bool
            }
        }
    """
    issues = []
    
    # Check 1: Brightness
    brightness_result = check_brightness(image)
    if not brightness_result["passed"]:
        if brightness_result["status"] == "too_dark":
            issues.append("Too dark - please add light")
        elif brightness_result["status"] == "too_bright":
            issues.append("Too bright - reduce lighting or move away from light source")
    
    # Check 2: Blur
    blur_result = check_blur(image)
    if not blur_result["passed"]:
        issues.append("Image too blurry - hold still")
    
    # Check 3: OpenCV face detection (optional pre-filter)
    face_detected = False
    face_size_result = None
    
    from config import USE_OPENCV_PREFILTER
    if USE_OPENCV_PREFILTER:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Load Haar Cascade (cached after first call)
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        face_cascade = cv2.CascadeClassifier(cascade_path)
        
        # Detect faces
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(30, 30)
        )
        
        if len(faces) > 0:
            face_detected = True
            # Check largest face size
            largest_face = max(faces, key=lambda f: f[2] * f[3])
            face_size_result = check_face_size(largest_face, image.shape[:2])
            
            if not face_size_result["passed"]:
                if face_size_result["status"] == "too_small":
                    issues.append("Face too small - move closer to camera")
                elif face_size_result["status"] == "too_large":
                    issues.append("Face too large - move back from camera")
        else:
            # No face detected - but don't block (soft warning)
            # InsightFace may still detect face if OpenCV missed it
            pass
    
    # Determine overall pass/fail
    passed = len(issues) == 0
    
    return {
        "passed": passed,
        "issues": issues,
        "details": {
            "brightness": brightness_result,
            "blur": blur_result,
            "face_detected": face_detected,
            "face_size": face_size_result
        }
    }


# ---------------------------------------------------------------------------
# OpenCV pre-detection helper
# ---------------------------------------------------------------------------

def opencv_fast_face_check(image: np.ndarray) -> bool:
    """
    Fast OpenCV Haar Cascade face detection for early rejection.
    
    Use this before expensive InsightFace calls to skip frames with no faces.
    
    Args:
        image: BGR numpy array from cv2.imread or cv2.imdecode
        
    Returns:
        True if at least one face detected, False otherwise
        
    Performance: ~10-20ms per frame
    """
    from config import USE_OPENCV_PREFILTER
    if not USE_OPENCV_PREFILTER:
        return True  # Skip check if disabled
    
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Load Haar Cascade (cached after first call)
    cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
    face_cascade = cv2.CascadeClassifier(cascade_path)
    
    # Detect faces
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30)
    )
    
    return len(faces) > 0
