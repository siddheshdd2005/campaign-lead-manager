import copy
import csv
import hashlib
import io
import json
import re
import secrets
import time
from datetime import timedelta
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from .campaigns import audience, metrics
from .catalogue import CATALOGUE
from .config import ROOT, WHATSAPP_WEBHOOK_PATH, settings
from .db import SessionLocal, get_db, now
from .flows import action_id, inbound, node_content
from .health import refresh_phone_health
from .imports import enqueue, phone_number
from .inbox import inbox_events, inbox_rows
from .models import (
    Audit,
    Campaign,
    Conversation,
    Customer,
    ImportBatch,
    ImportRow,
    Job,
    Lead,
    LeadNote,
    Message,
    Recipient,
    TemplateBinding,
    User,
)
from .security import (
    administrator,
    authenticate,
    manager,
    password_hash,
    secret_value,
    setting_value,
    store_setting,
)
from .whatsapp import ProviderError, WhatsApp, validate_template

router = APIRouter(prefix="/api")


def obj(record, fields):
    return {k: getattr(record, k) for k in fields.split()}


def audit(db, user, action, target="", details=None):
    db.add(Audit(user_id=user.id, action=action, target=target, details=details or {}))


def get_or_404(db, cls, id):
    record = db.get(cls, id)
    if not record:
        raise HTTPException(404, "Record not found.")
    return record


def conversation_access(db, user, conversation):
    if user.role == "executive" and conversation.assigned_to != user.id:
        raise HTTPException(403, "This conversation is not assigned to you.")


@router.get("/catalogue")
def catalogue(user=Depends(authenticate), db=Depends(get_db)):
    bindings = db.scalars(select(TemplateBinding)).all()
    return {
        "version": CATALOGUE["version"],
        "campaigns": list(CATALOGUE["campaigns"].values()),
        "nodes": CATALOGUE["nodes"],
        "product_start": CATALOGUE["product_start"],
        "selection_products": CATALOGUE["selection_products"],
        "bindings": [
            obj(
                x,
                "id campaign_key language template_name meta_language status media_id checked_at match_error",
            )
            for x in bindings
        ],
    }


@router.get("/overview")
def overview(user=Depends(authenticate), db=Depends(get_db)):
    if user.role == "executive":
        return {
            "customers": None,
            "campaigns": None,
            "leads": db.scalar(select(func.count()).select_from(Lead).where(Lead.assigned_to == user.id)),
            "messages": {},
            "daily": [],
            "jobs": {},
            "sending_enabled": settings.whatsapp_send_enabled,
        }
    messages = dict(db.execute(select(Message.state, func.count()).group_by(Message.state)).all())
    return {
        "customers": db.scalar(select(func.count()).select_from(Customer)),
        "campaigns": db.scalar(select(func.count()).select_from(Campaign)),
        "leads": db.scalar(select(func.count()).select_from(Lead)),
        "messages": messages,
        "jobs": dict(db.execute(select(Job.state, func.count()).group_by(Job.state)).all()),
        "daily": [
            {"date": str(day), "messages": count}
            for day, count in db.execute(
                select(func.date(Message.created_at), func.count())
                .where(Message.created_at > now() - timedelta(days=7))
                .group_by(func.date(Message.created_at))
            ).all()
        ],
        "sending_enabled": setting_value(db, "sending_enabled", settings.whatsapp_send_enabled),
        "global_pause": setting_value(db, "global_pause", False),
        "phone_health": setting_value(db, "phone_health", {}),
    }


@router.post("/imports")
def upload_import(file: UploadFile = File(...), user=Depends(manager), db=Depends(get_db)):
    if not file.filename or Path(file.filename).suffix.lower() != ".xlsx":
        raise HTTPException(400, "Upload an .xlsx workbook.")
    directory = ROOT / "data/imports"
    directory.mkdir(exist_ok=True, mode=0o700)
    path = directory / (secrets.token_hex(16) + ".xlsx")
    size = 0
    try:
        with path.open("wb") as target:
            while chunk := file.file.read(65536):
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise HTTPException(413, "Workbook exceeds the upload limit.")
                target.write(chunk)
        path.chmod(0o600)
        batch = ImportBatch(filename=Path(file.filename).name[:250], path=str(path), user_id=user.id)
        db.add(batch)
        db.flush()
        enqueue(db, "inspect:" + batch.id, "inspect_import", {"batch_id": batch.id})
        audit(db, user, "import.upload", batch.id)
        db.commit()
        return obj(batch, "id filename status")
    except Exception:
        path.unlink(missing_ok=True)
        raise


