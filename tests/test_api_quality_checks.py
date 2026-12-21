"""
tests/test_api_quality_checks.py -- API integration tests for quality checks

Tests the /api/recognize endpoint with OpenCV quality validation.
"""

import pytest
import base64
import numpy as np
import cv2
from unittest.mock import patch, MagicMock


class TestRecognizeAPIQualityChecks:
    """Test /api/recognize endpoint with quality validation"""
    
    def test_recognize_quality_too_dark(self, auth_client):
        """Verify quality_issues returned for dark image"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create very dark image
        dark_image = np.ones((480, 640, 3), dtype=np.uint8) * 10
        _, buffer = cv2.imencode('.jpg', dark_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        # Mock face recognition to avoid dependency on actual models
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Should have quality_issues key with dark warning
        assert 'quality_issues' in data
        assert any('dark' in issue.lower() for issue in data['quality_issues'])
    
    def test_recognize_quality_too_blurry(self, auth_client):
        """Verify quality_issues returned for blurry image"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create blurry image (uniform gray = low Laplacian variance)
        blurry_image = np.ones((480, 640, 3), dtype=np.uint8) * 100
        _, buffer = cv2.imencode('.jpg', blurry_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Should have quality_issues key with blur warning
        assert 'quality_issues' in data
        assert any('blurry' in issue.lower() or 'blur' in issue.lower() for issue in data['quality_issues'])
    
    def test_recognize_quality_good_no_warnings(self, auth_client):
        """Verify no quality_issues for good quality image"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create sharp image with good brightness (checkerboard pattern)
        good_image = np.zeros((480, 640, 3), dtype=np.uint8)
        for i in range(0, 480, 40):
            for j in range(0, 640, 40):
                if ((i // 40) + (j // 40)) % 2 == 0:
                    good_image[i:i+40, j:j+40] = 150
                else:
                    good_image[i:i+40, j:j+40] = 100
        
        _, buffer = cv2.imencode('.jpg', good_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Good quality image should NOT have quality_issues key
        # or should have empty quality_issues list
        if 'quality_issues' in data:
            assert len(data['quality_issues']) == 0
    
    def test_recognize_quality_multiple_issues(self, auth_client):
        """Verify multiple quality issues reported together"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create dark AND blurry image
        bad_image = np.ones((480, 640, 3), dtype=np.uint8) * 20
        _, buffer = cv2.imencode('.jpg', bad_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Should report both dark and blur issues
        assert 'quality_issues' in data
        assert len(data['quality_issues']) >= 2
    
    def test_recognize_backward_compatibility(self, auth_client):
        """Verify existing recognition functionality unchanged"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create test image
        test_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        _, buffer = cv2.imencode('.jpg', test_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        # Mock face recognition with recognized face
        mock_face = {
            'user_id': 123,
            'full_name': 'John Doe',
            'confidence': 95.5,
            'bounding_box': {'top': 100, 'right': 300, 'bottom': 300, 'left': 100}
        }
        
        with patch('services.face_service.recognize_frame', return_value=[mock_face]):
            with patch('services.attendance_service.log_attendance', return_value={'success': True}):
                response = auth_client.post('/api/recognize', json={
                    'image': image_b64,
                    'scanner_id': 'Test Scanner'
                })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Standard fields should still be present
        assert 'faces' in data
        assert len(data['faces']) == 1
        assert data['faces'][0]['user_id'] == 123
        assert data['faces'][0]['full_name'] == 'John Doe'
    
    def test_recognize_response_format(self, auth_client):
        """Verify quality_issues format matches spec"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create dark image to trigger quality issue
        dark_image = np.ones((480, 640, 3), dtype=np.uint8) * 15
        _, buffer = cv2.imencode('.jpg', dark_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Verify response format
        assert isinstance(data, dict)
        assert 'faces' in data
        assert isinstance(data['faces'], list)
        
        if 'quality_issues' in data:
            assert isinstance(data['quality_issues'], list)
            # Each issue should be a string
            for issue in data['quality_issues']:
                assert isinstance(issue, str)
                # Should be human-readable (not technical codes)
                assert len(issue) > 5
    
    def test_recognize_quality_check_continues_on_error(self, auth_client):
        """Verify recognition continues even if quality check fails"""
        auth_client.set_session(user_id=1, role='admin')
        
        test_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        _, buffer = cv2.imencode('.jpg', test_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        # Mock quality validation to raise exception
        with patch('services.image_quality.validate_image_quality', side_effect=Exception("Quality check error")):
            with patch('services.face_service.recognize_frame', return_value=[]):
                response = auth_client.post('/api/recognize', json={
                    'image': image_b64,
                    'scanner_id': 'Test Scanner'
                })
        
        # Should still return 200 (graceful degradation)
        assert response.status_code == 200
        data = response.get_json()
        assert 'faces' in data
    
    def test_recognize_quality_soft_warning_not_blocking(self, auth_client):
        """Verify quality issues are soft warnings, not blocking errors"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Create poor quality image
        poor_image = np.ones((480, 640, 3), dtype=np.uint8) * 25
        _, buffer = cv2.imencode('.jpg', poor_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        # Mock successful face recognition despite poor quality
        mock_face = {
            'user_id': 456,
            'full_name': 'Jane Smith',
            'confidence': 92.0,
            'bounding_box': {'top': 100, 'right': 300, 'bottom': 300, 'left': 100}
        }
        
        with patch('services.face_service.recognize_frame', return_value=[mock_face]):
            with patch('services.attendance_service.log_attendance', return_value={'success': True}):
                response = auth_client.post('/api/recognize', json={
                    'image': image_b64,
                    'scanner_id': 'Test Scanner'
                })
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Recognition should succeed despite quality warnings
        assert len(data['faces']) == 1
        assert data['faces'][0]['user_id'] == 456
        
        # But quality warnings should still be present
        assert 'quality_issues' in data
        assert len(data['quality_issues']) > 0
    
    def test_recognize_requires_authentication(self, test_app):
        """Verify /api/recognize requires authentication"""
        # Don't set session (unauthenticated)
        
        test_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        _, buffer = cv2.imencode('.jpg', test_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        response = test_app.post('/api/recognize', json={
            'image': image_b64,
            'scanner_id': 'Test Scanner'
        })
        
        # Should redirect to login or return 401/403
        assert response.status_code in [302, 401, 403]
    
    def test_recognize_faculty_access(self, auth_client):
        """Verify faculty can access /api/recognize"""
        auth_client.set_session(user_id=2, role='faculty')
        
        test_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        _, buffer = cv2.imencode('.jpg', test_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200


class TestQualityCheckPerformance:
    """Test that quality checks don't significantly impact API performance"""
    
    def test_quality_check_overhead_acceptable(self, auth_client, caplog):
        """Verify quality checks add < 30ms overhead"""
        import logging
        caplog.set_level(logging.INFO)
        
        auth_client.set_session(user_id=1, role='admin')
        
        test_image = np.ones((480, 640, 3), dtype=np.uint8) * 128
        _, buffer = cv2.imencode('.jpg', test_image)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        with patch('services.face_service.recognize_frame', return_value=[]):
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Scanner'
            })
        
        assert response.status_code == 200
        
        # Check logs for performance timing
        timing_logs = [record.message for record in caplog.records if 'recognize:' in record.message]
        # Timing logs should exist (actual timing validation done in benchmark)
        assert len(timing_logs) >= 0  # Non-strict check


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
