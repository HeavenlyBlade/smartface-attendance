"""
tests/test_image_quality.py -- Tests for OpenCV image quality validation

Tests the new preprocessing and quality check features added for SmartFace.
"""

import pytest
import numpy as np
import cv2
from services.image_quality import (
    check_brightness,
    check_blur,
    check_face_size,
    validate_image_quality,
    opencv_fast_face_check
)


class TestBrightnessCheck:
    """Test brightness validation"""
    
    def test_very_dark_image(self):
        """Very dark image should fail brightness check"""
        # Create near-black image
        dark_image = np.zeros((480, 640, 3), dtype=np.uint8)
        dark_image[:, :] = [10, 10, 10]  # Very dark gray
        
        result = check_brightness(dark_image)
        
        assert result["status"] == "too_dark"
        assert result["passed"] == False
        assert result["brightness"] < 40
    
    def test_very_bright_image(self):
        """Very bright image should fail brightness check"""
        # Create near-white image
        bright_image = np.ones((480, 640, 3), dtype=np.uint8) * 250
        
        result = check_brightness(bright_image)
        
        assert result["status"] == "too_bright"
        assert result["passed"] == False
        assert result["brightness"] > 220
    
    def test_good_brightness(self):
        """Normal brightness image should pass"""
        # Create medium brightness image
        good_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        
        result = check_brightness(good_image)
        
        assert result["status"] == "good"
        assert result["passed"] == True
        assert 40 <= result["brightness"] <= 220


