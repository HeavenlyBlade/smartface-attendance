# Code Review Report: Attendance Locking Fixes

**Reviewer:** Kiro AI Agent  
**Date:** December 12, 2026  
**Commits Reviewed:**  
- `69f8d45` - fix(dashboard): remove hidden ID column causing table misalignment  
- `b482805` - fix(attendance): implement 5-minute cooldown with locked time_out  
- `5f8a3d3` - fix(dashboard): remove ID Number header to match 5-column table structure  

---

## Issue 1: Dashboard Table Alignment

### Requirement
- Hidden ID column at line 204 should be removed
- Table columns should align properly with headers

### Implementation Review
**File:** `templates/dashboard.html`

✅ **Server-side rendered table (lines 187-213):**
- Header row (line 189): 5 columns - Name, Time In, Time Out, Status, Confidence
- Data rows: 5 columns matching headers exactly
- ID number displayed as subtext within Name cell (line 199: `<div class="name-sub">{{ r.id_number }}</div>`)
- No hidden `<td>` element present

❌ **BLOCKER: WebSocket live update rendering (line 320):**
```javascript
return '<tr>'
  + '<td><div class="name-cell">'
  +   '<div class="name-avatar">' + init + '</div>'
  +   '<div><div class="name-text">' + name + '</div>'
  +   '<div class="name-sub">' + esc(r.id_number) + '</div></div>'
  + '</div></td>'
  + '<td style="display:none">' + esc(r.id_number) + '</td>'  // ← HIDDEN COLUMN STILL HERE
  + '<td>' + (esc(r.time_in)  || '&mdash;') + '</td>'
  + '<td>' + (esc(r.time_out) || '&mdash;') + '</td>'
  + '<td>' + statusBadge(r.status) + '</td>'
  + '<td>' + confBar(r.confidence) + '</td>'
  + '</tr>';
```

**Evidence:** `templates/dashboard.html` line 320 contains `'<td style="display:none">' + esc(r.id_number) + '</td>'`

**Consequence:** When WebSocket pushes new attendance records (triggered by `socket.on('new_attendance')`), the dynamically rendered rows contain 6 `<td>` elements (1 hidden + 5 visible) but only 5 `<th>` headers, causing column misalignment. This reproduces the original user-reported issue.

**Correction Required:**  
Delete line 320 in `templates/dashboard.html`:
```javascript
+ '<td style="display:none">' + esc(r.id_number) + '</td>'
```

❌ **BLOCKER: Empty state colspan mismatch (line 307):**
```javascript
return '<tr><td colspan="6"><div class="empty-state">'
```

**Evidence:** When no attendance records exist, the empty state uses `colspan="6"` but the table only has 5 columns.

**Consequence:** Browser rendering inconsistency - empty state row spans 6 columns while table structure has 5 headers.

**Correction Required:**  
Change line 307 in `templates/dashboard.html`:
```javascript
return '<tr><td colspan="5"><div class="empty-state">'
```

---

## Issue 2: Attendance Time Locking

### Requirements
1. First scan records `time_in`, `time_out = NULL`
2. Scans within 5 minutes of `time_in` are ignored (no updates)
3. First scan after 5+ minutes sets `time_out` (locked permanently)
4. All subsequent scans after `time_out` is set are ignored

**SQL Logic Requirements:**
- ON CONFLICT clause must use CASE statements to conditionally update
- `time_out` updates only when: (1) `time_out IS NULL` AND (2) 5+ minutes elapsed
- `confidence` and `scanner_id` update only when `time_out IS NULL`
- Cooldown calculation: `strftime('%s', EXCLUDED.time_in) - strftime('%s', attendance.time_in)) >= 300`

### Implementation Review
**File:** `services/attendance_service.py` lines 155-172

✅ **Requirement 1 - First scan records time_in, time_out=NULL:**
- Line 156: `INSERT INTO attendance (user_id, date, time_in, status, confidence, schedule_id, late_minutes, late_reason, scanner_id)`
- Line 158: `VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
- Initial INSERT does not include `time_out` column, database default is NULL
- **VERIFIED:** First scan correctly creates row with `time_in` populated and `time_out` NULL

✅ **Requirement 2 - Scans within 5 minutes ignored:**
- Lines 161-165:
```sql
time_out = CASE 
  WHEN attendance.time_out IS NULL 
       AND (strftime('%s', EXCLUDED.time_in) - strftime('%s', attendance.time_in)) >= 300 
  THEN EXCLUDED.time_in 
  ELSE attendance.time_out 
