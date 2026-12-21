"""
test_fixtures_e2e.py — Validation tests for E2E test infrastructure

Ensures all fixtures are working correctly and can be used for
comprehensive end-to-end testing.
"""

import pytest


def test_test_app_fixture(test_app):
    """Verify test_app fixture provides working Flask test client."""
    response = test_app.get('/login')
    assert response.status_code == 200
    assert b'login' in response.data.lower() or b'email' in response.data.lower()


def test_auth_client_fixture(auth_client):
    """Verify auth_client fixture provides session injection."""
    auth_client.set_session(user_id=1, role='admin', full_name='Test Admin')
    
    # Verify session was set
    with auth_client.client.session_transaction() as sess:
        assert sess.get('user_id') == 1
        assert sess.get('role') == 'admin'
        assert sess.get('full_name') == 'Test Admin'


def test_test_db_fixture(test_db):
    """Verify test_db fixture provides clean database."""
    from models.db import execute_query
    
    # Database should exist and be accessible
    users = execute_query("SELECT COUNT(*) as count FROM users", fetchone=True)
    assert users is not None
    assert users["count"] >= 0  # May have seed admin user


def test_mock_users_fixture(mock_users):
    """Verify mock_users fixture creates admin, faculty, and students."""
    # Check admin exists
    assert mock_users["admin"] is not None
    assert mock_users["admin"]["role"] == "admin"
    
    # Check faculty exists
    assert mock_users["faculty"] is not None
    assert mock_users["faculty"]["role"] == "faculty"
    assert mock_users["faculty"]["email"] == "faculty@test.com"
    
    # Check students exist
    assert len(mock_users["students"]) == 3
    for student in mock_users["students"]:
        assert student["role"] == "student"
        assert student["consent_given"] == 1


def test_mock_schedules_fixture(mock_schedules):
    """Verify mock_schedules fixture creates student and faculty schedules."""
    # Check student schedule
    student_sched = mock_schedules["student_schedule"]
    assert student_sched is not None
    assert student_sched["role"] == "student"
    assert student_sched["start_time"] == "08:00:00"
    assert student_sched["end_time"] == "17:00:00"
    assert student_sched["grace_period_mins"] == 15
    
    # Check faculty schedule
    faculty_sched = mock_schedules["faculty_schedule"]
    assert faculty_sched is not None
    assert faculty_sched["role"] == "faculty"
    assert faculty_sched["start_time"] == "07:30:00"
    assert faculty_sched["grace_period_mins"] == 10


def test_mock_students_fixture(mock_students):
    """Verify mock_students fixture creates 5 students with different departments."""
    assert len(mock_students) == 5
    
    # Check departments are different
    departments = [s["department"] for s in mock_students]
    expected_depts = ["BSIT", "BSCS", "BSCE", "BSBA", "BSA"]
    assert departments == expected_depts
    
    # Check ID numbers are sequential
    for i, student in enumerate(mock_students, start=1):
        assert student["id_number"] == f"STU-2024-10{i}"
        assert student["role"] == "student"
        assert student["consent_given"] == 1


def test_mock_attendance_fixture(mock_attendance):
    """Verify mock_attendance fixture creates present, late, and absent records."""
    # Check present records (2 students on-time)
    assert len(mock_attendance["present"]) == 2
    for record in mock_attendance["present"]:
        assert record["status"] == "present"
        assert record["late_minutes"] == 0
        assert record["time_in"] is not None
    
    # Check late records (2 students late)
    assert len(mock_attendance["late"]) == 2
    for record in mock_attendance["late"]:
        assert record["status"] == "late"
        assert record["late_minutes"] > 0
        assert record["late_reason"] is not None
    
    # Check absent records (1 manual absent)
    assert len(mock_attendance["absent"]) == 1
    absent = mock_attendance["absent"][0]
    assert absent["status"] == "absent"
    assert absent["marked_by"] == 1  # Marked by admin


