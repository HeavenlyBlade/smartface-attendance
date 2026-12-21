r"""
config.py — SmartFace configuration

All settings are read from environment variables (loaded from .env via
python-dotenv).  Hard-coded defaults are provided so the app starts in
development without a .env file.

SQLite DB is stored in %APPDATA%\SmartFace\smartface.db (managed by models/db.py).
"""

import os
import sys
from dotenv import load_dotenv

# Load .env from the project root (or next to executable when frozen)
if getattr(sys, 'frozen', False):
    _exe_dir = os.path.dirname(sys.executable)
    for _p in [os.path.join(_exe_dir, ".env"), os.path.join(getattr(sys, '_MEIPASS', _exe_dir), ".env")]:
        if os.path.exists(_p):
            load_dotenv(_p)
            break
load_dotenv()

# ---------------------------------------------------------------------------
# Face-matching & Liveness
# ---------------------------------------------------------------------------

TOLERANCE: float = float(os.getenv("TOLERANCE", 0.42))
REQUIRE_LIVENESS: bool = os.getenv("REQUIRE_LIVENESS", "0").lower() in ("1", "true", "yes")

# InsightFace configuration
USE_INSIGHTFACE: bool = os.getenv("USE_INSIGHTFACE", "1").lower() in ("1", "true", "yes")
INSIGHTFACE_THRESHOLD: float = float(os.getenv("INSIGHTFACE_THRESHOLD", "0.35"))

# ---------------------------------------------------------------------------
# Attendance rules
# ---------------------------------------------------------------------------

LATE_TIME: str = os.getenv("LATE_TIME", "08:00:00")

# ---------------------------------------------------------------------------
# Flask / session
# ---------------------------------------------------------------------------

SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production")

_debug_mode = os.getenv("FLASK_DEBUG", "0") in ("1", "true", "True")
_test_mode = os.getenv("TESTING", "0") in ("1", "true", "True")
DEBUG: bool = _debug_mode

if SECRET_KEY == "change-me-in-production" and not _debug_mode and not _test_mode:
    if getattr(sys, 'frozen', False):
        SECRET_KEY = "smartface-desktop-production-key-sacli-2026"
    else:
        raise RuntimeError(
            "SECRET_KEY is set to the insecure default 'change-me-in-production'. "
            "Set a strong SECRET_KEY environment variable before running in production. "
            "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
        )

# ---------------------------------------------------------------------------
# File storage
# ---------------------------------------------------------------------------

_raw_upload_dir: str = os.getenv("UPLOAD_DIR", "uploads/face_samples")
if getattr(sys, "frozen", False) and not os.path.isabs(_raw_upload_dir):
    _portable_uploads = os.path.join(os.path.dirname(sys.executable), _raw_upload_dir)
    try:
        os.makedirs(_portable_uploads, exist_ok=True)
        UPLOAD_DIR: str = _portable_uploads
    except Exception:
        UPLOAD_DIR = os.path.join(
            os.environ.get("APPDATA", os.path.expanduser("~")),
            "SmartFace",
            _raw_upload_dir,
        )
        os.makedirs(UPLOAD_DIR, exist_ok=True)
else:
    UPLOAD_DIR: str = _raw_upload_dir

# ---------------------------------------------------------------------------
# Camera / image quality
# ---------------------------------------------------------------------------

BRIGHTNESS_THRESHOLD: int = int(os.getenv("BRIGHTNESS_THRESHOLD", 50))

# OpenCV preprocessing and quality checks
USE_OPENCV_PREFILTER: bool = os.getenv("USE_OPENCV_PREFILTER", "1").lower() in ("1", "true", "yes")
MIN_BRIGHTNESS: int = int(os.getenv("MIN_BRIGHTNESS", 40))
MAX_BRIGHTNESS: int = int(os.getenv("MAX_BRIGHTNESS", 220))
MIN_BLUR_THRESHOLD: int = int(os.getenv("MIN_BLUR_THRESHOLD", 100))
MIN_FACE_SIZE_PCT: float = float(os.getenv("MIN_FACE_SIZE_PCT", 10.0))
MAX_FACE_SIZE_PCT: float = float(os.getenv("MAX_FACE_SIZE_PCT", 70.0))

# ---------------------------------------------------------------------------
# Flask-Caching configuration
# ---------------------------------------------------------------------------

CACHE_TYPE: str = os.getenv("CACHE_TYPE", "SimpleCache")
CACHE_DEFAULT_TIMEOUT: int = int(os.getenv("CACHE_DEFAULT_TIMEOUT", 300))

# ---------------------------------------------------------------------------
# Flask-SocketIO configuration
# ---------------------------------------------------------------------------

SOCKETIO_CORS_ORIGINS: str = os.getenv("SOCKETIO_CORS_ORIGINS", "*")

# ---------------------------------------------------------------------------
# Flask-Limiter configuration
# ---------------------------------------------------------------------------

RATELIMIT_STORAGE_URI: str = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
RATELIMIT_DEFAULTS: list = [
    os.getenv("RATELIMIT_DEFAULT_DAY", "200 per day"),
    os.getenv("RATELIMIT_DEFAULT_HOUR", "50 per hour"),
]
