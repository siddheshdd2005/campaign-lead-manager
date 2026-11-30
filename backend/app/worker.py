import copy
import logging
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy import case, select

from .bootstrap import initialize
from .campaigns import exclusion, test_recipient_allowed
from .config import settings
from .db import SessionLocal, now
from .flows import action_id, apply_delivery, process_webhook
from .health import refresh_phone_health
from .imports import cleanup_batch_file, enqueue, inspect_batch, validate_batch
from .models import (
    Campaign,
    Conversation,
    Customer,
    ImportBatch,
    Job,
    Message,
    Recipient,
    Setting,
    WebhookEvent,
)
from .security import secret_value, setting_value, store_setting
from .template_refresh import TemplateRefreshPending, campaign_readiness
from .whatsapp import ProviderError, WhatsApp

logger = logging.getLogger("monyfriend.worker")


class Later(Exception):
    def __init__(self, seconds=5):
        self.seconds = seconds


def reserve_send_slot(db):
    record = db.scalar(select(Setting).where(Setting.key == "send_slot").with_for_update())
    if not record:
        store_setting(db, "send_slot", now().isoformat())
        db.flush()
        record = db.get(Setting, "send_slot")
    from datetime import datetime

    due = datetime.fromisoformat(record.value["value"])
    if due > now():
        raise Later(max((due - now()).total_seconds(), 0.1))
    record.value = {"value": (now() + timedelta(seconds=settings.send_interval_seconds)).isoformat()}


def prepare_opening(db, recipient_id):
    recipient = db.get(Recipient, recipient_id)
    if not recipient or recipient.state != "queued":
        return
    campaign = db.get(Campaign, recipient.campaign_id)
    if campaign.state == "paused":
        raise Later()
    customer = db.scalar(select(Customer).where(Customer.id == recipient.customer_id).with_for_update())
    definition = campaign.snapshot["campaigns"][campaign.campaign_key]
    test_campaign = campaign.snapshot.get("test_campaign", False)
    reason = (
        "Internal test recipient removed"
        if test_campaign and not test_recipient_allowed(db, customer)
        else ""
    )
    reason = (
        reason
        or exclusion(db, customer, mode=campaign.mode, frequency=not test_campaign)
        or campaign_readiness(db, campaign, recipient.language)
    )
    if reason:
        recipient.state, recipient.reason = "skipped", reason
        return
    recipient.reason = ""
    flow = {**copy.deepcopy(campaign.snapshot), "source_campaign": campaign.campaign_key}
    conversation = Conversation(
        customer_id=customer.id,
        campaign_id=campaign.id,
        recipient_id=recipient.id,
        mode=campaign.mode,
        language=recipient.language,
        node="opening",
        flow_snapshot=flow,
        product=definition.get(
            "product", campaign.campaign_key if campaign.campaign_key in flow["product_start"] else ""
        ),
    )
    db.add(conversation)
    db.flush()
    binding = flow["bindings"][recipient.language]
    opening = definition["languages"][recipient.language]
    components = []
    if opening.get("header_format", "IMAGE") != "NONE":
        components.append(
            {
                "type": "header",
                "parameters": [{"type": "image", "image": {"id": binding["media_id"] or "simulation-image"}}],
            }
        )
    for index in range(len(opening["options"])):
        components.append(
            {
                "type": "button",
                "sub_type": "quick_reply",
                "index": str(index),
                "parameters": [{"type": "payload", "payload": action_id(conversation, index)}],
            }
        )
    wire = {
        "messaging_product": "whatsapp",
        "to": customer.phone.lstrip("+"),
        "type": "template",
        "template": {
            "name": binding["template_name"],
            "language": {"code": binding["meta_language"]},
            "components": components,
        },
    }
    message = Message(
        conversation_id=conversation.id,
        recipient_id=recipient.id,
        customer_id=customer.id,
        direction="outbound",
        kind="template",
        body=opening["body"],
        dedupe_key="opening:" + recipient.id,
        payload={
            "wire": wire,
            "options": opening["options"],
            "image": ("/media/" + campaign.campaign_key + "/" + recipient.language)
            if opening.get("header_format", "IMAGE") != "NONE"
            else "",
            "footer": opening["footer"],
            "version": 0,
        },
    )
    db.add(message)
    db.flush()
    recipient.state = "prepared"
    enqueue(db, "send:" + message.id, "send", {"message_id": message.id})


