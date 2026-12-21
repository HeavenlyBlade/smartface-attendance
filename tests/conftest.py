"""
tests/conftest.py — pytest configuration and shared fixtures for SmartFace.

Fixtures
--------
test_app    Flask test client (TESTING=True, SQLite in-memory or APPDATA path).
auth_client Wraps test_app with a set_session() helper that injects session
            variables via client.session_transaction().

Hypothesis settings
-------------------
Profile "smartface" is registered and loaded globally:
    max_examples=100, deadline=5000 ms
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("TESTING", "true")

import pytest
from hypothesis import settings

# ---------------------------------------------------------------------------
# sys.path — ensure the project root is importable from any working directory
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from database.init_db import init_db
try:
    init_db()
except Exception:
    pass

settings.register_profile("smartface", max_examples=100, deadline=5000)
settings.load_profile("smartface")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def test_app():
    """
    Flask test client with TESTING=True.

    Configuration overrides applied to every test run:
        TESTING         = True
        SECRET_KEY      = 'test-secret-key'
        DB_NAME         = 'smartface_test_db'  (falls back to real DB if needed)

    Yields the Flask test client (not the app) so callers can make requests
    directly:

        def test_something(test_app):
            response = test_app.get('/login')
            assert response.status_code == 200
    """
    from app import create_app

    app = create_app()
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret-key"

    with app.test_client() as client:
        with app.app_context():
            yield client


# ---------------------------------------------------------------------------
# AuthenticatedClient helper
# ---------------------------------------------------------------------------

class AuthenticatedClient:
    """
    Thin wrapper around a Flask test client that provides a convenience
    method for injecting session state without going through the login
    endpoint.

    Usage
    -----
        def test_admin_page(auth_client):
            auth_client.set_session(user_id=1, role='admin')
            response = auth_client.get('/dashboard')
            assert response.status_code == 200

        def test_student_blocked(auth_client):
            auth_client.set_session(user_id=5, role='student')
            response = auth_client.get('/dashboard')
            assert response.status_code == 403
    """

    def __init__(self, client):
        self._client = client

    # ------------------------------------------------------------------
    # Session helpers
    # ------------------------------------------------------------------

    def set_session(self, user_id: int = 1, role: str = "admin",
                    full_name: str = "Test User") -> None:
        """
        Inject authentication state into the current session.

        Parameters
        ----------
        user_id:    Numeric user ID stored in session['user_id']
        role:       Role string — 'admin', 'faculty', or 'student'
        full_name:  Display name stored in session['full_name']
        """
        with self._client.session_transaction() as sess:
            sess["user_id"]   = user_id
            sess["role"]      = role
            sess["full_name"] = full_name

    def clear_session(self) -> None:
        """Remove all session variables (simulates logout or session expiry)."""
        with self._client.session_transaction() as sess:
            sess.clear()

    # ------------------------------------------------------------------
    # HTTP method proxies
    # ------------------------------------------------------------------

    def get(self, *args, **kwargs):
        """Proxy GET to the underlying test client."""
        return self._client.get(*args, **kwargs)

    def post(self, *args, **kwargs):
        """Proxy POST to the underlying test client."""
        return self._client.post(*args, **kwargs)

    def put(self, *args, **kwargs):
        """Proxy PUT to the underlying test client."""
        return self._client.put(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Proxy DELETE to the underlying test client."""
        return self._client.delete(*args, **kwargs)

    # ------------------------------------------------------------------
    # Expose the raw client when needed
    # ------------------------------------------------------------------

    @property
    def client(self):
        """Access the underlying Flask test client directly."""
        return self._client


@pytest.fixture
def auth_client(test_app):
    """
    Authenticated test client with a set_session() convenience method.

    Wraps the test_app fixture so callers get session-injection helpers
    without boilerplate ``session_transaction`` blocks in every test.

    Example
    -------
        def test_faculty_blocked_from_enroll(auth_client):
            auth_client.set_session(user_id=2, role='faculty')
            response = auth_client.get('/enroll')
            assert response.status_code == 403
    """
    return AuthenticatedClient(test_app)


