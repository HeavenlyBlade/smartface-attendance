"""
routes/api.py — JSON API Blueprint for SmartFace

Endpoints
---------
POST /api/enroll        — Enroll a new user with face samples (admin only)
GET  /api/live-feed     — Today's attendance records for dashboard polling
POST /api/recognize     — Frame recognition pipeline
GET  /api/model-status  — Check if InsightFace model is downloaded
"""

import base64
import logging
import os
import secrets

from flask import Blueprint, jsonify, request, session, current_app
from werkzeug.security import generate_password_hash

import time

import config
from models.audit import ACTION_ENROLL, write_audit
from models.db import execute_query, get_connection
from routes.auth import role_required
from services import attendance_service, face_service
from services.face_service import (
    encode_samples,
    reload_known_faces,
    serialize_encoding,
)

logger = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__)


# ---------------------------------------------------------------------------
# GET /api/model-status
# ---------------------------------------------------------------------------

@api_bp.route("/model-status", methods=["GET"])
@role_required("admin")
def model_status():
    """
    Check if InsightFace model is downloaded.
    Returns {"downloaded": true/false}
    """
    import os
    from pathlib import Path
    
    # Check for InsightFace buffalo_l model
    home = Path.home()
    model_path = home / ".insightface" / "models" / "buffalo_l"
    
    if model_path.exists() and any(model_path.iterdir()):
        return jsonify({"downloaded": True}), 200
    else:
        return jsonify({"downloaded": False}), 200


# ---------------------------------------------------------------------------
# POST /api/enroll
# ---------------------------------------------------------------------------