def send_message(db, message_id):
    message = db.get(Message, message_id)
    if message and message.state == "sending":
        message.state, message.error = "uncertain", "Send intent was interrupted; reconcile before retry"
        if message.recipient_id and message.kind == "template":
            recipient = db.get(Recipient, message.recipient_id)
            recipient.state, recipient.reason = "uncertain", message.error
        return
    if not message or message.state not in ["queued", "held"]:
        return
    conversation = db.get(Conversation, message.conversation_id)
    customer = db.scalar(select(Customer).where(Customer.id == message.customer_id).with_for_update())
    allow_stop = message.payload.get("allow_optout", False)
    if message.payload.get("version") is not None and message.payload["version"] != conversation.version:
        message.state = "cancelled"
        return
    if (customer.suppressed and not allow_stop) or (
        conversation.state in ["stopped", "closed"] and not allow_stop
    ):
        message.state = "cancelled"
        if message.kind == "template":
            recipient = db.get(Recipient, message.recipient_id)
            recipient.state, recipient.reason = "skipped", "Conversation stopped or closed"
        return
    if message.kind == "template":
        campaign = db.get(Campaign, conversation.campaign_id)
        if campaign.state == "paused":
            raise Later()
        test_campaign = campaign.snapshot.get("test_campaign", False)
        reason = (
            "Internal test recipient removed"
            if test_campaign and not test_recipient_allowed(db, customer)
            else ""
        )
        reason = reason or exclusion(
            db,
            customer,
            ignore_conversation=conversation.id,
            mode=conversation.mode,
            frequency=not test_campaign,
        )
        reason = reason or campaign_readiness(db, campaign, conversation.language)
        if reason:
            message.state, message.error = "cancelled", reason
            recipient = db.get(Recipient, message.recipient_id)
            recipient.state, recipient.reason = "skipped", reason
            conversation.state = "closed"
            return
        db.get(Recipient, message.recipient_id).reason = ""
    elif conversation.mode == "live" and (
        not customer.last_inbound_at or customer.last_inbound_at < now() - timedelta(hours=24)
    ):
        message.state, message.error = "held", "Customer-service window expired; waiting for a customer reply"
        return
    if conversation.mode == "simulation":
        message.state = "simulated"
        message.provider_id = "simulation." + message.id
        if message.kind == "template":
            db.get(Recipient, message.recipient_id).state = "simulated"
        message.updated_at = now()
        return
    if not setting_value(db, "sending_enabled", settings.whatsapp_send_enabled):
        message.state, message.error = "held", "Live sending disabled"
        return
    if setting_value(db, "global_pause", False) and not allow_stop:
        raise Later()
    reserve_send_slot(db)
    message.state = "sending"
    message.attempts += 1
    message.updated_at = now()
    db.commit()  # external send intent is durable before invoking Meta
    try:
        provider_id = WhatsApp(db).send(message.payload["wire"])
    except ProviderError as exc:
        message = db.get(Message, message_id)
        message.error = str(exc)
        message.updated_at = now()
        if exc.ambiguous:
            message.state = "uncertain"
        elif exc.retry and message.attempts < 3:
            message.state = "queued"
            db.commit()
            raise Later(30 * message.attempts)
        else:
            message.state = "failed"
        if message.kind == "template":
            recipient = db.get(Recipient, message.recipient_id)
            recipient.state, recipient.reason = message.state, message.error
        return
    message = db.get(Message, message_id)
    message.provider_id = provider_id
    message.state, message.error = "submitted", ""
    message.payload = {**message.payload, "submitted_at": now().isoformat()}
    message.updated_at = now()
    if message.kind == "template":
        db.get(Recipient, message.recipient_id).state = "submitted"
        customer.last_campaign_at = now()
    apply_delivery(db, message)