# ---------------------------------------------------------------------------
# Enhanced E2E Test Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def test_db():
    """
    Provides a clean test database connection.
    
    For SQLite: Uses the existing APPDATA test database (cleaned per test).
    Can be extended for PostgreSQL by setting TESTING_DB_URI environment variable.
    
    Yields the database connection and cleans up test data after each test.
    """
    from models.db import get_connection
    
    conn = get_connection()
    
    # Clean up test data before test
    _cleanup_test_data()
    
    yield conn
    
    # Clean up test data after test
    _cleanup_test_data()


def _cleanup_test_data():
    """Remove all test data from database tables (except seed data)."""
    from models.db import execute_query
    
    try:
        # Delete test attendance records (keep structure)
        execute_query("DELETE FROM attendance WHERE id > 0", commit=True)
        
        # Delete test face encodings (keep structure)
        execute_query("DELETE FROM face_encodings WHERE id > 0", commit=True)
        
        # Delete test users except seed admin (id=1)
        execute_query("DELETE FROM users WHERE id > 1", commit=True)
        
        # Delete test schedules except default (id=1)
        execute_query("DELETE FROM schedules WHERE id > 1", commit=True)
        
        # Delete test audit logs
        execute_query("DELETE FROM audit_logs WHERE id > 0", commit=True)
        
    except Exception as e:
        # Non-fatal - database might be in memory or not initialized
        pass


@pytest.fixture
def mock_users(test_db):
    """
    Create mock user accounts for E2E testing.
    
    Returns dict with:
        - admin: Admin user (id=1, pre-seeded)
        - faculty: Faculty user for teaching/monitoring
        - students: List of 3 student users with different departments
    """
    from models.user import create_user
    from werkzeug.security import generate_password_hash
    
    # Admin user (id=1) is pre-seeded, fetch it
    from models.user import get_user_by_id
    admin = get_user_by_id(1)
    
    # Create faculty user
    faculty_id = create_user(
        full_name="Dr. Jane Smith",
        email="faculty@test.com",
        password_hash=generate_password_hash("faculty123"),
        role="faculty",
        id_number="FAC-2024-001",
        department="Computer Science",
        consent_given=1,
    )
    faculty = get_user_by_id(faculty_id)
    
    # Create student users
    students = []
    student_data = [
        ("John Doe", "john@test.com", "STU-2024-001", "BSIT"),
        ("Alice Wong", "alice@test.com", "STU-2024-002", "BSCS"),
        ("Bob Martinez", "bob@test.com", "STU-2024-003", "BSCE"),
    ]
    
    for full_name, email, id_num, dept in student_data:
        student_id = create_user(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash("student123"),
            role="student",
            id_number=id_num,
            department=dept,
            consent_given=1,
        )
        students.append(get_user_by_id(student_id))
    
    return {
        "admin": admin,
        "faculty": faculty,
        "students": students,
    }


@pytest.fixture
def mock_schedules(test_db, mock_users):
    """
    Create mock schedules for E2E testing.
    
    Returns dict with:
        - student_schedule: Default student schedule (8AM-5PM, Mon-Fri)
        - faculty_schedule: Faculty schedule (7:30AM-5:30PM, Mon-Fri)
    """
    from models.schedule import create_schedule
    
    # Create student schedule
    student_schedule_id = create_schedule(
        name="Student Schedule - BSIT",
        department="BSIT",
        days_of_week="Monday,Tuesday,Wednesday,Thursday,Friday",
        start_time="08:00:00",
        end_time="17:00:00",
        grace_period_mins=15,
        is_default=1,
        is_active=1,
        role="student",
    )
    
    # Create faculty schedule
    faculty_schedule_id = create_schedule(
        name="Faculty Schedule - CS Department",
        department="Computer Science",
        days_of_week="Monday,Tuesday,Wednesday,Thursday,Friday",
        start_time="07:30:00",
        end_time="17:30:00",
        grace_period_mins=10,
        is_default=1,
        is_active=1,
        role="faculty",
    )
    
    from models.schedule import get_schedule_by_id
    
    return {
        "student_schedule": get_schedule_by_id(student_schedule_id),
        "faculty_schedule": get_schedule_by_id(faculty_schedule_id),
    }


