# SmartFace E2E Test Infrastructure

Comprehensive end-to-end testing infrastructure for SmartFace attendance system, covering authentication, enrollment, face recognition, attendance tracking, and reporting features.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Test Database Setup](#test-database-setup)
3. [Available Fixtures](#available-fixtures)
4. [Running Tests](#running-tests)
5. [Coverage Reporting](#coverage-reporting)
6. [CI/CD Integration](#cicd-integration)
7. [Writing New Tests](#writing-new-tests)
8. [Troubleshooting](#troubleshooting)

---

## Quick Start

### Prerequisites

- Python 3.11 or 3.14
- Virtual environment activated
- Dependencies installed: `pip install -r requirements.txt`

### Run All Tests

```powershell
# Run all tests with verbose output
pytest -v

# Run specific test file
pytest tests/test_auth.py -v

# Run tests matching a pattern
pytest -k "attendance" -v

# Run with coverage
pytest --cov=. --cov-report=html
```

---

## Test Database Setup

SmartFace tests use **SQLite** in APPDATA by default for isolated testing:

### Database Location

- **Windows**: `%APPDATA%\SmartFace\smartface.db`
- **Linux/Mac**: `~/.local/share/SmartFace/smartface.db`

### Database Isolation

Each test automatically:
1. **Cleans** existing test data before execution
2. **Seeds** required fixtures (users, schedules, attendance)
3. **Cleans up** after test completion

### Manual Database Reset

```powershell
# Delete test database (Windows)
Remove-Item "$env:APPDATA\SmartFace\smartface.db" -Force

# Tests will auto-create new database on next run
pytest
```

### PostgreSQL Testing (Optional)

For production-like testing with PostgreSQL:

```powershell
# Set PostgreSQL connection string
$env:TESTING_DB_URI = "postgresql://user:password@localhost/smartface_test"

# Run tests
pytest
```

---

## Available Fixtures

All fixtures are defined in `tests/conftest.py` and automatically available to all tests.

### Core Fixtures

#### `test_app`
Flask test client with `TESTING=True`.

```python
def test_login_page(test_app):
    response = test_app.get('/login')
    assert response.status_code == 200
```

#### `auth_client`
Authenticated test client with session injection helper.

```python
def test_dashboard_access(auth_client):
    auth_client.set_session(user_id=1, role='admin')
    response = auth_client.get('/dashboard')
    assert response.status_code == 200
```

#### `test_db`
Clean database connection (auto-cleanup).

```python
def test_database_query(test_db):
    from models.db import execute_query
    users = execute_query("SELECT * FROM users", fetchall=True)
    assert len(users) >= 1  # Admin seed user
```

### E2E Test Fixtures

#### `mock_users`
Pre-created user accounts (admin, faculty, 3 students).

```python
def test_user_roles(mock_users):
    assert mock_users["admin"]["role"] == "admin"
    assert mock_users["faculty"]["role"] == "faculty"
    assert len(mock_users["students"]) == 3
```

Returns:
```python
{
    "admin": {id: 1, role: "admin", ...},
    "faculty": {id: 2, role: "faculty", email: "faculty@test.com", ...},
    "students": [
        {id: 3, role: "student", department: "BSIT", ...},
        {id: 4, role: "student", department: "BSCS", ...},
        {id: 5, role: "student", department: "BSCE", ...},
    ]
}
```

#### `mock_schedules`
Pre-created student and faculty schedules.

```python
def test_schedule_evaluation(mock_schedules):
    student_sched = mock_schedules["student_schedule"]
    assert student_sched["start_time"] == "08:00:00"
    assert student_sched["grace_period_mins"] == 15
```

Returns:
```python
{
    "student_schedule": {
        id: 2,
        name: "Student Schedule - BSIT",
        start_time: "08:00:00",
        grace_period_mins: 15,
        ...
    },
    "faculty_schedule": {
        id: 3,
        name: "Faculty Schedule - CS Department",
        start_time: "07:30:00",
        grace_period_mins: 10,
        ...
    }
}
```

#### `mock_students`
5 student users with different departments (BSIT, BSCS, BSCE, BSBA, BSA).

```python
def test_multiple_enrollments(mock_students):
    assert len(mock_students) == 5
    assert mock_students[0]["department"] == "BSIT"
    assert mock_students[0]["id_number"] == "STU-2024-101"
```

#### `mock_attendance`
Sample attendance records (present, late, absent).

```python
def test_attendance_filtering(mock_attendance):
    assert len(mock_attendance["present"]) == 2
    assert len(mock_attendance["late"]) == 2
    assert len(mock_attendance["absent"]) == 1
```

Returns:
```python
{
    "present": [
        {user_id: 2, status: "present", time_in: "07:55:00", late_minutes: 0, ...},
        ...
    ],
    "late": [
        {user_id: 4, status: "late", time_in: "08:20:00", late_minutes: 20, ...},
        ...
    ],
    "absent": [
        {user_id: 6, status: "absent", marked_by: 1, ...},
    ]
}
```

---

## Running Tests

### Run by Category

```powershell
# Authentication tests
pytest tests/test_auth.py -v

# Enrollment tests
pytest tests/test_enrollment.py -v

# Face recognition tests
pytest tests/test_face_service.py -v

# Attendance tracking
pytest tests/test_attendance_service.py -v

# Dashboard/reports
pytest tests/test_dashboard.py tests/test_reports.py -v
```

### Run with Markers (if configured)

```powershell
# Run only E2E tests
pytest -m e2e -v

# Run only unit tests
pytest -m unit -v

# Skip slow tests
pytest -m "not slow" -v
```

### Parallel Execution

```powershell
# Install pytest-xdist
pip install pytest-xdist

# Run tests in parallel (4 workers)
pytest -n 4
```

### Stop on First Failure

```powershell
pytest -x
```

### Show Print Statements

```powershell
pytest -s
```

---

## Coverage Reporting

### Generate HTML Coverage Report

```powershell
# Run tests with coverage
pytest --cov=. --cov-report=html

# Open report in browser
start htmlcov/index.html
```

### Terminal Coverage Report

```powershell
# Show coverage in terminal
pytest --cov=. --cov-report=term-missing
```

### Coverage Configuration

Create `.coveragerc` in project root:

```ini
[run]
source = .
omit = 
    */tests/*
    */venv/*
    */__pycache__/*
    */migrations/*
    */scripts/*

[report]
exclude_lines =
    pragma: no cover
    def __repr__
    raise AssertionError
    raise NotImplementedError
    if __name__ == .__main__.:
```

### Target Coverage

- **Target**: 80%+ overall coverage
- **Critical paths**: 95%+ (authentication, attendance, face recognition)
- **UI routes**: 70%+ (focus on logic, not templates)

---

## CI/CD Integration

### GitHub Actions

Create `.github/workflows/tests.yml`:

```yaml
name: SmartFace Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: windows-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
      
      - name: Run tests
        run: |
          pytest --cov=. --cov-report=xml --cov-report=term
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
```

### GitLab CI

Create `.gitlab-ci.yml`:

```yaml
stages:
  - test

test:
  image: python:3.11
  stage: test
  before_script:
    - pip install -r requirements.txt
  script:
    - pytest --cov=. --cov-report=term --cov-report=html
  coverage: '/TOTAL.*\s+(\d+%)$/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
```

---

## Writing New Tests

### Test Structure

```python
"""
test_new_feature.py — Tests for new feature

Coverage:
- Functionality A (happy path)
- Functionality B (edge cases)
- Error handling
"""

import pytest

def test_feature_happy_path(auth_client, mock_users):
    """Test basic functionality with valid input."""
    auth_client.set_session(user_id=1, role='admin')
    
    response = auth_client.post('/api/feature', json={
        'param': 'value'
    })
    
    assert response.status_code == 200
    data = response.get_json()
    assert data['success'] is True


def test_feature_validation_error(auth_client):
    """Test that invalid input returns 400."""
    auth_client.set_session(user_id=1, role='admin')
    
    response = auth_client.post('/api/feature', json={})
    
    assert response.status_code == 400


def test_feature_requires_auth(test_app):
    """Test that unauthenticated users are redirected."""
    response = test_app.get('/feature')
    assert response.status_code in [302, 401]
```

### Using Fixtures

```python
def test_with_multiple_fixtures(auth_client, mock_students, mock_schedules):
    """Combine fixtures for comprehensive E2E test."""
    # Set up
    student = mock_students[0]
    schedule = mock_schedules["student_schedule"]
    
    auth_client.set_session(user_id=student["id"], role="student")
    
    # Test
    response = auth_client.get('/my-schedule')
    
    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data["schedule_id"] == schedule["id"]
```

### Property-Based Testing (Hypothesis)

```python
from hypothesis import given, strategies as st

@given(
    full_name=st.text(min_size=1, max_size=100),
    id_number=st.from_regex(r'STU-\d{4}-\d{3}', fullmatch=True)
)
def test_user_creation_properties(test_db, full_name, id_number):
    """Test user creation with generated inputs."""
    from models.user import create_user
    from werkzeug.security import generate_password_hash
    
    user_id = create_user(
        full_name=full_name,
        email=f"{id_number}@test.com",
        password_hash=generate_password_hash("test123"),
        role="student",
        id_number=id_number,
        department="BSIT",
    )
    
    assert user_id > 0
```

---

## Troubleshooting

### Common Issues

#### 1. Database Locked Error

**Symptom**: `sqlite3.OperationalError: database is locked`

**Solution**:
```powershell
# Close any running SmartFace instances
Get-Process python | Stop-Process -Force

# Delete lock file (if exists)
Remove-Item "$env:APPDATA\SmartFace\smartface.db-journal" -Force

# Retry tests
pytest
```

#### 2. Import Errors

**Symptom**: `ModuleNotFoundError: No module named 'models'`

**Solution**:
```powershell
# Ensure running from project root
cd C:\Users\Asus\Desktop\SmartFace

# Check Python path
python -c "import sys; print('\n'.join(sys.path))"

# Run tests
pytest
```

#### 3. Fixture Not Found

**Symptom**: `fixture 'mock_users' not found`

**Solution**:
- Check `conftest.py` exists in `tests/` directory
- Verify fixture is defined with `@pytest.fixture` decorator
- Clear pytest cache: `pytest --cache-clear`

#### 4. Tests Pass Locally but Fail in CI

**Common causes**:
- Different Python versions (check CI Python version)
- Missing environment variables
- File path differences (Windows vs Linux)
- Database state not cleaned between tests

**Solution**:
```python
# Use Path for cross-platform compatibility
from pathlib import Path
db_path = Path.home() / ".local" / "share" / "SmartFace" / "smartface.db"

# Clean database in fixture setup
@pytest.fixture(autouse=True)
def clean_db():
    _cleanup_test_data()
    yield
    _cleanup_test_data()
```

---

## Test Organization

```
tests/
├── __init__.py                      # Package marker
├── conftest.py                      # Shared fixtures and config
├── README.md                        # This file
├── fixtures/                        # Fixture data packages
│   └── __init__.py
├── test_auth.py                     # Authentication tests
├── test_auth_lockout.py             # Login lockout tests
├── test_enrollment.py               # Student enrollment tests
├── test_face_service.py             # Face recognition tests
├── test_attendance_service.py       # Attendance tracking tests
├── test_schedules_lateness.py       # Schedule evaluation tests
├── test_dashboard.py                # Dashboard UI tests
├── test_reports.py                  # Report generation tests
├── test_routes_api.py               # API endpoint tests
├── test_override.py                 # Admin override tests
└── test_student_isolation.py        # Student data isolation tests
```

---

## Best Practices

1. **Isolate tests**: Each test should be independent and not rely on execution order
2. **Use fixtures**: Reuse setup logic via fixtures instead of copying code
3. **Clean up**: Always clean database state after tests (use `test_db` fixture)
4. **Test edge cases**: Don't just test happy paths—test validation, errors, and boundaries
5. **Descriptive names**: Use clear test function names that describe what is being tested
6. **Document coverage**: Comment what each test file covers
7. **Fast tests**: Keep tests fast—mock external services, use in-memory databases
8. **Fail fast**: Use `pytest -x` during development to stop on first failure

---

## Resources

- [pytest Documentation](https://docs.pytest.org/)
- [Hypothesis Documentation](https://hypothesis.readthedocs.io/)
- [Flask Testing](https://flask.palletsprojects.com/en/3.0.x/testing/)
- [Coverage.py](https://coverage.readthedocs.io/)

---

## Support

For issues or questions:
1. Check [Troubleshooting](#troubleshooting) section
2. Review existing test files for examples
3. Check pytest output with `-vv` for detailed error messages
4. Review fixture definitions in `conftest.py`

---

**Last Updated**: December 2024  
**SmartFace Version**: 1.0  
**Testing Framework**: pytest 8.3.2
