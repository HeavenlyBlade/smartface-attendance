# SmartFace — Schedule Investigation Report

**Purpose:** Full-codebase reading to understand what a "schedule" means in this project before implementing the enrollment schedule-picker feature requested in the original user message.

---

## Executive Summary

The SmartFace codebase already has a **fully-implemented schedule system** in the database, models, and routes. The `schedules` table exists, `models/schedule.py` has complete CRUD and evaluation logic, and the Schedule Maker page at `/schedules` is live. What is **missing** is the enrollment form wiring: when enrolling a new user, the admin can see a read-only preview of the matching schedule, but there is **no form field that assigns a specific schedule to the user**. The user is matched to a schedule at scan-time by their `role` and `department` fields — not by a stored schedule_id on the user row. The user's request ("there should be options on what schedule that enrolling user has to be") means adding a schedule selector dropdown to Step 2 of the enrollment form and storing that choice on the user, so the kiosk lookup becomes deterministic instead of inferring from department.

---

## Q1 — Attendance Marking Logic: Present vs Late vs Absent

**Summary:** At scan time, `attendance_service.log_attendance()` calls `get_schedule_for_user()` to find the best matching schedule, then `evaluate_attendance_time()` to compare the wall-clock arrival against `start_time + grace_period_mins`. If arrival ≤ grace cutoff → `present`; if arrival > grace cutoff → `late`. Absent is never written by the kiosk; it is computed on the dashboard as `total_active_users − present − late`.

### LATE_TIME usage

`config.LATE_TIME` (default `"08:00:00"`, read from env var) is a **fallback only**. It is used in `_determine_status()` in `services/attendance_service.py` lines ~82–97 when `get_schedule_for_user()` raises an exception. In normal operation the schedule evaluation path runs first, so `LATE_TIME` is never reached.

### Evidence

**`services/attendance_service.py` — `_determine_status()`:**
```python
def _determine_status(time_in: datetime, user_id: int = None) -> str:
    if user_id is not None:
        try:
            from models.schedule import get_schedule_for_user, evaluate_attendance_time
            sched = get_schedule_for_user(user_id, time_in)
            eval_res = evaluate_attendance_time(sched, time_in)
            return eval_res["status"]
        except Exception as exc:
            logger.debug("_determine_status fallback to LATE_TIME: %s", exc)
    # Fallback: parse LATE_TIME from config
    parts = config.LATE_TIME.split(":")
    late_threshold: dt_time = dt_time(hour=int(parts[0]), minute=int(parts[1]), second=int(parts[2]))
    if time_in.time() <= late_threshold:
        return "present"
    return "late"
```

**`models/schedule.py` — `evaluate_attendance_time()`:**
```python
grace_cutoff = sched_start + timedelta(minutes=grace_mins)
if check_time <= grace_cutoff:
    status = "present"
    late_minutes = 0
else:
    status = "late"
    diff_secs = (check_time - sched_start).total_seconds()
    late_minutes = max(1, int(round(diff_secs / 60.0)))
```

**`services/attendance_service.py` — `log_attendance()`:**
The INSERT writes `status`, `late_minutes`, `late_reason`, and `schedule_id`. The ON CONFLICT clause updates `time_out` and `confidence` on a second scan of the same person on the same day (check-out pattern).

---

## Q2 — Users Table: All Columns

From `database/schema.sql`:

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | |
| `full_name` | TEXT NOT NULL | |
| `email` | TEXT UNIQUE NOT NULL | Used as login username |
| `password_hash` | TEXT NOT NULL | |
| `role` | TEXT DEFAULT `'student'` | CHECK: `'admin'`, `'faculty'`, `'student'` |
| `id_number` | TEXT UNIQUE | Student/Faculty ID badge number |
| `department` | TEXT | Stores degree program for students (BSA, BSBA, BSIT, BSCE, BSIE) or faculty department text |
| `consent_given` | INTEGER DEFAULT 0 | RA 10173 consent flag |
| `is_active` | INTEGER DEFAULT 1 | Soft-delete flag |
| `must_change_password` | INTEGER DEFAULT 0 | Force password-change on next login |
| `created_at` | TIMESTAMP DEFAULT CURRENT_TIMESTAMP | |