@api_bp.route("/enroll", methods=["POST"])
@role_required("admin")
def enroll():
    """
    Enroll a new user with 3–5 face samples.
    Rate limited to 10 enrollments per hour to prevent abuse.
    """
    data = request.get_json(silent=True) or {}

    # 1. Validate consent (RA 10173)
    if int(data.get("consent_given", 0)) != 1:
        return jsonify({"error": "Consent under RA 10173 is required before enrollment."}), 400

    # 2. Extract and basic-validate required fields
    full_name  = str(data.get("full_name",  "")).strip()
    email      = str(data.get("email",      "")).strip()
    id_number  = str(data.get("id_number",  "")).strip()
    department = str(data.get("department", "")).strip()
    role       = str(data.get("role",       "")).strip().lower()
    samples_b64: list = data.get("samples", [])
    
    # Support both schedule_id (legacy) and schedule_ids (new multi-select)
    schedule_id_raw = data.get("schedule_id")
    schedule_ids_raw = data.get("schedule_ids", [])
    
    # Normalize to list
    schedule_ids = []
    if schedule_id_raw is not None:
        schedule_ids.append(int(schedule_id_raw))
    if isinstance(schedule_ids_raw, list):
        schedule_ids.extend([int(sid) for sid in schedule_ids_raw if sid])
    
    # Deduplicate
    schedule_ids = list(set(schedule_ids))

    missing = [f for f, v in [
        ("full_name", full_name), ("email", email), ("id_number", id_number),
        ("department", department), ("role", role),
    ] if not v]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    if role not in {"admin", "faculty", "student"}:
        return jsonify({"error": f"Invalid role '{role}'. Must be admin, faculty, or student."}), 400

    if not isinstance(samples_b64, list) or not (3 <= len(samples_b64) <= 5):
        return jsonify({"error": "Between 3 and 5 face samples are required."}), 400

    # Validate all schedule_ids if provided
    if schedule_ids:
        placeholders = ','.join(['?'] * len(schedule_ids))
        valid_scheds = execute_query(
            f"SELECT id FROM schedules WHERE id IN ({placeholders}) AND is_active = 1",
            params=tuple(schedule_ids),
            fetchall=True,
        )
        valid_ids = {row['id'] for row in valid_scheds}
        invalid_ids = set(schedule_ids) - valid_ids
        if invalid_ids:
            return jsonify({"error": f"Schedule ID(s) {', '.join(map(str, invalid_ids))} do not exist or are inactive."}), 400

    # 3. Decode base64 samples → raw JPEG bytes
    raw_samples: list = []
    for idx, b64_str in enumerate(samples_b64, start=1):
        try:
            if isinstance(b64_str, str) and b64_str.startswith("data:"):
                b64_str = b64_str.split(",", 1)[1]
            raw = base64.b64decode(b64_str)
        except Exception:
            return jsonify({"error": f"Sample {idx}: invalid base64 encoding."}), 400
        if len(raw) > 5 * 1024 * 1024:
            return jsonify({"error": f"Sample {idx}: image exceeds the 5 MB size limit."}), 400
        raw_samples.append(raw)

    # 4. Detect faces in every sample
    try:
        encodings = encode_samples(raw_samples)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except RuntimeError as exc:
        logger.error("enroll: face_recognition unavailable: %s", exc)
        return jsonify({"error": "Face recognition library is unavailable on this server."}), 500

    # 5. Duplicate email / ID number check
    try:
        existing_email = execute_query(
            "SELECT id FROM users WHERE email = ? LIMIT 1",
            params=(email,),
            fetchone=True,
        )
        if existing_email:
            return jsonify({"error": "A user with that email already exists."}), 400

        existing_id = execute_query(
            "SELECT id FROM users WHERE id_number = ? LIMIT 1",
            params=(id_number,),
            fetchone=True,
        )
        if existing_id:
            return jsonify({"error": "A user with that ID number already exists."}), 400
    except Exception as exc:
        logger.error("enroll: duplicate check failed: %s", exc)
        return jsonify({"error": "Database error during duplicate check."}), 500

    # 6. Transaction: INSERT users, face_encodings, save JPEGs, audit log
    initial_password = secrets.token_urlsafe(16)
    password_hash = generate_password_hash(initial_password)

    conn = None
    cursor = None
    new_user_id = None

    try:
        conn = get_connection()

        # Step A: INSERT users row (without schedule_id in users table)
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users "
                "(full_name, email, password_hash, role, id_number, department, consent_given) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (full_name, email, password_hash, role, id_number, department, 1),
            )
            new_user_id = cursor.lastrowid
            if not new_user_id:
                raise Exception("INSERT returned no id")
            logger.info("enroll: inserted users row id=%s", new_user_id)
        except Exception as exc:
            logger.error("enroll: failed to insert users row: %s", exc)
            conn.rollback()
            return jsonify({"error": "Failed at step: creating user record."}), 500
        
        # Step A.5: INSERT user_schedules rows for multi-schedule assignment
        if schedule_ids:
            try:
                schedule_rows = [(new_user_id, sid) for sid in schedule_ids]
                cursor.executemany(
                    "INSERT INTO user_schedules (user_id, schedule_id) VALUES (?, ?)",
                    schedule_rows
                )
                logger.info("enroll: assigned %d schedule(s) to user_id=%s", len(schedule_ids), new_user_id)
            except Exception as exc:
                logger.error("enroll: failed to assign schedules: %s", exc)
                conn.rollback()
                return jsonify({"error": "Failed at step: assigning schedules."}), 500

        # Step B: INSERT face_encodings BLOBs
        try:
            # Determine encoding type based on encoding dimensions
            encoding_type = "insightface" if encodings and len(encodings[0]) == 512 else "dlib"
            
            # Serialize based on encoding type with graceful fallback
            from services.face_service import serialize_encoding
            try:
                from services.face_service_insightface import serialize_insightface_encoding
                insightface_serialize_available = True
            except ImportError:
                insightface_serialize_available = False
                if encoding_type == "insightface":
                    # Fallback if InsightFace not available
                    encoding_type = "dlib"
            
            if encoding_type == "insightface" and insightface_serialize_available:
                encoding_rows = [
                    (new_user_id, serialize_insightface_encoding(enc), idx + 1, encoding_type)
                    for idx, enc in enumerate(encodings)
                ]
            else:
                encoding_rows = [
                    (new_user_id, serialize_encoding(enc), idx + 1, encoding_type)
                    for idx, enc in enumerate(encodings)
                ]
            
            cursor.executemany(
                "INSERT INTO face_encodings (user_id, encoding, sample_no, encoding_type) VALUES (?, ?, ?, ?)",
                encoding_rows,
            )
            logger.info("enroll: inserted %d face_encodings (%s) for user_id=%s", 
                       len(encodings), encoding_type, new_user_id)
        except Exception as exc:
            logger.error("enroll: failed to insert face_encodings: %s", exc)
            conn.rollback()
            return jsonify({"error": "Failed at step: saving facial encodings."}), 500

        # Step C: Save raw JPEGs to disk
        user_sample_dir = os.path.join(config.UPLOAD_DIR, str(new_user_id))
        try:
            os.makedirs(user_sample_dir, exist_ok=True)
            for n, raw_jpeg in enumerate(raw_samples, start=1):
                sample_path = os.path.join(user_sample_dir, f"sample_{n}.jpg")
                with open(sample_path, "wb") as fh:
                    fh.write(raw_jpeg)
            logger.info("enroll: saved %d JPEG samples to %s", len(raw_samples), user_sample_dir)
        except Exception as exc:
            logger.error("enroll: failed to save JPEG samples: %s", exc)
            conn.rollback()
            try:
                import shutil
                shutil.rmtree(user_sample_dir, ignore_errors=True)
            except Exception:
                pass
            return jsonify({"error": "Failed at step: saving sample images to disk."}), 500

        # Step D: Commit transaction
        try:
            conn.commit()
            logger.info("enroll: transaction committed for user_id=%s", new_user_id)
        except Exception as exc:
            logger.error("enroll: commit failed: %s", exc)
            conn.rollback()
            return jsonify({"error": "Failed at step: committing database transaction."}), 500

    except Exception as exc:
        logger.error("enroll: unexpected error: %s", exc)
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        return jsonify({"error": "Unexpected server error during enrollment."}), 500
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                pass

    # 7. Post-commit: write audit log, reload encoding cache
    admin_id = session.get("user_id")
    write_audit(
        user_id=admin_id,
        action=ACTION_ENROLL,
        details=f"Admin user_id={admin_id} enrolled user_id={new_user_id} ({full_name}, {email})",
        ip_address=request.remote_addr or "",
    )

    try:
        reload_known_faces()
    except Exception as exc:
        logger.error("enroll: reload_known_faces() failed after enrollment: %s", exc)
    
    # Invalidate users cache
    cache = getattr(current_app, 'cache', None)
    if cache:
        cache.delete("all_users")
        # Also invalidate schedule-specific user caches if needed
        for sid in schedule_ids:
            cache.delete(f"user_schedules_{new_user_id}")

    return jsonify({
        "success": True,
        "user_id": new_user_id,
        "message": "User enrolled successfully",
    }), 200


