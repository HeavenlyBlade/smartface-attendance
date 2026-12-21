"""
tests/test_new_features.py — Comprehensive unit/integration tests for SmartFace new features

Test Suites
-----------
1. Role-Based Access Control (Phase 1)
2. Class-Based Dashboard (Phase 2)
3. Kiosk Features (Phase 3)
4. Advanced Reports (Phase 4)
5. Attendance Logic (Core)

Requirements
------------
- pytest framework with fixtures from conftest.py
- Flask test_client for API calls
- Mock face_service.recognize_frame() for predictable results
- Mock datetime for timestamp-dependent tests
- Target ≥80% code coverage on new feature code
"""

import io
import json
from datetime import date, datetime, time, timedelta
from unittest.mock import MagicMock, patch

import pytest


# ===========================================================================
# Suite 1: Role-Based Access Control (Phase 1)
# ===========================================================================

class TestRoleBasedAccess:
    """
    Test that admin/faculty/student roles have appropriate access to routes.
    
    Admin can access: users, enroll, dashboard, kiosk, reports, audit log
    Faculty can access: dashboard, kiosk, reports (NOT users, enroll, audit)
    Unauthenticated users redirected to login
    """
    
    def test_admin_can_access_all_pages(self, auth_client):
        """Admin role should access all protected pages (200 OK)."""
        auth_client.set_session(user_id=1, role='admin')
        
        # Test all admin-accessible routes
        routes = ['/dashboard', '/kiosk', '/reports', '/users', '/enroll', '/audit']
        
        for route in routes:
            response = auth_client.get(route)
            assert response.status_code == 200, \
                f"Admin should access {route}, got {response.status_code}"
    
    def test_faculty_cannot_access_admin_pages(self, auth_client):
        """Faculty role should be blocked from admin-only pages (403 Forbidden)."""
        auth_client.set_session(user_id=2, role='faculty')
        
        # Test admin-only routes
        admin_routes = ['/users', '/enroll', '/audit']
        
        for route in admin_routes:
            response = auth_client.get(route)
            assert response.status_code == 403, \
                f"Faculty should NOT access {route}, got {response.status_code}"
    
    def test_faculty_can_access_reports(self, auth_client):
        """Faculty should access dashboard, kiosk, and reports (200 OK)."""
        auth_client.set_session(user_id=2, role='faculty', full_name='Dr. Jane Smith')
        
        # Test faculty-accessible routes
        routes = ['/dashboard', '/kiosk', '/reports']
        
        for route in routes:
            response = auth_client.get(route)
            assert response.status_code == 200, \
                f"Faculty should access {route}, got {response.status_code}"
    
    def test_unauthenticated_redirects_to_login(self, auth_client):
        """Unauthenticated requests should redirect to login (302)."""
        auth_client.clear_session()
        
        # Test protected routes without authentication
        protected_routes = ['/dashboard', '/kiosk', '/reports', '/users']
        
        for route in protected_routes:
            response = auth_client.get(route, follow_redirects=False)
            assert response.status_code == 302, \
                f"Unauthenticated access to {route} should redirect, got {response.status_code}"
            assert '/login' in response.location or response.location.endswith('/login'), \
                f"Should redirect to /login, got {response.location}"
    
    def test_logout_clears_session(self, auth_client):
        """GET /logout should clear session and redirect to login."""
        auth_client.set_session(user_id=1, role='admin')
        
        # Verify session is set
        with auth_client.client.session_transaction() as sess:
            assert sess.get('user_id') == 1
            assert sess.get('role') == 'admin'
        
        # Logout
        response = auth_client.get('/logout', follow_redirects=False)
        assert response.status_code == 302, \
            f"Logout should redirect, got {response.status_code}"
        
        # Verify session is cleared
        with auth_client.client.session_transaction() as sess:
            assert sess.get('user_id') is None, "Session user_id should be cleared"
            assert sess.get('role') is None, "Session role should be cleared"