**There is no `schedule_id` column on the users table.** The current design derives schedule assignment at scan time by matching `users.role` and `users.department` against `schedules.role` and `schedules.department`. This is the core gap the user's request wants to fix.

---

## Q3 — Enrollment Form Step 2: All Fields

From `templates/enroll.html`, Step 2 (`#enroll-step-2`) contains the following fields:

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `full_name` | text input | ✓ | 1–100 characters |
| `email` | email input | ✓ | Used as login username |
| `id_number` | text input | ✓ | 1–50 characters |
| `role` | select | ✓ | student / faculty / admin; triggers show/hide of department fields |
| `student-program-select` | select (visual) | ✓ when role=student | BSA / BSBA / BSIT / BSCE / BSIE; syncs to hidden `department` field |
| `faculty-department-input` | text input (visual) | ✓ when role=faculty/admin | Free text; syncs to hidden `department` field |
| `department` | hidden input | ✓ | Actual submitted value |
| `consent_given` | checkbox | ✓ | RA 10173 |

Additionally there is a **read-only "Assigned Class / Shift Schedule" preview** (`#enroll-schedule-preview`) that shows the matched schedule name, times, and grace period — but it is display-only and no `schedule_id` is submitted to the API.

---

## Q4 — Kiosk Recognition Flow After Face Match

**Flow in `routes/api.py` — `POST /api/recognize`:**
1. Receives a base64 frame from the browser (`kiosk.html` JS polls every ~2s).
2. Calls `face_service.recognize_frame(image_b64)` → returns list of `{user_id, confidence, name, ...}` dicts.
3. For each identified face with a `user_id`, calls `attendance_service.log_attendance(uid, confidence, scanner_id)`.

**`log_attendance()` writes these fields to `attendance`:**
- `user_id` — the matched user
- `date` — today's date
- `time_in` — HH:MM:SS wall-clock time of this scan
- `status` — `'present'` or `'late'` (from schedule evaluation)
- `confidence` — face match confidence float
- `schedule_id` — ID of the schedule that was evaluated (FK to schedules)
- `late_minutes` — integer minutes past schedule start
- `late_reason` — text explanation string from `evaluate_attendance_time()`
- `scanner_id` — string from request, defaults to `"Main Kiosk"`

ON CONFLICT (user_id, date): updates `time_out`, `confidence`, `scanner_id` — so the second scan of the day becomes a check-out.

---

## Q5 — Schedule-Relevant Routes

### `routes/admin.py`

| Route | Method | Auth | Purpose |
|-------|--------|------|---------|
| `GET /schedules` | GET | admin, faculty | Lists all schedules split into Student/Faculty tabs |
| `POST /schedules/create` | POST | admin | Creates a new schedule via form |
| `POST /schedules/<sched_id>/edit` | POST | admin | Updates an existing schedule |
| `POST /schedules/<sched_id>/delete` | POST | admin | Hard-deletes a schedule |
| `GET /enroll` | GET | admin | Renders enrollment form; passes `schedules` and `student_programs` to template |

### `routes/attendance.py`

| Route | Method | Auth | Purpose |
|-------|--------|------|---------|
| `GET /dashboard` | GET | admin, faculty | Loads `active_schedules`, `student_schedules`, `faculty_schedules` for display |
| `GET /lateness` | GET | admin, faculty | Lateness breakdown; joins attendance → schedules for `schedule_name` and `scheduled_start` |
| `GET /reports` | GET | admin, faculty | Filtered attendance; JOINs schedules for `schedule_name` column |
| `GET /my-attendance` | GET | student | Student's own records; JOINs schedules for `schedule_name` |

### `routes/api.py`

| Route | Method | Auth | Purpose |
|-------|--------|------|---------|
| `POST /api/enroll` | POST | admin | Accepts `full_name`, `email`, `id_number`, `department`, `role`, `samples`; **does not accept `schedule_id`** |
| `POST /api/recognize` | POST | admin, faculty | Calls `log_attendance()` which calls `get_schedule_for_user()` at scan time |