@router.get("/import-template.xlsx")
def download_import_template(user=Depends(manager)):
    return FileResponse(
        ROOT / "assets" / "monyfriend-recipients.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="monyfriend-recipients.xlsx",
    )


class LabStart(BaseModel):
    campaign_key: str
    language: Literal["en", "hi"] = "en"


@router.post("/test-lab")
def start_test_lab(body: LabStart, user=Depends(manager), db=Depends(get_db)):
    definition = CATALOGUE["campaigns"].get(body.campaign_key)
    if not definition:
        raise HTTPException(400, "Choose a valid campaign.")
    if body.language not in definition["languages"]:
        raise HTTPException(400, "This campaign opening is not available in the selected language.")
    # Reserved synthetic number; the simulation path never invokes Meta or contacts a real recipient.
    customer = Customer(
        phone="+999" + str(secrets.randbelow(10**15)).zfill(15),
        name="Test · " + definition["title"],
        language=body.language,
    )
    db.add(customer)
    db.flush()
    conversation = Conversation(
        customer_id=customer.id,
        language=body.language,
        mode="simulation",
        product=definition.get(
            "product", body.campaign_key if body.campaign_key in CATALOGUE["product_start"] else ""
        ),
        flow_snapshot={**copy.deepcopy(CATALOGUE), "source_campaign": body.campaign_key},
    )
    db.add(conversation)
    db.flush()
    content = definition["languages"][body.language]
    db.add(
        Message(
            customer_id=customer.id,
            conversation_id=conversation.id,
            direction="outbound",
            kind="template",
            body=content["body"],
            state="simulated",
            dedupe_key="lab:" + conversation.id,
            payload={
                "options": content["options"],
                "image": ("/media/" + body.campaign_key + "/" + body.language)
                if content.get("header_format", "IMAGE") != "NONE"
                else "",
                "footer": content["footer"],
                "version": 0,
            },
        )
    )
    audit(
        db,
        user,
        "flow.simulate",
        conversation.id,
        {"campaign_key": body.campaign_key, "language": body.language},
    )
    db.commit()
    return {"conversation_id": conversation.id}


@router.get("/imports")
def imports(user=Depends(manager), db=Depends(get_db)):
    return [
        obj(b, "id filename status worksheets mapping summary error created_at")
        for b in db.scalars(select(ImportBatch).order_by(ImportBatch.created_at.desc()).limit(100))
    ]


@router.get("/imports/{batch_id}")
def import_detail(batch_id: str, user=Depends(manager), db=Depends(get_db)):
    batch = get_or_404(db, ImportBatch, batch_id)
    return {
        **obj(batch, "id filename status worksheets mapping summary error created_at"),
        "rows": [
            obj(r, "row_number name phone language reason")
            for r in db.scalars(
                select(ImportRow)
                .where(ImportRow.batch_id == batch_id)
                .order_by(ImportRow.row_number)
                .limit(100)
            )
        ],
    }


class Mapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    worksheet: str
    columns: dict[str, int | None]


@router.post("/imports/{batch_id}/validate")
def map_import(batch_id: str, body: Mapping, user=Depends(manager), db=Depends(get_db)):
    batch = get_or_404(db, ImportBatch, batch_id)
    if batch.status != "awaiting_mapping":
        raise HTTPException(409, "Upload a new batch to revise an already validated import.")
    headers = batch.worksheets.get(body.worksheet)
    if headers is None or body.columns.get("phone") is None:
        raise HTTPException(400, "Select a worksheet and a phone column.")
    if any(v is not None and (v < 0 or v >= len(headers)) for v in body.columns.values()):
        raise HTTPException(400, "Invalid column mapping.")
    if set(body.columns) - {
        "name",
        "phone",
        "language",
    }:
        raise HTTPException(400, "Unsupported mapping field.")
    if len(set(v for v in body.columns.values() if v is not None)) != len(
        [v for v in body.columns.values() if v is not None]
    ):
        raise HTTPException(400, "Map each column to only one field.")
    batch.mapping, batch.status = body.model_dump(), "validating"
    enqueue(db, "validate:" + batch.id, "validate_import", {"batch_id": batch.id})
    audit(db, user, "import.validate", batch.id)
    db.commit()
    return {"status": batch.status}


