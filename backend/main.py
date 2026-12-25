import os
from pathlib import Path

from flask import Flask
from flask_cors import CORS

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from api_routes import create_api
from database import Database
from services import StudentService


def create_app():
    app = Flask(__name__)

    raw_origins = os.getenv("FRONTEND_ORIGIN", "*").strip()
    if raw_origins == "*":
        origins = "*"
    else:
        origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    CORS(app, origins=origins)

    database_path = os.getenv(
        "SQLITE_PATH",
        str(Path(__file__).parent / "students.db"),
    )
    database_url = os.getenv("DATABASE_URL", "")

    database = Database(path=database_path, database_url=database_url)
    service = StudentService(database)

    role_keys = {
        "student": os.getenv("STUDENT_REGISTRATION_KEY", ""),
        "registrar": os.getenv("REGISTRAR_KEY", ""),
        "teacher": os.getenv("TEACHER_KEY", ""),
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
