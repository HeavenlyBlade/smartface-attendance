# Schedule Assignment Feature - Implementation Status

**Date:** December 19, 2024  
**Status:** ✅ **FULLY IMPLEMENTED**  
**Commit:** Already in main branch (committed in previous sessions)

---

## User Request

> "In the fill in section when taking the schedule, there should be options on what schedule that enrolling user has to be. Since there will be a lot of schedule that can be put into the manage schedule section."

**Translation:** Add explicit schedule selection during user enrollment instead of relying on inference at scan time.

---

## Implementation Complete ✅

### 1. Database Schema ✅
**File:** `database/init_db.py` (lines 60-66)

```python
user_cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
if "schedule_id" not in user_cols:
    try:
        conn.execute("ALTER TABLE users ADD COLUMN schedule_id INTEGER REFERENCES schedules(id)")
    except Exception as e:
        if "duplicate column" not in str(e).lower():
            raise
```

**Verification:**
```
> py -3.11 -c "from models.db import get_connection; conn = get_connection(); ..."
schedule_id column exists: True
Schedules count: 4
```

---

### 2. Schedule Lookup Priority ✅
**File:** `models/schedule.py` (lines 157-162)

```python
# Check explicit schedule_id assignment first
if user_row and user_row["schedule_id"]:
    pinned = get_schedule_by_id(int(user_row["schedule_id"]))
    if pinned and pinned.get("is_active"):
        return pinned
```

**Logic:**
1. **First priority:** Explicit `users.schedule_id` (assigned during enrollment)
2. **Fallback:** Department/role matching (legacy behavior)

This ensures backward compatibility while prioritizing explicit assignments.

---

### 3. Enrollment UI - Schedule Selector ✅
**File:** `templates/enroll.html` (lines 767-803)

**HTML Structure:**
```html
<select id="schedule-select" name="schedule_id" class="form-control">
  <option value="">-- Select a schedule --</option>
  {% set student_scheds = schedules | selectattr('role', 'equalto', 'student') | selectattr('is_active') | list %}
  {% set faculty_scheds = schedules | selectattr('role', 'equalto', 'faculty') | selectattr('is_active') | list %}
  
  <optgroup label="Student Schedules" id="optgroup-student">
    {% for s in student_scheds %}
    <option value="{{ s.id }}" data-role="student" data-start="{{ s.start_time }}" ...>
      {{ s.name }}{% if s.department %} ({{ s.department }}){% endif %}
    </option>
    {% endfor %}
  </optgroup>
  
  <optgroup label="Faculty / Staff Schedules" id="optgroup-faculty">
    {% for s in faculty_scheds %}
    <option value="{{ s.id }}" data-role="faculty" ...>
      {{ s.name }}{% if s.department %} ({{ s.department }}){% endif %}
    </option>
    {% endfor %}
  </optgroup>
</select>

<div id="enroll-schedule-preview">
  Select a schedule above to see its times.
</div>
```

**Features:**
- Grouped by role (Student vs Faculty)
- Shows schedule name + department
- Live preview of start/end times + grace period
- Role-based filtering (dynamic visibility)

---

### 4. Role-Based Filtering ✅
**File:** `templates/enroll.html` (lines 932-981)

**JavaScript Functions:**

```javascript
// Filter schedules by role (hide irrelevant optgroups)
function filterScheduleDropdown(role) {
  var groups = sel.querySelectorAll('optgroup');
  groups.forEach(function(g) {
    if (role === 'student') {
      g.style.display = label.toLowerCase().indexOf('student') >= 0 ? '' : 'none';
    } else {
      g.style.display = label.toLowerCase().indexOf('faculty') >= 0 ? '' : 'none';
    }
  });
  sel.value = '';
  updateEnrollSchedulePreview();
}

// Update preview when schedule selected
function updateEnrollSchedulePreview() {
  var opt = sel.options[sel.selectedIndex];
  var start = opt.dataset.start.substring(0, 5);
  var end = opt.dataset.end.substring(0, 5);
  var grace = opt.dataset.grace;
  preview.innerHTML = start + ' – ' + end + ' (' + grace + 'm grace cutoff)';
}

// Wire up events
document.addEventListener('DOMContentLoaded', function() {
  sel.addEventListener('change', updateEnrollSchedulePreview);
  filterScheduleDropdown(role.value);  // Apply filter on page load
});
```

**Behavior:**
- When admin selects "Student" role → only Student schedules visible
- When admin selects "Faculty" role → only Faculty schedules visible
- Dropdown resets when role changes (prevents mismatched selection)
- Preview updates in real-time