---

## Q6 — Reports Page: Columns and Filters

**Columns displayed in `templates/reports.html`:**
- Name, ID Number, Department, Role, Date, Time In, Time Out, Status, Confidence

**Filters available:**
- Start Date, End Date (date range)
- Role (All / Admin / Faculty / Student)
- Department (free text)

**Export formats:** CSV and PDF. CSV columns match the displayed columns exactly. The `schedule_name` column is fetched by the SQL query in `models/attendance.py` (`get_records()`) but is **not displayed** in the reports table or CSV — it is currently unused in reports, though it appears in the lateness page.

---

## Q7 — Existing Concepts of Departments, Sections, Subjects, Class Schedules

### What exists

**Departments:**
- `users.department` stores degree program for students (`BSA`, `BSBA`, `BSIT`, `BSCE`, `BSIE`) or free-text faculty department
- `schedules.department` stores the program/department a schedule applies to — used for schedule-to-user matching
- Reports and lateness pages filter by `users.department`

**Schedules (fully implemented):**
- `schedules` table: `id`, `name`, `role`, `department`, `days_of_week`, `start_time`, `end_time`, `grace_period_mins`, `is_default`, `is_active`
- Full CRUD in `models/schedule.py` and `routes/admin.py`
- Schedule Maker UI at `/schedules` with Student/Faculty tabs
- Two default schedules seeded by `database/init_db.py`: "Default Student Schedule" (08:00–17:00) and "Default Faculty Schedule" (07:30–17:30), both with 15-minute grace periods

**Student Programs hardcoded in `models/schedule.py`:**
```python
STUDENT_PROGRAMS = ["BSA", "BSBA", "BSIT", "BSCE", "BSIE"]
```

### What does NOT exist

- No `sections` concept (e.g., BSIT-2A)
- No `subjects` or `courses` (attendance is campus entry-level, not per-class)
- No `schedule_id` on the `users` table (schedule is inferred at scan time, not stored per user)
- No concept of a user belonging to a fixed section with its own schedule

---

## Q8 — Navbar Links and Admin-Only Access

From `templates/base.html`:

### Admin role sees:
- Dashboard (`/dashboard`)
- Kiosk (`/kiosk`)
- Enroll (`/enroll`) — admin only
- Users (`/users`) — admin only
- **Manage** dropdown:
  - Schedules (`/schedules`) — admin + faculty
  - Lateness (`/lateness`) — admin + faculty
- Reports (`/reports`)
- Audit Log (`/audit`) — admin only
- User avatar dropdown → **Stop Server** — admin only, **Sign Out**

### Faculty role sees:
- Dashboard, Kiosk, Manage dropdown (Schedules + Lateness), Reports
- No Enroll, Users, or Audit Log links

### Student role sees:
- My Attendance (`/my-attendance`) only

### Admin-only links (not visible to faculty or student):
- Enroll (`/enroll`)
- Users (`/users`)
- Audit Log (`/audit`)
- Stop Server (in user dropdown)

---

## Q9 — Full Database Schema

From `database/schema.sql` (read in full):

### `users`
```sql
id, full_name, email, password_hash, role, id_number, department,
consent_given, is_active, must_change_password, created_at
```

### `face_encodings`
```sql
id, user_id (FK → users.id CASCADE), encoding (BLOB), sample_no, created_at
```

### `schedules`
```sql
id, name, role (student|faculty), department, days_of_week,
start_time, end_time, grace_period_mins, is_default, is_active, created_at
```

### `attendance`
```sql
id, user_id (FK → users.id CASCADE), date, time_in, time_out,
status (present|late|absent|manual), confidence, marked_by,
schedule_id (FK → schedules.id), late_minutes, late_reason, late_remarks,
scanner_id, is_excused, created_at,
UNIQUE (user_id, date)
```

### `audit_logs`
```sql
id, user_id, action, details, ip_address, timestamp
```