class Preview(BaseModel):
    batch_id: str
    campaign_key: str
    default_language: Literal["en", "hi"] = "en"
    mode: Literal["simulation", "live"] = "live"
    test_campaign: bool = False


def prepare_preview(db, body):
    batch = get_or_404(db, ImportBatch, body.batch_id)
    if batch.status != "ready" or body.campaign_key not in CATALOGUE["campaigns"]:
        raise HTTPException(400, "Choose a validated import and one campaign.")
    if body.test_campaign and body.mode != "live":
        raise HTTPException(
            400, "Internal-test campaigns use live mode; use the simulator for offline tests."
        )
    result = audience(
        db, body.batch_id, body.campaign_key, body.default_language, body.mode, body.test_campaign
    )
    bindings = {
        b.language: obj(b, "template_name meta_language media_id status match_error")
        for b in db.scalars(select(TemplateBinding).where(TemplateBinding.campaign_key == body.campaign_key))
    }
    hash_input = {
        "request": body.model_dump(),
        "included": result["included"],
        "excluded": result["excluded"],
        "bindings": bindings,
        "content_hash": CATALOGUE["content_hash"],
    }
    result["preview_hash"] = hashlib.sha256(json.dumps(hash_input, sort_keys=True).encode()).hexdigest()
    result["bindings"] = bindings
    return result


@router.post("/campaigns/preview")
def preview(body: Preview, user=Depends(manager), db=Depends(get_db)):
    return prepare_preview(db, body)


class Launch(Preview):
    launch_key: str = Field(min_length=8, max_length=100)
    preview_hash: str
    accept_exclusions: bool = False


@router.post("/campaigns")
def launch(body: Launch, user=Depends(manager), db=Depends(get_db)):
    existing = db.scalar(select(Campaign).where(Campaign.launch_key == body.launch_key))
    if existing:
        if (
            existing.batch_id != body.batch_id
            or existing.campaign_key != body.campaign_key
            or existing.mode != body.mode
            or existing.default_language != body.default_language
            or existing.snapshot.get("test_campaign", False) != body.test_campaign
        ):
            raise HTTPException(409, "This launch key was used for a different campaign.")
        return {"id": existing.id, "reused": True}
    result = prepare_preview(db, Preview(**body.model_dump()))
    if result["preview_hash"] != body.preview_hash:
        raise HTTPException(409, "Audience or template changed. Preview again before launching.")
    if not result["eligible"]:
        raise HTTPException(400, "No eligible recipients.")
    if result["excluded_count"] and not body.accept_exclusions:
        raise HTTPException(400, "Review exclusions and explicitly accept the eligible subset.")
    snapshot = {
        **copy.deepcopy(CATALOGUE),
        "bindings": result["bindings"],
        "test_campaign": body.test_campaign,
    }
    campaign = Campaign(
        launch_key=body.launch_key,
        title=CATALOGUE["campaigns"][body.campaign_key]["title"],
        campaign_key=body.campaign_key,
        batch_id=body.batch_id,
        default_language=body.default_language,
        mode=body.mode,
        snapshot=snapshot,
        user_id=user.id,
    )
    db.add(campaign)
    try:
        db.flush()
        for person in result["included"]:
            recipient = Recipient(
                campaign_id=campaign.id, customer_id=person["customer_id"], language=person["language"]
            )
            db.add(recipient)
            db.flush()
            enqueue(db, "opening:" + recipient.id, "opening", {"recipient_id": recipient.id})
        audit(
            db, user, "campaign.launch", campaign.id, {"mode": campaign.mode, "eligible": result["eligible"]}
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Campaign).where(Campaign.launch_key == body.launch_key))
        if existing:
            return {"id": existing.id, "reused": True}
        raise
    return {"id": campaign.id, "reused": False}


@router.get("/campaigns")
def campaigns(user=Depends(manager), db=Depends(get_db)):
    result = []
    for c in db.scalars(select(Campaign).order_by(Campaign.created_at.desc()).limit(100)):
        counts = metrics(db, c.id)
        result.append(
            {
                **obj(c, "id title campaign_key mode state created_at"),
                "test_campaign": c.snapshot.get("test_campaign", False),
                "counts": counts,
                "sending_complete": not any(counts.get(s, 0) for s in ["queued", "prepared", "sending"]),
                "responses": db.scalar(
                    select(func.count())
                    .select_from(Recipient)
                    .where(Recipient.campaign_id == c.id, Recipient.responded.is_(True))
                ),
            }
        )
    return result


