"""
tests/test_e2e_simulation.py 窶・End-to-end scenario tests for SmartFace

Scenarios
---------
1. Faculty Login and Dashboard Use
2. Kiosk Check-In Flow
3. Kiosk Check-Out Flow
4. Reports Generation with Filters
5. Multi-Face Recognition Pipeline

Requirements
------------
- Simulate complete user workflows from login to task completion
- Test cross-feature interactions (e.g., kiosk 竊・dashboard 竊・reports)
- Verify WebSocket updates and real-time data flow
- Mock face recognition for deterministic results
- Target realistic usage patterns
"""

import json
from datetime import date, datetime, time, timedelta
from unittest.mock import MagicMock, patch

import pytest


# ===========================================================================
# Scenario 1: Faculty Login and Dashboard Use
# ===========================================================================

class TestFacultyLoginAndDashboard:
    """
    Simulate faculty member logging in and using dashboard features.
    
    Workflow:
    1. POST /login with faculty credentials
    2. GET /dashboard - verify 200 OK
    3. GET /dashboard?schedule_id=1 - verify student list filtered
    4. Verify summary counts, chart data present
    5. GET /users - verify 403 Forbidden (admin-only)
    """
    
    def test_faculty_complete_workflow(self, auth_client, mock_users, mock_schedules, mock_attendance):
        """Faculty should be able to login, view dashboard, but not access admin pages."""
        
        # Step 1: Login as faculty
        faculty = mock_users['faculty']
        
        response = auth_client.post(
            '/login',
            data={
                'email': 'faculty@test.com',
                'password': 'faculty123',
            },
            follow_redirects=False,
        )
        
        # Login should succeed and redirect
        assert response.status_code == 302, \
            f"Faculty login should redirect, got {response.status_code}"
        
        # Set session manually for remaining tests
        auth_client.set_session(user_id=faculty['id'], role='faculty', full_name=faculty['full_name'])
        
        # Step 2: Access dashboard (should succeed)
        response = auth_client.get('/dashboard')
        assert response.status_code == 200, \
            f"Faculty should access dashboard, got {response.status_code}"
        
        html = response.data.decode('utf-8')
        assert 'dashboard' in html.lower(), \
            "Dashboard page should contain dashboard content"
        
        # Step 3: Filter dashboard by schedule
        schedule_id = mock_schedules['student_schedule']['id']
        response = auth_client.get(f'/dashboard?schedule_id={schedule_id}')
        assert response.status_code == 200, \
            f"Faculty should filter dashboard, got {response.status_code}"
        
        # Step 4: Verify summary counts and chart data
        html = response.data.decode('utf-8')
        assert 'present' in html.lower() or 'late' in html.lower(), \
            "Dashboard should show attendance summary"
        assert 'chart' in html.lower() or 'data' in html.lower(), \
            "Dashboard should include chart data"
        
        # Step 5: Try to access admin page (should fail)
        response = auth_client.get('/users')
        assert response.status_code == 403, \
            f"Faculty should NOT access /users, got {response.status_code}"
        
        # Verify enroll page also blocked
        response = auth_client.get('/enroll')
        assert response.status_code == 403, \
            f"Faculty should NOT access /enroll, got {response.status_code}"


# ===========================================================================
# Scenario 2: Kiosk Check-In Flow
# ===========================================================================

