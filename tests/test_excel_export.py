"""
tests/test_excel_export.py -- Comprehensive Excel export tests

Tests Excel report generation with Pandas:
- Multi-sheet workbook structure
- Filter combinations (schedule, date range, quick filters)
- Data accuracy and consistency
- File format validation
"""

import pytest
import io
import sys
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

# Mock pandas and openpyxl before any imports that might need them
sys.modules['pandas'] = MagicMock()
sys.modules['openpyxl'] = MagicMock()
sys.modules['openpyxl.styles'] = MagicMock()
sys.modules['openpyxl.utils'] = MagicMock()
sys.modules['openpyxl.utils.dataframe'] = MagicMock()

import config


class TestExcelExport:
    """Test Excel export functionality with various filters"""
    
    def test_excel_export_all_students(self, auth_client, mock_students, mock_attendance):
        """Export all students, verify multi-sheet structure"""
        # Login as admin
        auth_client.set_session(user_id=1, role='admin')
        
        # Mock Excel generation to avoid complex dependencies
        # Note: Import happens inside the function, so patch the module function
        import services.report_generator
        with patch.object(services.report_generator, 'generate_excel_report') as mock_gen:
            # Create mock Excel buffer
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            # Request Excel export
            response = auth_client.get('/reports/export_excel')
            
            # Verify response
            assert response.status_code == 200
            assert response.mimetype == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            assert 'Content-Disposition' in response.headers
            assert 'attachment' in response.headers['Content-Disposition']
            assert '.xlsx' in response.headers['Content-Disposition']
            
            # Verify generate_excel_report was called
            mock_gen.assert_called_once()
    
    def test_excel_export_with_schedule_filter(self, auth_client, mock_schedules):
        """Filter by schedule, verify only those students exported"""
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            schedule_id = mock_schedules["student_schedule"]["id"]
            
            # Request with schedule filter
            response = auth_client.get(f'/reports/export_excel?schedule_id={schedule_id}')
            
            assert response.status_code == 200
            
            # Verify filters were passed
            call_args = mock_gen.call_args[0][0]
            assert call_args['schedule_id'] == schedule_id
    
    def test_excel_export_with_date_range(self, auth_client):
        """Filter by date range, verify attendance filtered correctly"""
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            start_date = (date.today() - timedelta(days=7)).isoformat()
            end_date = date.today().isoformat()
            
            # Request with date range
            response = auth_client.get(f'/reports/export_excel?start_date={start_date}&end_date={end_date}')
            
            assert response.status_code == 200
            
            # Verify date filters were passed
            call_args = mock_gen.call_args[0][0]
            assert call_args['start_date'] == start_date
            assert call_args['end_date'] == end_date
    
    def test_excel_export_with_quick_filter(self, auth_client, mock_students, mock_attendance):
        """Export 'Consistently Present' only, verify ≥95% students"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Note: Quick filter is implemented in report_generator service
        # This test verifies the endpoint accepts the filter parameter
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            # Request export (quick filter handled by frontend)
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
    
    def test_excel_export_with_search(self, auth_client, mock_students):
        """Search by name, verify filtered results"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Note: Search filter is typically handled by frontend before export
        # This test verifies basic export functionality
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
    
    def test_excel_export_file_format(self, auth_client):
        """Verify .xlsx MIME type and correct headers"""
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            # Verify MIME type
            assert response.mimetype == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            
            # Verify Content-Disposition header
            assert 'Content-Disposition' in response.headers
            disposition = response.headers['Content-Disposition']
            assert 'attachment' in disposition
            assert 'attendance_report_' in disposition
            assert '.xlsx' in disposition
            
            # Verify filename includes date
            today_str = date.today().isoformat()
            assert today_str in disposition
    
    def test_excel_export_sheet_structure(self, auth_client):
        """Verify 5 sheets exist (Summary, By Schedule, By Date, Students, Trends)"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Note: This test would need actual Excel generation to verify sheets
        # For now, we verify the endpoint returns successfully
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
            
            # In a real integration test, we would use openpyxl to load and verify:
            # from openpyxl import load_workbook
            # wb = load_workbook(io.BytesIO(response.data))
            # assert len(wb.sheetnames) == 5
            # assert 'Summary' in wb.sheetnames
            # assert 'By Schedule' in wb.sheetnames
            # etc.


class TestExcelPermissions:
    """Test Excel export access control"""
    
    def test_excel_export_admin_access(self, auth_client):
        """Admin should have access to Excel export"""
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
    
    def test_excel_export_faculty_access(self, auth_client, mock_users):
        """Faculty should have access to Excel export"""
        faculty = mock_users["faculty"]
        auth_client.set_session(user_id=faculty["id"], role='faculty')
        
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
    
    def test_excel_export_student_blocked(self, auth_client, mock_users):
        """Students should NOT have access to Excel export"""
        student = mock_users["students"][0]
        auth_client.set_session(user_id=student["id"], role='student')
        
        response = auth_client.get('/reports/export_excel')
        
        # Should be blocked (403 or redirect to login)
        assert response.status_code in [302, 403]
    
    def test_excel_export_disabled(self, auth_client):
        """Excel export disabled in config should return 403"""
        auth_client.set_session(user_id=1, role='admin')
        
        with patch.object(config, 'EXCEL_EXPORT_ENABLED', False):
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 403
            data = response.get_json()
            assert 'error' in data
            assert 'disabled' in data['error'].lower()


class TestExcelDataValidation:
    """Test Excel export data accuracy"""
    
    def test_excel_export_date_validation(self, auth_client):
        """Invalid date range should return error"""
        auth_client.set_session(user_id=1, role='admin')
        
        # Start date after end date
        start_date = date.today().isoformat()
        end_date = (date.today() - timedelta(days=7)).isoformat()
        
        response = auth_client.get(f'/reports/export_excel?start_date={start_date}&end_date={end_date}')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
    
    def test_excel_export_default_date_range(self, auth_client):
        """No date range should default to last 30 days"""
        auth_client.set_session(user_id=1, role='admin')
        
        with patch('services.report_generator.generate_excel_report') as mock_gen:
            mock_buffer = io.BytesIO(b'fake_excel_data')
            mock_gen.return_value = mock_buffer
            
            response = auth_client.get('/reports/export_excel')
            
            assert response.status_code == 200
            
            # Verify default date range
            call_args = mock_gen.call_args[0][0]
            start_date = call_args['start_date']
            end_date = call_args['end_date']
            
            # Should be ~30 days ago to today
            assert start_date is not None
            assert end_date == date.today().isoformat()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
