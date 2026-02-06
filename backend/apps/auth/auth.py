import hashlib
import secrets
from datetime import datetime, timedelta
from pathlib import Path
import json

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials


# Simple file-based user storage
USERS_FILE = Path(__file__).parent.parent.parent.parent / "data" / "users.json"
SESSIONS_FILE = Path(__file__).parent.parent.parent.parent / "data" / "sessions.json"

# Session duration
SESSION_DURATION_HOURS = 24

security = HTTPBearer(auto_error=False)


def _hash_password(password: str, salt: str) -> str:
    """Hash a password with salt."""
    return hashlib.sha256(f"{salt}{password}".encode()).hexdigest()


def _load_users() -> dict:
    """Load users from file."""
    if USERS_FILE.exists():
        return json.loads(USERS_FILE.read_text())
    return {}


def _save_users(users: dict):
    """Save users to file."""
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USERS_FILE.write_text(json.dumps(users, indent=2))


def _load_sessions() -> dict:
    """Load sessions from file."""
    if SESSIONS_FILE.exists():
        return json.loads(SESSIONS_FILE.read_text())
    return {}


def _save_sessions(sessions: dict):
    """Save sessions to file."""
    SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SESSIONS_FILE.write_text(json.dumps(sessions, indent=2))


def init_admin_user():
    """Initialize default admin user if no users exist."""
    users = _load_users()
    if not users:
        salt = secrets.token_hex(16)
        # Default password is "admin" - should be changed!
        password_hash = _hash_password("admin", salt)
        users["admin"] = {
            "username": "admin",
            "password_hash": password_hash,
            "salt": salt,
            "role": "admin",
            "created_at": datetime.now().isoformat(),
        }
        _save_users(users)
        print("Created default admin user (username: admin, password: admin)")
        print("IMPORTANT: Change the default password!")


def verify_password(username: str, password: str) -> bool:
    """Verify a user's password."""
    users = _load_users()
    if username not in users:
        return False

    user = users[username]
    password_hash = _hash_password(password, user["salt"])
    return password_hash == user["password_hash"]


def create_session(username: str) -> str:
    """Create a new session for a user."""
    sessions = _load_sessions()
    token = secrets.token_urlsafe(32)

    sessions[token] = {
        "username": username,
        "created_at": datetime.now().isoformat(),
        "expires_at": (datetime.now() + timedelta(hours=SESSION_DURATION_HOURS)).isoformat(),
    }
    _save_sessions(sessions)
    return token


def get_session(token: str) -> dict | None:
    """Get session data if valid."""
    sessions = _load_sessions()
    if token not in sessions:
        return None

    session = sessions[token]
    expires_at = datetime.fromisoformat(session["expires_at"])

    if datetime.now() > expires_at:
        # Session expired, remove it
        del sessions[token]
        _save_sessions(sessions)
        return None

    return session


def delete_session(token: str):
    """Delete a session (logout)."""
    sessions = _load_sessions()
    if token in sessions:
        del sessions[token]
        _save_sessions(sessions)


def get_user(username: str) -> dict | None:
    """Get user data."""
    users = _load_users()
    return users.get(username)


def change_password(username: str, new_password: str) -> bool:
    """Change a user's password."""
    users = _load_users()
    if username not in users:
        return False

    salt = secrets.token_hex(16)
    password_hash = _hash_password(new_password, salt)
    users[username]["password_hash"] = password_hash
    users[username]["salt"] = salt
    _save_users(users)
    return True


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
) -> dict | None:
    """Get current user from token (optional auth)."""
    if not credentials:
        return None

    session = get_session(credentials.credentials)
    if not session:
        return None

    user = get_user(session["username"])
    return user


async def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
) -> dict:
    """Require authentication."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    session = get_session(credentials.credentials)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = get_user(session["username"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


async def require_admin(user: dict = Depends(require_auth)) -> dict:
    """Require admin role."""
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user
