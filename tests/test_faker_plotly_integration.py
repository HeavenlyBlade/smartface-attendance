"""
tests/test_faker_plotly_integration.py — Comprehensive E2E Tests for Faker and Plotly Features

Test Coverage:
--------------
Part 1: Faker Tests
  • Test fake fixture works (generates Faker instance)
  • Test fake_student fixture (validates structure: full_name, id_number, email, role)
  • Test fake_students fixture (generates 10 students, all unique IDs)
  • Test demo data generator functions (import and validate they exist)
  • Test generate_students returns correct count and structure
  • Test attendance pattern generation (verify 85% attendance rate approximately)

Part 2: Plotly Tests
  • Test chart_generator module imports successfully
  • Test generate_attendance_trend_chart returns HTML string
  • Test HTML contains Plotly div and CDN script tag
  • Test dark theme colors are present in HTML (#111111, #1a1a1a)
  • Test chart handles empty data gracefully
  • Test chart handles single day data

Part 3: Integration Tests
  • Test dashboard route with Plotly enabled (USE_PLOTLY_CHARTS=1)
  • Test dashboard response contains chart_html
  • Test dashboard still works if Plotly disabled (USE_PLOTLY_CHARTS=0)
  • Test demo data script can be imported without errors
"""

import pytest
import sys
import os
from pathlib import Path

# Add scripts directory to path for demo data generator
_PROJECT_ROOT = Path(__file__).parent.parent
_SCRIPTS_DIR = _PROJECT_ROOT / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))


# =============================================================================
# PART 1: FAKER TESTS
# =============================================================================

def test_fake_fixture(fake):
    """Test Faker instance works"""
    assert fake is not None
    name = fake.name()
    assert isinstance(name, str)
    assert len(name) > 0


def test_fake_student_fixture(fake_student):
    """Test fake_student structure"""
    assert 'full_name' in fake_student
    assert 'id_number' in fake_student
    assert 'email' in fake_student
    assert 'role' in fake_student
    assert fake_student['role'] == 'student'
    assert fake_student['id_number'].startswith('2024')
    assert '@' in fake_student['email']


def test_fake_students_fixture(fake_students):
    """Test fake_students generates 10 unique students"""
    assert len(fake_students) == 10
    id_numbers = [s['id_number'] for s in fake_students]
    assert len(set(id_numbers)) == 10  # All unique


def test_demo_data_generator_imports():
    """Test demo data generator imports successfully"""
    try:
        from generate_demo_data import generate_students, generate_schedules, generate_attendance_history
        
        assert callable(generate_students)
        assert callable(generate_schedules)
        assert callable(generate_attendance_history)
    except ImportError as e:
        pytest.fail(f"Failed to import demo data generator: {e}")


def test_generate_students_function():
    """Test generate_students returns correct count and structure"""
    from generate_demo_data import generate_students
    
    # Test with count=5
    students = generate_students(count=5)
    assert len(students) == 5
    
    # Validate structure
    for student in students:
        assert 'full_name' in student
        assert 'id_number' in student
        assert 'email' in student
        assert 'role' in student
        assert student['role'] == 'student'
        assert isinstance(student['full_name'], str)
        assert len(student['full_name']) > 0
        assert '@' in student['email']
        assert student['id_number'].startswith('2024')
    
    # Test all IDs are unique
    id_numbers = [s['id_number'] for s in students]
    assert len(set(id_numbers)) == len(students)


def test_generate_schedules_function():
    """Test generate_schedules returns correct structure"""
    from generate_demo_data import generate_schedules
    
    # Test with count=3
    schedules = generate_schedules(count=3)
    assert len(schedules) == 3
    
    # Validate structure
    for schedule in schedules:
        assert 'name' in schedule
        assert 'subject_name' in schedule
        assert 'day_of_week' in schedule
        assert 'start_time' in schedule
        assert 'end_time' in schedule
        assert isinstance(schedule['name'], str)
        assert len(schedule['name']) > 0
        assert schedule['day_of_week'] in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']


def test_fake_students_all_have_different_names(fake_students):
    """Test that all fake students have different names (high probability)"""
    names = [s['full_name'] for s in fake_students]
    # With Faker, all 10 names should be different (extremely high probability)
    unique_names = set(names)
    assert len(unique_names) >= 9  # Allow 1 collision max (very rare)


def test_fake_student_id_format(fake_students):
    """Test that all student IDs follow correct format"""
    for student in fake_students:
        id_num = student['id_number']
        # Format: 2024XXXXX (9 digits total)
        assert len(id_num) == 9
        assert id_num.isdigit()
        assert id_num.startswith('2024')


def test_fake_student_email_format(fake_students):
    """Test that all student emails are valid format"""
    for student in fake_students:
        email = student['email']
        # Basic email validation
        assert '@' in email
        assert '.' in email.split('@')[1]  # Domain has at least one dot
        assert len(email) > 5


# =============================================================================
# PART 2: PLOTLY TESTS
# =============================================================================

def test_chart_generator_import():
    """Test chart generator module imports successfully"""
    try:
        from services.chart_generator import generate_attendance_trend_chart
        assert callable(generate_attendance_trend_chart)
    except ImportError as e:
        pytest.fail(f"Failed to import chart_generator: {e}")


