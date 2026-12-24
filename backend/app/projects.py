import sqlite3
import time
import uuid
from pathlib import Path

from app.auth.security import get_connection

ALLOWED_EXTENSIONS = {"csv", "xlsx", "json", "txt"}
EDITABLE_EXTENSIONS = {"csv", "json", "txt"}
MAX_PROJECT_SIZE = 100 * 1024 * 1024


def initialize_projects():
    with get_connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                filename TEXT NOT NULL,
                content BLOB NOT NULL,
                editable INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_projects_user
            ON projects(user_id, updated_at DESC)
        """)
        db.commit()


def clean_filename(filename):
    filename = Path(filename or "untitled.txt").name
    filename = filename.replace("\x00", "").strip()
    if not filename or filename in {".", ".."}:
        filename = "untitled.txt"

    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only CSV, XLSX, JSON and TXT files are supported.")

    return filename, extension


def project_summary(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "filename": row["filename"],
        "editable": bool(row["editable"]),
        "size": len(row["content"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_project(user_id, name, filename, content=b"", editable=None):
    filename, extension = clean_filename(filename)
    if len(content) > MAX_PROJECT_SIZE:
        raise ValueError("Project files cannot exceed 100 MB.")

    name = (name or Path(filename).stem).strip()
    if not name or len(name) > 100:
        raise ValueError("Project name must contain 1–100 characters.")

    if editable is None:
        editable = extension in EDITABLE_EXTENSIONS

    now = int(time.time())
    project_id = uuid.uuid4().hex

    with get_connection() as db:
        db.execute("""
            INSERT INTO projects
            (id, user_id, name, filename, content, editable, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project_id, user_id, name, filename, sqlite3.Binary(content),
            int(editable), now, now
        ))
        db.commit()

    return get_project(user_id, project_id)


def list_projects(user_id):
    with get_connection() as db:
        rows = db.execute("""
            SELECT * FROM projects
            WHERE user_id = ?
            ORDER BY updated_at DESC
        """, (user_id,)).fetchall()
    return [project_summary(row) for row in rows]


def get_project(user_id, project_id):
    with get_connection() as db:
        row = db.execute("""
            SELECT * FROM projects
            WHERE id = ? AND user_id = ?
        """, (project_id, user_id)).fetchone()

    if not row:
        return None

    result = project_summary(row)
    if row["editable"]:
        try:
            result["content"] = bytes(row["content"]).decode("utf-8")
        except UnicodeDecodeError:
            result["content"] = ""
    else:
        result["content"] = None
    return result


def update_project(user_id, project_id, name=None, content=None):
    with get_connection() as db:
        row = db.execute("""
            SELECT * FROM projects
            WHERE id = ? AND user_id = ?
        """, (project_id, user_id)).fetchone()

        if not row:
            return None

        new_name = row["name"]
        new_content = row["content"]

        if name is not None:
            new_name = name.strip()
            if not new_name or len(new_name) > 100:
                raise ValueError("Project name must contain 1–100 characters.")

        if content is not None:
            if not row["editable"]:
                raise ValueError("This file type cannot be edited in the text editor.")
            encoded = content.encode("utf-8")
            if len(encoded) > MAX_PROJECT_SIZE:
                raise ValueError("Project files cannot exceed 100 MB.")
            new_content = sqlite3.Binary(encoded)

        db.execute("""
            UPDATE projects
            SET name = ?, content = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
        """, (new_name, new_content, int(time.time()), project_id, user_id))
        db.commit()

    return get_project(user_id, project_id)


initialize_projects()