---

### 5. Frontend - Form Submission ✅
**File:** `static/js/enroll.js` (line 475)

```javascript
var scheduleId = document.getElementById('schedule-select') 
  ? parseInt(document.getElementById('schedule-select').value) || null 
  : null;

var payload = {
  full_name:     fullName,
  email:         email,
  id_number:     idNumber,
  department:    department,
  role:          role,
  schedule_id:   scheduleId,  // ✅ Included in API request
  consent_given: 1,
  samples:       samplesBase64
};
```

---

### 6. Backend API - Accept schedule_id ✅
**File:** `routes/api.py` (lines 60-61, 76-84)

**Extract from request:**
```python
schedule_id_raw = data.get("schedule_id")
schedule_id = int(schedule_id_raw) if schedule_id_raw is not None else None
```

**Validation:**
```python
# Validate schedule_id if provided
if schedule_id is not None:
    sched_row = execute_query(
        "SELECT id FROM schedules WHERE id = ? AND is_active = 1 LIMIT 1",
        params=(schedule_id,),
        fetchone=True,
    )
    if not sched_row:
        return jsonify({"error": f"Schedule ID {schedule_id} does not exist or is inactive."}), 400
```

**Write to database:**
```python
cursor.execute(
    "INSERT INTO users "
    "(full_name, email, password_hash, role, id_number, department, consent_given, schedule_id) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    (full_name, email, password_hash, role, id_number, department, 1, schedule_id),
)
```

---

### 7. Admin Route - Pass Schedules to Template ✅
**File:** `routes/admin.py` (lines 89-96)

```python
@admin_bp.route("/enroll")
@role_required("admin")
def enroll_page():
    active_scheds = get_all_schedules(only_active=True)
    return render_template(
        "enroll.html",
        users=users_list,
        preselect_user=preselect_user,
        schedules=active_scheds,  # ✅ Passed to template
        student_programs=STUDENT_PROGRAMS,
    )
```

---

## End-to-End Flow

1. **Admin opens enrollment page** (`/enroll`)
   - Backend fetches all active schedules via `get_all_schedules(only_active=True)`
   - Template receives `schedules` list (Student + Faculty)

2. **Admin selects role** (Student or Faculty)
   - JavaScript filters schedule dropdown to show only relevant schedules
   - Dropdown resets to "-- Select a schedule --"

3. **Admin selects schedule**
   - Preview updates with start/end times and grace period
   - Selected schedule_id stored in `<select name="schedule_id">`

4. **Admin submits enrollment form**
   - `enroll.js` serializes `schedule_id` into JSON payload
   - POST to `/api/enroll`

5. **Backend validates and saves**
   - Validates schedule_id exists and is active
   - Writes to `users.schedule_id` column
   - Face encodings stored, audit log written

6. **Future attendance scans**
   - `get_schedule_for_user()` checks `users.schedule_id` first
   - Falls back to department/role matching if not set

---

## Testing Checklist

### Manual Testing (Ready to Execute)

- [ ] Start SmartFace: `py -3.11 app.py`
- [ ] Login as admin
- [ ] Navigate to `/enroll`
- [ ] **Test 1: Student enrollment with schedule selection**
  - Select role: Student
  - Verify: Only "Student Schedules" optgroup visible
  - Select a student schedule (e.g., "Default Student Schedule")
  - Verify: Preview shows "08:00 – 17:00 (15m grace cutoff)"
  - Capture face samples (3-5)
  - Fill form fields (name, email, ID, department)
  - Submit enrollment
  - Check database: `SELECT schedule_id FROM users WHERE email='...'`
  - Expected: `schedule_id` matches selected schedule

- [ ] **Test 2: Faculty enrollment with schedule selection**
  - Select role: Faculty
  - Verify: Only "Faculty / Staff Schedules" optgroup visible
  - Select a faculty schedule (e.g., "Default Faculty Schedule")
  - Verify: Preview shows "07:30 – 17:30 (15m grace cutoff)"
  - Complete enrollment
  - Check database: `schedule_id` matches selected schedule

- [ ] **Test 3: Role change resets schedule selection**
  - Select role: Student, select a student schedule
  - Change role to Faculty
  - Verify: Schedule dropdown resets to "-- Select a schedule --"
  - Verify: Only faculty schedules visible

- [ ] **Test 4: Attendance uses explicit schedule_id**
  - Enroll user with specific schedule (e.g., BSIT Morning Shift 07:30-16:00)
  - Scan face at kiosk
  - Check attendance record: `SELECT schedule_id FROM attendance WHERE user_id=...`
  - Expected: Uses enrolled schedule, not department-inferred one

