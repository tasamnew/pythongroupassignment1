import os
from pathlib import Path

from flask import Flask
from flask_cors import CORS

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from api import create_api
from database import Database
from service import StudentService


def _parse_origins(raw_value: str):
    cleaned = raw_value.strip().strip('"').strip("'")
    if not cleaned or cleaned == "*":
        return "*"
    origins = [
        origin.strip().strip('"').strip("'").rstrip("/")
        for origin in cleaned.split(",")
        if origin.strip()
    ]
    return origins or "*"


def create_app():
    app = Flask(__name__)

    origins = _parse_origins(os.getenv("FRONTEND_ORIGIN", "*"))
    CORS(app, origins=origins)

    database_path = os.getenv(
        "SQLITE_PATH",
        str(Path(__file__).parent / "students.db"),
    )
    database_url = os.getenv("DATABASE_URL", "").strip().strip('"').strip("'")

    database = Database(path=database_path, database_url=database_url)
    if not database.is_postgres:
        app.logger.warning(
            "DATABASE_URL is not set to a Postgres URI; falling back to SQLite at %s",
            database.path,
        )

    service = StudentService(database)

    role_keys = {
        "student": os.getenv("STUDENT_REGISTRATION_KEY", "").strip(),
        "registrar": os.getenv("REGISTRAR_KEY", "").strip(),
        "teacher": os.getenv("TEACHER_KEY", "").strip(),
    }

    api = create_api(service, role_keys)
    app.register_blueprint(api, url_prefix="/api")

    @app.get("/")
    def home():
        return {
            "success": True,
            "message": "Student Registration System API is running.",
            "database": "postgresql" if database.is_postgres else "sqlite",
        }

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)