@router.post("/campaigns/{campaign_id}/{action}")
def control_campaign(campaign_id: str, action: str, user=Depends(manager), db=Depends(get_db)):
    if action not in ["pause", "resume"]:
        raise HTTPException(400, "Invalid campaign action.")
    campaign = get_or_404(db, Campaign, campaign_id)
    campaign.state = "paused" if action == "pause" else "running"
    audit(db, user, "campaign." + action, campaign.id)
    db.commit()
    return {"state": campaign.state}


@router.get("/customers")
def customers(q: str = "", limit: int = 100, user=Depends(manager), db=Depends(get_db)):
    query = select(Customer)
    q = q.strip()[:100]
    if q:
        matches = Customer.name.icontains(q, autoescape=True)
        if re.fullmatch(r"[0-9+().\s-]+", q):
            digits = re.sub(r"[^0-9]", "", q)
            if digits:
                matches = matches | Customer.phone.contains(digits, autoescape=True)
                query = query.order_by((Customer.phone == f"+{digits}").desc())
        query = query.where(matches)
    return [
        obj(x, "id name phone language suppressed suppression_reason last_campaign_at last_inbound_at")
        for x in db.scalars(query.order_by(Customer.created_at.desc()).limit(max(1, min(limit, 500))))
    ]


class Suppress(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/customers/{customer_id}/suppress")
def suppress(customer_id: str, body: Suppress, user=Depends(manager), db=Depends(get_db)):
    customer = get_or_404(db, Customer, customer_id)
    customer.suppressed, customer.suppression_reason = True, body.reason
    db.execute(
        update(Recipient)
        .where(Recipient.customer_id == customer.id, Recipient.state.in_(["queued", "prepared"]))
        .values(state="skipped", reason="Opted out")
    )
    db.execute(
        update(Message)
        .where(Message.customer_id == customer.id, Message.state.in_(["queued", "held"]))
        .values(state="cancelled")
    )
    db.execute(
        update(Conversation)
        .where(Conversation.customer_id == customer.id, Conversation.mode == "live")
        .values(state="stopped")
    )
    audit(db, user, "customer.suppress", customer.id)
    db.commit()
    return {"ok": True}


@router.get("/inbox/events")
def live_inbox(request: Request):
    # Authenticate in a short session; do not retain a DB connection for the stream.
    with SessionLocal() as db:
        authenticate(request, db=db)
        session_id = request.state.session.id
    return StreamingResponse(
        inbox_events(request, session_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations")
def conversations(user=Depends(authenticate), db=Depends(get_db)):
    return inbox_rows(db, user)


@router.get("/conversations/{conversation_id}")
def conversation_detail(conversation_id: str, user=Depends(authenticate), db=Depends(get_db)):
    c = get_or_404(db, Conversation, conversation_id)
    conversation_access(db, user, c)
    content = node_content(c)
    return {
        **obj(c, "id product language mode state node answers assigned_to"),
        "customer": obj(db.get(Customer, c.customer_id), "id name phone"),
        "choices": [
            {"label": o["label"], "id": action_id(c, i)} for i, o in enumerate(content.get("options", []))
        ]
        if c.state == "awaiting_reply"
        else [],
        "messages": [
            obj(m, "id direction kind body payload state error created_at")
            for m in db.scalars(
                select(Message).where(Message.conversation_id == c.id).order_by(Message.created_at).limit(500)
            )
        ],
    }


class Simulate(BaseModel):
    text: str = Field(default="", max_length=1000)
    choice_id: str = Field(default="", max_length=256)


@router.post("/conversations/{conversation_id}/simulate")
def simulate(conversation_id: str, body: Simulate, user=Depends(manager), db=Depends(get_db)):
    c = get_or_404(db, Conversation, conversation_id)
    if c.mode != "simulation":
        raise HTTPException(403, "Simulation is only available on simulated conversations.")
    customer = db.get(Customer, c.customer_id)
    event = {
        "id": "simulation.reply." + secrets.token_hex(16),
        "from": customer.phone.lstrip("+"),
        "timestamp": str(int(time.time())),
        "type": "interactive" if body.choice_id else "text",
        "text": {"body": body.text},
        "interactive": {"button_reply": {"id": body.choice_id, "title": body.text}},
    }
    inbound(db, event, mode="simulation", conversation_id=c.id)
    db.commit()
    return {"ok": True}


class AgentReply(BaseModel):
    body: str = Field(min_length=1, max_length=1024)


@router.post("/conversations/{conversation_id}/reply")
def agent_reply(conversation_id: str, body: AgentReply, user=Depends(authenticate), db=Depends(get_db)):
    c = get_or_404(db, Conversation, conversation_id)
    conversation_access(db, user, c)
    customer = db.get(Customer, c.customer_id)
    if c.state in ["stopped", "closed"] or customer.suppressed:
        raise HTTPException(409, "Conversation is stopped or closed.")
    if c.mode == "live" and (
        not customer.last_inbound_at or customer.last_inbound_at < now() - timedelta(hours=24)
    ):
        raise HTTPException(409, "Customer-service window expired. Wait for a customer reply.")
    c.state, c.assigned_to = "human", user.id
    lead = db.scalar(select(Lead).where(Lead.conversation_id == c.id))
    if lead:
        lead.assigned_to = user.id
    db.execute(
        update(Message)
        .where(
            Message.conversation_id == c.id,
            Message.direction == "outbound",
            Message.state.in_(["queued", "held"]),
        )
        .values(state="cancelled")
    )
    message = Message(
        conversation_id=c.id,
        customer_id=c.customer_id,
        direction="outbound",
        kind="agent",
        body=body.body,
        dedupe_key="agent:" + secrets.token_hex(16),
        payload={
            "wire": {
                "messaging_product": "whatsapp",
                "to": customer.phone.lstrip("+"),
                "type": "text",
                "text": {"body": body.body},
            }
        },
    )
    db.add(message)
    db.flush()
    enqueue(db, "send:" + message.id, "send", {"message_id": message.id})
    audit(db, user, "conversation.reply", c.id)
    db.commit()
    return {"id": message.id}


@router.post("/conversations/{conversation_id}/close")
def close_conversation(conversation_id: str, user=Depends(authenticate), db=Depends(get_db)):
    c = get_or_404(db, Conversation, conversation_id)
    conversation_access(db, user, c)
    c.state = "closed"
    audit(db, user, "conversation.close", c.id)
    db.commit()
    return {"ok": True}


@router.get("/leads")
def leads(user=Depends(authenticate), db=Depends(get_db)):
    query = select(Lead).order_by(Lead.created_at.desc())
    if user.role == "executive":
        query = query.where(Lead.assigned_to == user.id)
    return [
        {
            **obj(
                lead, "id conversation_id product status contact_preference answers assigned_to created_at"
            ),
            "mode": db.get(Conversation, lead.conversation_id).mode,
            "customer": obj(db.get(Customer, lead.customer_id), "name phone"),
            "notes": [
                obj(n, "body created_at user_id")
                for n in db.scalars(
                    select(LeadNote).where(LeadNote.lead_id == lead.id).order_by(LeadNote.created_at)
                )
            ],
        }
        for lead in db.scalars(query.limit(500))
    ]


class LeadUpdate(BaseModel):
    status: Literal[
        "New Lead",
        "Interested",
        "Callback Required",
        "Assigned to Executive",
        "Contacted",
        "Converted",
        "Not Interested",
    ]
    assigned_to: str | None = None
    note: str = Field(default="", max_length=2000)


@router.patch("/leads/{lead_id}")
def update_lead(lead_id: str, body: LeadUpdate, user=Depends(authenticate), db=Depends(get_db)):
    lead = get_or_404(db, Lead, lead_id)
    c = db.get(Conversation, lead.conversation_id)
    conversation_access(db, user, c)
    if user.role == "executive" and body.assigned_to != user.id:
        raise HTTPException(403, "Managers control assignment.")
    if body.assigned_to:
        assignee = get_or_404(db, User, body.assigned_to)
        if not assignee.active:
            raise HTTPException(400, "Assignee is inactive.")
    lead.status, lead.assigned_to, c.assigned_to = body.status, body.assigned_to, body.assigned_to
    if body.note.strip():
        db.add(LeadNote(lead_id=lead.id, user_id=user.id, body=body.note.strip()))
    audit(db, user, "lead.update", lead.id, {"status": body.status})
    db.commit()
    return {"ok": True}


@router.get("/users")
def users(user=Depends(authenticate), db=Depends(get_db)):
    if user.role == "executive":
        return [obj(user, "id name role")]
    return [obj(u, "id name email role active") for u in db.scalars(select(User))]


class NewUser(BaseModel):
    email: str = Field(max_length=254)
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=512)
    role: Literal["manager", "executive"]


@router.post("/users")
def new_user(body: NewUser, user=Depends(administrator), db=Depends(get_db)):
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", body.email):
        raise HTTPException(400, "Enter a valid email.")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "Email already exists.")
    record = User(
        email=body.email.lower(), name=body.name, role=body.role, password_hash=password_hash(body.password)
    )
    db.add(record)
    db.flush()
    audit(db, user, "user.create", record.id)
    db.commit()
    return {"id": record.id}


@router.get("/settings")
def get_settings(user=Depends(administrator), db=Depends(get_db)):
    public = setting_value(db, "public_base_url", settings.public_base_url)
    return {
        "public_base_url": public,
        "callback_url": public.rstrip("/") + WHATSAPP_WEBHOOK_PATH if public else "",
        "verify_token": secret_value(db, "webhook_verify_token", settings.webhook_verify_token),
        "phone_number_id": secret_value(db, "whatsapp_phone_number_id", settings.whatsapp_phone_number_id),
        "waba_id": secret_value(db, "whatsapp_waba_id", settings.whatsapp_waba_id),
        "app_secret_configured": bool(secret_value(db, "whatsapp_app_secret", settings.whatsapp_app_secret)),
        "access_token_configured": bool(
            secret_value(db, "whatsapp_access_token", settings.whatsapp_access_token)
        ),
        "sending_enabled": setting_value(db, "sending_enabled", settings.whatsapp_send_enabled),
        "test_recipient_phones": setting_value(db, "test_recipient_phones", []),
        "phone_health": setting_value(db, "phone_health", {}),
        "graph_version": settings.graph_api_version,
        "global_pause": setting_value(db, "global_pause", False),
        "general_subtypes_confirmed": setting_value(
            db, "general_subtypes_confirmed", settings.general_insurance_subtypes_confirmed
        ),
    }


class Integration(BaseModel):
    public_base_url: str = Field(default="", max_length=500)
    app_secret: str = Field(default="", max_length=1000)
    access_token: str = Field(default="", max_length=5000)
    phone_number_id: str = Field(max_length=50)
    waba_id: str = Field(max_length=50)
    global_pause: bool = False
    sending_enabled: bool = False
    test_recipient_phones: list[str] = Field(default_factory=list, max_length=10)
    general_subtypes_confirmed: bool = False


@router.put("/settings")
def save_settings(body: Integration, user=Depends(administrator), db=Depends(get_db)):
    if body.public_base_url and not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::\d+)?", body.public_base_url):
        raise HTTPException(400, "Use an HTTPS origin without a path.")
    if not body.phone_number_id.isdigit() or not body.waba_id.isdigit():
        raise HTTPException(400, "Meta account IDs must contain digits.")
    try:
        test_phones = sorted({phone_number(phone) for phone in body.test_recipient_phones})
    except ValueError as exc:
        raise HTTPException(400, "Invalid internal test number: " + str(exc))
    store_setting(db, "test_recipient_phones", test_phones)
    if body.sending_enabled and not (
        (body.app_secret or secret_value(db, "whatsapp_app_secret", settings.whatsapp_app_secret))
        and (body.access_token or secret_value(db, "whatsapp_access_token", settings.whatsapp_access_token))
    ):
        raise HTTPException(400, "Configure both Meta credentials before enabling live sending.")
    for key in ["public_base_url", "global_pause", "general_subtypes_confirmed", "sending_enabled"]:
        store_setting(db, key, getattr(body, key))
    for key, value in [
        ("whatsapp_app_secret", body.app_secret),
        ("whatsapp_access_token", body.access_token),
        ("whatsapp_phone_number_id", body.phone_number_id),
        ("whatsapp_waba_id", body.waba_id),
    ]:
        if value:
            store_setting(db, key, value, confidential=True)
    audit(db, user, "integration.update")  # never include secrets in audit
    db.commit()
    return {"ok": True}


