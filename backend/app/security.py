import base64
import hashlib
import hmac
import secrets
from datetime import timedelta

from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request

from .config import settings
from .db import get_db, now
from .models import LoginSession, Setting, User


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
    return "pbkdf2$600000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def password_valid(password, stored):
    try:
        _, iterations, salt, expected = stored.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(actual, base64.b64decode(expected))
    except (ValueError, TypeError):
        return False


def encrypt(value):
    return Fernet(settings.encryption_key.encode()).encrypt(value.encode()).decode()


def decrypt(value):
    return Fernet(settings.encryption_key.encode()).decrypt(value.encode()).decode()


def secret_value(db, key, fallback=""):
    stored = db.get(Setting, key)
    return decrypt(stored.value["encrypted"]) if stored else fallback


def setting_value(db, key, fallback=None):
    stored = db.get(Setting, key)
    return stored.value["value"] if stored else fallback


def store_setting(db, key, value, confidential=False):
    record = db.get(Setting, key)
    content = {"encrypted": encrypt(value)} if confidential else {"value": value}
    if record:
        record.value = content
    else:
        db.add(Setting(key=key, value=content))


def authenticate(request: Request, db=Depends(get_db)):
    token = request.cookies.get("mf_session", "")
    session = db.get(LoginSession, hashlib.sha256(token.encode()).hexdigest()) if token else None
    if not session or session.expires_at <= now():
        raise HTTPException(401, "Please sign in.")
    user = db.get(User, session.user_id)
    if not user or not user.active:
        raise HTTPException(401, "Account unavailable.")
    if request.method not in ["GET", "HEAD", "OPTIONS"]:
        if not hmac.compare_digest(request.headers.get("X-CSRF-Token", ""), session.csrf):
            raise HTTPException(403, "Session verification failed. Refresh and try again.")
    request.state.session = session
    return user


def administrator(user=Depends(authenticate)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required.")
    return user


def manager(user=Depends(authenticate)):
    if user.role not in ["admin", "manager"]:
        raise HTTPException(403, "Campaign manager access required.")
    return user


def create_session(db, user):
    token = secrets.token_urlsafe(32)
    session = LoginSession(
        id=hashlib.sha256(token.encode()).hexdigest(),
        user_id=user.id,
        csrf=secrets.token_urlsafe(32),
        expires_at=now() + timedelta(hours=settings.session_hours),
    )
    db.add(session)
    return token, session
