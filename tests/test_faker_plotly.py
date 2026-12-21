"""
tests/test_faker_plotly.py — Tests for Faker and Plotly integration

Test Coverage:
--------------
1. Faker fixtures work correctly
2. Plotly chart generation succeeds
3. Config options are properly set
4. Dashboard renders with Plotly charts
"""

import pytest


# ---------------------------------------------------------------------------
# Faker Fixture Tests
# ---------------------------------------------------------------------------

class TestFakerFixtures:
    """Test that Faker fixtures are properly configured."""
    
    def test_fake_fixture_generates_data(self, fake):
        """Test that fake fixture returns a Faker instance."""
        assert fake is not None
        name = fake.name()
        email = fake.email()
        
        # Verify data looks realistic
        assert isinstance(name, str)
        assert len(name) > 0
        assert isinstance(email, str)
        assert '@' in email
    
    def test_fake_student_fixture(self, fake_student):
        """Test that fake_student fixture returns valid student data."""
        assert 'full_name' in fake_student
        assert 'id_number' in fake_student
        assert 'email' in fake_student
        assert 'role' in fake_student
        
        # Verify data format
        assert fake_student['role'] == 'student'
        assert '@' in fake_student['email']
        assert len(fake_student['id_number']) == 9  # Format: 2024XXXXX
        assert fake_student['id_number'].startswith('2024')
    
    def test_fake_students_fixture(self, fake_students):
        """Test that fake_students fixture returns 10 students."""
        assert len(fake_students) == 10
        
        # Verify all students have required fields
        for student in fake_students:
            assert 'full_name' in student
            assert 'id_number' in student
            assert 'email' in student
            assert student['role'] == 'student'
        
        # Verify ID numbers are unique
        id_numbers = [s['id_number'] for s in fake_students]
        assert len(id_numbers) == len(set(id_numbers))


# ---------------------------------------------------------------------------
# Plotly Chart Generation Tests
# ---------------------------------------------------------------------------

class TestPlotlyChartGeneration:
    """Test that Plotly charts are generated correctly."""
    
    def test_attendance_trend_chart_generation(self):
        """Test that attendance trend chart generates valid HTML."""
        from services.chart_generator import generate_attendance_trend_chart
        
        chart_labels = ['12-15', '12-16', '12-17', '12-18', '12-19', '12-20', '12-21']
        chart_present = [45, 42, 48, 50, 43, 46, 49]
        chart_late = [5, 8, 2, 3, 7, 4, 1]
        
        chart_html = generate_attendance_trend_chart(chart_labels, chart_present, chart_late)
        
        # Verify HTML output
        assert isinstance(chart_html, str)
        assert len(chart_html) > 0
        assert 'attendance-chart' in chart_html
        assert 'plotly' in chart_html.lower()
        
        # Verify data is in HTML
        assert '7-Day Attendance Trend' in chart_html
    
    def test_schedule_distribution_chart_generation(self):
        """Test that schedule distribution chart generates valid HTML."""
        from services.chart_generator import generate_schedule_distribution_chart
        
        schedule_data = [
            {'schedule_name': 'BSIT-3A', 'count': 45},
            {'schedule_name': 'BSCS-2B', 'count': 38},
            {'schedule_name': 'BSCE-4A', 'count': 42},
        ]
        
        chart_html = generate_schedule_distribution_chart(schedule_data)
        
        # Verify HTML output
        assert isinstance(chart_html, str)
        assert len(chart_html) > 0
        assert 'schedule-chart' in chart_html
        assert 'plotly' in chart_html.lower()
        assert 'Attendance Distribution by Schedule' in chart_html
    
    def test_schedule_distribution_chart_empty_data(self):
        """Test that empty schedule data returns placeholder."""
        from services.chart_generator import generate_schedule_distribution_chart
        
        chart_html = generate_schedule_distribution_chart([])
        
        # Should return empty state message
        assert 'No schedule data available' in chart_html
    
    def test_weekly_summary_chart_generation(self):
        """Test that weekly summary chart generates valid HTML."""
        from services.chart_generator import generate_weekly_summary_chart
        
        daily_summary = [
            {'date': '2024-12-15', 'present': 45, 'late': 5, 'absent': 10},
            {'date': '2024-12-16', 'present': 42, 'late': 8, 'absent': 10},
            {'date': '2024-12-17', 'present': 48, 'late': 2, 'absent': 10},
        ]
        
        chart_html = generate_weekly_summary_chart(daily_summary)
        
        # Verify HTML output
        assert isinstance(chart_html, str)
        assert len(chart_html) > 0
        assert 'weekly-summary-chart' in chart_html
        assert 'Weekly Attendance Trend' in chart_html
    
    def test_weekly_summary_chart_empty_data(self):
        """Test that empty weekly data returns placeholder."""
        from services.chart_generator import generate_weekly_summary_chart
        
        chart_html = generate_weekly_summary_chart([])
        
        # Should return empty state message
        assert 'No data available' in chart_html