class BindingUpdate(BaseModel):
    template_name: str = Field(pattern=r"^[a-z0-9_]{1,100}$")
    meta_language: str = Field(pattern=r"^[a-z]{2}(?:_[A-Z]{2})?$")


@router.put("/bindings/{binding_id}")
def update_binding(binding_id: str, body: BindingUpdate, user=Depends(administrator), db=Depends(get_db)):
    binding = get_or_404(db, TemplateBinding, binding_id)
    binding.template_name, binding.meta_language = body.template_name, body.meta_language
    binding.status, binding.checked_at, binding.match_error = "NOT_SYNCED", None, ""
    audit(db, user, "template.remap", binding.id)
    db.commit()
    return {"ok": True}


@router.post("/templates/sync")
def sync_templates(user=Depends(administrator), db=Depends(get_db)):
    try:
        records = WhatsApp(db).templates()
    except ProviderError as exc:
        raise HTTPException(502, str(exc))
    indexed = {(r["name"], r["language"]): r for r in records}
    for binding in db.scalars(select(TemplateBinding)):
        record = indexed.get((binding.template_name, binding.meta_language))
        binding.status, binding.checked_at = (record["status"] if record else "NOT_FOUND"), now()
        expected = CATALOGUE["campaigns"][binding.campaign_key]["languages"][binding.language]
        binding.match_error = (
            validate_template(record, expected) if record else "Template name/language not found in WABA."
        )
    audit(db, user, "templates.sync")
    db.commit()
    return {"count": len(records)}


