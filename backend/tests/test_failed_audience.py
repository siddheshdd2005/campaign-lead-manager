import copy
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from backend.app.campaigns import audience, exclusion
from backend.app.catalogue import CATALOGUE
from backend.app.config import settings
from backend.app.db import SessionLocal, now
from backend.app.flows import apply_delivery
from backend.app.models import (
    Campaign,
    Conversation,
    Customer,
    DeliveryEvent,
    ImportBatch,
    ImportRow,
    Lead,
    Message,
    Recipient,
    TemplateBinding,
)
from backend.app.whatsapp import ProviderError, WhatsApp
from backend.app.worker import send_message
from backend.tests.test_application import choose


def setup_case(db, state="failed", recent=True):
    batch = ImportBatch(filename="retry.xlsx", path="", status="ready", user_id="test-admin")
    customer = Customer(
        phone="+919876543210", last_campaign_at=now() if recent else now() - timedelta(days=3)
    )
    db.add_all([batch, customer])
    db.flush()
    content = CATALOGUE["campaigns"]["home_loan"]["languages"]["en"]
    binding = TemplateBinding(
        campaign_key="home_loan",
        language="en",
        template_name=content["template_name"],
        meta_language=content["meta_language"],
        status="APPROVED",
        match_error="",
        checked_at=now(),
        media_id="test-home-image",
    )
    campaign = Campaign(
        title="Retry",
        campaign_key="home_loan",
        batch_id=batch.id,
        user_id="test-admin",
        launch_key="retry-case",
        mode="live",
        snapshot={
            **copy.deepcopy(CATALOGUE),
            "bindings": {
                "en": {
                    "template_name": content["template_name"],
                    "meta_language": content["meta_language"],
                    "media_id": "test-home-image",
                }
            },
        },
    )
    db.add_all([binding, campaign])
    db.flush()
    recipient = Recipient(campaign_id=campaign.id, customer_id=customer.id, language="en", state=state)
    db.add(recipient)
    db.flush()
    conversation = Conversation(
        customer_id=customer.id,
        campaign_id=campaign.id,
        recipient_id=recipient.id,
        mode="live",
        language="en",
        node="opening",
        state="awaiting_reply",
        product="home_loan",
        flow_snapshot={**copy.deepcopy(CATALOGUE), "source_campaign": "home_loan"},
    )
    db.add(conversation)
    db.flush()
    opening = Message(
        customer_id=customer.id,
        conversation_id=conversation.id,
        recipient_id=recipient.id,
        direction="outbound",
        kind="template",
        state=state,
        provider_id="wamid.test-opening",
        dedupe_key="retry-opening",
        body=content["body"],
        payload={"submitted_at": now().isoformat(), "wire": {"type": "template"}, "version": 0},
    )
    row = ImportRow(
        batch_id=batch.id, row_number=2, customer_id=customer.id, phone=customer.phone, language="en"
    )
    db.add_all([opening, row])
    db.flush()
    return customer, conversation, recipient, opening, batch, campaign