@pytest.fixture
def mock_students(test_db):
    """
    Create 5 mock students for comprehensive E2E testing.
    
    Returns list of 5 student user dicts with:
        - Different departments (BSIT, BSCS, BSCE, BSBA, BSA)
        - Sequential ID numbers (STU-2024-101 to STU-2024-105)
        - All with consent_given=1
    """
    from models.user import create_user, get_user_by_id
    from werkzeug.security import generate_password_hash
    
    students_data = [
        ("Student One", "student1@test.com", "STU-2024-101", "BSIT"),
        ("Student Two", "student2@test.com", "STU-2024-102", "BSCS"),
        ("Student Three", "student3@test.com", "STU-2024-103", "BSCE"),
        ("Student Four", "student4@test.com", "STU-2024-104", "BSBA"),
        ("Student Five", "student5@test.com", "STU-2024-105", "BSA"),
    ]
    
    students = []
    for full_name, email, id_num, dept in students_data:
        student_id = create_user(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash("test123"),
            role="student",
            id_number=id_num,
            department=dept,
            consent_given=1,
        )
        students.append(get_user_by_id(student_id))
    
    return students


@pytest.fixture
def mock_attendance(test_db, mock_students, mock_schedules):
    """
    Create sample attendance records for E2E testing.
    
    Returns dict with:
        - present: List of on-time attendance records
        - late: List of late attendance records
        - absent: List of absent records (manual)
    """
    from models.db import execute_query
    from datetime import date, time
    
    today = date.today().isoformat()
    student_schedule_id = mock_schedules["student_schedule"]["id"]
    
    # Create present records (first 2 students, on-time)
    present_records = []
    for i in range(2):
        student = mock_students[i]
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, confidence, schedule_id, late_minutes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            params=(student["id"], today, "07:55:00", "present", 0.95, student_schedule_id, 0),
            commit=True,
        )
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student["id"], today),
            fetchone=True,
        )
        present_records.append(dict(record))
    
    # Create late records (next 2 students)
    late_records = []
    for i in range(2, 4):
        student = mock_students[i]
        execute_query(
            "INSERT INTO attendance (user_id, date, time_in, status, confidence, schedule_id, late_minutes, late_reason) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            params=(student["id"], today, "08:20:00", "late", 0.92, student_schedule_id, 20, "Traffic"),
            commit=True,
        )
        record = execute_query(
            "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
            params=(student["id"], today),
            fetchone=True,
        )
        late_records.append(dict(record))
    
    # Create manual absent record (last student)
    absent_records = []
    student = mock_students[4]
    execute_query(
        "INSERT INTO attendance (user_id, date, status, marked_by, schedule_id) "
        "VALUES (?, ?, ?, ?, ?)",
        params=(student["id"], today, "absent", 1, student_schedule_id),
        commit=True,
    )
    record = execute_query(
        "SELECT * FROM attendance WHERE user_id = ? AND date = ?",
        params=(student["id"], today),
        fetchone=True,
    )
    absent_records.append(dict(record))
    
    return {
        "present": present_records,
        "late": late_records,
        "absent": absent_records,
    }


# ---------------------------------------------------------------------------
# OpenCV and Excel Testing Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def dark_image():
    """Generate a synthetically dark test image (brightness < MIN_BRIGHTNESS)."""
    import numpy as np
    import cv2
    
    # Create dark gray image (brightness ~20)
    img = np.ones((480, 640, 3), dtype=np.uint8) * 20
    return img


@pytest.fixture
def bright_image():
    """Generate a synthetically bright test image (brightness > MAX_BRIGHTNESS)."""
    import numpy as np
    import cv2
    
    # Create bright image (brightness ~230)
    img = np.ones((480, 640, 3), dtype=np.uint8) * 230
    return img


