"""
services/scheduler.py — Automated background tasks with APScheduler

Provides scheduled tasks for:
- Daily attendance summary generation
- Weekly faculty reports
- Face encoding cache refresh
- Old log cleanup
"""

import logging
from datetime import date, datetime, timedelta
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from database.db import get_db_connection

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = BackgroundScheduler()


def daily_attendance_summary():
    """
    Generate and store daily summary at end of day.
    
    Creates a summary record in daily_summaries table with:
    - Total present/late/absent counts
    - Per-schedule breakdown (JSON)
    """
    try:
        today = date.today()
        logger.info(f"Generating daily attendance summary for {today}")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Calculate overall statistics
        cursor.execute("""
            SELECT 
                COUNT(CASE WHEN status = 'Present' THEN 1 END) as total_present,
                COUNT(CASE WHEN status = 'Late' THEN 1 END) as total_late,
                COUNT(CASE WHEN status = 'Absent' THEN 1 END) as total_absent
            FROM attendance
            WHERE date = ?
        """, (today.isoformat(),))
        
        row = cursor.fetchone()
        total_present, total_late, total_absent = row if row else (0, 0, 0)
        
        # Get per-schedule breakdown
        cursor.execute("""
            SELECT 
                s.subject_name,
                COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present,
                COUNT(CASE WHEN a.status = 'Late' THEN 1 END) as late,
                COUNT(CASE WHEN a.status = 'Absent' THEN 1 END) as absent
            FROM attendance a
            JOIN schedules s ON a.schedule_id = s.id
            WHERE a.date = ?
            GROUP BY s.id, s.subject_name
        """, (today.isoformat(),))
        
        schedules_data = []
        for row in cursor.fetchall():
            schedules_data.append({
                'subject': row[0],
                'present': row[1],
                'late': row[2],
                'absent': row[3]
            })
        
        # Store summary
        import json
        cursor.execute("""
            INSERT OR REPLACE INTO daily_summaries 
            (date, total_present, total_late, total_absent, schedules_data)
            VALUES (?, ?, ?, ?, ?)
        """, (
            today.isoformat(),
            total_present,
            total_late,
            total_absent,
            json.dumps(schedules_data)
        ))
        
        conn.commit()
        conn.close()
        
        logger.info(
            f"Daily summary generated: {total_present} present, "
            f"{total_late} late, {total_absent} absent"
        )
        
    except Exception as e:
        logger.error(f"Error generating daily summary: {e}", exc_info=True)


def weekly_faculty_report():
    """
    Generate weekly report for each faculty member.
    
    Creates summary of attendance for all schedules taught by each faculty
    over the past week.
    """
    try:
        logger.info("Generating weekly faculty reports")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all faculty users
        cursor.execute("SELECT id, full_name, email FROM users WHERE role = 'faculty'")
        faculty_members = cursor.fetchall()
        
        end_date = date.today()
        start_date = end_date - timedelta(days=7)
        
        for faculty_id, faculty_name, faculty_email in faculty_members:
            # Get faculty's schedules
            cursor.execute("""
                SELECT s.id, s.subject_name
                FROM schedules s
                WHERE s.faculty_id = ?
            """, (faculty_id,))
            
            schedules = cursor.fetchall()
            
            if not schedules:
                continue
            
            # Calculate attendance for each schedule
            report_data = []
            for schedule_id, subject_name in schedules:
                cursor.execute("""
                    SELECT 
                        COUNT(CASE WHEN status = 'Present' THEN 1 END) as present,
                        COUNT(CASE WHEN status = 'Late' THEN 1 END) as late,
                        COUNT(CASE WHEN status = 'Absent' THEN 1 END) as absent
                    FROM attendance
                    WHERE schedule_id = ? AND date BETWEEN ? AND ?
                """, (schedule_id, start_date.isoformat(), end_date.isoformat()))
                
                row = cursor.fetchone()
                if row:
                    report_data.append({
                        'schedule_id': schedule_id,
                        'subject': subject_name,
                        'present': row[0],
                        'late': row[1],
                        'absent': row[2],
                        'total': row[0] + row[1] + row[2]
                    })
            
            # Store report (optional: could also send via email)
            import json
            cursor.execute("""
                INSERT INTO faculty_reports 
                (faculty_id, week_start, week_end, report_data)
                VALUES (?, ?, ?, ?)
            """, (
                faculty_id,
                start_date.isoformat(),
                end_date.isoformat(),
                json.dumps(report_data)
            ))
            
            logger.info(f"Weekly report generated for faculty: {faculty_name}")
        
        conn.commit()
        conn.close()
        
        logger.info(f"Weekly faculty reports generated for {len(faculty_members)} faculty members")
        
    except Exception as e:
        logger.error(f"Error generating weekly faculty reports: {e}", exc_info=True)