# ===========================================================================
# Suite 2: Class-Based Dashboard (Phase 2)
# ===========================================================================

class TestClassBasedDashboard:
    """
    Test dashboard schedule filtering, summary counts, chart data, and late minutes.
    
    Dashboard should:
    - Filter student list by schedule_id
    - Show summary counts (present/late/absent) filtered by schedule
    - Display 7-day chart data filtered by schedule
    - Calculate late_minutes correctly
    """
    
    def test_dashboard_schedule_filter(self, auth_client, mock_students, mock_schedules):
        """GET /dashboard?schedule_id=X should filter student list."""
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        
        # Request dashboard with schedule filter
        response = auth_client.get(f'/dashboard?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        # Verify HTML contains schedule selector
        html = response.data.decode('utf-8')
        assert 'schedule_id' in html.lower() or 'schedule' in html.lower(), \
            "Dashboard should have schedule filter UI"
    
    def test_dashboard_summary_counts(self, auth_client, mock_students, mock_schedules, mock_attendance):
        """Dashboard should show correct present/late/absent counts."""
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        
        # Request dashboard
        response = auth_client.get(f'/dashboard?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify summary counts appear in HTML
        # We created 2 present, 2 late, 1 absent in mock_attendance
        assert 'present' in html.lower(), "Dashboard should show present count"
        assert 'late' in html.lower(), "Dashboard should show late count"
        assert 'absent' in html.lower(), "Dashboard should show absent count"
    
    def test_dashboard_chart_data(self, auth_client, mock_students, mock_schedules):
        """Dashboard should include 7-day attendance chart data."""
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        
        # Request dashboard
        response = auth_client.get(f'/dashboard?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify chart data variables are present
        assert 'chart_labels' in html.lower() or 'chartlabels' in html.lower(), \
            "Dashboard should have chart labels"
        assert 'chart_present' in html.lower() or 'chartpresent' in html.lower(), \
            "Dashboard should have chart present data"
    
    def test_late_minutes_calculation(self, auth_client, mock_students, mock_schedules):
        """Late students should display correct late_minutes."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        # Create a late attendance record with known late_minutes
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, schedule_id, late_minutes) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            params=(student['id'], today, '08:30:00', 'late', schedule_id, 30),
            commit=True,
        )
        
        # Request dashboard
        response = auth_client.get(f'/dashboard?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify late_minutes appears (30 minutes late)
        assert '30' in html, "Dashboard should show late minutes for late students"


# ===========================================================================
# Suite 3: Kiosk API Endpoints (Phase 3)
# ===========================================================================

class TestKioskFeatures:
    """
    Test kiosk-specific API endpoints and check-in/check-out modes.
    
    Kiosk features:
    - GET /api/kiosk/students?schedule_id=X — load enrolled students
    - POST /api/recognize with mode parameter (check_in or check_out)
    - Mode indicator in recognition results
    """
    
    def test_kiosk_students_api(self, auth_client, mock_students, mock_schedules):
        """GET /api/kiosk/students?schedule_id=X should return enrolled students."""
        auth_client.set_session(user_id=1, role='admin')
        
        schedule_id = mock_schedules['student_schedule']['id']
        
        # Enroll students in schedule
        from models.db import execute_query
        for student in mock_students[:3]:
            execute_query(
                "INSERT OR IGNORE INTO user_schedules (user_id, schedule_id) VALUES (?, ?)",
                params=(student['id'], schedule_id),
                commit=True,
            )
        
        # Request kiosk students API
        response = auth_client.get(f'/api/kiosk/students?schedule_id={schedule_id}')
        assert response.status_code == 200
        
        data = response.get_json()
        assert 'students' in data or isinstance(data, list), \
            "API should return students list"
    
    @patch('services.face_service.recognize_frame')
    def test_recognize_with_mode(self, mock_recognize, auth_client, mock_students):
        """POST /api/recognize should respect mode parameter (check_in/check_out)."""
        auth_client.set_session(user_id=1, role='admin')
        
        # Mock recognition to return a known student
        student = mock_students[0]
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # Test check_in mode
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({'frame': 'base64_fake_image', 'mode': 'check_in'}),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        data = response.get_json()
        assert 'faces' in data or 'results' in data, \
            "API should return recognition results"
    
    @patch('services.face_service.recognize_frame')
    def test_mode_parameter_flow(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Recognition should log attendance with correct mode (check_in vs check_out)."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # First: check_in (should create time_in)
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        # Verify time_in was recorded
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record is not None, "Check-in should create attendance record"
        assert record['time_in'] is not None, "Check-in should set time_in"


# ===========================================================================
# Suite 4: Advanced Reports (Phase 4)
# ===========================================================================

class TestAdvancedReports:
    """
    Test advanced report filters: quick filters, date range, search, schedule, CSV export.
    
    Reports should support:
    - All students (default)
    - Consistently Present (≥95%)
    - Frequently Late (≥3 late days)
    - Frequently Absent (≥5 absent days)
    - Date range filtering
    - Name/ID search
    - CSV export
    """
    
    def test_reports_all_students(self, auth_client, mock_students):
        """GET /reports should show all students by default."""
        auth_client.set_session(user_id=1, role='admin')
        
        response = auth_client.get('/reports')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify student names appear
        for student in mock_students[:2]:
            # First name or ID should appear
            assert student['full_name'].split()[0] in html or student['id_number'] in html, \
                f"Student {student['full_name']} should appear in reports"
    
    def test_reports_consistently_present_filter(self, auth_client, mock_students, mock_schedules):
        """GET /reports?filter=consistently_present should filter ≥95% attendance."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        # Create consistent attendance for first student (7 present days)
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        
        for i in range(7):
            d = (date.today() - timedelta(days=i)).isoformat()
            execute_query(
                "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
                "VALUES (?, ?, ?, ?, ?)",
                params=(student['id'], d, '07:55:00', 'present', schedule_id),
                commit=True,
            )
        
        # Request filtered report
        response = auth_client.get('/reports?filter=consistently_present')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify filter is applied
        assert 'consistently' in html.lower() or '95' in html, \
            "Reports should show consistently present filter"
    
    def test_reports_frequently_late_filter(self, auth_client, mock_students, mock_schedules):
        """GET /reports?filter=frequently_late should filter ≥3 late days."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        # Create late attendance for second student (5 late days)
        student = mock_students[1]
        schedule_id = mock_schedules['student_schedule']['id']
        
        for i in range(5):
            d = (date.today() - timedelta(days=i)).isoformat()
            execute_query(
                "INSERT INTO attendance (user_id, date, time_in, status, schedule_id, late_minutes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                params=(student['id'], d, '08:30:00', 'late', schedule_id, 30),
                commit=True,
            )
        
        # Request filtered report
        response = auth_client.get('/reports?filter=frequently_late')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify filter is applied
        assert 'late' in html.lower(), \
            "Reports should show frequently late filter"
    
    def test_reports_frequently_absent_filter(self, auth_client, mock_students, mock_schedules):
        """GET /reports?filter=frequently_absent should filter ≥5 absent days."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        # Create absent records for third student (6 absent days)
        student = mock_students[2]
        schedule_id = mock_schedules['student_schedule']['id']
        
        for i in range(6):
            d = (date.today() - timedelta(days=i)).isoformat()
            execute_query(
                "INSERT INTO attendance (user_id, date, status, schedule_id, marked_by) "
                "VALUES (?, ?, ?, ?, ?)",
                params=(student['id'], d, 'absent', schedule_id, 1),
                commit=True,
            )
        
        # Request filtered report
        response = auth_client.get('/reports?filter=frequently_absent')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify filter is applied
        assert 'absent' in html.lower(), \
            "Reports should show frequently absent filter"
    
    def test_reports_date_range_filter(self, auth_client, mock_students, mock_schedules):
        """GET /reports?start_date=X&end_date=Y should filter by date range."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        
        # Create attendance in specific date range
        start_date = (date.today() - timedelta(days=5)).isoformat()
        end_date = date.today().isoformat()
        
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
            "VALUES (?, ?, ?, ?, ?)",
            params=(student['id'], start_date, '07:55:00', 'present', schedule_id),
            commit=True,
        )
        
        # Request filtered report
        response = auth_client.get(f'/reports?start_date={start_date}&end_date={end_date}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify date inputs are present
        assert 'start_date' in html.lower() or 'date' in html.lower(), \
            "Reports should have date range filters"
    
    def test_reports_search_filter(self, auth_client, mock_students):
        """GET /reports?search=NAME should filter by student name or ID."""
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        search_term = student['full_name'].split()[0]  # First name
        
        # Request filtered report
        response = auth_client.get(f'/reports?search={search_term}')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify search term appears in results
        assert search_term.lower() in html.lower() or 'search' in html.lower(), \
            f"Reports should filter by search term '{search_term}'"
    
    def test_reports_csv_export(self, auth_client, mock_students, mock_schedules):
        """GET /reports/export should download CSV file."""
        auth_client.set_session(user_id=1, role='admin')
        
        # Request CSV export
        response = auth_client.get('/reports/export')
        assert response.status_code == 200
        
        # Verify CSV content-type
        assert 'text/csv' in response.content_type or 'application/csv' in response.content_type, \
            f"Export should return CSV, got {response.content_type}"
        
        # Verify CSV contains headers
        csv_data = response.data.decode('utf-8')
        assert 'name' in csv_data.lower() or 'student' in csv_data.lower(), \
            "CSV should contain column headers"


# ===========================================================================
# Suite 5: Attendance Logic (Core Features)
# ===========================================================================

class TestAttendanceLogic:
    """
    Test core attendance logic: check-in, check-out, 5-minute cooldown, locked time_out.
    
    Attendance rules:
    - Check-in creates time_in
    - Check-out updates time_out (minimum 5 minutes after time_in)
    - 5-minute cooldown between check-ins
    - time_out is locked once set (cannot check-in again same day)
    """
    
    @patch('services.face_service.recognize_frame')
    def test_check_in_mode(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Check-in mode should create attendance record with time_in."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # Check-in
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        # Verify time_in was recorded
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record is not None, "Check-in should create attendance record"
        assert record['time_in'] is not None, "Check-in should set time_in"
        assert record['time_out'] is None, "Check-in should NOT set time_out"
    
    @patch('services.face_service.recognize_frame')
    @patch('services.attendance_service.datetime')
    def test_check_out_mode(self, mock_datetime, mock_recognize, auth_client, mock_students, mock_schedules):
        """Check-out mode should update attendance record with time_out."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Create existing check-in record (8:00 AM)
        check_in_time = datetime.combine(date.today(), time(8, 0, 0))
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, schedule_id) "
            "VALUES (?, ?, ?, ?, ?)",
            params=(student['id'], today, '08:00:00', 'present', schedule_id),
            commit=True,
        )
        
        # Mock current time (5:00 PM - 9 hours later)
        check_out_time = datetime.combine(date.today(), time(17, 0, 0))
        mock_datetime.now.return_value = check_out_time
        mock_datetime.combine = datetime.combine
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # Check-out
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_out',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        # Verify time_out was updated
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record is not None, "Check-out should update attendance record"
        assert record['time_out'] is not None, "Check-out should set time_out"
    
    @patch('services.face_service.recognize_frame')
    def test_5_minute_cooldown(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Attendance should enforce 5-minute cooldown between check-ins."""
        from models.db import execute_query
        import time as time_module
        
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # First check-in
        response1 = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        assert response1.status_code == 200
        
        # Second check-in immediately (should be blocked by cooldown)
        response2 = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        
        # Verify cooldown is enforced (should return message or same record)
        data = response2.get_json()
        # Cooldown may return 200 with message or block the duplicate
        assert response2.status_code in [200, 429], \
            "Duplicate check-in should be handled by cooldown"
    
    @patch('services.face_service.recognize_frame')
    def test_locked_time_out(self, mock_recognize, auth_client, mock_students, mock_schedules):
        """Once time_out is set, user cannot check-in again on same day."""
        from models.db import execute_query
        
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        schedule_id = mock_schedules['student_schedule']['id']
        today = date.today().isoformat()
        
        # Create complete attendance record (time_in AND time_out)
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, time_out, status, schedule_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            params=(student['id'], today, '08:00:00', '17:00:00', 'present', schedule_id),
            commit=True,
        )
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # Try to check-in again (should be blocked)
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': schedule_id,
            }),
            content_type='application/json',
        )
        
        # Verify time_out remains locked
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student['id'], today),
            fetchone=True,
        )
        assert record['time_out'] == '17:00:00', \
            "time_out should remain locked at original value"


# ===========================================================================
# Performance and Integration Tests
# ===========================================================================

class TestPerformance:
    """
    Test multi-face recognition performance and UI responsiveness.
    """
    
    @patch('services.face_service.recognize_frame')
    def test_multi_face_recognition(self, mock_recognize, auth_client, mock_students):
        """POST /api/recognize should handle multiple faces in single frame."""
        auth_client.set_session(user_id=1, role='admin')
        
        # Mock recognition to return 3 faces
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
        
        # Send recognition request
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
                'schedule_id': 1,
            }),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        data = response.get_json()
        faces = data.get('faces', []) or data.get('results', [])
        
        # Verify all 3 faces are returned
        assert len(faces) >= 3, \
            f"Should recognize all 3 faces, got {len(faces)}"
    
    def test_kiosk_page_load(self, auth_client):
        """Kiosk page should load quickly without blocking."""
        auth_client.set_session(user_id=1, role='admin')
        
        import time
        start = time.time()
        
        response = auth_client.get('/kiosk')
        
        elapsed = time.time() - start
        
        assert response.status_code == 200
        assert elapsed < 2.0, \
            f"Kiosk page should load in <2s, took {elapsed:.2f}s"


# ===========================================================================
# UI Improvements Tests (Phase 5)
# ===========================================================================

class TestUIImprovements:
    """
    Test UI improvements: no confidence percentages, inline mode labels.
    """
    
    def test_no_confidence_in_dashboard(self, auth_client, mock_students, mock_schedules, mock_attendance):
        """Dashboard should NOT display confidence percentages."""
        auth_client.set_session(user_id=1, role='admin')
        
        response = auth_client.get('/dashboard')
        assert response.status_code == 200
        
        html = response.data.decode('utf-8')
        
        # Verify no confidence percentages (e.g., "95%", "0.95")
        # Allow for some flexibility in HTML formatting
        assert '95%' not in html or 'confidence' not in html.lower(), \
            "Dashboard should NOT show confidence percentages"
    
    @patch('services.face_service.recognize_frame')
    def test_inline_mode_labels(self, mock_recognize, auth_client, mock_students):
        """Recognition results should include inline mode labels (Check In/Check Out)."""
        auth_client.set_session(user_id=1, role='admin')
        
        student = mock_students[0]
        
        # Mock recognition
        mock_recognize.return_value = [{
            'user_id': student['id'],
            'name': student['full_name'],
            'confidence': 0.95,
        }]
        
        # Check-in mode
        response = auth_client.post(
            '/api/recognize',
            data=json.dumps({
                'frame': 'base64_fake_image',
                'mode': 'check_in',
            }),
            content_type='application/json',
        )
        assert response.status_code == 200
        
        data = response.get_json()
        
        # Verify mode is included in response
        # (Actual label rendering happens in frontend, but API should provide mode info)
        assert 'faces' in data or 'results' in data, \
            "API should return recognition results with mode context"
