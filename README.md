# SmartFace — Face Recognition Attendance System
**St. Anne College Lucena, Inc. (SACLI) | Capstone Project**

SmartFace is a real-time face recognition attendance system built with Flask and dlib.
A webcam kiosk identifies enrolled users and automatically logs their time-in/time-out
against their assigned class schedule.

---

## Quick Start (Local — Recommended)

### Step 1 — Install Python 3.11
Download from https://www.python.org/downloads/release/python-3119/

> **Must be 3.11.x** — dlib pre-compiled wheels only exist for Python 3.11.
> Do NOT use 3.12 or 3.13.

During installation, check **"Add Python to PATH"**.

### Step 2 — Install dependencies

Open a terminal in the SmartFace folder:

```
py -3.11 -m pip install dlib-bin==20.0.1
py -3.11 -m pip install face_recognition==1.3.0 --no-deps
py -3.11 -m pip install face-recognition-models
py -3.11 -m pip install -r requirements-local.txt
```

> If `dlib-bin` fails, see the **Troubleshooting** section below.

### Step 3 — Download the shape predictor model

This is a ~95MB file needed for liveness detection (blink check).
Only needs to be downloaded once.

```
py -3.11 -c "
import urllib.request, bz2, os, pathlib
pathlib.Path('models').mkdir(exist_ok=True)
url = 'http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2'
out = 'models/shape_predictor_68_face_landmarks.dat'
print('Downloading (~95MB)...')
urllib.request.urlretrieve(url, out + '.bz2')
with bz2.open(out + '.bz2') as i, open(out, 'wb') as o: o.write(i.read())
os.remove(out + '.bz2')
print('Done:', os.path.getsize(out), 'bytes')
"
```

### Step 4 — Run the app

```
py -3.11 app.py
```

Open your browser at **http://127.0.0.1:5000**

The database is created automatically on first run at:
`C:\Users\<YourName>\AppData\Roaming\SmartFace\smartface.db`

---

## Default Login Credentials

| Email | Password | Role |
|---|---|---|
| `admin@sacli.edu.ph` | `Admin123` | Admin |
| `test.faculty@sacli.edu.ph` | `Admin123` | Faculty |

> Students are enrolled through the web UI — there are no pre-seeded students.

---

## Running as an .exe (No Python Required)

A pre-built `.exe` is available in `dist\SmartFace\`.

1. Double-click `dist\SmartFace\SmartFace.exe`
2. The browser opens automatically at `http://localhost:5000`
3. No console window appears — the server runs in the background
4. To stop it: **Task Manager → SmartFace.exe → End Task**

If the app fails to start, check the log at:
`C:\Users\<YourName>\AppData\Roaming\SmartFace\smartface.log`

To rebuild the `.exe` after code changes:
```
py -3.11 -m pip install pyinstaller
py -3.11 -m PyInstaller smartface.spec
```

---

## Role Overview

| Role | Home Page | Access |
|---|---|---|
| Admin | `/dashboard` | Everything — enroll users, manage schedules, view audit log |
| Faculty | `/dashboard` | Kiosk, dashboard, reports, lateness page |
| Student | `/my-attendance` | Own attendance records only |

---

## Key Pages

| Page | URL | Who |
|---|---|---|
| Dashboard | `/dashboard` | Admin, Faculty |
| Kiosk | `/kiosk` | Admin, Faculty |
| Enroll | `/enroll` | Admin only |
| Users | `/users` | Admin only |
| Schedules | `/schedules` | Admin, Faculty |
| Lateness | `/lateness` | Admin, Faculty |
| Reports | `/reports` | Admin, Faculty |
| Audit Log | `/audit` | Admin only |
| My Attendance | `/my-attendance` | Students only |

---

## Configuration (`.env`)

The `.env` file in the project root controls runtime settings.
**Never edit it with Notepad** — it adds a BOM that breaks python-dotenv.
Use VS Code or Notepad++ (UTF-8 without BOM).

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | *(set)* | Flask session signing key — do not change |
| `TOLERANCE` | `0.45` | Face match threshold (lower = stricter). Range: 0.3–0.6 |
| `LATE_TIME` | `08:00:00` | Fallback late cutoff (used only when no schedule is assigned) |
| `BRIGHTNESS_THRESHOLD` | `50` | Kiosk low-light warning threshold (0–255) |
| `UPLOAD_DIR` | `uploads/face_samples` | Where enrollment JPEG samples are stored |

