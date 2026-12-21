"""
services/report_generator.py — Enhanced reporting with Pandas and Excel export

Provides multi-sheet Excel reports with pivot tables, trends, and statistical analysis
using pandas DataFrame operations and openpyxl for Excel generation.
"""

import io
import logging
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional, Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows

from models.db import get_connection

logger = logging.getLogger(__name__)


def _fetch_attendance_data(
    schedule_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Fetch attendance records from database with optional filters.
    
    Args:
        schedule_id: Filter by schedule ID
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        user_id: Filter by user ID
        
    Returns:
        List of attendance records as dictionaries
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    query = """
        SELECT 
            a.id, a.user_id, a.date, a.time_in, a.time_out, 
            a.status, a.confidence, a.schedule_id, a.late_minutes,
            u.full_name, u.id_number, u.role,
            s.name as subject_name, s.start_time, s.end_time
        FROM attendance a
        JOIN users u ON a.user_id = u.id
        LEFT JOIN schedules s ON a.schedule_id = s.id
        WHERE 1=1
    """
    params = []
    
    if schedule_id:
        query += " AND a.schedule_id = ?"
        params.append(schedule_id)
    
    if start_date:
        query += " AND a.date >= ?"
        params.append(start_date)
    
    if end_date:
        query += " AND a.date <= ?"
        params.append(end_date)
    
    if user_id:
        query += " AND a.user_id = ?"
        params.append(user_id)
    
    query += " ORDER BY a.date DESC, a.time_in DESC"
    
    cursor.execute(query, params)
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(zip(columns, row)) for row in rows]


def generate_summary_sheet(df: pd.DataFrame) -> pd.DataFrame:
    """Generate summary statistics DataFrame."""
    if df.empty:
        return pd.DataFrame({
            'Metric': ['No data available'],
            'Value': ['—']
        })
    
    total_records = len(df)
    total_present = len(df[df['status'] == 'Present'])
    total_late = len(df[df['status'] == 'Late'])
    total_absent = len(df[df['status'] == 'Absent'])
    
    avg_confidence = df['confidence'].mean() if 'confidence' in df.columns else 0
    unique_students = df['user_id'].nunique() if 'user_id' in df.columns else 0
    
    summary = pd.DataFrame({
        'Metric': [
            'Total Records',
            'Total Present',
            'Total Late',
            'Total Absent',
            'Present Rate (%)',
            'Late Rate (%)',
            'Absent Rate (%)',
            'Average Confidence (%)',
            'Unique Students',
        ],
        'Value': [
            total_records,
            total_present,
            total_late,
            total_absent,
            f"{(total_present / total_records * 100):.1f}" if total_records > 0 else "0.0",
            f"{(total_late / total_records * 100):.1f}" if total_records > 0 else "0.0",
            f"{(total_absent / total_records * 100):.1f}" if total_records > 0 else "0.0",
            f"{avg_confidence:.1f}" if avg_confidence > 0 else "—",
            unique_students,
        ]
    })
    
    return summary


def generate_pivot_table(df: pd.DataFrame, by: str = 'schedule') -> pd.DataFrame:
    """
    Generate pivot table analysis.
    
    Args:
        df: Attendance DataFrame
        by: Grouping column ('schedule', 'date', 'student')
        
    Returns:
        Pivot table DataFrame
    """
    if df.empty:
        return pd.DataFrame({'Message': ['No data available']})
    
    if by == 'schedule':
        pivot = df.groupby(['subject_name', 'status']).size().unstack(fill_value=0)
        pivot['Total'] = pivot.sum(axis=1)
        return pivot
    
    elif by == 'date':
        pivot = df.groupby(['date', 'status']).size().unstack(fill_value=0)
        pivot['Total'] = pivot.sum(axis=1)
        return pivot
    
    elif by == 'student':
        pivot = df.groupby(['full_name', 'status']).size().unstack(fill_value=0)
        pivot['Total'] = pivot.sum(axis=1)
        # Add attendance rate
        if 'Present' in pivot.columns and 'Late' in pivot.columns:
            pivot['Attendance Rate (%)'] = (
                (pivot['Present'] + pivot['Late']) / pivot['Total'] * 100
            ).round(1)
        return pivot
    
    return df


def generate_monthly_summary(start_date: str, end_date: str) -> pd.DataFrame:
    """
    Generate monthly aggregated summary.
    
    Args:
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        
    Returns:
        Monthly summary DataFrame
    """
    data = _fetch_attendance_data(start_date=start_date, end_date=end_date)
    
    if not data:
        return pd.DataFrame({'Message': ['No data available for date range']})
    
    df = pd.DataFrame(data)
    df['date'] = pd.to_datetime(df['date'])
    df['month'] = df['date'].dt.to_period('M')
    
    monthly = df.groupby(['month', 'status']).size().unstack(fill_value=0)
    monthly['Total'] = monthly.sum(axis=1)
    
    if 'Present' in monthly.columns and 'Late' in monthly.columns:
        monthly['Attendance Rate (%)'] = (
            (monthly['Present'] + monthly['Late']) / monthly['Total'] * 100
        ).round(1)
    
    return monthly