def test_failed_opening_reimport_is_eligible_without_deleting_history(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_send_enabled", True)
    with SessionLocal() as db:
        customer, conv, recipient, message, batch, _ = setup_case(db)
        before = (customer.last_campaign_at, conv.state, message.state, recipient.state)
        assert exclusion(db, customer) == ""
        result = audience(db, batch.id, "home_loan", "en", "live")
        assert result["eligible"] == 1 and result["excluded_count"] == 0
        assert before == (customer.last_campaign_at, conv.state, message.state, recipient.state)
        assert db.scalar(select(func.count()).select_from(Message)) == 1


@pytest.mark.parametrize(
    "state", ["queued", "held", "sending", "submitted", "sent", "delivered", "read", "uncertain"]
)
def test_pending_success_and_ambiguous_openings_stay_protected(state):
    with SessionLocal() as db:
        customer, *_ = setup_case(db, state=state, recent=False)
        assert exclusion(db, customer) == "Active conversation or human handover"


@pytest.mark.parametrize(
    "evidence",
    [
        "human",
        "assigned",
        "responded",
        "inbound",
        "lead",
        "later_node",
        "team_message",
        "delivered_event",
        "read_event",
    ],
)
def test_failed_status_does_not_override_real_contact_evidence(evidence):
    with SessionLocal() as db:
        customer, conv, recipient, message, *_ = setup_case(db, recent=False)
        if evidence == "human":
            conv.state = "human"
        elif evidence == "assigned":
            conv.assigned_to = "test-admin"
        elif evidence == "responded":
            recipient.responded = True
        elif evidence == "inbound":
            db.add(
                Message(
                    customer_id=customer.id,
                    conversation_id=conv.id,
                    direction="inbound",
                    kind="text",
                    state="received",
                    dedupe_key="customer-reply",
                )
            )
        elif evidence == "lead":
            db.add(Lead(customer_id=customer.id, conversation_id=conv.id, product="home_loan"))
        elif evidence == "later_node":
            conv.node = "home.purpose"
        elif evidence == "team_message":
            db.add(
                Message(
                    customer_id=customer.id,
                    conversation_id=conv.id,
                    direction="outbound",
                    kind="text",
                    state="queued",
                    dedupe_key="team-reply",
                )
            )
        else:
            db.add(
                DeliveryEvent(
                    id=evidence,
                    provider_id=message.provider_id,
                    status=evidence.removesuffix("_event"),
                    timestamp=now(),
                )
            )
        db.flush()
        assert exclusion(db, customer) == "Active conversation or human handover"


def test_opt_out_is_never_overridden_for_failed_contact():
    with SessionLocal() as db:
        customer, *_ = setup_case(db)
        customer.suppressed = True
        assert exclusion(db, customer) == "Opted out"


def add_previous_contact(db, customer, days, payload=True):
    conv = Conversation(
        customer_id=customer.id,
        mode="live",
        state="closed",
        flow_snapshot={},
        created_at=now() - timedelta(days=days),
    )
    db.add(conv)
    db.flush()
    stamp = now() - timedelta(days=days)
    msg = Message(
        customer_id=customer.id,
        conversation_id=conv.id,
        direction="outbound",
        kind="template",
        state="read",
        provider_id="wamid.previous",
        dedupe_key="previous-contact",
        created_at=stamp,
        updated_at=now(),
        payload={"submitted_at": stamp.isoformat()} if payload else {},
    )
    db.add(msg)
    db.flush()
    return conv, msg, stamp


def test_failure_does_not_extend_cooldown_from_old_success():
    with SessionLocal() as db:
        customer, *_ = setup_case(db)
        add_previous_contact(db, customer, 3)
        assert exclusion(db, customer) == ""


def test_recent_success_still_enforces_cooldown_after_later_failure():
    with SessionLocal() as db:
        customer, *_ = setup_case(db)
        add_previous_contact(db, customer, 0.25)
        assert exclusion(db, customer) == "Campaign sent within 1 day"
        assert exclusion(db, customer, frequency=False) == ""


def test_legacy_delivery_events_recover_actual_contact_time():
    with SessionLocal() as db:
        customer, *_ = setup_case(db)
        _, message, stamp = add_previous_contact(db, customer, 3, payload=False)
        db.add(
            DeliveryEvent(id="legacy-sent", provider_id=message.provider_id, status="sent", timestamp=stamp)
        )
        db.add(
            DeliveryEvent(id="legacy-read", provider_id=message.provider_id, status="read", timestamp=now())
        )
        db.flush()
        assert exclusion(db, customer) == ""


def test_simulation_failure_does_not_change_live_legacy_cooldown():
    with SessionLocal() as db:
        customer, conv, *_ = setup_case(db)
        conv.mode = "simulation"
        db.flush()
        assert exclusion(db, customer) == "Campaign sent within 1 day"
        assert exclusion(db, customer, mode="simulation") == "Active conversation or human handover"


def test_delayed_delivery_after_failure_protects_customer_again():
    with SessionLocal() as db:
        customer, _, _, message, *_ = setup_case(db)
        assert exclusion(db, customer) == ""
        db.add(
            DeliveryEvent(
                id="late-delivery", provider_id=message.provider_id, status="delivered", timestamp=now()
            )
        )
        db.flush()
        apply_delivery(db, message)
        assert exclusion(db, customer) == "Active conversation or human handover"


def test_failure_after_sent_webhook_becomes_retryable():
    with SessionLocal() as db:
        customer, _, _, message, *_ = setup_case(db, state="sent")
        db.add(
            DeliveryEvent(
                id="old-sent",
                provider_id=message.provider_id,
                status="sent",
                timestamp=now() - timedelta(seconds=5),
            )
        )
        db.add(
            DeliveryEvent(
                id="failed-later",
                provider_id=message.provider_id,
                status="failed",
                error="Meta error 131049",
                timestamp=now(),
            )
        )
        db.flush()
        apply_delivery(db, message)
        assert message.state == "failed"
        assert exclusion(db, customer) == ""


def test_late_customer_reply_still_routes_through_original_flow():
    with SessionLocal() as db:
        customer, conv, *_ = setup_case(db)
        assert exclusion(db, customer) == ""
        choose(db, conv, 0)
        assert conv.node == "home.purpose"
        assert exclusion(db, customer) == "Active conversation or human handover"


def test_synchronous_provider_failure_is_retryable(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_send_enabled", True)

    def fail(*args, **kwargs):
        raise ProviderError("Meta rejected request (code 131026).")

    monkeypatch.setattr(WhatsApp, "send", fail)
    with SessionLocal() as db:
        customer, _, recipient, message, *_ = setup_case(db, state="queued")
        customer.last_campaign_at = None
        message.provider_id = None
        recipient.state = "prepared"
        send_message(db, message.id)
        db.flush()
        assert message.state == "failed" and recipient.state == "failed"
        assert exclusion(db, customer) == ""


def test_multiple_failed_conversations_do_not_hide_another_active_success():
    with SessionLocal() as db:
        customer, *_ = setup_case(db)
        previous, _, _ = add_previous_contact(db, customer, 3)
        previous.state = "awaiting_reply"
        previous.node = "opening"
        db.flush()
        assert exclusion(db, customer) == "Active conversation or human handover"