# ---------------------------------------------------------------------------
# GET /api/live-feed
# ---------------------------------------------------------------------------

@api_bp.route("/live-feed", methods=["GET"])
@role_required("admin", "faculty")
def live_feed():
    """
    Get today's attendance records for dashboard polling.
    Supports optional schedule_id parameter to filter by class.
    Rate limited to 100 requests per minute per IP.
    """
    schedule_id = request.args.get('schedule_id', type=int)
    
    try:
        if schedule_id:
            # Get class attendance with schedule filter
            from services.attendance_service import get_class_attendance
            from datetime import date as date_type
            today = date_type.today().isoformat()
            records = get_class_attendance(schedule_id, today)
        else:
            # Get all today's records
            from models.attendance import get_today_records
            records = get_today_records()
        
        safe = []
        for r in records:
            safe.append({
                "full_name":  r.get("full_name", ""),
                "id_number":  r.get("id_number", ""),
                "time_in":    str(r["time_in"])  if r.get("time_in")  else None,
                "time_out":   str(r["time_out"]) if r.get("time_out") else None,
                "status":     r.get("status"),
                "confidence": r.get("confidence"),
                "late_minutes": r.get("late_minutes"),
                "scanner_id": r.get("scanner_id") or "Main Kiosk",
            })
        return jsonify({"faces": safe}), 200
    except Exception as exc:
        logger.error("live_feed: DB error — %s", exc)
        return jsonify({"error": "Database unavailable"}), 503