---

## How It Works

```
Browser (kiosk page, every 600ms)
  POST /api/recognize  { image: base64 JPEG }
    face_service.py
      HOG face detection → 128-dim dlib encoding → cache comparison
      EAR blink detection (liveness) → must blink before first match
    attendance_service.py
      Schedule lookup (user's assigned schedule)
      present / late determination
      INSERT attendance row (ON CONFLICT → update time_out)
```

**Enrollment flow:**
1. Admin opens Enroll → Step 1: webcam, capture 3–5 face samples (blur check on each)
2. Step 2: fill in name, email, ID number, program, role, assign schedule
3. Server runs quality checks (CLAHE + unsharp mask + HOG/CNN fallback) → stores 128-dim encodings in DB

---

## Database

SQLite — stored in `%APPDATA%\SmartFace\smartface.db` (created automatically).

| Table | Purpose |
|---|---|
| `users` | Login accounts + enrolled students |
| `face_encodings` | 128-dim dlib face encodings (BLOB) |
| `schedules` | Class/shift schedules with start time, days, grace period |
| `attendance` | Daily time-in/time-out records with status and late minutes |
| `audit_logs` | Admin action trail |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `dlib-bin` install fails | Try `py -3.11 -m pip install dlib-bin==19.24.4` (older wheel) or install Visual C++ Build Tools and run `pip install dlib` |
| Camera not starting | Allow camera permission in browser. For LAN access, HTTPS is required |
| Face not recognized | Re-enroll with better lighting. Ensure the person blinks in front of the camera |
| "Waiting for face..." on kiosk | Check camera permission. Restart the server and hard-refresh (`Ctrl+Shift+R`) |
| Shape predictor missing | Re-run Step 3 of setup (download script above) |
| App won't start (exe) | Check `%APPDATA%\SmartFace\smartface.log` for the error |
| `.env` not loading | Resave it as UTF-8 **without BOM** in VS Code |
| DB locked error | Only one instance of SmartFace can run at a time — check Task Manager |

---

## Project Structure

```
SmartFace/
├── app.py                  Flask app factory
├── launcher.py             Silent .exe launcher (Waitress + browser open)
├── serve.py                Waitress server (for direct py run)
├── config.py               .env loader
├── smartface.spec          PyInstaller build spec
├── requirements.txt        Cloud/minimal deps
├── requirements-local.txt  Full local deps (includes dlib)
├── .env                    Runtime secrets (not in git)
│
├── models/
│   ├── db.py               SQLite connection (threading.local)
│   ├── user.py             User CRUD
│   ├── attendance.py       Attendance queries
│   ├── schedule.py         Schedule CRUD + evaluation logic
│   └── audit.py            Audit log queries
│
├── routes/
│   ├── auth.py             Login, logout, role_required
│   ├── admin.py            Enroll, users, schedules, audit
│   ├── attendance.py       Dashboard, kiosk, reports, lateness, PDF/CSV
│   └── api.py              JSON endpoints (recognize, enroll, live-feed)
│
├── services/
│   ├── face_service.py     Recognition pipeline + EAR liveness
│   └── attendance_service.py  Debounce, status, schedule lookup
│
├── database/
│   ├── schema.sql          SQLite table definitions
│   ├── seed.py             Seeds admin + test_faculty on first run
│   └── init_db.py          Auto-init + migration runner
│
├── templates/              Jinja2 HTML templates
├── static/                 CSS, JS, audio, images
│   ├── js/camera.js        Kiosk capture loop + bounding box
│   ├── js/enroll.js        Enrollment webcam + blur check
│   └── models/             face-api.js model weights (unused — removed)
│
└── models/
    └── shape_predictor_68_face_landmarks.dat  (~95MB, liveness)
```

---

*Python 3.11 · Flask · dlib · face_recognition · OpenCV · SQLite · Waitress*
*SACLI Capstone Project — St. Anne College Lucena, Inc.*
