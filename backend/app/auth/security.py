import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE = DATA_DIR / "users.db"

SESSION_COOKIE = "analyser_session"
SESSION_DURATION = 7 * 24 * 60 * 60

COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"


def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at INTEGER NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_sessions_token
            ON sessions(token_hash)
        """)

        db.commit()


def hash_password(password: str, salt: bytes | None = None):
    salt = salt or secrets.token_bytes(16)

    password_hash = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )

    return password_hash.hex(), salt.hex()


def verify_password(password: str, stored_hash: str, stored_salt: str):
    try:
        calculated, _ = hash_password(
            password,
            bytes.fromhex(stored_salt),
        )
        return hmac.compare_digest(calculated, stored_hash)
    except (ValueError, TypeError):
        return False


def create_user(username: str, password: str):
    username = username.strip()

    if not 3 <= len(username) <= 40:
        raise ValueError("Username must contain 3–40 characters.")

    if any(character.isspace() or not character.isprintable() for character in username):
        raise ValueError("Username cannot contain spaces or control characters.")

    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")

    password_hash, salt = hash_password(password)

    try:
        with get_connection() as db:
            cursor = db.execute(
                """
                INSERT INTO users
                (username, password_hash, password_salt, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (username, password_hash, salt, int(time.time())),
            )
            db.commit()
            return {
                "id": cursor.lastrowid,
                "username": username,
            }
    except sqlite3.IntegrityError:
        raise ValueError("That username is already registered.")


def authenticate_user(username: str, password: str):
    with get_connection() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE",
            (username.strip(),),
        ).fetchone()

    if not user:
        return None

    if not verify_password(
        password,
        user["password_hash"],
        user["password_salt"],
    ):
        return None

    return {
        "id": user["id"],
        "username": user["username"],
    }


def create_session(user_id: int):
    token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires = int(time.time()) + SESSION_DURATION

    with get_connection() as db:
        db.execute(
            "DELETE FROM sessions WHERE expires_at < ?",
            (int(time.time()),),
        )

        db.execute(
            """
            INSERT INTO sessions (user_id, token_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (user_id, token_hash, expires),
        )
        db.commit()

    return token, expires


def get_user_from_session(token: str | None):
    if not token:
        return None

    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with get_connection() as db:
        row = db.execute(
            """
            SELECT users.id, users.username
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ?
            AND sessions.expires_at > ?
            """,
            (token_hash, int(time.time())),
        ).fetchone()

    if not row:
        return None

    return {"id": row["id"], "username": row["username"]}


def delete_session(token: str | None):
    if not token:
        return

    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with get_connection() as db:
        db.execute(
            "DELETE FROM sessions WHERE token_hash = ?",
            (token_hash,),
        )
        db.commit()


initialize_database()


# Restrict access to the account database on supported systems.
try:
    os.chmod(DATABASE, 0o600)
except OSError:
    pass


def change_user_password(user_id: int, current_password: str,
                         new_password: str, current_token: str | None = None):
    if not 8 <= len(new_password) <= 128:
        raise ValueError("New password must contain 8–128 characters.")

    with get_connection() as db:
        user = db.execute(
            "SELECT password_hash, password_salt FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

        if not user or not verify_password(
            current_password, user["password_hash"], user["password_salt"]
        ):
            raise ValueError("Your current password is incorrect.")

        password_hash, salt = hash_password(new_password)
        db.execute("""
            UPDATE users
            SET password_hash = ?, password_salt = ?
            WHERE id = ?
        """, (password_hash, salt, user_id))

        if current_token:
            current_hash = hashlib.sha256(current_token.encode()).hexdigest()
            db.execute("""
                DELETE FROM sessions
                WHERE user_id = ? AND token_hash != ?
            """, (user_id, current_hash))
        else:
            db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

        db.commit()