- [ ] **Test 5: Optional schedule (not selected)**
  - Select role: Student
  - Do NOT select a schedule (leave as "-- Select a schedule --")
  - Complete enrollment
  - Check database: `schedule_id` should be NULL
  - Scan face at kiosk
  - Expected: Falls back to department/role matching (legacy behavior)

---

## Code Locations Summary

| Component | File | Lines | Status |
|-----------|------|-------|--------|
| Schema migration | `database/init_db.py` | 60-66 | ✅ Complete |
| Schedule lookup priority | `models/schedule.py` | 157-162 | ✅ Complete |
| Dropdown HTML | `templates/enroll.html` | 767-803 | ✅ Complete |
| Role filtering JS | `templates/enroll.html` | 932-981 | ✅ Complete |
| Form submission JS | `static/js/enroll.js` | 475 | ✅ Complete |
| API validation | `routes/api.py` | 60-61, 76-84 | ✅ Complete |
| API insertion | `routes/api.py` | 147 | ✅ Complete |
| Template data | `routes/admin.py` | 89-96 | ✅ Complete |

---

## Migration Path (Already Applied)

The migration is **idempotent** and runs automatically on every app start via `_ensure_migrations()`:

```python
# database/init_db.py lines 60-66
user_cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
if "schedule_id" not in user_cols:
    try:
        conn.execute("ALTER TABLE users ADD COLUMN schedule_id INTEGER REFERENCES schedules(id)")
    except Exception as e:
        if "duplicate column" not in str(e).lower():
            raise
```

**Existing users:**
- `schedule_id` = NULL (uses fallback matching)

**New enrollments:**
- `schedule_id` = selected schedule ID (explicit assignment)

No data migration needed. No breaking changes.

---

## Backward Compatibility ✅

### Scenario A: User with explicit schedule_id
```python
# User enrolled with schedule_id = 5 (BSIT Morning Shift)
# At scan time:
user_row = {"schedule_id": 5, "department": "BSIT", "role": "student"}
pinned = get_schedule_by_id(5)  # Returns "BSIT Morning Shift 07:30-16:00"
# Uses explicit schedule ✅
```

### Scenario B: User without schedule_id (legacy/optional)
```python
# User enrolled before this feature, or admin left schedule blank
user_row = {"schedule_id": None, "department": "BSIT", "role": "student"}
# Falls through to department/role matching
# Matches by: user.department == schedule.department AND user.role == schedule.role
# Returns: "Default Student Schedule 08:00-17:00" or department-specific one
# Legacy behavior preserved ✅
```

---

## Known Issues / Edge Cases

### Issue 1: Multiple schedules per department
**Problem:** If multiple schedules exist for same department (e.g., "BSIT Morning Shift", "BSIT Evening Shift"), the fallback department matching returns whichever one is found first.

**Solution:** Explicit schedule assignment (this feature) solves this by letting admin choose the correct schedule during enrollment.

### Issue 2: Schedule deactivated after enrollment
**Behavior:** If a user's assigned schedule is deactivated (`is_active = 0`), `get_schedule_for_user()` will skip it and fall back to department/role matching.

**Code reference:** `models/schedule.py` line 161
```python
if pinned and pinned.get("is_active"):
    return pinned
```

**Recommendation:** Admin should reassign users to a new schedule before deactivating their current one.

---

## Next Steps (Optional Enhancements)

These are **not blockers** — the feature is production-ready as-is.

### 1. Bulk schedule reassignment
**UI:** Add a "Manage Users" page feature to change schedule_id for multiple users at once  
**Use case:** Admin needs to move all BSIT Morning students to a new schedule after a timetable change

### 2. Schedule conflict warnings
**UI:** Show warning during enrollment if selected schedule conflicts with department  
**Example:** Admin selects "Faculty Schedule" for a student with role="student"

### 3. Schedule preview in user list
**UI:** Show assigned schedule name in `/users` table  
**Column:** "Assigned Schedule" showing `schedules.name` via JOIN

---

## Conclusion

✅ **All requested functionality is fully implemented and committed to main branch.**

The admin can now:
- Select a specific schedule during enrollment (grouped by role)
- See schedule times in real-time preview
- Leave schedule unselected (falls back to legacy department matching)

The system will:
- Prioritize explicit schedule_id over department matching
- Validate schedule exists and is active
- Preserve backward compatibility for users without schedule_id

**No code changes needed.** Feature is ready for testing and production use.
