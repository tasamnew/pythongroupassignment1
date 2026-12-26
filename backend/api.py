import hmac
import io
import secrets
from functools import wraps
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file

from exceptions import (
    AuthenticationError,
    AuthorizationError,
    DuplicateStudentError,
    FileStorageError,
    InvalidInputError,
    RegistrationError,
    StudentNotFoundError,
)
from file_handler import (
    build_students_csv_bytes,
    build_students_pdf_bytes,
    export_students,
)


def create_api(service, role_keys):
    api = Blueprint("api", __name__)
    sessions = {}
    backend_dir = Path(__file__).resolve().parent

    def error_response(message, status_code):
        return jsonify({"success": False, "error": message, "message": message}), status_code

    def get_session():
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None
        token = auth_header.split(" ", 1)[1].strip()
        return sessions.get(token)

    def require_roles(*allowed_roles):
        def decorator(fn):
            @wraps(fn)
            def wrapper(*args, **kwargs):
                session = get_session()
                if not session:
                    raise AuthenticationError("Authentication required. Please log in.")
                if allowed_roles and session.get("role") not in allowed_roles:
                    raise AuthorizationError("You do not have permission for this action.")
                return fn(session, *args, **kwargs)
            return wrapper
        return decorator

    def _resolve_export_path(raw_path):
        path = Path(raw_path)
        if not path.is_absolute():
            path = backend_dir / path
        return path.resolve()

    def _normalize_export_format(raw_fmt):
        fmt = (raw_fmt or "txt").strip().lower()
        if fmt not in ("txt", "csv", "pdf"):
            raise InvalidInputError("Unsupported export format. Use txt, csv, or pdf.")
        return fmt

    def _send_export_file(students, fmt="txt"):
        fmt = _normalize_export_format(fmt)

        if fmt == "csv":
            data = build_students_csv_bytes(students)
            return send_file(
                io.BytesIO(data),
                mimetype="text/csv; charset=utf-8",
                as_attachment=True,
                download_name="students_export.csv",
                max_age=0,
            )

        if fmt == "pdf":
            data = build_students_pdf_bytes(students)
            return send_file(
                io.BytesIO(data),
                mimetype="application/pdf",
                as_attachment=True,
                download_name="students_export.pdf",
                max_age=0,
            )

        raw_path = export_students(students)
        resolved = _resolve_export_path(raw_path)
        if not resolved.exists():
            raise FileStorageError(f"Export file not found at {resolved}.")
        return send_file(
            resolved,
            mimetype="text/plain; charset=utf-8",
            as_attachment=True,
            download_name="students_export.txt",
            max_age=0,
        )

    @api.errorhandler(InvalidInputError)
    def handle_invalid_input(error):
        return error_response(str(error), 400)

    @api.errorhandler(AuthenticationError)
    def handle_auth_error(error):
        return error_response(str(error), 401)

    @api.errorhandler(AuthorizationError)
    def handle_authorization_error(error):
        return error_response(str(error), 403)

    @api.errorhandler(StudentNotFoundError)
    def handle_not_found(error):
        return error_response(str(error), 404)

    @api.errorhandler(DuplicateStudentError)
    def handle_duplicate(error):
        return error_response(str(error), 409)

    @api.errorhandler(FileStorageError)
    def handle_file_error(error):
        return error_response(str(error), 500)

    @api.errorhandler(RegistrationError)
    def handle_registration_error(error):
        return error_response(str(error), 400)

    @api.post("/auth/login")
    def login():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("Request body must be valid JSON.", 400)

        role = str(payload.get("role", "student")).strip().lower()

        if role == "student":
            student_id = (
                payload.get("student_id")
                or payload.get("studentId")
                or payload.get("username")
            )
            password = payload.get("password", "")
            student = service.authenticate_student(student_id, password)
            if student is None:
                return error_response("Invalid student ID or password.", 401)

            token = secrets.token_urlsafe(32)
            sessions[token] = {"role": "student", "student_id": student.student_id}
            student_data = student.to_dict()
            return jsonify({
                "success": True,
                "token": token,
                "role": "student",
                "student": student_data,
                "data": student_data,
            })

        if role in ("registrar", "teacher"):
            expected_key = (role_keys or {}).get(role, "")
            if not expected_key:
                return error_response(
                    f"{role.capitalize()} key is not configured on the server.",
                    503,
                )
            submitted_key = str(payload.get("key", ""))
            if not hmac.compare_digest(submitted_key, expected_key):
                return error_response(f"Invalid {role} key.", 401)

            token = secrets.token_urlsafe(32)
            sessions[token] = {"role": role}
            return jsonify({
                "success": True,
                "token": token,
                "role": role,
            })

        return error_response("Unsupported role.", 400)

    @api.post("/auth/logout")
    def logout():
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()
            sessions.pop(token, None)
        return jsonify({"success": True, "message": "Logged out."})

    @api.post("/students/register")
    def register_student():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("Request body must be valid JSON.", 400)

        expected_key = (role_keys or {}).get("student", "")
        if not expected_key:
            return error_response(
                "Student registration key is not configured on the server.",
                503,
            )

        submitted_key = str(payload.get("registration_key", ""))
        if not hmac.compare_digest(submitted_key, expected_key):
            return error_response("Invalid student registration key.", 403)

        password = payload.get("password", "")
        student = service.create_student(payload, password)
        student_data = student.to_dict()
        return jsonify({
            "success": True,
            "student": student_data,
            "data": student_data,
        }), 201

    @api.get("/student/me")
    @require_roles("student")
    def get_my_student(session):
        student = service.get_student(session["student_id"])
        student_data = student.to_dict()
        return jsonify({
            "success": True,
            "student": student_data,
            "data": student_data,
        })

    @api.get("/registrar/students")
    @require_roles("registrar", "teacher")
    def list_registrar_students(session):
        students = [student.to_dict() for student in service.list_students()]
        return jsonify({
            "success": True,
            "students": students,
            "data": students,
        })

    @api.get("/registrar/students/<student_id>")
    @require_roles("registrar", "teacher")
    def get_registrar_student_by_id(session, student_id):
        student = service.get_student(student_id)
        student_data = student.to_dict()
        return jsonify({
            "success": True,
            "student": student_data,
            "data": student_data,
        })

    @api.post("/registrar/students")
    @require_roles("registrar")
    def create_registrar_student(session):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("Request body must be valid JSON.", 400)
        password = payload.get("password", "")
        student = service.create_student(payload, password)
        student_data = student.to_dict()
        return jsonify({
            "success": True,
            "student": student_data,
            "data": student_data,
        }), 201

    @api.put("/registrar/students/<student_id>")
    @require_roles("registrar")
    def update_registrar_student(session, student_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("Request body must be valid JSON.", 400)
        student = service.update_student(student_id, payload)
        student_data = student.to_dict()
        return jsonify({
            "success": True,
            "student": student_data,
            "data": student_data,
        })

    @api.delete("/registrar/students/<student_id>")
    @require_roles("registrar")
    def delete_registrar_student(session, student_id):
        service.delete_student(student_id)
        return jsonify({"success": True, "message": "Student deleted."})

    @api.patch("/teacher/students/<student_id>/cgpa")
    @require_roles("teacher")
    def update_teacher_cgpa(session, student_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return error_response("Request body must be valid JSON.", 400)
        student = service.update_cgpa(student_id, payload.get("cgpa"))
        student_data = student.to_dict()
        return jsonify({
            "success": True,
            "student": student_data,
            "data": student_data,
        })

    @api.post("/teacher/export")
    @require_roles("teacher")
    def export_teacher_students(session):
        fmt = _normalize_export_format(request.args.get("format", "txt"))
        students = service.list_students()
        download = request.args.get("download", "").strip().lower() in ("1", "true", "yes")
        if download:
            return _send_export_file(students, fmt)

        path = export_students(students)
        return jsonify({
            "success": True,
            "file": str(path),
            "download_url": f"/api/teacher/export/download?format={fmt}",
        })

    @api.get("/teacher/export/download")
    @require_roles("teacher")
    def download_teacher_students_export(session):
        fmt = request.args.get("format", "txt")
        return _send_export_file(service.list_students(), fmt)

    return api