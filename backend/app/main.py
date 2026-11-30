import hashlib
import hmac
import json
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .api import router
from .bootstrap import initialize
from .catalogue import CATALOGUE
from .config import ROOT, WHATSAPP_WEBHOOK_PATH, settings
from .db import SessionLocal, get_db, now
from .models import Job, LoginAttempt, LoginSession, User, WebhookEvent
from .security import authenticate, create_session, password_valid, secret_value, setting_value


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(title="Money Friend API", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_hosts,
)


@app.middleware("http")
async def browser_security(request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method not in ["GET", "HEAD", "OPTIONS"]
        and request.url.path != WHATSAPP_WEBHOOK_PATH
        and origin
    ):
        with SessionLocal() as db:
            public = setting_value(db, "public_base_url", settings.public_base_url)
        if origin not in {
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:8001",
            "http://127.0.0.1:8001",
            public,
        }:
            return Response("Origin not allowed", status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok", "service": "Money Friend"}


@app.get("/brand/logo.png")
def brand():
    return FileResponse(ROOT / "assets/brand/money-friend-logo-original.png")


@app.get("/media/{campaign_key}/{language}")
def media(campaign_key: str, language: str):
    campaign = CATALOGUE["campaigns"].get(campaign_key)
    if not campaign or language not in campaign["languages"]:
        raise HTTPException(404, "Image unavailable.")
    opening = campaign["languages"][language]
    if opening.get("header_format") == "NONE":
        raise HTTPException(404, "This campaign has no image header.")
    path = ROOT / opening["media_path"]
    if not path.exists():
        raise HTTPException(404, "Image not prepared yet.")
    return FileResponse(path)


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=512)


@app.post("/api/auth/login")
def login(body: Login, request: Request, response: Response, db=Depends(get_db)):
    ip = request.client.host
    failures = db.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.ip == ip, LoginAttempt.created_at > now() - timedelta(minutes=15))
    )
    if failures >= 10:
        raise HTTPException(429, "Too many sign-in attempts. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.email == body.email.strip().lower(), User.active.is_(True)))
    if not user or not password_valid(body.password, user.password_hash):
        db.add(LoginAttempt(ip=ip))
        db.commit()
        raise HTTPException(401, "Email or password is incorrect.")
    token, session = create_session(db, user)
    db.commit()
    response.set_cookie(
        "mf_session",
        token,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        max_age=settings.session_hours * 3600,
    )
    return {
        "user": {"id": user.id, "email": user.email, "name": user.name, "role": user.role},
        "csrf": session.csrf,
    }


@app.get("/api/auth/me")
def me(request: Request, user=Depends(authenticate)):
    return {
        "user": {"id": user.id, "email": user.email, "name": user.name, "role": user.role},
        "csrf": request.state.session.csrf,
    }


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, user=Depends(authenticate), db=Depends(get_db)):
    session = db.get(LoginSession, request.state.session.id)
    if session:
        db.delete(session)
        db.commit()
    response.delete_cookie("mf_session")
    return {"ok": True}


@app.get(WHATSAPP_WEBHOOK_PATH)
def verify_webhook(request: Request, db=Depends(get_db)):
    expected = secret_value(db, "webhook_verify_token", settings.webhook_verify_token)
    supplied = request.query_params.get("hub.verify_token", "")
    if (
        not expected
        or request.query_params.get("hub.mode") != "subscribe"
        or not hmac.compare_digest(expected, supplied)
    ):
        raise HTTPException(403, "Webhook verification failed.")
    challenge = request.query_params.get("hub.challenge", "")
    if not challenge or len(challenge) > 1024:
        raise HTTPException(400, "Invalid challenge.")
    return PlainTextResponse(challenge)


@app.post(WHATSAPP_WEBHOOK_PATH)
async def receive_webhook(request: Request):
    raw = bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw) > 2 * 1024 * 1024:
            raise HTTPException(413, "Webhook body too large.")
    with SessionLocal() as db:
        app_secret = secret_value(db, "whatsapp_app_secret", settings.whatsapp_app_secret)
    if not app_secret:
        raise HTTPException(503, "Meta app secret has not been configured.")
    signature = "sha256=" + hmac.new(app_secret.encode(), bytes(raw), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, request.headers.get("x-hub-signature-256", "")):
        raise HTTPException(403, "Webhook signature invalid.")
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid JSON.")
    if not isinstance(payload, dict) or payload.get("object") != "whatsapp_business_account":
        raise HTTPException(400, "Unsupported webhook object.")
    event_id = hashlib.sha256(raw).hexdigest()

    def persist():
        with SessionLocal() as db:
            if db.get(WebhookEvent, event_id):
                return
            db.add(WebhookEvent(id=event_id, payload=payload))
            db.add(Job(dedupe_key="webhook:" + event_id, kind="webhook", payload={"event_id": event_id}))
            try:
                db.commit()
            except IntegrityError:
                db.rollback()  # duplicate concurrent delivery

    import anyio

    await anyio.to_thread.run_sync(persist)
    return {"received": True}


app.include_router(router)


frontend_dist = ROOT / "frontend/dist"
if (frontend_dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="dashboard-assets")


@app.get("/")
def dashboard():
    if not (frontend_dist / "index.html").exists():
        raise HTTPException(503, "Dashboard build is not available yet.")
    return FileResponse(frontend_dist / "index.html", headers={"Cache-Control": "no-store"})
