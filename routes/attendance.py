"""
routes/attendance.py — Attendance Blueprint (fully implemented)

Routes
------
GET  /kiosk              — Live recognition kiosk (Task 3.1)
GET  /dashboard          — Attendance dashboard with summary cards (Task 4.1)
GET  /reports            — Attendance reports with filters (Task 4.3)
GET  /reports/export     — CSV download (Task 4.4)
GET  /my-attendance      — Student self-service (Task 4.7)
POST /attendance/manual  — Admin manual override (Task 4.5)
"""

import csv
import io
import logging
from datetime import date as date_type, datetime, timedelta

import config as app_config
from flask import (
    Blueprint, flash, jsonify, redirect, render_template,
    request, session, url_for, Response,
)
from models.attendance import (
    get_today_records,
    get_records,
    get_lateness_records,
    update_late_details,
    manual_override as db_manual_override,
)
from models.audit import (
    write_audit,
    ACTION_MANUAL_OVERRIDE,
    ACTION_UPDATE_LATE_REASON,
)
from models.db import execute_query
from models.user import get_user_by_id
from routes.auth import role_required

logger = logging.getLogger(__name__)

attendance_bp = Blueprint("attendance", __name__)


# ---------------------------------------------------------------------------
# Kiosk
# ---------------------------------------------------------------------------

@attendance_bp.route("/kiosk")
@role_required("admin", "faculty")
def kiosk():
    from models.schedule import get_all_schedules
    
    # Fetch active student schedules for dropdown
    all_schedules = get_all_schedules(only_active=True)
    schedules = [s for s in all_schedules if s.get('role') == 'student']
    
    return render_template(
        "kiosk.html", 
        brightness_threshold=app_config.BRIGHTNESS_THRESHOLD,
        schedules=schedules
    )


# ---------------------------------------------------------------------------
# Dashboard  (Task 4.1 — Requirements 7.1, 7.2, 7.4, 7.5, 7.6)
# ---------------------------------------------------------------------------