# ---------------------------------------------------------------------------
# POST /api/recognize
# ---------------------------------------------------------------------------

@api_bp.route("/recognize", methods=["POST"])
@role_required("admin", "faculty")
def recognize():
    """
    Frame recognition pipeline with real-time WebSocket notifications.
    Includes OpenCV quality validation before InsightFace recognition.
    Rate limited to 100 requests per minute per IP.
    """
    t_total_start = time.monotonic()
    
    if request.content_length is not None and request.content_length > 300 * 1024:
        return jsonify({"status": "error", "message": "frame too large"}), 413

    data = request.get_json(silent=True) or {}

    image_b64 = data.get("image")
    scanner_id = str(data.get("scanner_id") or "Main Kiosk").strip()
    if not image_b64 or not isinstance(image_b64, str):
        return jsonify({"error": "Invalid image payload"}), 400

    if image_b64.startswith("data:"):
        image_b64 = image_b64.split(",", 1)[-1]

    # Step 1: Decode image for quality checks
    t_quality_start = time.monotonic()
    try:
        import base64
        import numpy as np
        import cv2
        img_data = base64.b64decode(image_b64)
        np_arr = np.frombuffer(img_data, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            return jsonify({"error": "Could not decode image"}), 400
    except Exception as exc:
        logger.warning("recognize: failed to decode image for quality check: %s", exc)
        return jsonify({"error": "Invalid image payload"}), 400
    
    # Step 2: Run quality validation (OpenCV)
    try:
        from services.image_quality import validate_image_quality
        quality_result = validate_image_quality(frame)
        t_quality = (time.monotonic() - t_quality_start) * 1000
        
        # If quality issues detected, return soft warning (not blocking)
        if not quality_result["passed"]:
            logger.info("recognize: quality issues detected - %s (continuing anyway)", quality_result["issues"])
            # Note: We continue to recognition even with quality issues (soft warnings)
            # This prevents false negatives from overly strict quality checks
    except Exception as exc:
        logger.warning("recognize: quality validation failed: %s (continuing anyway)", exc)
        t_quality = (time.monotonic() - t_quality_start) * 1000
        quality_result = {"passed": True, "issues": [], "details": {}}

    # Step 3: Face recognition (InsightFace)
    t_start = time.monotonic()
    try:
        faces = face_service.recognize_frame(image_b64)
    except ValueError as exc:
        err_msg = str(exc)
        logger.warning("recognize: ValueError from recognize_frame: %s", err_msg)
        if "Could not decode image" in err_msg:
            return jsonify({"error": "Could not decode image"}), 400
        return jsonify({"error": "Invalid image payload"}), 400
    except Exception as exc:
        logger.error("recognize: unexpected error in recognition pipeline: %s", exc)
        return jsonify({"error": "Invalid image payload"}), 400

    t_recognition = time.monotonic() - t_start
    
    # Log recognition performance
    if t_recognition > 0.5:
        logger.warning("recognize: face detection took %.3f s (> 500ms threshold)", t_recognition)
    elif t_recognition > 0.3:
        logger.info("recognize: face detection took %.3f s (acceptable)", t_recognition)

    t_db_start = time.monotonic()
    for face in faces:
        uid = face.get("user_id")
        if uid is None:
            continue

        confidence = face.get("confidence")
        
        # Extract mode parameter (auto, check_in, check_out)
        mode = data.get('mode', 'auto')
        
        result = attendance_service.log_attendance(uid, confidence, scanner_id=scanner_id, mode=mode)

        if result.get("reason") == "db_error":
            logger.error(
                "recognize: DB error while logging attendance for user_id=%d: %s",
                uid, result.get("error"),
            )
            return jsonify({"error": "Database unavailable"}), 503
        
        # Emit WebSocket event for successful attendance log
        if result.get("success"):
            try:
                # Fetch user details for real-time notification
                user_data = execute_query(
                    "SELECT full_name, id_number FROM users WHERE id = ?",
                    params=(uid,),
                    fetchone=True
                )
                if user_data:
                    # Get latest attendance record for this user
                    attendance_data = execute_query(
                        "SELECT time_in, time_out, status, confidence FROM attendance "
                        "WHERE user_id = ? ORDER BY time_in DESC LIMIT 1",
                        params=(uid,),
                        fetchone=True
                    )
                    if attendance_data:
                        socketio = getattr(current_app, 'socketio', None)
                        if socketio:
                            socketio.emit('new_attendance', {
                                'full_name': user_data['full_name'],
                                'id_number': user_data['id_number'],
                                'time_in': str(attendance_data['time_in']) if attendance_data.get('time_in') else None,
                                'time_out': str(attendance_data['time_out']) if attendance_data.get('time_out') else None,
                                'status': attendance_data.get('status'),
                                'confidence': attendance_data.get('confidence'),
                                'scanner_id': scanner_id,
                            })
                            logger.info("WebSocket: emitted new_attendance for user_id=%d", uid)
            except Exception as exc:
                logger.warning("recognize: failed to emit WebSocket event: %s", exc)

    t_db = time.monotonic() - t_db_start
    t_total = time.monotonic() - t_total_start
    
    # Log overall performance breakdown
    if t_total > 0.5:
        logger.info("recognize: total=%.3fs (quality=%.3fs, recognition=%.3fs, db=%.3fs)", 
                   t_total, t_quality / 1000, t_recognition, t_db)

    # Include quality issues in response (soft warnings for frontend)
    response_data = {"faces": faces}
    if not quality_result["passed"]:
        response_data["quality_issues"] = quality_result["issues"]

    return jsonify(response_data), 200


# ---------------------------------------------------------------------------
# GET /api/kiosk/students?schedule_id=<id>
# ---------------------------------------------------------------------------

@api_bp.route("/kiosk/students", methods=["GET"])
@role_required("admin", "faculty")
def get_kiosk_students():
    """
    Fetch student list for a specific schedule with today's attendance status.
    Required for kiosk sidebar display.
    """
    schedule_id = request.args.get('schedule_id', type=int)
    
    if not schedule_id:
        return jsonify({"error": "schedule_id parameter required"}), 400
    
    from datetime import date
    today = date.today()
    
    try:
        # Query students enrolled in this schedule with their attendance status
        sql = """
            SELECT 
                u.id as user_id,
                u.full_name,
                u.id_number,
                a.time_in,
                a.time_out,
                a.status
            FROM user_schedules us
            JOIN users u ON us.user_id = u.id
            LEFT JOIN attendance a ON a.user_id = u.id AND a.date = ?
            WHERE us.schedule_id = ?
            ORDER BY u.full_name ASC
        """
        
        rows = execute_query(sql, params=(today, schedule_id), fetchall=True)
        
        logger.info("get_kiosk_students: Found %d students for schedule_id=%d", len(rows), schedule_id)
        
        students = []
        for row in rows:
            students.append({
                "user_id": row["user_id"],
                "full_name": row["full_name"],
                "id_number": row["id_number"],
                "time_in": row.get("time_in"),
                "time_out": row.get("time_out"),
                "status": row.get("status") or "absent"
            })
        
        return jsonify({"students": students})
        
    except Exception as exc:
        logger.error("get_kiosk_students: error fetching students: %s", exc)
        return jsonify({"error": "Failed to fetch student list"}), 500