def recover(db):
    cutoff = now() - timedelta(minutes=3)
    for job in db.scalars(select(Job).where(Job.state == "processing", Job.claimed_at < cutoff)):
        if job.kind == "send":
            msg = db.get(Message, job.payload["message_id"])
            if msg and msg.state == "sending":
                msg.state, msg.error = (
                    "uncertain",
                    "Worker interrupted during external send; reconcile before retry",
                )
                if msg.kind == "template" and msg.recipient_id:
                    db.get(Recipient, msg.recipient_id).state = "uncertain"
                job.state = "done"
                continue
        job.state, job.available_at = "queued", now()


def run_once():
    with SessionLocal() as db:
        recover(db)
        db.commit()
        priority = case(
            (Job.kind == "webhook", 0),
            (Job.kind == "phone_health", 0),
            (Job.kind.in_(["inspect_import", "validate_import", "cleanup_import"]), 1),
            (Job.kind == "send", 2),
            else_=3,
        )
        job = db.scalar(
            select(Job)
            .where(Job.state == "queued", Job.available_at <= now())
            .order_by(priority, Job.available_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not job:
            return False
        job.state, job.claimed_at = "processing", now()
        job.attempts += 1
        db.commit()
        try:
            if job.kind == "inspect_import":
                inspect_batch(db, job.payload["batch_id"])
            elif job.kind == "validate_import":
                validate_batch(db, job.payload["batch_id"])
            elif job.kind == "cleanup_import":
                cleanup_batch_file(db, job.payload["batch_id"])
            elif job.kind == "opening":
                prepare_opening(db, job.payload["recipient_id"])
            elif job.kind == "send":
                send_message(db, job.payload["message_id"])
            elif job.kind == "phone_health":
                refresh_phone_health(db)
            elif job.kind == "webhook":
                process_webhook(db, db.get(WebhookEvent, job.payload["event_id"]).payload)
            else:
                raise ValueError("Unsupported job kind")
            job.state, job.error = "done", ""
            db.commit()
        except (Later, TemplateRefreshPending) as exc:
            db.rollback()
            job = db.get(Job, job.id)
            job.state, job.available_at = "queued", now() + timedelta(seconds=exc.seconds)
            job.attempts = max(0, job.attempts - 1)
            if isinstance(exc, TemplateRefreshPending):
                job.error = str(exc)
                if job.kind == "opening":
                    recipient = db.get(Recipient, job.payload["recipient_id"])
                    if recipient:
                        recipient.reason = str(exc)
                elif job.kind == "send":
                    message = db.get(Message, job.payload["message_id"])
                    if message:
                        message.state, message.error = "held", str(exc)
                        if message.recipient_id:
                            db.get(Recipient, message.recipient_id).reason = str(exc)
                logger.warning("Campaign job %s waiting: %s", job.id, str(exc))
            db.commit()
        except Exception as exc:
            db.rollback()
            job = db.get(Job, job.id)
            job.error = type(exc).__name__ + ": operation failed; inspect worker diagnostics"
            job.state = (
                "failed"
                if job.attempts >= 3 or job.kind in ["inspect_import", "validate_import"]
                else "queued"
            )
            job.available_at = now() + timedelta(seconds=10)
            if job.kind in ["inspect_import", "validate_import"]:
                batch = db.get(ImportBatch, job.payload["batch_id"])
                batch.status, batch.error = "failed", str(exc)[:300]
            db.commit()
            logger.exception("Job %s failed (%s)", job.id, job.kind)
        return True


if __name__ == "__main__":
    initialize()
    logging.basicConfig(level=logging.INFO)
    logger.info("Local durable worker running; live sending enabled: %s", settings.whatsapp_send_enabled)
    last_health_schedule = 0
    last_heartbeat = 0
    while True:
        if settings.worker_heartbeat_path and time.monotonic() - last_heartbeat > 10:
            Path(settings.worker_heartbeat_path).touch()
            last_heartbeat = time.monotonic()
        if time.monotonic() - last_health_schedule > 120:
            with SessionLocal() as db:
                if secret_value(db, "whatsapp_access_token", settings.whatsapp_access_token):
                    enqueue(db, "phone-health:" + str(int(time.time() // 120)), "phone_health", {})
                    db.commit()
            last_health_schedule = time.monotonic()
        if not run_once():
            time.sleep(0.25)
