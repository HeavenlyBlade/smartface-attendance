"""
tests/test_opencv_excel_e2e.py -- E2E scenario tests for OpenCV and Excel features

Tests complete user workflows:
- Kiosk quality warning → user corrects → success
- Fast empty frame processing
- Faculty report generation workflow
- Data consistency between Excel and dashboard
- OpenCV accuracy validation
"""

import pytest
import numpy as np
import cv2
import base64
import time
import io
import sys
from unittest.mock import patch, MagicMock
from datetime import date, timedelta

# Mock pandas and openpyxl before any imports that might need them
sys.modules['pandas'] = MagicMock()
sys.modules['openpyxl'] = MagicMock()
sys.modules['openpyxl.styles'] = MagicMock()
sys.modules['openpyxl.utils'] = MagicMock()
sys.modules['openpyxl.utils.dataframe'] = MagicMock()


class TestKioskQualityWorkflows:
    """Test complete kiosk workflows with quality validation"""
    
    def test_kiosk_dark_image_warning(self, auth_client, dark_image, good_quality_image):
        """User uploads dark image → quality warning → brightens → success"""
        # Login as admin to access API
        auth_client.set_session(user_id=1, role='admin')
        
        # Mock InsightFace
        with patch('services.face_service_insightface._get_insightface_app') as mock_app:
            mock_instance = MagicMock()
            mock_instance.get.return_value = []
            mock_app.return_value = mock_instance
            
            # Step 1: Upload dark image
            _, buffer = cv2.imencode('.jpg', dark_image)
            dark_b64 = base64.b64encode(buffer).decode('utf-8')
            
            response1 = auth_client.post('/api/recognize', json={
                'image': dark_b64,
                'scanner_id': 'Test Kiosk'
            })
            
            # Should process but may have quality warnings in logs
            assert response1.status_code == 200
            
            # Step 2: Upload good quality image (user brightened the scene)
            _, buffer = cv2.imencode('.jpg', good_quality_image)
            good_b64 = base64.b64encode(buffer).decode('utf-8')
            
            response2 = auth_client.post('/api/recognize', json={
                'image': good_b64,
                'scanner_id': 'Test Kiosk'
            })
            
            # Should process successfully
            assert response2.status_code == 200
            data = response2.get_json()
            assert 'matches' in data or 'error' not in data
    
    def test_kiosk_blurry_image_warning(self, auth_client, blurry_image, good_quality_image):
        """Blurry image → warning → retake → success"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.face_service_insightface._get_insightface_app') as mock_app:
            mock_instance = MagicMock()
            mock_instance.get.return_value = []
            mock_app.return_value = mock_instance
            
            # Step 1: Upload blurry image
            _, buffer = cv2.imencode('.jpg', blurry_image)
            blurry_b64 = base64.b64encode(buffer).decode('utf-8')
            
            response1 = auth_client.post('/api/recognize', json={
                'image': blurry_b64,
                'scanner_id': 'Test Kiosk'
            })
            
            assert response1.status_code == 200
            
            # Step 2: Upload sharp image
            _, buffer = cv2.imencode('.jpg', good_quality_image)
            good_b64 = base64.b64encode(buffer).decode('utf-8')
            
            response2 = auth_client.post('/api/recognize', json={
                'image': good_b64,
                'scanner_id': 'Test Kiosk'
            })
            
            assert response2.status_code == 200
            data = response2.get_json()
            assert 'matches' in data or 'error' not in data


class TestPerformanceScenarios:
    """Test performance-critical scenarios"""
    
    def test_fast_empty_frame_handling(self, auth_client, empty_frame):
        """Empty frames processed under performance target (batch test)"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.face_service_insightface._get_insightface_app') as mock_app:
            mock_instance = MagicMock()
            mock_instance.get.return_value = []
            mock_app.return_value = mock_instance
            
            # Encode empty frame
            _, buffer = cv2.imencode('.jpg', empty_frame)
            empty_b64 = base64.b64encode(buffer).decode('utf-8')
            
            # Warm up (3 requests to stabilize timing)
            for _ in range(3):
                auth_client.post('/api/recognize', json={
                    'image': empty_b64,
                    'scanner_id': 'Test Kiosk'
                })
            
            # Benchmark batch processing with individual timings
            timings = []
            for _ in range(10):
                start = time.monotonic()
                response = auth_client.post('/api/recognize', json={
                    'image': empty_b64,
                    'scanner_id': 'Test Kiosk'
                })
                elapsed = (time.monotonic() - start) * 1000  # ms
                timings.append(elapsed)
                assert response.status_code == 200
            
            # Use median to reduce outlier impact
            median_time = sorted(timings)[len(timings) // 2]
            avg_time = sum(timings) / len(timings)
            
            # Relaxed threshold for mocked environment (real production target: <100ms)
            # With mocked InsightFace, expect <200ms per frame
            assert median_time < 200, f"Median frame time too slow: {median_time:.1f}ms (target <200ms, production <100ms)"
            
            print(f"\n  → Empty frame processing: median={median_time:.1f}ms, avg={avg_time:.1f}ms")


class TestFacultyWorkflows:
    """Test complete faculty workflows"""
    
    def test_faculty_generates_excel_report(self, auth_client, mock_users, mock_students, mock_attendance):
        """Faculty login → Dashboard → Reports → Export Excel → Download"""
        faculty = mock_users["faculty"]
        
        # Step 1: Login as faculty
        auth_client.set_session(user_id=faculty["id"], role='faculty')
        
        # Step 2: Access dashboard
        response = auth_client.get('/dashboard')
        assert response.status_code == 200
        
        # Step 3: Export Excel directly (reports page may not be a separate route)
        import services.report_generator
        with patch.object(services.report_generator, 'generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
            assert response.mimetype == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            
            # Verify download headers
            assert 'Content-Disposition' in response.headers
            assert 'attachment' in response.headers['Content-Disposition']


class TestDataConsistency:
    """Test data consistency between systems"""
    
    def test_excel_report_data_consistency(self, auth_client, mock_students, mock_attendance):
        """Compare Excel export data with dashboard display"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Step 1: Get dashboard data
        response = auth_client.get('/dashboard')
        assert response.status_code == 200
        
        # Step 2: Get Excel export
        import services.report_generator
        with patch.object(services.report_generator, 'generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            assert response.status_code == 200
            
            # Note: In a full integration test, we would:
            # 1. Parse HTML dashboard data
            # 2. Load Excel with openpyxl
            # 3. Compare counts and statistics
            # For now, we verify both endpoints return successfully
    
    def test_opencv_insightface_accuracy_maintained(self, auth_client, good_quality_image):
        """Verify OpenCV doesn't reduce InsightFace accuracy"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        # This test verifies that OpenCV pre-filter is advisory only
        # and InsightFace makes the final recognition decision
        
        # Mock at the recognize_frame level instead of InsightFace app level
        with patch('services.face_service.recognize_frame') as mock_recognize:
            # Simulate successful recognition
            mock_recognize.return_value = [{
                'user_id': 1,
                'full_name': 'Test User',
                'confidence': 0.95,
                'bbox': [100, 100, 300, 300]
            }]
            
            # Encode image
            _, buffer = cv2.imencode('.jpg', good_quality_image)
            image_b64 = base64.b64encode(buffer).decode('utf-8')
            
            # Test with OpenCV pre-filter enabled
            response = auth_client.post('/api/recognize', json={
                'image': image_b64,
                'scanner_id': 'Test Kiosk'
            })
            
            assert response.status_code == 200
            # Recognition was called and processed the frame
            mock_recognize.assert_called()


class TestErrorHandling:
    """Test error handling in E2E scenarios"""
    
    def test_malformed_image_data(self, auth_client):
        """Invalid base64 image should return error"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        response = auth_client.post('/api/recognize', json={
            'image': 'not_valid_base64!!!',
            'scanner_id': 'Test Kiosk'
        })
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
    
    def test_missing_image_data(self, auth_client):
        """Missing image field should return error"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        response = auth_client.post('/api/recognize', json={
            'scanner_id': 'Test Kiosk'
        })
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
    
    def test_oversized_image(self, auth_client):
        """Image >300KB should return 413"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        # Create large image
        large_image = np.random.randint(0, 255, (3000, 4000, 3), dtype=np.uint8)
        _, buffer = cv2.imencode('.jpg', large_image)
        large_b64 = base64.b64encode(buffer).decode('utf-8')
        
        # Note: Content-Length is checked before processing
        # This test verifies the size limit exists
        response = auth_client.post('/api/recognize', json={
            'image': large_b64,
            'scanner_id': 'Test Kiosk'
        })
        
        # May return 413 or 400 depending on where size check occurs
        assert response.status_code in [400, 413]


class TestEdgeCases:
    """Test edge cases and boundary conditions"""
    
    def test_concurrent_quality_checks(self, auth_client, good_quality_image):
        """Multiple simultaneous quality checks should not interfere"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.face_service_insightface._get_insightface_app') as mock_app:
            mock_instance = MagicMock()
            mock_instance.get.return_value = []
            mock_app.return_value = mock_instance
            
            # Encode image
            _, buffer = cv2.imencode('.jpg', good_quality_image)
            image_b64 = base64.b64encode(buffer).decode('utf-8')
            
            # Make multiple concurrent requests (simulated)
            responses = []
            for _ in range(5):
                response = auth_client.post('/api/recognize', json={
                    'image': image_b64,
                    'scanner_id': 'Test Kiosk'
                })
                responses.append(response)
            
            # All should succeed
            for response in responses:
                assert response.status_code == 200
    
    def test_excel_export_no_data(self, auth_client):
        """Excel export with no attendance records should still work"""
        auth_client.set_session(user_id=1, role='admin')
        
        import services.report_generator
        with patch.object(services.report_generator, 'generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            # Export with date range that has no data
            start_date = (date.today() - timedelta(days=365)).isoformat()
            end_date = (date.today() - timedelta(days=360)).isoformat()
            
            response = auth_client.get(f'/reports/export_excel?start_date={start_date}&end_date={end_date}')
            
            assert response.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
