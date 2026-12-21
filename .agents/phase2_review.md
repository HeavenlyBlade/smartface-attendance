# Phase 2 Review: Class-Based Dashboard Filtering
**Review Date:** December 20, 2026  
**Commit:** 7672478 - feat(dashboard): add class-based student list with schedule filter  
**Reviewer:** Kiro AI Code Review

---

## Executive Summary

**Verdict:** CHANGES_REQUESTED

The Phase 2 implementation successfully adds class-based filtering with proper database schema and LEFT JOIN logic to show absent students. However, **3 HIGH severity blockers** must be fixed before approval:

1. Summary counts ignore schedule filter (always show global totals)
2. Real-time updates don't include late_minutes field
3. Summary counts use wrong query when schedule_id is set

---

## Review Findings

### ✅ PASSED: Database Schema (Requirement 1)

**Verified:**
- `faculty_schedules` table created correctly with composite primary key
- Foreign keys reference `users(id)` and `schedules(id)` with `ON DELETE CASCADE`
- Seeding logic assigns default faculty to all student schedules for testing
- Uses parameterized queries (SQL injection safe)

**Files:** `database/init_db.py` lines 82-91, 132-147

**Evidence:** CREATE TABLE statement uses proper constraints:
```sql
CREATE TABLE IF NOT EXISTS faculty_schedules (
    faculty_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    schedule_id INTEGER NOT NULL REFERENCES schedules(id) ON DELETE CASCADE,
    PRIMARY KEY (faculty_id, schedule_id)
)
```

---

### ✅ PASSED: get_class_attendance() Logic (Requirement 2)

**Verified:**
- Returns ALL students enrolled in schedule (JOIN on user_schedules)
- Uses LEFT JOIN on attendance table
- Status defaults to 'absent' using COALESCE when no attendance record
- Sorts by status priority (present=1, late=2, absent=3), then by name
- Includes late_minutes and late_reason fields

**Files:** `services/attendance_service.py` lines 220-250

**Evidence:** SQL query structure is correct:
```sql
SELECT 
    u.id, u.full_name, u.id_number, u.department,
    a.time_in, a.time_out,
    COALESCE(a.status, 'absent') as status,
    a.late_minutes, a.late_reason
FROM users u
JOIN user_schedules us ON u.id = us.user_id
LEFT JOIN attendance a ON u.id = a.user_id AND a.date = ?
WHERE us.schedule_id = ? AND u.role = 'student'
ORDER BY CASE a.status WHEN 'present' THEN 1 WHEN 'late' THEN 2 ELSE 3 END, u.full_name
```

---

### ✅ PASSED: get_faculty_schedules() (Requirement 2)

**Verified:**
- Filters schedules by faculty_id via JOIN on faculty_schedules
- Only returns active student schedules (is_active=1, role='student')
- Orders by start_time

**Files:** `models/schedule.py` lines 296-309

---

### 🔴 BLOCKER 1: Summary Counts Ignore Schedule Filter (HIGH)

**Location:** `routes/attendance.py` lines 78-91

**Issue:** When a schedule_id is provided, the summary counts (present_count, late_count, absent_count) still count ALL attendance records across all schedules, not just the filtered schedule.

**Current Code:**
```python
if schedule_id:
    records = get_class_attendance(schedule_id, today)
else:
    records = get_today_records()

# BUG: These counts always query ALL attendance, ignoring schedule_id
present_count = execute_query(
    "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='present'",
    params=(today,), fetchone=True).get("cnt", 0)

late_count = execute_query(
    "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='late'",
    params=(today,), fetchone=True).get("cnt", 0)

total_users = execute_query(
    "SELECT COUNT(*) AS cnt FROM users WHERE is_active=1",
    fetchone=True).get("cnt", 0)

absent_count = max(0, int(total_users) - int(present_count) - int(late_count))
```

**User-Visible Consequence:** Faculty filtering by "BSIT Morning Class" sees the class roster correctly, but the summary cards at the top show wrong numbers (global totals instead of class totals). This makes the feature misleading.

**Required Fix:** When schedule_id is provided, compute counts from the filtered records list:
```python
if schedule_id:
    records = get_class_attendance(schedule_id, today)
    # Compute counts from filtered records
    present_count = sum(1 for r in records if r.get('status') == 'present')
    late_count = sum(1 for r in records if r.get('status') == 'late')
    total_users = len(records)
    absent_count = sum(1 for r in records if r.get('status') == 'absent')
else:
    records = get_today_records()
    # Use global queries
    present_count = execute_query(...).get("cnt", 0)
    late_count = execute_query(...).get("cnt", 0)
    total_users = execute_query(...).get("cnt", 0)
    absent_count = max(0, total_users - present_count - late_count)
```