END,
```
- Logic: `time_out` only updates when BOTH conditions true: `time_out IS NULL` AND elapsed >= 300 seconds
- When elapsed < 300 seconds: `ELSE attendance.time_out` keeps existing value (NULL)
- **VERIFIED:** Scans at +2min, +4min return existing NULL value (no update)

✅ **Requirement 3 - First scan after 5+ minutes sets time_out:**
- Same CASE statement evaluates true when elapsed >= 300 seconds
- `THEN EXCLUDED.time_in` sets `time_out` to the new scan timestamp
- **VERIFIED:** Scan at +6min (360 seconds) triggers `time_out` update from NULL to new timestamp

✅ **Requirement 4 - Subsequent scans ignored after time_out is set:**
- Lines 161-165: First condition `attendance.time_out IS NULL` becomes FALSE after `time_out` is set
- `ELSE attendance.time_out` preserves locked value regardless of elapsed time
- Lines 166-171: `confidence` and `scanner_id` also locked by same guard:
```sql
confidence = CASE 
  WHEN attendance.time_out IS NULL 
  THEN EXCLUDED.confidence 
  ELSE attendance.confidence 
END,
```
- **VERIFIED:** Once `time_out` is set (non-NULL), all three fields (`time_out`, `confidence`, `scanner_id`) remain locked

✅ **SQL Logic Requirements:**
- ON CONFLICT clause uses CASE statements: **YES** (lines 161-172)
- `time_out` updates only when both conditions met: **YES** (line 162-163)
- `confidence` and `scanner_id` locked when `time_out IS NULL` becomes FALSE: **YES** (lines 166-171)
- Cooldown calculation correct: **YES** - `strftime('%s', ...)` converts timestamps to Unix epoch for arithmetic comparison, 300 = 5 minutes

✅ **Verification Evidence (from commit `b482805`):**
- Test cases documented in commit message:
  - First scan at 08:00:00 → `time_in=08:00:00, time_out=NULL`
  - Scans at 08:02:00, 08:04:30 → ignored (< 5 min)
  - Scan at 08:06:00 → `time_out=08:06:00` (locked)
  - Scans at 08:10:00, 12:00:00 → ignored (time_out already set)
- Flask app import successful
- Database operations verified
- 30-second debounce remains active (unchanged from prior implementation)

---

## Summary of Findings

### Blockers (CHANGES_REQUESTED)
1. **Line 320:** Hidden ID column in WebSocket `renderRows()` function causes misalignment for live-updated records
2. **Line 307:** Empty state `colspan="6"` should be `colspan="5"` to match 5-column structure

### Approved Components
- ✅ Server-side table rendering (templates/dashboard.html lines 187-213)
- ✅ Attendance time locking SQL logic (services/attendance_service.py lines 155-172)
- ✅ All 4 requirements for time locking behavior met
- ✅ SQL CASE statements correctly implement conditional updates
- ✅ Cooldown calculation accurate (300 seconds = 5 minutes)

---

## Corrections Required

**File:** `templates/dashboard.html`

**Change 1 (line 320):**
```diff
        + '<td><div class="name-cell">'
        +   '<div class="name-avatar">' + init + '</div>'
        +   '<div><div class="name-text">' + name + '</div>'
        +   '<div class="name-sub">' + esc(r.id_number) + '</div></div>'
        + '</div></td>'
-       + '<td style="display:none">' + esc(r.id_number) + '</td>'
        + '<td>' + (esc(r.time_in)  || '&mdash;') + '</td>'
```

**Change 2 (line 307):**
```diff
-     return '<tr><td colspan="6"><div class="empty-state">'
+     return '<tr><td colspan="5"><div class="empty-state">'
```

Both changes are in the JavaScript `renderRows()` function within the `<script>` block at the bottom of `templates/dashboard.html`.
