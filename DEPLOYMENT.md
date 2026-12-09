# SmartFace — Setup & Deployment Guide

Two ways to run SmartFace:
- **Option A — Run from source** (requires Python 3.11, full setup below)
- **Option B — Run the .exe** (no Python needed, just double-click)

---

## Option A — Run from Source

### Requirements

| Requirement | Version | Notes |
|---|---|---|
| Windows | 10 or 11 | Tested on Windows 10/11 64-bit |
| Python | **3.11.x only** | 3.12+ breaks dlib. Download: https://python.org/downloads/release/python-3119/ |
| Git | any | Optional — only needed to clone from GitHub |
| Webcam | any | Built-in or USB |

---

### Step 1 — Get the project files

**From GitHub:**
```
git clone https://github.com/HeavenlyBlade/smartface-attendance.git
cd smartface-attendance
```

**Or copy the SmartFace folder directly** to the target machine.

---

### Step 2 — Install dlib and face_recognition

Open a terminal inside the SmartFace folder and run these **in order**:

```
py -3.11 -m pip install dlib-bin==20.0.1
py -3.11 -m pip install face_recognition==1.3.0 --no-deps
py -3.11 -m pip install face-recognition-models
```

Then install the rest of the dependencies:

```
py -3.11 -m pip install -r requirements-local.txt
```

> If `dlib-bin==20.0.1` fails, try `dlib-bin==19.24.4`.
> If that also fails, see the **dlib from source** section at the bottom.

---

### Step 3 — Download the shape predictor

This ~95MB file is required for liveness detection (blink check).
Run this once — it downloads and extracts automatically:

```
py -3.11 -c "
import urllib.request, bz2, os, pathlib
pathlib.Path('models').mkdir(exist_ok=True)
url = 'http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2'
out = 'models/shape_predictor_68_face_landmarks.dat'
print('Downloading shape predictor (~95MB)...')
urllib.request.urlretrieve(url, out + '.bz2')
with bz2.open(out + '.bz2') as i, open(out, 'wb') as o:
    o.write(i.read())
os.remove(out + '.bz2')
print('Done. Size:', os.path.getsize(out), 'bytes')
"
```

Expected output: `Done. Size: 99693937 bytes`

---

### Step 4 — Check the .env file

The `.env` file should already be configured. Open it in VS Code to verify:

```
SECRET_KEY=<a long random string — do not change>
TOLERANCE=0.45
LATE_TIME=08:00:00
BRIGHTNESS_THRESHOLD=50
UPLOAD_DIR=uploads/face_samples
```

> If the file is missing, copy `.env.example` to `.env` and generate a secret key:
> ```
> py -3.11 -c "import secrets; print(secrets.token_hex(32))"
> ```
> Paste the result as `SECRET_KEY`.

> **Important:** Never edit `.env` with Windows Notepad — it adds a hidden BOM character
> that breaks the app. Use VS Code or Notepad++ (save as UTF-8 without BOM).

---

### Step 5 — Run the app

```
py -3.11 app.py
```

Open: **http://127.0.0.1:5000**

The SQLite database is created automatically on first run at:
`C:\Users\<YourName>\AppData\Roaming\SmartFace\smartface.db`

Two accounts are seeded automatically:

| Email | Password | Role |
|---|---|---|
| `admin@sacli.edu.ph` | `Admin123` | Admin |
| `test.faculty@sacli.edu.ph` | `Admin123` | Faculty |

---

## Option B — Run the .exe (No Python Required)

The `dist\SmartFace\` folder contains a self-contained build.

### To run:
1. Copy the entire `dist\SmartFace\` folder to the target machine
   (both `SmartFace.exe` and `_internal\` must stay together)
2. Double-click **SmartFace.exe**
3. The browser opens automatically at `http://localhost:5000`
4. No console window — server runs silently in background

### To stop:
Open **Task Manager** → find **SmartFace.exe** → **End Task**

### If it fails to start:
Check the log file at:
`C:\Users\<YourName>\AppData\Roaming\SmartFace\smartface.log`