@pytest.fixture
def blurry_image():
    """Generate a synthetically blurry test image (blur score < MIN_BLUR_THRESHOLD)."""
    import numpy as np
    import cv2
    
    # Create image and apply heavy blur
    img = np.random.randint(100, 150, (480, 640, 3), dtype=np.uint8)
    img = cv2.GaussianBlur(img, (51, 51), 0)
    return img


@pytest.fixture
def good_quality_image():
    """Generate a good quality test image (passes all checks)."""
    import numpy as np
    import cv2
    
    # Create good quality image with face-like pattern
    img = np.ones((480, 640, 3), dtype=np.uint8) * 150
    
    # Add face-like features (ellipse for face, circles for eyes)
    cv2.ellipse(img, (320, 240), (100, 130), 0, 0, 360, (120, 120, 120), -1)
    cv2.circle(img, (280, 220), 10, (50, 50, 50), -1)
    cv2.circle(img, (360, 220), 10, (50, 50, 50), -1)
    
    return img


@pytest.fixture
def small_face_image():
    """Generate image with face <10% of frame."""
    import numpy as np
    import cv2
    
    # Large frame with tiny face
    img = np.ones((480, 640, 3), dtype=np.uint8) * 150
    
    # Small face in corner (20x20 = 400px, frame = 307200px, ~0.13%)
    cv2.ellipse(img, (100, 100), (10, 13), 0, 0, 360, (120, 120, 120), -1)
    cv2.circle(img, (95, 95), 2, (50, 50, 50), -1)
    cv2.circle(img, (105, 95), 2, (50, 50, 50), -1)
    
    return img


@pytest.fixture
def large_face_image():
    """Generate image with face >70% of frame."""
    import numpy as np
    import cv2
    
    # Small frame with large face
    img = np.ones((480, 640, 3), dtype=np.uint8) * 150
    
    # Large face covering most of frame
    cv2.ellipse(img, (320, 240), (280, 350), 0, 0, 360, (120, 120, 120), -1)
    cv2.circle(img, (220, 180), 30, (50, 50, 50), -1)
    cv2.circle(img, (420, 180), 30, (50, 50, 50), -1)
    
    return img


@pytest.fixture
def empty_frame():
    """Generate frame with no faces (plain background)."""
    import numpy as np
    
    # Plain gray background
    img = np.ones((480, 640, 3), dtype=np.uint8) * 128
    return img


# ---------------------------------------------------------------------------
# Faker Test Data Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def fake():
    """
    Faker instance for generating test data.
    
    Usage:
        def test_something(fake):
            name = fake.name()
            email = fake.email()
    """
    from faker import Faker
    return Faker()


@pytest.fixture
def fake_student(fake):
    """
    Generate a single fake student record.
    
    Returns dict with:
        - full_name: Random realistic name
        - id_number: Format STU-2024-XXXXX
        - email: Random email address
        - role: 'student'
    
    Usage:
        def test_enrollment(fake_student):
            assert fake_student['role'] == 'student'
            assert '@' in fake_student['email']
    """
    return {
        'full_name': fake.name(),
        'id_number': f"2024{fake.random_number(digits=5, fix_len=True)}",
        'email': fake.email(),
        'role': 'student'
    }


@pytest.fixture
def fake_students(fake):
    """
    Generate 10 fake student records.
    
    Returns list of 10 student dicts with:
        - full_name: Random realistic names
        - id_number: Format STU-2024-XXXXX (unique per student)
        - email: Random email addresses
        - role: 'student'
    
    Usage:
        def test_bulk_enrollment(fake_students):
            assert len(fake_students) == 10
            assert all(s['role'] == 'student' for s in fake_students)
    """
    return [{
        'full_name': fake.name(),
        'id_number': f"2024{fake.random_number(digits=5, fix_len=True)}",
        'email': fake.email(),
        'role': 'student'
    } for _ in range(10)]