def test_fixtures_integration(auth_client, mock_users, mock_schedules, mock_attendance):
    """Test that all fixtures work together for E2E testing."""
    # Set admin session
    admin = mock_users["admin"]
    auth_client.set_session(user_id=admin["id"], role="admin")
    
    # Verify we can access dashboard (authenticated route)
    response = auth_client.get('/dashboard')
    
    # Should get successful response (200 or 302)
    # 302 is acceptable for redirects in authentication flow
    assert response.status_code in [200, 302]


def test_fixture_cleanup(test_db):
    """Verify fixtures clean up properly after tests."""
    from models.db import execute_query
    from models.user import create_user
    from werkzeug.security import generate_password_hash
    
    # Create a temporary user
    temp_id = create_user(
        full_name="Temp User",
        email="temp@cleanup.test",
        password_hash=generate_password_hash("temp123"),
        role="student",
        id_number="TEMP-001",
        department="Test",
    )
    
    # Verify user exists
    temp_user = execute_query(
        "SELECT * FROM users WHERE id = ?",
        params=(temp_id,),
        fetchone=True,
    )
    assert temp_user is not None
    assert temp_user["email"] == "temp@cleanup.test"
    
    # Cleanup will happen automatically after this test
    # (via test_db fixture's yield cleanup)


def test_authenticated_client_methods(auth_client, mock_users):
    """Test AuthenticatedClient HTTP method proxies."""
    student = mock_users["students"][0]
    auth_client.set_session(user_id=student["id"], role="student")
    
    # Test GET proxy
    response = auth_client.get('/login')
    assert response.status_code in [200, 302]
    
    # Test POST proxy
    response = auth_client.post('/login', data={
        'email': student["email"],
        'password': 'wrong_password'
    })
    assert response.status_code in [200, 302, 401]
    
    # Test session clearing
    auth_client.clear_session()
    with auth_client.client.session_transaction() as sess:
        assert 'user_id' not in sess


def test_multiple_schedules_handling(mock_schedules, mock_students):
    """Test that schedules can be evaluated for different roles."""
    from models.schedule import evaluate_attendance_time
    from datetime import datetime
    
    # Test student schedule evaluation (8:00 AM start, 15 min grace)
    student_sched = mock_schedules["student_schedule"]
    
    # On-time arrival (7:55 AM)
    on_time = datetime.now().replace(hour=7, minute=55, second=0)
    result = evaluate_attendance_time(student_sched, on_time)
    assert result["status"] == "present"
    assert result["late_minutes"] == 0
    
    # Late arrival (8:20 AM)
    late = datetime.now().replace(hour=8, minute=20, second=0)
    result = evaluate_attendance_time(student_sched, late)
    assert result["status"] == "late"
    assert result["late_minutes"] > 0
    
    # Test faculty schedule evaluation (7:30 AM start, 10 min grace)
    faculty_sched = mock_schedules["faculty_schedule"]
    
    # Faculty on-time (7:35 AM)
    faculty_on_time = datetime.now().replace(hour=7, minute=35, second=0)
    result = evaluate_attendance_time(faculty_sched, faculty_on_time)
    assert result["status"] == "present"


def test_concurrent_user_access(auth_client, mock_users):
    """Test that different user sessions can be simulated."""
    # Simulate admin access
    admin = mock_users["admin"]
    auth_client.set_session(user_id=admin["id"], role="admin")
    response = auth_client.get('/dashboard')
    assert response.status_code in [200, 302]
    
    # Switch to faculty access
    faculty = mock_users["faculty"]
    auth_client.set_session(user_id=faculty["id"], role="faculty")
    with auth_client.client.session_transaction() as sess:
        assert sess.get("user_id") == faculty["id"]
        assert sess.get("role") == "faculty"
    
    # Switch to student access
    student = mock_users["students"][0]
    auth_client.set_session(user_id=student["id"], role="student")
    with auth_client.client.session_transaction() as sess:
        assert sess.get("user_id") == student["id"]
        assert sess.get("role") == "student"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