@attendance_bp.route("/dashboard")
@role_required("admin", "faculty")
def dashboard():
    """
    GET /dashboard — summary cards + live-updating attendance table.
    Summary counts are computed server-side on page load; the table is
    refreshed every 3 s by dashboard.js polling GET /api/live-feed.
    """
    schedule_id = request.args.get('schedule_id', type=int)
    today = date_type.today().isoformat()

    import json as _json
    try:
        # Get attendance records based on schedule filter
        if schedule_id:
            from services.attendance_service import get_class_attendance
            records = get_class_attendance(schedule_id, today)
        else:
            records = get_today_records()
        
        # Compute summary counts — filtered when schedule_id is provided
        if schedule_id:
            # Count from filtered records list
            present_count = sum(1 for r in records if r.get('status') == 'present')
            late_count = sum(1 for r in records if r.get('status') == 'late')
            absent_count = sum(1 for r in records if r.get('status') == 'absent')
            # Get total enrolled students for this schedule
            total_users = (execute_query(
                "SELECT COUNT(DISTINCT user_id) AS cnt FROM user_schedules WHERE schedule_id=?",
                params=(schedule_id,), fetchone=True) or {}).get("cnt", 0)
        else:
            # Global counts for "All Classes" view
            present_count = (execute_query(
                "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='present'",
                params=(today,), fetchone=True) or {}).get("cnt", 0)

            late_count = (execute_query(
                "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='late'",
                params=(today,), fetchone=True) or {}).get("cnt", 0)

            total_users = (execute_query(
                "SELECT COUNT(*) AS cnt FROM users WHERE is_active=1",
                fetchone=True) or {}).get("cnt", 0)

            absent_count = max(0, int(total_users) - int(present_count) - int(late_count))

        # Chart data — last 7 days attendance trend
        chart_labels = []
        chart_present = []
        chart_late = []
        from datetime import timedelta
        for i in range(6, -1, -1):
            d = (date_type.today() - timedelta(days=i)).isoformat()
            chart_labels.append(d[5:])  # MM-DD
            
            if schedule_id:
                # Count only students in selected schedule
                p = (execute_query(
                    "SELECT COUNT(*) AS cnt FROM attendance a "
                    "JOIN user_schedules us ON a.user_id = us.user_id "
                    "WHERE a.date=? AND a.status='present' AND us.schedule_id=?",
                    params=(d, schedule_id), fetchone=True) or {}).get("cnt", 0)
                l = (execute_query(
                    "SELECT COUNT(*) AS cnt FROM attendance a "
                    "JOIN user_schedules us ON a.user_id = us.user_id "
                    "WHERE a.date=? AND a.status='late' AND us.schedule_id=?",
                    params=(d, schedule_id), fetchone=True) or {}).get("cnt", 0)
            else:
                # Global count for "All Classes" view
                p = (execute_query(
                    "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='present'",
                    params=(d,), fetchone=True) or {}).get("cnt", 0)
                l = (execute_query(
                    "SELECT COUNT(*) AS cnt FROM attendance WHERE date=? AND status='late'",
                    params=(d,), fetchone=True) or {}).get("cnt", 0)
            
            chart_present.append(int(p))
            chart_late.append(int(l))
        
        # Generate Plotly chart HTML (if enabled in config)
        chart_html = None
        if app_config.USE_PLOTLY_CHARTS:
            try:
                from services.chart_generator import generate_attendance_trend_chart
                chart_html = generate_attendance_trend_chart(chart_labels, chart_present, chart_late)
            except Exception as chart_exc:
                logger.error("Plotly chart generation error — %s", chart_exc)
                chart_html = None

    except Exception as exc:
        logger.error("dashboard: DB error — %s", exc)
        present_count = late_count = total_users = absent_count = 0
        records = []
        chart_labels = chart_present = chart_late = []
        chart_html = None

    # Get schedules for dropdown
    schedules = []
    try:
        if session.get('role') == 'faculty':
            from models.schedule import get_faculty_schedules
            schedules = get_faculty_schedules(session['user_id'])
        else:
            # Admin sees all student schedules
            from models.schedule import get_all_schedules
            all_scheds = get_all_schedules(only_active=True)
            schedules = [s for s in all_scheds if s.get('role') == 'student']
    except Exception as exc:
        logger.error("dashboard schedules load error — %s", exc)
        schedules = []

    try:
        from models.schedule import get_all_schedules
        active_scheds = get_all_schedules(only_active=True)
        student_scheds = [s for s in active_scheds if s.get("role") == "student"]
        faculty_scheds = [s for s in active_scheds if s.get("role") == "faculty"]
    except Exception as exc:
        logger.error("dashboard schedules load error — %s", exc)
        active_scheds = []
        student_scheds = []
        faculty_scheds = []

    return render_template(
        "dashboard.html",
        now=datetime.now(),
        present_count=present_count,
        late_count=late_count,
        total_users=total_users,
        absent_count=absent_count,
        records=records,
        schedules=schedules,
        selected_schedule=schedule_id,
        active_schedules=active_scheds,
        student_schedules=student_scheds,
        faculty_schedules=faculty_scheds,
        chart_labels=_json.dumps(chart_labels),
        chart_present=_json.dumps(chart_present),
        chart_late=_json.dumps(chart_late),
        chart_html=chart_html,
        use_plotly=app_config.USE_PLOTLY_CHARTS,
    )


# ---------------------------------------------------------------------------
# Reports  (Phase 4: Advanced Reports — Student Summary Aggregations)
# ---------------------------------------------------------------------------