### To rebuild the .exe after code changes:
```
py -3.11 -m pip install pyinstaller
py -3.11 -m PyInstaller smartface.spec
```
Output is in `dist\SmartFace\`.

---

## First-Time Use Checklist

After the app starts, do this in order:

- [ ] Log in as `admin@sacli.edu.ph` / `Admin123`
- [ ] Go to **Manage → Schedules** and create at least one schedule
      (e.g. "BSIT Morning" — Student, BSIT, Mon-Fri, 07:00–12:00, 15 min grace)
- [ ] Go to **Enroll** and enroll the first student:
      - Step 1: Capture 3–5 face samples (watch the Sharpness indicator — stay at "Good")
      - Step 2: Fill in name, ID, program, assign a schedule
- [ ] Open the **Kiosk** page and stand in front of the camera
      - Wait for models to load (~2s on first open)
      - Blink once — the system requires a blink before the first match is accepted
      - Green box + name = recognized
- [ ] Check **Dashboard** to confirm the attendance row was recorded

---

## LAN Access (Kiosk on a Separate Device)

`getUserMedia` (webcam) requires either `localhost` or HTTPS.
To access the kiosk from another device on the same network:

1. Install pyopenssl: `py -3.11 -m pip install pyopenssl`
2. In `app.py`, find the bottom `app.run(...)` line and change to:
   ```python
   app.run(host='0.0.0.0', port=5000, ssl_context='adhoc', debug=False, use_reloader=False)
   ```
3. Access from another device: `https://192.168.x.x:5000`
   (accept the self-signed certificate warning in the browser)

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `dlib-bin` install fails | Try `pip install dlib-bin==19.24.4` or see **dlib from source** below |
| `No module named face_recognition` | Run `pip install face_recognition==1.3.0 --no-deps` and `pip install face-recognition-models` |
| Shape predictor not found | Re-run Step 3 (download script) |
| Camera permission denied | Click the camera icon in the browser address bar and allow access |
| Face not recognized | Re-enroll with better lighting. Make sure to blink in front of the camera |
| "Waiting for face..." on kiosk | Hard-refresh the page (`Ctrl+Shift+R`). Check camera permission |
| App crashes on start | Check `%APPDATA%\SmartFace\smartface.log` |
| `.env` variables not loading | Resave `.env` as **UTF-8 without BOM** in VS Code |
| DB locked / already in use | Only one instance of SmartFace can run — check Task Manager for existing process |
| Kiosk bounding box on wrong side | Expected — the video is mirrored (like a mirror), box follows correctly |
| Enrollment "blurry" error | Improve lighting, hold still, watch the Sharpness indicator on the capture page |

---

## dlib from Source (Last Resort)

If no pre-compiled wheel works:

1. Download **Visual C++ Build Tools** from:
   https://visualstudio.microsoft.com/visual-cpp-build-tools/
   Install with **"C++ build tools"** workload selected.

2. Install cmake:
   ```
   py -3.11 -m pip install cmake
   ```

3. Build dlib from source:
   ```
   py -3.11 -m pip install dlib
   py -3.11 -m pip install face_recognition==1.3.0 --no-deps
   py -3.11 -m pip install face-recognition-models
   ```

---

## Re-seeding the Database

To wipe all data and start fresh:

```
py -3.11 -c "
import sys, os; sys.path.insert(0,'.')
import dotenv; dotenv.load_dotenv()
from models.db import execute_query, get_connection
execute_query('DELETE FROM face_encodings', commit=True)
execute_query('DELETE FROM attendance', commit=True)
execute_query('DELETE FROM audit_logs', commit=True)
execute_query('DELETE FROM users', commit=True)
execute_query('DELETE FROM schedules', commit=True)
execute_query('DELETE FROM sqlite_sequence', commit=True)
print('Database cleared.')
"
py -3.11 database/seed.py
```

---

*SmartFace — SACLI Capstone Project | Python 3.11 · Flask · dlib · SQLite*