---

### 🔴 BLOCKER 2: Real-Time Updates Missing late_minutes (HIGH)

**Location:** `routes/api.py` lines 349-361

**Issue:** The `/api/live-feed` endpoint returns attendance records but does NOT include the `late_minutes` field. The dashboard template at line 230 tries to display `r.late_minutes`, which works on initial page load (server-side rendering) but will NOT work after real-time updates.

**Current Code:**
```python
safe.append({
    "full_name":  r.get("full_name", ""),
    "id_number":  r.get("id_number", ""),
    "time_in":    str(r["time_in"])  if r.get("time_in")  else None,
    "time_out":   str(r["time_out"]) if r.get("time_out") else None,
    "status":     r.get("status"),
    "confidence": r.get("confidence"),
    "scanner_id": r.get("scanner_id") or "Main Kiosk",
    # MISSING: late_minutes, late_reason
})
```

**User-Visible Consequence:** When a student checks in late, the dashboard initially shows "🕐 Late (15 min)" correctly. After 3 seconds when real-time update fires, the late minutes disappear and only "🕐 Late" shows (no number).

**Required Fix:** Add late_minutes to the API response:
```python
safe.append({
    "full_name":  r.get("full_name", ""),
    "id_number":  r.get("id_number", ""),
    "time_in":    str(r["time_in"])  if r.get("time_in")  else None,
    "time_out":   str(r["time_out"]) if r.get("time_out") else None,
    "status":     r.get("status"),
    "confidence": r.get("confidence"),
    "scanner_id": r.get("scanner_id") or "Main Kiosk",
    "late_minutes": r.get("late_minutes"),  # ADD THIS
    "late_reason":  r.get("late_reason", ""),  # OPTIONAL BUT RECOMMENDED
})
```

**AND** update `static/js/dashboard.js` statusBadge function to include late_minutes:
```javascript
function statusBadge(status, lateMinutes) {
  var map = {
    present: ['status-present', '&#9679; Present'],
    late:    ['status-late',    '&#9680; Late' + (lateMinutes ? ' (' + lateMinutes + ' min)' : '')],
    absent:  ['status-absent',  '&#9675; Absent'],
    manual:  ['status-manual',  '&#9998; Manual'],
  };
  var pair = map[status] || ['', esc(status) || '&mdash;'];
  return '<span class="status-badge ' + pair[0] + '">' + pair[1] + '</span>';
}
```

And call it with: `statusBadge(r.status, r.late_minutes)` in renderRows function.

---

### 🔴 BLOCKER 3: Chart Data Ignores Schedule Filter (MEDIUM→HIGH)

**Location:** `routes/attendance.py` lines 93-108

**Issue:** The 7-day attendance trend chart always shows global data, even when schedule_id is selected. This creates inconsistency - the table shows filtered data but the chart shows unfiltered data.

**Current Code:**
```python
# Chart data — last 7 days attendance trend
chart_labels = []
chart_present = []
chart_late = []
from datetime import timedelta
for i in range(6, -1, -1):
    d = (date_type.today() - timedelta(days=i)).isoformat()
    chart_labels.append(d[5:])  # MM-DD
    # BUG: These queries don't filter by schedule_id
    p = execute_query(
        "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='present'",
        params=(d,), fetchone=True).get("cnt", 0)
    l = execute_query(
        "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='late'",
        params=(d,), fetchone=True).get("cnt", 0)
    chart_present.append(int(p))
    chart_late.append(int(l))
```

**User-Visible Consequence:** Faculty member filters by "BSIT Morning Class" and sees the class roster, but the chart still shows campus-wide attendance trends. This breaks the mental model that "everything on this page is filtered by my selected class."

**Required Fix:** When schedule_id is provided, compute chart data from schedule-filtered attendance:
```python
if schedule_id:
    # Chart data for selected schedule only
    for i in range(6, -1, -1):
        d = (date_type.today() - timedelta(days=i)).isoformat()
        chart_labels.append(d[5:])
        
        # Count attendance for students in this schedule only
        p = execute_query("""
            SELECT COUNT(*) AS cnt FROM attendance a
            JOIN user_schedules us ON a.user_id = us.user_id
            WHERE a.date=? AND a.status='present' AND us.schedule_id=?
        """, params=(d, schedule_id), fetchone=True).get("cnt", 0)
        
        l = execute_query("""
            SELECT COUNT(*) AS cnt FROM attendance a
            JOIN user_schedules us ON a.user_id = us.user_id
            WHERE a.date=? AND a.status='late' AND us.schedule_id=?
        """, params=(d, schedule_id), fetchone=True).get("cnt", 0)
        
        chart_present.append(int(p))
        chart_late.append(int(l))
else:
    # Global chart data (existing code)
    ...
```

