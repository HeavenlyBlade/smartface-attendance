# Schedule Picker – Code Review

**Commit:** `09fa682`  
**Verdict:** APPROVED

---

## Evidence Summary

All seven stated requirements were verified against the produced code. No blockers were found.

### 1. `database/schema.sql` and `database/init_db.py` — `schedule_id` migration

`schema.sql` adds `schedule_id INTEGER REFERENCES schedules(id)` to the `users` table definition (line 11 of the new schema). `_ensure_migrations()` in `init_db.py` reads `PRAGMA table_info(users)` and applies `ALTER TABLE users ADD COLUMN schedule_id INTEGER REFERENCES schedules(id)` only when the column is absent, with a `"duplicate column"` guard on the exception so a concurrent or repeated call does not abort startup. Both paths — fresh schema creation and migration of an existing database — are covered.

### 2. `models/schedule.py` — `get_schedule_for_user()` priority check

The query now fetches `schedule_id` alongside `department` and `role`. When `user_row["schedule_id"]` is non-null, `get_schedule_by_id()` is called and, if the returned schedule is active, it is returned immediately. The fallback chain (dept match → default → day match → role bucket → hardcoded sentinel) is wholly intact below the new block; none of its logic was removed or reordered.

The kiosk recognition flow (`attendance_service.log_attendance` → `get_schedule_for_user`) is unchanged in its call site and gains the new priority behavior as intended. Attendance record storage is unaffected.

### 3. `templates/enroll.html` — `<select id="schedule-select">` in Step 2

A `<select id="schedule-select" name="schedule_id">` dropdown is present in Step 2 of the enrollment wizard. It is populated server-side from the `schedules` variable passed by `enroll_page()`, split into `Student Schedules` and `Faculty / Staff Schedules` optgroups using Jinja2 `selectattr`. Jinja2's `selectattr('is_active')` with a single argument applies `bool()`, and SQLite integer `1` is truthy in Python, so the filter correctly excludes inactive schedules. Each `<option>` carries `data-role`, `data-start`, `data-end`, `data-grace`, and `data-name` attributes for the preview. A "Schedule Maker →" link opens the admin schedule page in a new tab.

The live-updating preview (`updateEnrollSchedulePreview`) fires on the `change` event of the dropdown. `filterScheduleDropdown(role)` hides the irrelevant optgroup and resets the selection when the role select changes — called from both `handleEnrollRoleChange` and the initial `DOMContentLoaded` handler.

### 4. `static/js/enroll.js` — `schedule_id` in payload and role-change filtering

`scheduleId` is derived as `parseInt(select.value) || null`. `parseInt('')` returns `NaN`; `NaN || null` correctly resolves to `null` when no schedule is chosen. The payload sent to `/api/enroll` includes `schedule_id: scheduleId`. Role-change logic calls `filterScheduleDropdown(role)` which shows only the matching optgroup and resets the selection, satisfying the requirement.

### 5. `routes/api.py` — `POST /api/enroll` accepts and stores `schedule_id`

`schedule_id_raw = data.get("schedule_id")` is extracted. If non-null it is cast to `int` and validated against `schedules WHERE id = ? AND is_active = 1`; a missing or inactive ID returns HTTP 400. The `INSERT INTO users` now includes `schedule_id` as the eighth column and eighth parameter. Parameter and placeholder counts match.

### 6. `routes/admin.py` — `users()` and `edit_user_route()`

`users()` fetches `get_all_schedules(only_active=True)` and passes it to `users.html` as `schedules`. `edit_user_route()` reads `schedule_id` from `request.form`, converts a non-empty string to `int`, and stores `None` for an empty string. The `schedule_id` key is present in `models/user.py`'s `_UPDATABLE_FIELDS` set, so `update_user()` will include it in the `SET` clause. When only `schedule_id=None` is in `fields`, the `safe` dict is non-empty and the `UPDATE users SET schedule_id = NULL WHERE id = ?` executes correctly.

### 7. `templates/users.html` — edit modal schedule dropdown

The edit modal contains `<select id="edit-schedule" name="schedule_id">` with the same Student/Faculty optgroup structure as `enroll.html`. The `data-sched` attribute on each Edit button carries `user.schedule_id` (or empty string). `openEditModal` accepts `schedId` as its sixth argument and sets `schedSelect.value = schedId || ''`, which pre-selects the user's current schedule or the blank "auto-match" option.

---

## Constraint Verification

| Constraint | Status |
|---|---|
| Fallback role/dept matching intact | ✅ Unchanged below the new priority block |
| Kiosk recognition flow unchanged | ✅ `log_attendance` call site and logic unmodified |
| Attendance record storage unchanged | ✅ `log_attendance` SQL and parameters unmodified |
| Schedule field optional for admin/faculty | ✅ No `required` attribute; empty string maps to `NULL` |

---

## Verification Evidence (from commit message)

1. App import OK  
2. `schedule_id` column in `users` table confirmed present  
3. `GET /enroll` returns HTTP 302 (auth redirect — correct for unauthenticated request)  
4. `schedule-select` present in `enroll.html`  
5. `schedule_id` present in `enroll.js` payload  