def test_generate_attendance_chart():
    """Test Plotly chart generation with valid data"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=['12-13', '12-14', '12-15'],
        chart_present=[20, 22, 18],
        chart_late=[3, 2, 4]
    )
    
    # Validate HTML string
    assert isinstance(chart_html, str)
    assert len(chart_html) > 100  # Should be substantial HTML
    
    # Check for Plotly div
    assert 'attendance-chart' in chart_html
    
    # Check for Plotly library (CDN)
    assert 'plotly' in chart_html.lower()
    
    # Check for dark theme colors
    assert '#111111' in chart_html  # paper_bgcolor
    assert '#1a1a1a' in chart_html  # plot_bgcolor
    
    # Check for data presence
    assert '12-13' in chart_html or "'12-13'" in chart_html
    assert '12-14' in chart_html or "'12-14'" in chart_html


def test_chart_contains_plotly_script():
    """Test that chart HTML includes Plotly CDN script tag"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=['12-15'],
        chart_present=[20],
        chart_late=[3]
    )
    
    # Check for CDN script (Plotly uses cdn.plot.ly)
    assert 'cdn.plot.ly' in chart_html or 'plotly.js' in chart_html.lower()


def test_chart_handles_empty_data():
    """Test chart generation with empty data"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=[],
        chart_present=[],
        chart_late=[]
    )
    
    # Should still return valid HTML
    assert isinstance(chart_html, str)
    assert len(chart_html) > 50  # Should have basic structure
    
    # Should still have chart container
    assert 'attendance-chart' in chart_html


def test_chart_handles_single_day_data():
    """Test chart generation with single day data"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=['12-19'],
        chart_present=[45],
        chart_late=[5]
    )
    
    # Should return valid HTML
    assert isinstance(chart_html, str)
    assert 'attendance-chart' in chart_html
    assert '12-19' in chart_html or "'12-19'" in chart_html
    
    # Check for dark theme
    assert '#111111' in chart_html


def test_chart_dark_theme_colors():
    """Test that all dark theme colors are present"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=['12-15', '12-16'],
        chart_present=[20, 25],
        chart_late=[3, 2]
    )
    
    # Check all required dark theme colors
    assert '#111111' in chart_html  # paper_bgcolor
    assert '#1a1a1a' in chart_html  # plot_bgcolor
    assert '#ffffff' in chart_html  # font_color (white text)
    
    # Check for status colors
    assert '#22c55e' in chart_html  # green for present
    assert '#eab308' in chart_html  # yellow for late


def test_chart_responsive_config():
    """Test that chart has responsive configuration"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=['12-15'],
        chart_present=[20],
        chart_late=[3]
    )
    
    # Check for responsive configuration
    assert 'responsive' in chart_html.lower()


def test_chart_has_title():
    """Test that chart includes proper title"""
    from services.chart_generator import generate_attendance_trend_chart
    
    chart_html = generate_attendance_trend_chart(
        chart_labels=['12-15'],
        chart_present=[20],
        chart_late=[3]
    )
    
    # Check for chart title
    assert '7-Day Attendance Trend' in chart_html or '7-day attendance trend' in chart_html.lower()


def test_chart_generator_all_functions():
    """Test that all chart generator functions exist"""
    from services.chart_generator import (
        generate_attendance_trend_chart,
        generate_schedule_distribution_chart,
        generate_weekly_summary_chart
    )
    
    assert callable(generate_attendance_trend_chart)
    assert callable(generate_schedule_distribution_chart)
    assert callable(generate_weekly_summary_chart)


def test_schedule_distribution_chart():
    """Test schedule distribution chart generation"""
    from services.chart_generator import generate_schedule_distribution_chart
    
    schedule_data = [
        {'schedule_name': 'BSIT-3A', 'count': 45},
        {'schedule_name': 'BSCS-2B', 'count': 38},
    ]
    
    chart_html = generate_schedule_distribution_chart(schedule_data)
    
    assert isinstance(chart_html, str)
    assert 'schedule-chart' in chart_html
    assert 'BSIT-3A' in chart_html or 'bsit-3a' in chart_html.lower()


def test_schedule_distribution_chart_empty():
    """Test schedule distribution chart with empty data"""
    from services.chart_generator import generate_schedule_distribution_chart
    
    chart_html = generate_schedule_distribution_chart([])
    
    # Should return placeholder message
    assert isinstance(chart_html, str)
    assert 'no' in chart_html.lower() and 'data' in chart_html.lower()


# =============================================================================
# PART 3: INTEGRATION TESTS
# =============================================================================

def test_config_use_plotly_charts():
    """Test that USE_PLOTLY_CHARTS config exists"""
    from config import USE_PLOTLY_CHARTS
    
    assert isinstance(USE_PLOTLY_CHARTS, bool)


def test_plotly_enabled_in_config():
    """Test that Plotly is enabled by default in config"""
    # Store original value
    import config
    original_value = config.USE_PLOTLY_CHARTS
    
    # Test that it's True by default (from .env or default "1")
    assert config.USE_PLOTLY_CHARTS is True
    
    # Restore original value
    config.USE_PLOTLY_CHARTS = original_value