# ---------------------------------------------------------------------------
# Config Tests
# ---------------------------------------------------------------------------

class TestFakerPlotlyConfig:
    """Test that Faker and Plotly config options work."""
    
    def test_config_has_faker_options(self):
        """Test that config has Faker demo data options."""
        import config
        
        assert hasattr(config, 'DEMO_DATA_ENABLED')
        assert hasattr(config, 'DEMO_STUDENT_COUNT')
        assert hasattr(config, 'DEMO_ATTENDANCE_DAYS')
        
        # Verify defaults
        assert isinstance(config.DEMO_DATA_ENABLED, bool)
        assert isinstance(config.DEMO_STUDENT_COUNT, int)
        assert isinstance(config.DEMO_ATTENDANCE_DAYS, int)
        
        # Verify sensible defaults
        assert config.DEMO_STUDENT_COUNT == 100
        assert config.DEMO_ATTENDANCE_DAYS == 60
    
    def test_config_has_plotly_options(self):
        """Test that config has Plotly chart options."""
        import config
        
        assert hasattr(config, 'USE_PLOTLY_CHARTS')
        assert hasattr(config, 'CHART_THEME')
        
        # Verify defaults
        assert isinstance(config.USE_PLOTLY_CHARTS, bool)
        assert isinstance(config.CHART_THEME, str)
        
        # Verify sensible defaults
        assert config.USE_PLOTLY_CHARTS is True  # Enabled by default
        assert config.CHART_THEME == 'dark'


# ---------------------------------------------------------------------------
# Dashboard Integration Tests
# ---------------------------------------------------------------------------

class TestDashboardPlotlyIntegration:
    """Test that dashboard properly integrates Plotly charts."""
    
    def test_dashboard_renders_with_plotly(self, auth_client):
        """Test that dashboard renders with Plotly chart HTML."""
        auth_client.set_session(user_id=1, role='admin')
        
        response = auth_client.get('/dashboard')
        
        # Verify response
        assert response.status_code == 200
        
        # Verify Plotly chart is in response
        html = response.data.decode('utf-8')
        
        # Should contain either Plotly chart container or fallback
        assert ('attendance-chart-container' in html or 'trend-chart' in html)
    
    def test_dashboard_chart_data_passed_to_template(self, auth_client):
        """Test that dashboard passes chart data to template."""
        auth_client.set_session(user_id=1, role='admin')
        
        response = auth_client.get('/dashboard')
        
        assert response.status_code == 200
        html = response.data.decode('utf-8')
        
        # Verify chart labels/data are present in some form
        # (Either in Chart.js format or embedded in Plotly HTML)
        assert 'chart' in html.lower()


# ---------------------------------------------------------------------------
# Demo Data Generator Tests
# ---------------------------------------------------------------------------

class TestDemoDataGenerator:
    """Test demo data generator script functions."""
    
    def test_generate_students_function(self):
        """Test that generate_students creates valid student data."""
        import sys
        from pathlib import Path
        
        # Add scripts directory to path
        scripts_dir = Path(__file__).parent.parent / 'scripts'
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        
        from generate_demo_data import generate_students
        
        students = generate_students(count=10)
        
        assert len(students) == 10
        
        for student in students:
            assert 'full_name' in student
            assert 'id_number' in student
            assert 'email' in student
            assert 'role' in student
            assert student['role'] == 'student'
            assert len(student['id_number']) == 9
    
    def test_generate_schedules_function(self):
        """Test that generate_schedules creates valid schedule data."""
        import sys
        from pathlib import Path
        
        scripts_dir = Path(__file__).parent.parent / 'scripts'
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        
        from generate_demo_data import generate_schedules
        
        schedules = generate_schedules(count=5)
        
        assert len(schedules) == 5
        
        for schedule in schedules:
            assert 'name' in schedule
            assert 'subject_name' in schedule
            assert 'day_of_week' in schedule
            assert 'start_time' in schedule
            assert 'end_time' in schedule
            
            # Verify time format
            assert ':' in schedule['start_time']
            assert ':' in schedule['end_time']