@attendance_bp.route("/reports")
@role_required("admin", "faculty")
def reports():
    """
    GET /reports — Advanced attendance summary report with aggregations.
    Shows summary per student: total present, late, absent, attendance %, avg late minutes.
    """
    # Get filters
    schedule_id = request.args.get("schedule_id", type=int)
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    search = request.args.get("search", "").strip()
    quick_filter = request.args.get("filter", "all").strip()

    # Default date range: last 30 days if not specified
    if not start_date:
        start_date = (date_type.today() - timedelta(days=30)).isoformat()
    if not end_date:
        end_date = date_type.today().isoformat()

    filter_error = None
    if start_date and end_date and start_date > end_date:
        filter_error = "Start date cannot be after end date."

    # Get schedules for dropdown
    schedules = []
    try:
        if session.get('role') == 'faculty':
            from models.schedule import get_faculty_schedules
            schedules = get_faculty_schedules(session['user_id'])
        else:
            from models.schedule import get_all_schedules
            all_scheds = get_all_schedules(only_active=True)
            schedules = [s for s in all_scheds if s.get('role') == 'student']
    except Exception as exc:
        logger.error("reports schedules load error — %s", exc)

    summary_records = []
    
    if not filter_error:
        try:
            from models.attendance import get_attendance_summary
            summary_records = get_attendance_summary(
                schedule_id=schedule_id,
                start_date=start_date,
                end_date=end_date,
                search=search,
                quick_filter=quick_filter
            )
        except Exception as exc:
            logger.error("reports: DB error — %s", exc)
            filter_error = "Database error — could not load summary."

    return render_template(
        "reports.html",
        summary_records=summary_records,
        schedules=schedules,
        selected_schedule=schedule_id,
        start_date=start_date,
        end_date=end_date,
        search=search,
        quick_filter=quick_filter,
        filter_error=filter_error,
    )


# ---------------------------------------------------------------------------
# Reports CSV Export  (Phase 4: Export Summary Data)
# ---------------------------------------------------------------------------

@attendance_bp.route("/reports/export")
@role_required("admin", "faculty")
def reports_export():
    """
    GET /reports/export — download summary report as CSV.
    """
    schedule_id = request.args.get("schedule_id", type=int)
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    search = request.args.get("search", "").strip()
    quick_filter = request.args.get("filter", "all").strip()

    # Default date range
    if not start_date:
        start_date = (date_type.today() - timedelta(days=30)).isoformat()
    if not end_date:
        end_date = date_type.today().isoformat()

    # Validate date range
    if start_date and end_date and start_date > end_date:
        return jsonify({"error": "Start date cannot be after end date."}), 400

    try:
        from models.attendance import get_attendance_summary
        summary_records = get_attendance_summary(
            schedule_id=schedule_id,
            start_date=start_date,
            end_date=end_date,
            search=search,
            quick_filter=quick_filter
        )
    except Exception as exc:
        logger.error("reports_export: DB error — %s", exc)
        return jsonify({"error": "Database error."}), 503

    # Build CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Name", "ID Number", "Total Present", "Total Late", "Total Absent",
        "Attendance %", "Avg Late Minutes"
    ])
    for r in summary_records:
        writer.writerow([
            r.get("full_name", ""),
            r.get("id_number", ""),
            r.get("total_present", 0),
            r.get("total_late", 0),
            r.get("total_absent", 0),
            f"{r.get('attendance_percentage', 0):.1f}",
            f"{r.get('avg_late_minutes', 0):.1f}" if r.get("avg_late_minutes") else "0.0",
        ])

    output.seek(0)
    filename = f"attendance_report_{date_type.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Reports Excel Export  (Pandas + openpyxl multi-sheet workbook)
# ---------------------------------------------------------------------------