@router.post("/bindings/{binding_id}/media")
def upload_media(binding_id: str, user=Depends(administrator), db=Depends(get_db)):
    binding = get_or_404(db, TemplateBinding, binding_id)
    opening = CATALOGUE["campaigns"][binding.campaign_key]["languages"][binding.language]
    if opening.get("header_format", "IMAGE") == "NONE":
        raise HTTPException(400, "This template has no image header; no upload is required.")
    path = ROOT / opening["media_path"]
    if not path.exists():
        raise HTTPException(400, "Prepared media file is missing.")
    try:
        binding.media_id = WhatsApp(db).upload_image(path)
    except ProviderError as exc:
        raise HTTPException(502, str(exc))
    audit(db, user, "media.upload", binding.id)
    db.commit()
    return {"ok": True}


def csv_response(rows, columns, filename):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        safe = {}
        for key in columns:
            value = str(row.get(key, ""))
            safe[key] = "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
        writer.writerow(safe)
    return Response(
        "\ufeff" + stream.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="' + filename + '"'},
    )


@router.get("/reports/leads.csv")
def export_leads(user=Depends(manager), db=Depends(get_db)):
    rows = []
    for lead in db.scalars(select(Lead).order_by(Lead.created_at.desc())):
        c = db.get(Customer, lead.customer_id)
        rows.append(
            {
                "name": c.name,
                "phone": c.phone,
                "product": lead.product,
                "status": lead.status,
                "contact_preference": lead.contact_preference,
                "answers": json.dumps(lead.answers, ensure_ascii=False),
                "campaign_id": lead.campaign_id,
                "mode": db.get(Conversation, lead.conversation_id).mode,
            }
        )
    return csv_response(
        rows,
        ["name", "phone", "product", "status", "contact_preference", "answers", "campaign_id", "mode"],
        "leads.csv",
    )


@router.get("/reports/exclusions.csv")
def export_exclusions(
    batch_id: str,
    campaign_key: str,
    default_language: Literal["en", "hi"] = "en",
    mode: Literal["simulation", "live"] = "simulation",
    test_campaign: bool = False,
    user=Depends(manager),
    db=Depends(get_db),
):
    result = prepare_preview(
        db,
        Preview(
            batch_id=batch_id,
            campaign_key=campaign_key,
            default_language=default_language,
            mode=mode,
            test_campaign=test_campaign,
        ),
    )
    return csv_response(result["excluded"], ["row_number", "name", "phone", "reason"], "exclusions.csv")


@router.get("/audit")
def audit_log(user=Depends(administrator), db=Depends(get_db)):
    return [
        obj(x, "id user_id action target details created_at")
        for x in db.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(100))
    ]


@router.post("/phone-health/refresh")
def refresh_health(user=Depends(administrator), db=Depends(get_db)):
    health = refresh_phone_health(db)
    audit(db, user, "phone.quality_check", details={"rating": health["rating"]})
    db.commit()
    return health
