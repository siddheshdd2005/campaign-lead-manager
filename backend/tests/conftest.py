import atexit
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
_test_directory = tempfile.TemporaryDirectory(prefix="monyfriend-tests-")
atexit.register(_test_directory.cleanup)
os.environ.update(
    DATABASE_URL="sqlite:///" + _test_directory.name + "/test.db",
    ADMIN_EMAIL="admin@example.test",
    ADMIN_PASSWORD="test-password-123456",
    WHATSAPP_ACCESS_TOKEN="test-token",
    WHATSAPP_APP_SECRET="test-secret",
    WEBHOOK_VERIFY_TOKEN="test-verify",
    WHATSAPP_SEND_ENABLED="false",
)
from cryptography.fernet import Fernet

os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()

import pytest
from fastapi.testclient import TestClient

from backend.app.config import settings
from backend.app.db import Base, SessionLocal, engine, now
from backend.app.main import app
from backend.app.models import User
from backend.app.security import password_hash, store_setting

_HASH = password_hash(settings.admin_password)


@pytest.fixture(autouse=True)
def database(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        user = User(
            id="test-admin", email=settings.admin_email, name="Test Admin", role="admin", password_hash=_HASH
        )
        db.add(user)
        store_setting(
            db,
            "phone_health",
            {
                "phone_id": settings.whatsapp_phone_number_id,
                "rating": "GREEN",
                "checked_at": now().isoformat(),
                "error": "",
            },
        )
        db.commit()
    monkeypatch.setattr(settings, "whatsapp_send_enabled", False)
    yield


@pytest.fixture
def client():
    with TestClient(app) as client:
        r = client.post(
            "/api/auth/login", json={"email": settings.admin_email, "password": settings.admin_password}
        )
        assert r.status_code == 200
        client.headers["X-CSRF-Token"] = r.json()["csrf"]
        yield client