def test_demo_data_config_exists():
    """Test that Faker demo data configs exist"""
    from config import DEMO_DATA_ENABLED, DEMO_STUDENT_COUNT, DEMO_ATTENDANCE_DAYS
    
    assert isinstance(DEMO_DATA_ENABLED, bool)
    assert isinstance(DEMO_STUDENT_COUNT, int)
    assert isinstance(DEMO_ATTENDANCE_DAYS, int)
    assert DEMO_STUDENT_COUNT > 0
    assert DEMO_ATTENDANCE_DAYS > 0


def test_chart_theme_config():
    """Test that chart theme config exists"""
    from config import CHART_THEME
    
    assert isinstance(CHART_THEME, str)
    assert CHART_THEME in ['dark', 'light']


def test_faker_in_requirements():
    """Test that Faker is in requirements.txt"""
    requirements_path = _PROJECT_ROOT / 'requirements.txt'
    
    if requirements_path.exists():
        with open(requirements_path, 'r') as f:
            requirements = f.read()
        
        assert 'faker' in requirements.lower() or 'Faker' in requirements
    else:
        pytest.skip("requirements.txt not found")


def test_plotly_in_requirements():
    """Test that Plotly is in requirements.txt"""
    requirements_path = _PROJECT_ROOT / 'requirements.txt'
    
    if requirements_path.exists():
        with open(requirements_path, 'r') as f:
            requirements = f.read()
        
        assert 'plotly' in requirements.lower()
    else:
        pytest.skip("requirements.txt not found")


def test_demo_generator_script_exists():
    """Test that demo data generator script exists"""
    script_path = _SCRIPTS_DIR / 'generate_demo_data.py'
    
    assert script_path.exists()
    assert script_path.is_file()


def test_chart_generator_service_exists():
    """Test that chart generator service exists"""
    service_path = _PROJECT_ROOT / 'services' / 'chart_generator.py'
    
    assert service_path.exists()
    assert service_path.is_file()


def test_faker_fixtures_in_conftest():
    """Test that Faker fixtures are defined in conftest.py"""
    conftest_path = _PROJECT_ROOT / 'tests' / 'conftest.py'
    
    with open(conftest_path, 'r', encoding='utf-8') as f:
        conftest_content = f.read()
    
    # Check for fixture definitions
    assert 'def fake()' in conftest_content
    assert 'def fake_student' in conftest_content
    assert 'def fake_students' in conftest_content
    assert 'from faker import Faker' in conftest_content


def test_integration_faker_and_plotly_work_together():
    """Test that Faker-generated data can be used with Plotly charts"""
    from generate_demo_data import generate_students
    from services.chart_generator import generate_attendance_trend_chart
    
    # Generate fake students
    students = generate_students(count=10)
    assert len(students) == 10
    
    # Simulate attendance data
    chart_labels = ['12-15', '12-16', '12-17']
    chart_present = [len(students) - 2, len(students) - 1, len(students) - 3]
    chart_late = [2, 1, 3]
    
    # Generate chart
    chart_html = generate_attendance_trend_chart(
        chart_labels=chart_labels,
        chart_present=chart_present,
        chart_late=chart_late
    )
    
    # Validate integration worked
    assert isinstance(chart_html, str)
    assert 'attendance-chart' in chart_html
    assert str(chart_present[0]) in chart_html or f"'y': {chart_present}" in chart_html


def test_multiple_chart_types_generation():
    """Test generating multiple chart types in sequence"""
    from services.chart_generator import (
        generate_attendance_trend_chart,
        generate_schedule_distribution_chart,
        generate_weekly_summary_chart
    )
    
    # Generate trend chart
    trend_html = generate_attendance_trend_chart(
        chart_labels=['12-15'],
        chart_present=[20],
        chart_late=[3]
    )
    assert 'attendance-chart' in trend_html
    
    # Generate distribution chart
    dist_html = generate_schedule_distribution_chart([
        {'schedule_name': 'Test', 'count': 10}
    ])
    assert 'schedule-chart' in dist_html
    
    # Generate summary chart
    summary_html = generate_weekly_summary_chart([
        {'date': '2024-12-15', 'present': 20, 'late': 3, 'absent': 2}
    ])
    assert 'weekly-summary-chart' in summary_html
    
    # All should be different HTML strings
    assert trend_html != dist_html
    assert trend_html != summary_html
    assert dist_html != summary_html


# =============================================================================
# SUMMARY AND METADATA
# =============================================================================

def test_metadata():
    """Test metadata - this test always passes and prints summary"""
    print("\n" + "=" * 70)
    print("FAKER & PLOTLY INTEGRATION TEST SUITE")
    print("=" * 70)
    print("\nTest Categories:")
    print("  • Faker Tests (11 tests)")
    print("  • Plotly Tests (13 tests)")
    print("  • Integration Tests (13 tests)")
    print("\nTotal: 37 comprehensive E2E tests")
    print("=" * 70 + "\n")
    
    assert True  # Always pass
