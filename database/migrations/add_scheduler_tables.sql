-- Database migration: Add tables for APScheduler features
-- Creates daily_summaries and faculty_reports tables

-- Daily summaries table (stores end-of-day attendance statistics)
CREATE TABLE IF NOT EXISTS daily_summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL UNIQUE,
    total_present INTEGER DEFAULT 0,
    total_late INTEGER DEFAULT 0,
    total_absent INTEGER DEFAULT 0,
    schedules_data TEXT,  -- JSON with per-schedule breakdown
    generated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_daily_summaries_date ON daily_summaries(date);

-- Faculty reports table (stores weekly reports per faculty member)
CREATE TABLE IF NOT EXISTS faculty_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    faculty_id INTEGER NOT NULL,
    week_start DATE NOT NULL,
    week_end DATE NOT NULL,
    report_data TEXT,  -- JSON with schedule-wise attendance data
    generated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (faculty_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_faculty_reports_faculty ON faculty_reports(faculty_id);
CREATE INDEX IF NOT EXISTS idx_faculty_reports_dates ON faculty_reports(week_start, week_end);

-- System logs table (if not exists - for cleanup task)
CREATE TABLE IF NOT EXISTS system_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_system_logs_created ON system_logs(created_at);