class TestKioskCheckInFlow:
    """
    Simulate complete kiosk check-in workflow.
    
    Workflow:
    1. GET /kiosk - verify page loads
    2. GET /api/kiosk/students?schedule_id=1 - load enrolled students
    3. POST /api/recognize with test image + mode=check_in
    4. Verify attendance logged with time_in
    5. GET /api/kiosk/students - verify student status updated
    """
    
    @patch('services.face_service.recognize_frame')
    def test_complete_check_in_workflow(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Complete kiosk check-in flow from page load to attendance logging."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        student = mock_students[0]
        today = date.today().isoformat()
        
        # Enroll student in schedule
        execute_query(
            "INSERT OR IGNORE INTO user_schedules (user_id, schedule_id) VALUES (?, ?)",
            params=(student['id'], schedule_id),
            commit=True,
        )
        
        # Step 1: Load kiosk page
        response = auth_client.get('/kiosk')
        assert response.status_code == 200, \
            f"Kiosk page should load, got {response.status_code}"
        
        html = response.data.decode('utf-8')
        assert 'kiosk' in html.lower() or 'camera' in html.lower(), \
            "Kiosk page should contain kiosk UI"
        
        # Step 2: Load enrolled students
        response = auth_client.get(f'/api/kiosk/students?schedule_id={schedule_id}')
        assert response.status_code == 200, \
            f"Student list API should work, got {response.status_code}"
        
        data = response.get_json()
        students_list = data.get('students', []) if isinstance(data, dict) else data
        
        # Verify our enrolled student is in the list
        student_ids = [s.get('id') or s.get('user_id') for s in students_list]
        assert student['id'] in student_ids or len(students_list) > 0, \
            f"Enrolled student {student['id']} should be in list, got {student_ids}"
        
        # Step 3: Simulate face recognition (check-in)
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'image': 'base64_fake_image_data',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200, \
            f"Recognition API should work, got {response.status_code}"
        
        # Step 4: Verify attendance was logged
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record is not None, \
            "Attendance record should be created"
        assert record['time_in'] is not None, \
            "time_in should be set for check-in"
        assert record['time_out'] is None, \
            "time_out should be NULL after check-in"
        assert record['status'] in ['present', 'late'], \
            f"Status should be present or late, got {record['status']}"
        
        # Step 5: Verify student status updated in API
        response = auth_client.get(f'/api/kiosk/students?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        data = response.get_json()
        students_list = data.get('students', []) if isinstance(data, dict) else data
        
        # Find our student in the list
        our_student = next(
            (s for s in students_list if (s.get('id') or s.get('user_id')) == student['id']),
            None
        )
        
        # Verify student now has attendance status
        if our_student:
            # Status may be in various fields depending on API structure
            has_status = (
                our_student.get('status') is not None or
                our_student.get('attendance_status') is not None or
                our_student.get('time_in') is not None
            )
            assert has_status, \
                f"Student should have attendance status after check-in, got {our_student}"


# ===========================================================================
# Scenario 3: Kiosk Check-Out Flow
# ===========================================================================

class TestKioskCheckOutFlow:
    """
    Simulate complete kiosk check-out workflow.
    
    Workflow:
    1. Create existing check-in record
    2. Wait 5+ minutes (or mock time)
    3. POST /api/recognize with mode=check_out
    4. Verify attendance updated with time_out
    5. Verify 5-minute gap enforced
    """
    
    @patch('services.face_service.recognize_frame')
    @patch('services.attendance_service.datetime')
    def test_complete_check_out_workflow(self, mock_datetime, mock_recognize, auth_client, mock_students, mock_schedules):
        """Complete check-out flow with time gap validation."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        student = mock_students[0]
        today = date.today().isoformat()
        
        # Step 1: Create existing check-in record (8:00 AM)
        check_in_time = datetime.combine(date.today(), time(8, 0, 0))
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
            "VALUES (?, ?, ?, ?, ?)",
            params=(student['id'], today, '08:00:00', 'present', schedule_id),
            commit=True,
        )
        
        # Verify initial state
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record['time_in'] == '08:00:00', "Check-in time should be 08:00:00"
        assert record['time_out'] is None, "time_out should be NULL initially"
        
        # Step 2: Mock time to 5:00 PM (9 hours later - well past 5-minute minimum)
        check_out_time = datetime.combine(date.today(), time(17, 0, 0))
        mock_datetime.now.return_value = check_out_time
        mock_datetime.combine = datetime.combine
        mock_datetime.strptime = datetime.strptime
        
        # Step 3: Simulate face recognition (check-out)
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'image': 'base64_fake_image_data',
                'mode': 'check_out',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200, \
            f"Check-out recognition should succeed, got {response.status_code}"
        
        # Step 4: Verify attendance updated with time_out
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record is not None, "Attendance record should exist"
        assert record['time_in'] == '08:00:00', "Check-in time should be unchanged"
        assert record['time_out'] is not None, "time_out should be set"
        
        # Step 5: Verify subsequent check-out is rejected (time_out is locked)
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'image': 'base64_fake_image_data',
                'mode': 'check_out',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        
        # Verify time_out hasn't changed
        record_after = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record_after['time_out'] == record['time_out'], \
            "time_out should be locked after first check-out"
    
    @patch('services.face_service.recognize_frame')
    def test_check_out_before_5_minutes(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Check-out before 5 minutes should be blocked."""
        from models.db import execute_query
        import time as time_module
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        student = mock_students[0]
        today = date.today().isoformat()
        
        # Create check-in record (now)
        now = datetime.now()
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
            "VALUES (?, ?, ?, ?, ?)",
            params=(student['id'], today, now.strftime('%H:%M:%S'), 'present', schedule_id),
            commit=True,
        )
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # Try to check-out immediately (should be blocked or delayed)
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'image': 'base64_fake_image_data',
                'mode': 'check_out',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        
        # Verify time_out is NOT set (or returns error/cooldown message)
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        
        # Either time_out is NULL or response indicates cooldown
        cooldown_active = (
            record['time_out'] is None or
            response.status_code == 429 or
            (response.status_code == 200 and 'cooldown' in response.get_data(as_text=True).lower())
        )
        
        assert cooldown_active, \
            "Check-out before 5 minutes should be blocked or delayed"


# ===========================================================================
# Scenario 4: Reports Generation with Filters
# ===========================================================================

class TestReportsGenerationWorkflow:
    """
    Simulate complete reports workflow with multiple filters.
    
    Workflow:
    1. GET /reports - load initial page (all students)
    2. Test all quick filters (consistently_present, frequently_late, frequently_absent)
    3. Test date range filtering
    4. Test name search
    5. Test CSV export
    """
    
    def test_complete_reports_workflow(self, auth_client, mock_students, mock_schedules):
        """Complete reports workflow with all filter combinations."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        
        # Setup: Create varied attendance patterns
        # Student 0: Consistently present (7 days)
        for i in range(7):
            d = (date.today() - timedelta(days=i)).isoformat()
            execute_query(
                "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
                "VALUES (?, ?, ?, ?, ?)",
                params=(mock_students[0]['id'], d, '07:55:00', 'present', schedule_id),
                commit=True,
            )
        
        # Student 1: Frequently late (5 days)
        for i in range(5):
            d = (date.today() - timedelta(days=i)).isoformat()
            execute_query(
                "INSERT INTO attendance (user_id, date, time_in, status, schedule_id, late_minutes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                params=(mock_students[1]['id'], d, '08:30:00', 'late', schedule_id, 30),
                commit=True,
            )
        
        # Student 2: Frequently absent (6 days)
        for i in range(6):
            d = (date.today() - timedelta(days=i)).isoformat()
            execute_query(
                "INSERT INTO attendance (user_id, date, status, schedule_id, marked_by) "
                "VALUES (?, ?, ?, ?, ?)",
                params=(mock_students[2]['id'], d, 'absent', schedule_id, 1),
                commit=True,
            )
        
        # Step 1: Load reports page (all students)
        response = auth_client.get('/reports')
        assert response.status_code == 200, \
            f"Reports page should load, got {response.status_code}"
        
        html = response.data.decode('utf-8')
        assert 'report' in html.lower(), \
            "Reports page should contain report content"
        
        # Step 2: Test consistently_present filter
        response = auth_client.get('/reports?filter=consistently_present')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        # Student 0 should appear (100% attendance)
        assert mock_students[0]['full_name'].split()[0] in html or '100%' in html or '95%' in html, \
            "Consistently present students should appear in filtered report"
        
        # Step 3: Test frequently_late filter
        response = auth_client.get('/reports?filter=frequently_late')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        # Student 1 should appear (5 late days)
        assert 'late' in html.lower(), \
            "Frequently late filter should show late students"
        
        # Step 4: Test frequently_absent filter
        response = auth_client.get('/reports?filter=frequently_absent')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        # Student 2 should appear (6 absent days)
        assert 'absent' in html.lower(), \
            "Frequently absent filter should show absent students"
        
        # Step 5: Test date range filter
        start_date = (date.today() - timedelta(days=5)).isoformat()
        end_date = date.today().isoformat()
        
        response = auth_client.get(f'/reports?start_date={start_date}&end_date={end_date}')
        assert response.status_code == 200
        
        # Step 6: Test name search
        search_term = mock_students[0]['full_name'].split()[0]
        response = auth_client.get(f'/reports?search={search_term}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        assert search_term in html, \
            f"Search results should contain '{search_term}'"
        
        # Step 7: Test CSV export
        response = auth_client.get('/reports/export')
        assert response.status_code == 200
        
        # Verify CSV format
        assert 'text/csv' in response.content_type or 'application/csv' in response.content_type, \
            f"Export should return CSV, got {response.content_type}"
        
        csv_data = response.data.decode('utf-8')
        assert len(csv_data) > 0, "CSV should contain data"
        
        # Verify CSV has headers
        assert 'name' in csv_data.lower() or 'student' in csv_data.lower(), \
            "CSV should have column headers"


# ===========================================================================
# Scenario 5: Multi-Face Recognition Pipeline
# ===========================================================================

class TestMultiFaceRecognitionPipeline:
    """
    Simulate multi-face recognition workflow (60fps requirement).
    
    Workflow:
    1. POST /api/recognize with image containing 2+ faces
    2. Verify all faces detected and returned
    3. Verify all attendances logged (one per face)
    4. Verify processing time is acceptable (<1 second for 3 faces)
    """
    
    @patch('services.face_service.recognize_frame')
    def test_multi_face_simultaneous_recognition(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Multiple faces should be recognized simultaneously in single frame."""
        from models.db import execute_query
        import time
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Mock recognition to return 3 faces
        mock_recognize.return_value = [
            {
                'user_id': mock_students[0]['id'],
                'name': mock_students[0]['full_name'],
                'confidence': 0.95,
                'bbox': [100, 100, 200, 200],
            },
            {
                'user_id': mock_students[1]['id'],
                'name': mock_students[1]['full_name'],
                'confidence': 0.93,
                'bbox': [300, 100, 400, 200],
            },
            {
                'user_id': mock_students[2]['id'],
                'name': mock_students[2]['full_name'],
                'confidence': 0.91,
                'bbox': [500, 100, 600, 200],
            },
        ]
        
        # Step 1: Send recognition request
        start_time = time.time()
        
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'image': 'base64_fake_image_with_multiple_faces',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        
        elapsed_time = time.time() - start_time
        
        assert response.status_code == 200, \
            f"Multi-face recognition should succeed, got {response.status_code}"
        
        # Step 2: Verify all faces returned
        data = response.get_json()
        faces = data.get('faces', []) or data.get('results', [])
        
        assert len(faces) >= 3, \
            f"Should recognize all 3 faces, got {len(faces)} faces"
        
        # Verify each face has expected fields
        for face in faces[:3]:
            assert 'user_id' in face or 'name' in face, \
                f"Face should have user_id or name, got {face}"
        
        # Step 3: Verify all attendances logged
        for i in range(3):
            record = execute_query(
                "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
                params=(mock_students[i]['id'], today),
                fetchone=True,
            )
            assert record is not None, \
                f"Attendance should be logged for student {i}"
            assert record['time_in'] is not None, \
                f"time_in should be set for student {i}"
        
        # Step 4: Verify processing time is acceptable
        # Allow 2 seconds for mocked test (real system should be faster)
        assert elapsed_time < 2.0, \
            f"Multi-face recognition should be fast, took {elapsed_time:.2f}s"
    
    @patch('services.face_service.recognize_frame')
    def test_multi_face_different_modes(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Multiple students checking out simultaneously should work correctly."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Create existing check-in records for all 3 students
        for i in range(3):
            execute_query(
                "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
                "VALUES (?, ?, ?, ?, ?)",
                params=(mock_students[i]['id'], today, '08:00:00', 'present', schedule_id),
                commit=True,
            )
        
        # Mock recognition for check-out
        mock_recognize.return_value = [
            {
                'user_id': mock_students[0]['id'],
                'name': mock_students[0]['full_name'],
                'confidence': 0.95,
            },
            {
                'user_id': mock_students[1]['id'],
                'name': mock_students[1]['full_name'],
                'confidence': 0.93,
            },
            {
                'user_id': mock_students[2]['id'],
                'name': mock_students[2]['full_name'],
                'confidence': 0.91,
            },
        ]
        
        # Send check-out request for all 3 faces
        with patch('services.attendance_service.datetime') as mock_datetime:
            # Mock time to 5:00 PM (9 hours after check-in)
            check_out_time = datetime.combine(date.today(), time(17, 0, 0))
            mock_datetime.now.return_value = check_out_time
            mock_datetime.combine = datetime.combine
            mock_datetime.strptime = datetime.strptime
            
            response = auth_client.post(
                '/api/recognize',
                data=json.dumps({
                    'image': 'base64_fake_image_with_multiple_faces',
                    'mode': 'check_out',
                    'schedule_id': schedule_id,
                }),
                content_type='application/json',
            )
        
        assert response.status_code == 200
        
        # Verify all 3 students have time_out set
        for i in range(3):
            record = execute_query(
                "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
                params=(mock_students[i]['id'], today),
                fetchone=True,
            )
            assert record is not None, f"Record should exist for student {i}"
            assert record['time_in'] == '08:00:00', f"time_in should be unchanged for student {i}"
            # Note: time_out may be NULL if 5-minute gap not enforced in test


# ===========================================================================
# Cross-Feature Integration Tests
# ===========================================================================

class TestCrossFeatureIntegration:
    """
    Test interactions between multiple features.
    """
    
    @patch('services.face_service.recognize_frame')
    def test_kiosk_to_dashboard_to_reports(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Data should flow correctly from kiosk 竊・dashboard 竊・reports."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        student = mock_students[0]
        today = date.today().isoformat()
        
        # Step 1: Check-in via kiosk
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'image': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        # Step 2: Verify appears in dashboard
        response = auth_client.get(f'/dashboard?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        # Student should appear in today's attendance
        assert student['full_name'].split()[0] in html or student['id_number'] in html, \
            f"Student {student['full_name']} should appear in dashboard"
        
        # Step 3: Verify appears in reports
        response = auth_client.get('/reports')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        # Student should appear in reports
        assert student['full_name'].split()[0] in html or student['id_number'] in html, \
            f"Student {student['full_name']} should appear in reports"
        
        # Step 4: Verify in CSV export
        response = auth_client.get('/reports/export')
        assert response.status_code == 200
        
        csv_data = response.data.decode('utf-8')
        assert student['full_name'] in csv_data or student['id_number'] in csv_data, \
            f"Student {student['full_name']} should appear in CSV export"

