# db/auth.py
import bcrypt
import pymysql
from db.connection import get_connection


def hash_password(password: str) -> str:
    """Generate a bcrypt hash for the given password."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def authenticate(username: str, password: str):
    """
    Authenticate a user by username and password.
    Returns a full user dict on success, else None.
    """
    conn = get_connection()
    if not conn:
        return None

    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
            user = cursor.fetchone()
            if not user:
                return None

            # Block inactive users
            if user["status"] != "Active":
                return None

            # Verify password hash
            if not verify_password(password, user["password_hash"]):
                return None

            # Update last login
            cursor.execute(
                "UPDATE users SET last_login = NOW() WHERE id = %s",
                (user["id"],),
            )
            conn.commit()

            # Return sanitized user dict
            return {
                "id": user["id"],
                "username": user["username"],
                "role": user["role"],
                "status": user["status"],
                "last_login": user["last_login"],
            }

    except pymysql.MySQLError as e:
        print("Database error during authentication:", e)
        return None

    finally:
        conn.close()
