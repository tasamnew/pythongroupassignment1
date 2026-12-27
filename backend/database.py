import os
import sqlite3
from contextlib import closing
from pathlib import Path


class Database:
    """Dual-mode data-access layer: Supabase PostgreSQL (via DATABASE_URL) or local SQLite."""

    def __init__(self, path="students.db", database_url=None):
        self.database_url = (
            database_url if database_url is not None else os.getenv("DATABASE_URL", "")
        ).strip()
        self.is_postgres = self.database_url.startswith(("postgres://", "postgresql://"))
        self.placeholder = "%s" if self.is_postgres else "?"
        self.path = str(path)

        if self.is_postgres:
            if self.database_url.startswith("postgres://"):
                self.database_url = self.database_url.replace("postgres://", "postgresql://", 1)
        elif self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)

        self.initialize()

    def _format_sql(self, sql):
        if self.is_postgres:
            return sql.replace("?", "%s")
        return sql

    def connect(self):
        if self.is_postgres:
            import psycopg
            from psycopg.rows import dict_row

            kwargs = {
                "row_factory": dict_row,
                "prepare_threshold": None,  # Required for Supabase Transaction Pooler (:6543)
            }
            if "sslmode=" not in self.database_url:
                kwargs["sslmode"] = "require"
            return psycopg.connect(self.database_url, **kwargs)

        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self):
        with closing(self.connect()) as connection:
            with connection:
                if self.is_postgres:
                    connection.execute("""
                        CREATE TABLE IF NOT EXISTS students (
                            student_id TEXT PRIMARY KEY,
                            name TEXT NOT NULL,
                            email TEXT NOT NULL UNIQUE,
                            program TEXT NOT NULL,
                            password_hash TEXT,
                            cgpa DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        )
                    """)
                    connection.execute("""
                        ALTER TABLE students
                        ADD COLUMN IF NOT EXISTS password_hash TEXT
                    """)
                    connection.execute("""
                        ALTER TABLE students
                        ADD COLUMN IF NOT EXISTS cgpa DOUBLE PRECISION NOT NULL DEFAULT 0.0
                    """)
                    connection.execute("""
                        ALTER TABLE students
                        ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    """)
                    return

                connection.execute("""
                    CREATE TABLE IF NOT EXISTS students (
                        student_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        email TEXT NOT NULL UNIQUE,
                        program TEXT NOT NULL,
                        password_hash TEXT,
                        cgpa REAL NOT NULL DEFAULT 0.0
                    )
                """)
                existing = {
                    row["name"]
                    for row in connection.execute("PRAGMA table_info(students)").fetchall()
                }
                if "name" not in existing:
                    connection.execute("ALTER TABLE students ADD COLUMN name TEXT")
                    if "full_name" in existing:
                        connection.execute(
                            "UPDATE students SET name = full_name WHERE name IS NULL"
                        )
                if "password_hash" not in existing:
                    connection.execute("ALTER TABLE students ADD COLUMN password_hash TEXT")
                if "cgpa" not in existing:
                    connection.execute(
                        "ALTER TABLE students ADD COLUMN cgpa REAL NOT NULL DEFAULT 0.0"
                    )

    def execute(self, sql, parameters=()):
        formatted_sql = self._format_sql(sql)
        with closing(self.connect()) as connection:
            with connection:
                cursor = connection.execute(formatted_sql, parameters)
                if formatted_sql.lstrip().upper().startswith(("SELECT", "PRAGMA")):
                    return cursor.fetchall()
                return cursor.rowcount

    def fetch_one(self, sql, parameters=()):
        formatted_sql = self._format_sql(sql)
        with closing(self.connect()) as connection:
            cursor = connection.execute(formatted_sql, parameters)
            return cursor.fetchone()

    def fetch_all(self, sql, parameters=()):
        formatted_sql = self._format_sql(sql)
        with closing(self.connect()) as connection:
            cursor = connection.execute(formatted_sql, parameters)
            return cursor.fetchall()