### Relationships
- `face_encodings.user_id` → `users.id` (CASCADE DELETE)
- `attendance.user_id` → `users.id` (CASCADE DELETE)
- `attendance.schedule_id` → `schedules.id` (nullable FK, no cascade)
- `attendance.marked_by` — references user who performed manual override (no FK constraint declared)

---

## Q10 — `models/attendance.py` Fully Read

The module provides these functions:

### `get_today_records()`
Joins `attendance → users → schedules`; returns all attendance records for today's date including `schedule_name`. Used for the dashboard live feed.

### `get_records(filters: dict)`
Paginated report query. Accepts: `start_date`, `end_date`, `role`, `department`, `page`, `per_page`. Joins schedules but `schedule_name` is fetched and available though not surfaced in the reports template currently.

### `get_lateness_records(filters: dict)`
Lateness-specific query (`status = 'late'`). Returns `schedule_name`, `scheduled_start`, `grace_period_mins` per record. Also returns aggregate stats: `total_late`, `excused_count`, `unexcused_count`, `avg_late_mins`, and top-5 frequent late students.

### `update_late_details(attendance_id, reason, remarks, is_excused, admin_id)`
Updates `late_reason`, `late_remarks`, `is_excused`, `marked_by` on a single attendance record.

### `manual_override(user_id, date, admin_id, status='manual')`
INSERT OR UPDATE attendance with status `'manual'` for admin-initiated overrides.

---

## Conclusions and Recommendations

### The Core Gap

The user asked: *"In the fill in section when taking the schedule, there should be options on what schedule that enrolling user has to be. Since there will be a lot of schedule that can be put into the manage schedule section."*

The gap is clear: `users` has no `schedule_id` column. At enrollment time, an admin cannot pin a specific schedule to a user — the system infers it at scan time via `get_schedule_for_user()`, which matches by `role + department`. This works when schedules are defined one-per-program, but breaks when multiple schedules exist for the same program (e.g., BSIT Morning Shift vs BSIT Evening Shift).

### Recommended Fix (do not implement here — planning only)

**1. Add `schedule_id` column to `users` table** (migration in `_ensure_migrations()`):
```sql
ALTER TABLE users ADD COLUMN schedule_id INTEGER REFERENCES schedules(id);
```

**2. Update `get_schedule_for_user()` in `models/schedule.py`** to check `users.schedule_id` first before falling back to department/role matching:
```python
# Priority 1: explicit schedule_id on user
user_row = execute_query("SELECT department, role, schedule_id FROM users WHERE id = ?", ...)
if user_row.get("schedule_id"):
    sched = get_schedule_by_id(user_row["schedule_id"])
    if sched and sched["is_active"]:
        return sched
# Priority 2: existing department/role matching (unchanged)
```

**3. Add a `schedule_id` selector to enrollment Step 2** in `templates/enroll.html`. Replace the read-only preview `#enroll-schedule-preview` with an actual `<select name="schedule_id">` populated from the `schedules` list passed by `admin.enroll_page()`. Show all active schedules matching the selected role, filtered live by JS when role changes. Keep the preview text updating next to the selector for context.

**4. Update `POST /api/enroll` in `routes/api.py`** to accept `schedule_id` from the JSON body and write it to the `users` row:
```python
schedule_id = data.get("schedule_id")  # optional int
# In INSERT: add schedule_id column
cursor.execute(
    "INSERT INTO users (full_name, email, password_hash, role, id_number, department, consent_given, schedule_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    (full_name, email, password_hash, role, id_number, department, 1, schedule_id),
)
```

**5. Update `enroll.js`** to include `schedule_id` in the JSON payload sent to `/api/enroll`.

**6. (Optional) Update Users page** (`templates/users.html` + `routes/admin.py` → `edit_user_route`) to allow changing an enrolled user's assigned schedule post-enrollment.

### No Other Issues Found

- The `schedules` table, its model, its routes, and its UI are all fully functional.
- The lateness system, grace period logic, and audit trail are complete.
- The only missing connection is the user→schedule assignment link at enrollment time.