def generate_student_trends(user_id: int, days: int = 30) -> pd.DataFrame:
    """
    Generate individual student attendance trends.
    
    Args:
        user_id: Student user ID
        days: Number of days to analyze (default 30)
        
    Returns:
        Student trends DataFrame with rolling averages
    """
    end_date = date.today().isoformat()
    start_date = (date.today() - timedelta(days=days)).isoformat()
    
    data = _fetch_attendance_data(user_id=user_id, start_date=start_date, end_date=end_date)
    
    if not data:
        return pd.DataFrame({'Message': [f'No data for user {user_id} in last {days} days']})
    
    df = pd.DataFrame(data)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')
    
    # Create daily summary
    daily = df.groupby('date').agg({
        'status': lambda x: (x.isin(['Present', 'Late'])).sum(),
        'confidence': 'mean'
    }).rename(columns={'status': 'attended', 'confidence': 'avg_confidence'})
    
    # Add 7-day rolling average
    daily['attended_7d_avg'] = daily['attended'].rolling(window=7, min_periods=1).mean()
    daily['confidence_7d_avg'] = daily['avg_confidence'].rolling(window=7, min_periods=1).mean()
    
    return daily.round(2)


def generate_excel_report(
    filters: Optional[Dict[str, Any]] = None
) -> io.BytesIO:
    """
    Generate multi-sheet Excel report with attendance data and analysis.
    
    Args:
        filters: Dictionary with optional keys:
            - schedule_id: Filter by schedule
            - start_date: Start date (YYYY-MM-DD)
            - end_date: End date (YYYY-MM-DD)
            
    Returns:
        BytesIO buffer containing Excel workbook
    """
    filters = filters or {}
    
    logger.info(f"Generating Excel report with filters: {filters}")
    
    # Fetch data
    data = _fetch_attendance_data(
        schedule_id=filters.get('schedule_id'),
        start_date=filters.get('start_date'),
        end_date=filters.get('end_date')
    )
    
    if not data:
        logger.warning("No data found for Excel report")
        # Create minimal workbook with message
        wb = Workbook()
        ws = wb.active
        ws.title = "No Data"
        ws['A1'] = "No attendance records found for the selected filters."
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        return buffer
    
    df = pd.DataFrame(data)
    
    # Create Excel workbook
    wb = Workbook()
    wb.remove(wb.active)  # Remove default sheet
    
    # Sheet 1: Summary
    ws_summary = wb.create_sheet("Summary")
    summary_df = generate_summary_sheet(df)
    _write_dataframe_to_sheet(ws_summary, summary_df, title="Attendance Summary")
    
    # Sheet 2: By Schedule
    ws_schedule = wb.create_sheet("By Schedule")
    schedule_pivot = generate_pivot_table(df, by='schedule')
    _write_dataframe_to_sheet(ws_schedule, schedule_pivot, title="Attendance by Schedule")
    
    # Sheet 3: By Date
    ws_date = wb.create_sheet("By Date")
    date_pivot = generate_pivot_table(df, by='date')
    _write_dataframe_to_sheet(ws_date, date_pivot, title="Daily Attendance")
    
    # Sheet 4: Students Detail
    ws_students = wb.create_sheet("Students")
    students_df = df[['full_name', 'id_number', 'date', 'time_in', 'time_out', 
                      'status', 'confidence', 'subject_name']].copy()
    _write_dataframe_to_sheet(ws_students, students_df, title="Individual Records")
    
    # Sheet 5: Student Analysis
    ws_analysis = wb.create_sheet("Student Analysis")
    student_pivot = generate_pivot_table(df, by='student')
    _write_dataframe_to_sheet(ws_analysis, student_pivot, title="Student Attendance Analysis")
    
    # Save to buffer
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    logger.info(f"Excel report generated successfully ({len(data)} records, 5 sheets)")
    
    return buffer


def _write_dataframe_to_sheet(ws, df: pd.DataFrame, title: str):
    """
    Write DataFrame to worksheet with formatting.
    
    Args:
        ws: Openpyxl worksheet
        df: DataFrame to write
        title: Sheet title
    """
    # Write title
    ws['A1'] = title
    ws['A1'].font = Font(bold=True, size=14)
    ws['A1'].alignment = Alignment(horizontal='left')
    
    # Write DataFrame starting at row 3
    for r_idx, row in enumerate(dataframe_to_rows(df, index=True, header=True), start=3):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            
            # Header row formatting
            if r_idx == 3:
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
                cell.alignment = Alignment(horizontal='center')
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