def refresh_face_encodings():
    """
    Reload face encodings from database into cache.
    
    Calls face_service.load_known_faces() to refresh the in-memory cache
    with latest enrollment data from database.
    """
    try:
        logger.info("Refreshing face encodings cache")
        
        from services import face_service
        face_service.load_known_faces()
        
        logger.info("Face encodings cache refreshed successfully")
        
    except Exception as e:
        logger.error(f"Error refreshing face encodings: {e}", exc_info=True)


def cleanup_old_logs():
    """
    Delete logs older than 90 days.
    
    Removes old records from system_logs table to prevent database bloat.
    """
    try:
        logger.info("Cleaning up old logs")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cutoff_date = (date.today() - timedelta(days=90)).isoformat()
        
        cursor.execute("""
            DELETE FROM system_logs 
            WHERE created_at < ?
        """, (cutoff_date,))
        
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        
        logger.info(f"Cleaned up {deleted_count} old log records (older than {cutoff_date})")
        
    except Exception as e:
        logger.error(f"Error cleaning up logs: {e}", exc_info=True)


def initialize_scheduler(app_config: Optional[dict] = None):
    """
    Initialize and start the background scheduler with all jobs.
    
    Args:
        app_config: Optional configuration dictionary with keys:
            - SCHEDULER_ENABLED: Enable/disable scheduler
            - DAILY_SUMMARY_TIME: Time for daily summary (HH:MM format)
            - WEEKLY_REPORT_DAY: Day for weekly reports (mon, tue, etc.)
            - FACE_CACHE_REFRESH_HOURS: Hours between cache refresh
    """
    app_config = app_config or {}
    
    # Check if scheduler is enabled
    if not app_config.get('SCHEDULER_ENABLED', True):
        logger.info("APScheduler is disabled in configuration")
        return
    
    # Parse daily summary time
    daily_time = app_config.get('DAILY_SUMMARY_TIME', '23:59')
    try:
        hour, minute = map(int, daily_time.split(':'))
    except ValueError:
        logger.warning(f"Invalid DAILY_SUMMARY_TIME format: {daily_time}, using 23:59")
        hour, minute = 23, 59
    
    # Register daily summary job
    scheduler.add_job(
        daily_attendance_summary,
        CronTrigger(hour=hour, minute=minute),
        id='daily_summary',
        name='Daily Attendance Summary',
        replace_existing=True
    )
    logger.info(f"Scheduled daily summary at {hour:02d}:{minute:02d}")
    
    # Register weekly faculty report job
    weekly_day = app_config.get('WEEKLY_REPORT_DAY', 'sun')
    scheduler.add_job(
        weekly_faculty_report,
        CronTrigger(day_of_week=weekly_day, hour=20, minute=0),
        id='weekly_reports',
        name='Weekly Faculty Reports',
        replace_existing=True
    )
    logger.info(f"Scheduled weekly reports on {weekly_day} at 20:00")
    
    # Register face cache refresh job
    refresh_hours = app_config.get('FACE_CACHE_REFRESH_HOURS', 6)
    scheduler.add_job(
        refresh_face_encodings,
        'interval',
        hours=refresh_hours,
        id='refresh_cache',
        name='Refresh Face Encodings Cache',
        replace_existing=True
    )
    logger.info(f"Scheduled cache refresh every {refresh_hours} hours")
    
    # Register log cleanup job (weekly on Monday at 2 AM)
    scheduler.add_job(
        cleanup_old_logs,
        CronTrigger(day_of_week='mon', hour=2, minute=0),
        id='cleanup_logs',
        name='Cleanup Old Logs',
        replace_existing=True
    )
    logger.info("Scheduled log cleanup on Mondays at 02:00")
    
    # Start scheduler
    scheduler.start()
    logger.info("APScheduler started successfully with 4 jobs")


def shutdown_scheduler():
    """Shutdown the scheduler gracefully."""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("APScheduler shutdown complete")