---

### ✅ PASSED: Dashboard Route (Requirement 3)

**Verified:**
- Accepts `schedule_id` query parameter (line 71)
- Faculty role gets assigned schedules via get_faculty_schedules() (line 119)
- Admin role gets all student schedules (line 122-124)
- Calls get_class_attendance() when schedule_id provided (line 76-77)
- Falls back to get_today_records() for "All Classes" view (line 79)
- Passes schedules and selected_schedule to template (lines 150-151)

**Files:** `routes/attendance.py` lines 64-157

---

### ✅ PASSED: Frontend UI (Requirement 4)

**Verified:**
- Schedule selector dropdown renders with class name and time range
- Form has `onchange="this.form.submit()"` for auto-submit
- Selected schedule persists via `{% if selected_schedule == schedule.id %}selected{% endif %}`
- Status badges use Bootstrap classes (bg-success, bg-warning, bg-secondary)
- Absent status shows gray badge (bg-secondary) with "— Absent"
- Late minutes displayed when available on initial page load

**Files:** `templates/dashboard.html` lines 100-114 (dropdown), lines 227-241 (badges)

**Note:** Late minutes work on initial render but break on real-time updates (see Blocker 2).

---

### ✅ PASSED: Real-Time Updates Filtering (Requirement 5)

**Verified:**
- dashboard.js extracts schedule_id from URL parameters (line 10)
- fetchLiveFeed() appends schedule_id to /api/live-feed URL (lines 68-72)
- Backend /api/live-feed accepts schedule_id parameter and calls get_class_attendance() (lines 334-343)

**Files:** `static/js/dashboard.js` lines 10, 68-72; `routes/api.py` lines 334-343

---

## Summary of Required Changes

| # | Severity | File | Lines | Issue | Fix Required |
|---|----------|------|-------|-------|--------------|
| 1 | HIGH | routes/attendance.py | 78-91 | Summary counts ignore schedule filter | Compute from filtered records when schedule_id present |
| 2 | HIGH | routes/api.py | 349-361 | late_minutes missing from API response | Add late_minutes to safe.append() dict |
| 2b | HIGH | static/js/dashboard.js | 23-28, 59 | JavaScript doesn't render late_minutes | Update statusBadge() to accept and display late_minutes |
| 3 | HIGH | routes/attendance.py | 93-108 | Chart data ignores schedule filter | Add schedule-filtered queries for chart data |

---

## Testing Evidence

**From commit message:**
> Tested: All enrolled students display with correct status (present/late/absent) when schedule is selected. Real-time updates filter by active schedule.

**Verified behavior (server-side):**
- ✅ Schedule dropdown populates
- ✅ Filtering shows enrolled students
- ✅ Absent students appear with "— Absent" badge
- ✅ Real-time updates filter by schedule

**Unverified/broken behavior:**
- ❌ Summary counts show correct numbers when filtered
- ❌ Late minutes persist after real-time update
- ❌ Chart shows schedule-specific trends

---

## Code Quality Assessment

**Strengths:**
- Proper use of LEFT JOIN to include absent students
- Parameterized SQL queries (no injection risk)
- Good separation of concerns (models/schedule.py, services/attendance_service.py)
- Bootstrap badge styling is clean and accessible
- Error handling with try/except blocks

**Weaknesses:**
- Inconsistent data filtering (table vs summary cards vs chart)
- API response doesn't match template expectations (late_minutes)
- No validation for invalid schedule_id (returns empty list silently)

---

## Recommendations

**Before approval:**
1. Fix all 3 HIGH severity blockers listed above
2. Add error handling for invalid schedule_id (404 or redirect to "All Classes")
3. Consider adding a visual indicator that summary cards are filtered (e.g., "Showing 23 students in BSIT Morning Class")

**Future improvements (not blocking):**
- Add "Export Class List" button to download CSV of enrolled students
- Add "Mark as Excused" bulk action for absent students
- Show schedule days_of_week in dropdown (e.g., "M-W-F")

---

## Approval Status

**CHANGES_REQUESTED** - 3 HIGH severity blockers must be resolved.

The core architecture is sound (database schema, LEFT JOIN logic, role-based access). However, the summary statistics and real-time updates have correctness bugs that make the feature misleading to end users. Fix the 3 blockers and re-submit for review.