@attendance_bp.route("/reports/export_excel")
@role_required("admin", "faculty")
def reports_export_excel():
    """
    GET /reports/export_excel — download enhanced Excel report with multiple sheets.
    
    Features:
    - Sheet 1: Summary statistics (totals, percentages, averages)
    - Sheet 2: By Schedule pivot table
    - Sheet 3: By Date pivot table
    - Sheet 4: Individual student records
    - Sheet 5: Student analysis with attendance rates
    """
    # Check if Excel export is enabled
    if not app_config.EXCEL_EXPORT_ENABLED:
        return jsonify({"error": "Excel export is disabled in configuration."}), 403
    
    schedule_id = request.args.get("schedule_id", type=int)
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    # Default date range
    if not start_date:
        start_date = (date_type.today() - timedelta(days=30)).isoformat()
    if not end_date:
        end_date = date_type.today().isoformat()

    # Validate date range
    if start_date and end_date and start_date > end_date:
        return jsonify({"error": "Start date cannot be after end date."}), 400

    try:
        from services.report_generator import generate_excel_report
        
        filters = {
            'schedule_id': schedule_id,
            'start_date': start_date,
            'end_date': end_date
        }
        
        excel_buffer = generate_excel_report(filters)
        
        filename = f"attendance_report_{date_type.today().isoformat()}.xlsx"
        
        return Response(
            excel_buffer.getvalue(),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
        
    except Exception as exc:
        logger.error("Excel export error: %s", exc, exc_info=True)
        return jsonify({"error": "Failed to generate Excel report."}), 500


# ---------------------------------------------------------------------------
# Manual Attendance Override  (Task 4.5 — Requirements 9.1–9.5)
# ---------------------------------------------------------------------------

@attendance_bp.route("/attendance/manual", methods=["POST"])
@role_required("admin")
def manual_override():
    """
    POST /attendance/manual
    JSON body: {user_id: int, date: "YYYY-MM-DD"}
    """
    admin_id = session["user_id"]
    data = request.get_json(silent=True) or {}

    target_user_id = data.get("user_id")
    target_date    = data.get("date", "").strip()

    # -- Validate user_id (Req 9.3) --
    if not target_user_id:
        return jsonify({"error": "user_id is required."}), 400
    try:
        target_user_id = int(target_user_id)
    except (TypeError, ValueError):
        return jsonify({"error": "user_id must be an integer."}), 400

    user = get_user_by_id(target_user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404

    # -- Validate date (Req 9.4) --
    if not target_date:
        return jsonify({"error": "date is required (YYYY-MM-DD)."}), 400
    try:
        parsed_date = datetime.strptime(target_date, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date format — use YYYY-MM-DD."}), 400

    today = date_type.today()
    if parsed_date > today:
        return jsonify({"error": "Date cannot be in the future."}), 400
    if (today - parsed_date).days > 365:
        return jsonify({"error": "Date must be within the past 365 days."}), 400

    # -- Apply override then write audit (Req 9.1, 9.2, 9.5) --
    try:
        db_manual_override(target_user_id, target_date, admin_id)
    except Exception as exc:
        logger.error("manual_override: DB error — %s", exc)
        return jsonify({"error": "Database error — override could not be applied."}), 503

    # Audit write — if it fails we must roll back the attendance change (Req 9.5)
    try:
        write_audit(
            user_id=admin_id,
            action=ACTION_MANUAL_OVERRIDE,
            details=(
                f"Admin user_id={admin_id} manually set "
                f"attendance for user_id={target_user_id} on {target_date} to 'manual'"
            ),
            ip_address=request.remote_addr or "",
        )
    except Exception as exc:
        logger.error("manual_override: audit write failed, rolling back — %s", exc)
        # Roll back: delete the row we just inserted/updated
        try:
            execute_query(
                "DELETE FROM attendance WHERE user_id=? AND date=? AND status='manual'",
                params=(target_user_id, target_date), commit=True,
            )
        except Exception:
            pass
        return jsonify({"error": "Audit log failure — override rolled back."}), 500

    return jsonify({"success": True, "message": "Attendance overridden successfully."}), 200


# ---------------------------------------------------------------------------
# Student self-service  (Task 4.7 — Requirements 12.1, 12.2, 12.3)
# ---------------------------------------------------------------------------

@attendance_bp.route("/my-attendance")
@role_required("student")
def my_attendance():
    """
    GET /my-attendance — only the current student's own records.
    """
    student_id = session["user_id"]
    try:
        records = execute_query(
            "SELECT a.date, a.time_in, a.time_out, a.status, "
            "       a.late_minutes, a.late_reason, a.late_remarks, a.is_excused, "
            "       s.name AS schedule_name "
            "FROM attendance a "
            "LEFT JOIN schedules s ON a.schedule_id = s.id "
            "WHERE a.user_id=? "
            "ORDER BY a.date DESC",
            params=(student_id,), fetchall=True,
        ) or []
    except Exception as exc:
        logger.error("my_attendance: DB error — %s", exc)
        records = []

    return render_template("my_attendance.html", records=records)


# ---------------------------------------------------------------------------
# Lateness Breakdown & Reasons
# ---------------------------------------------------------------------------

@attendance_bp.route("/lateness")
@role_required("admin", "faculty")
def lateness():
    """
    GET /lateness — Lateness Breakdown & Insights.
    Displays why and how students got late, metrics, and reason management.
    """
    start_date = request.args.get("start_date", "")
    end_date   = request.args.get("end_date", "")
    dept       = request.args.get("department", "")
    search     = request.args.get("search", "")
    is_excused = request.args.get("is_excused", "")
    try:
        page = int(request.args.get("page", 1))
    except (TypeError, ValueError):
        page = 1

    filters = {
        "start_date": start_date or None,
        "end_date": end_date or None,
        "department": dept or None,
        "search": search or None,
        "is_excused": is_excused if is_excused != "" else None,
        "page": page,
        "per_page": 20,
    }

    try:
        data = get_lateness_records(filters)
        dept_rows = execute_query(
            "SELECT DISTINCT department FROM users WHERE department IS NOT NULL AND department != '' ORDER BY department",
            fetchall=True,
        ) or []
        departments = [r["department"] for r in dept_rows]
    except Exception as exc:
        logger.error("lateness: DB error — %s", exc)
        data = {
            "records": [],
            "total": 0,
            "pages": 1,
            "summary": {
                "total_late": 0,
                "excused_count": 0,
                "unexcused_count": 0,
                "avg_late_mins": 0,
                "top_students": [],
            },
        }
        departments = []

    standard_reasons = [
        "Traffic / Commute Delay",
        "Inclement Weather / Heavy Rain / Flood",
        "Public Transit Breakdown / Delay",
        "Medical / Health Issue",
        "Family Emergency",
        "Official School Activity / Event",
        "Class Schedule / Room Conflict",
        "Personal / Overslept",
    ]

    return render_template(
        "lateness.html",
        records=data["records"],
        summary=data["summary"],
        total=data["total"],
        pages=data["pages"],
        current_page=page,
        start_date=start_date,
        end_date=end_date,
        department=dept,
        search=search,
        is_excused=is_excused,
        departments=departments,
        standard_reasons=standard_reasons,
    )


@attendance_bp.route("/lateness/<int:attendance_id>/update", methods=["POST"])
@role_required("admin", "faculty")
def update_lateness(attendance_id):
    """
    POST /lateness/<attendance_id>/update
    Update why a student was late (reason, remarks, excused status).
    """
    reason = request.form.get("reason", "").strip()
    custom_reason = request.form.get("custom_reason", "").strip()
    remarks = request.form.get("remarks", "").strip()
    is_excused = 1 if request.form.get("is_excused") == "1" else 0

    final_reason = custom_reason if (reason == "Other" and custom_reason) else reason

    admin_id = session.get("user_id")
    try:
        update_late_details(
            attendance_id=attendance_id,
            reason=final_reason,
            remarks=remarks,
            is_excused=is_excused,
            admin_id=admin_id,
        )
        write_audit(
            user_id=admin_id,
            action=ACTION_UPDATE_LATE_REASON,
            details=f"Updated lateness for record ID={attendance_id}: reason='{final_reason}', excused={is_excused}",
            ip_address=request.remote_addr or "",
        )
        flash("Lateness record updated successfully.", "success")
    except Exception as exc:
        logger.error("update_lateness error: %s", exc)
        flash(f"Failed to update lateness reason: {exc}", "danger")

    ref = request.referrer or url_for("attendance.lateness")
    return redirect(ref)

# ---------------------------------------------------------------------------
# PDF Export
# ---------------------------------------------------------------------------

@attendance_bp.route("/reports/export/pdf")
@role_required("admin", "faculty")
def reports_pdf():
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
    from reportlab.lib.enums import TA_CENTER
    import io as _io

    start_date = request.args.get("start_date", "").strip()
    end_date   = request.args.get("end_date",   "").strip()
    role_f     = request.args.get("role",        "").strip()
    dept_f     = request.args.get("department",  "").strip()[:100]

    try:
        result = get_records({
            "start_date": start_date or None, "end_date": end_date or None,
            "role": role_f or None, "department": dept_f or None,
            "page": 1, "per_page": 10000,
        })
        records = result["records"]
    except Exception as exc:
        logger.error("reports_pdf: DB error -- %s", exc)
        return jsonify({"error": "Database error"}), 503

    buf = _io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4),
                            leftMargin=1.5*cm, rightMargin=1.5*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles  = getSampleStyleSheet()
    green   = colors.HexColor("#4CAF82")
    t_style = ParagraphStyle("T", parent=styles["Heading1"], textColor=green,
                              fontSize=18, spaceAfter=4, alignment=TA_CENTER)
    s_style = ParagraphStyle("S", parent=styles["Normal"],
                              textColor=colors.HexColor("#64748b"),
                              fontSize=9, spaceAfter=2, alignment=TA_CENTER)
    story = [
        Paragraph("SmartFace Attendance Report", t_style),
        Paragraph("St. Anne College Lucena, Inc. (SACLI)", s_style),
    ]
    parts = []
    if start_date: parts.append("From: " + start_date)
    if end_date:   parts.append("To: "   + end_date)
    if role_f:     parts.append("Role: " + role_f)
    if dept_f:     parts.append("Dept: " + dept_f)
    story.append(Paragraph("  |  ".join(parts) if parts else "All Records", s_style))
    story.append(Paragraph(
        "Generated: " + datetime.now().strftime("%B %d, %Y %H:%M") +
        "  |  Total: " + str(len(records)), s_style))
    story.append(Spacer(1, 0.4*cm))
    story.append(HRFlowable(width="100%", thickness=2, color=green))
    story.append(Spacer(1, 0.4*cm))

    headers = ["Full Name","ID Number","Department","Role","Date","Time In","Time Out","Status","Confidence"]
    data = [headers]
    for r in records:
        conf = "{:.1f}%".format(float(r.get("confidence", 0))) if r.get("confidence") else "--"
        data.append([
            r.get("full_name",""), r.get("id_number",""), r.get("department",""),
            str(r.get("role","")).capitalize(), str(r.get("date","")),
            str(r.get("time_in","") or "--"), str(r.get("time_out","") or "--"),
            str(r.get("status","")).capitalize(), conf,
        ])
    col_widths = [3.8*cm,2.4*cm,3.5*cm,2*cm,2.2*cm,2*cm,2*cm,2*cm,2*cm]
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,0), green),
        ("TEXTCOLOR",     (0,0),(-1,0), colors.white),
        ("FONTNAME",      (0,0),(-1,0), "Helvetica-Bold"),
        ("FONTSIZE",      (0,0),(-1,0), 8),
        ("ALIGN",         (0,0),(-1,-1),"CENTER"),
        ("VALIGN",        (0,0),(-1,-1),"MIDDLE"),
        ("FONTNAME",      (0,1),(-1,-1),"Helvetica"),
        ("FONTSIZE",      (0,1),(-1,-1), 7.5),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#f0fdf4")]),
        ("GRID",          (0,0),(-1,-1), 0.4, colors.HexColor("#e2e8f0")),
        ("TOPPADDING",    (0,0),(-1,-1), 4),
        ("BOTTOMPADDING", (0,0),(-1,-1), 4),
    ]))
    story.append(tbl)
    doc.build(story)
    buf.seek(0)
    filename = "attendance_" + date_type.today().isoformat() + ".pdf"
    return Response(buf.getvalue(), mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=" + filename})