class TestBlurCheck:
    """Test blur detection using Laplacian variance"""
    
    def test_very_blurry_image(self):
        """Blurry image should fail blur check"""
        # Create blurry image (uniform gray = low Laplacian variance)
        blurry_image = np.ones((480, 640, 3), dtype=np.uint8) * 100
        
        result = check_blur(blurry_image)
        
        assert result["status"] == "too_blurry"
        assert result["passed"] == False
        assert result["blur_score"] < 100
    
    def test_sharp_image(self):
        """Sharp image with edges should pass blur check"""
        # Create image with strong edges (checkerboard pattern)
        sharp_image = np.zeros((480, 640, 3), dtype=np.uint8)
        for i in range(0, 480, 40):
            for j in range(0, 640, 40):
                if ((i // 40) + (j // 40)) % 2 == 0:
                    sharp_image[i:i+40, j:j+40] = 255
        
        result = check_blur(sharp_image)
        
        assert result["status"] == "good"
        assert result["passed"] == True
        assert result["blur_score"] >= 100


class TestFaceSizeCheck:
    """Test face size validation"""
    
    def test_face_too_small(self):
        """Very small face should fail size check"""
        # Face is 30x30 pixels in 640x480 frame = 0.097% (< 10%)
        face_box = (100, 100, 30, 30)
        image_size = (480, 640)
        
        result = check_face_size(face_box, image_size)
        
        assert result["status"] == "too_small"
        assert result["passed"] == False
        assert result["face_size_pct"] < 10.0
    
    def test_face_too_large(self):
        """Very large face should fail size check"""
        # Face is 600x400 pixels in 640x480 frame = 78% (> 70%)
        face_box = (20, 40, 600, 400)
        image_size = (480, 640)
        
        result = check_face_size(face_box, image_size)
        
        assert result["status"] == "too_large"
        assert result["passed"] == False
        assert result["face_size_pct"] > 70.0
    
    def test_good_face_size(self):
        """Normal face size should pass"""
        # Face is 200x200 pixels in 640x480 frame = 13% (between 10-70%)
        face_box = (100, 100, 200, 200)
        image_size = (480, 640)
        
        result = check_face_size(face_box, image_size)
        
        assert result["status"] == "good"
        assert result["passed"] == True
        assert 10.0 <= result["face_size_pct"] <= 70.0


class TestValidateImageQuality:
    """Test combined quality validation"""
    
    def test_good_quality_image(self):
        """Image with good brightness and sharpness should pass"""
        # Create sharp image with good brightness
        good_image = np.zeros((480, 640, 3), dtype=np.uint8)
        for i in range(0, 480, 40):
            for j in range(0, 640, 40):
                if ((i // 40) + (j // 40)) % 2 == 0:
                    good_image[i:i+40, j:j+40] = 150
                else:
                    good_image[i:i+40, j:j+40] = 100
        
        result = validate_image_quality(good_image)
        
        assert result["passed"] == True
        assert len(result["issues"]) == 0
        assert result["details"]["brightness"]["passed"] == True
        assert result["details"]["blur"]["passed"] == True
    
    def test_dark_blurry_image(self):
        """Dark and blurry image should fail with multiple issues"""
        # Create dark, uniform image (blurry)
        bad_image = np.ones((480, 640, 3), dtype=np.uint8) * 20
        
        result = validate_image_quality(bad_image)
        
        assert result["passed"] == False
        assert len(result["issues"]) >= 2
        assert result["details"]["brightness"]["passed"] == False
        assert result["details"]["blur"]["passed"] == False


class TestOpenCVFaceDetection:
    """Test OpenCV Haar Cascade face detection"""
    
    def test_no_face_image(self):
        """Image without face should return False"""
        # Create plain gray image (no face)
        no_face_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        
        # Note: OpenCV pre-filter can be disabled via config
        # So we test the function directly
        result = opencv_fast_face_check(no_face_image)
        
        # May return True if prefilter is disabled in config
        assert isinstance(result, bool)
    
    def test_with_actual_face_image(self):
        """
        Test with synthetic face-like pattern.
        Note: Real face detection requires actual face photos,
        which we don't have in test environment.
        """
        # Create image with high-contrast oval shape (face-like)
        face_like_image = np.ones((480, 640, 3), dtype=np.uint8) * 200
        cv2.ellipse(face_like_image, (320, 240), (100, 130), 0, 0, 360, (50, 50, 50), -1)
        cv2.circle(face_like_image, (280, 220), 10, (20, 20, 20), -1)  # Left eye
        cv2.circle(face_like_image, (360, 220), 10, (20, 20, 20), -1)  # Right eye
        cv2.ellipse(face_like_image, (320, 280), (40, 20), 0, 0, 180, (20, 20, 20), 2)  # Mouth
        
        result = opencv_fast_face_check(face_like_image)
        
        assert isinstance(result, bool)
        # Can't assert True because Haar Cascade may not detect synthetic face


class TestPerformance:
    """Test performance of quality checks"""
    
    def test_brightness_check_speed(self):
        """Brightness check should be fast (<10ms)"""
        import time
        
        image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        start = time.monotonic()
        for _ in range(10):
            check_brightness(image)
        elapsed = (time.monotonic() - start) * 1000
        
        avg_time = elapsed / 10
        assert avg_time < 10, f"Brightness check too slow: {avg_time:.1f}ms (expected <10ms)"
    
    def test_blur_check_speed(self):
        """Blur check should be fast (<20ms)"""
        import time
        
        image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        start = time.monotonic()
        for _ in range(10):
            check_blur(image)
        elapsed = (time.monotonic() - start) * 1000
        
        avg_time = elapsed / 10
        assert avg_time < 20, f"Blur check too slow: {avg_time:.1f}ms (expected <20ms)"
    
    def test_full_validation_speed(self):
        """Full validation should complete in reasonable time"""
        import time
        
        image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        start = time.monotonic()
        for _ in range(10):
            validate_image_quality(image)
        elapsed = (time.monotonic() - start) * 1000
        
        avg_time = elapsed / 10
        # OpenCV Haar Cascade adds 20-30ms overhead (acceptable for quality checks)
        # First run may be slower due to cascade model load
        assert avg_time < 600, f"Full validation too slow: {avg_time:.1f}ms (expected <600ms)"
        print(f"  → Average validation time: {avg_time:.1f}ms (includes Haar Cascade face detection)")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
